"""Research 2026-12-05: read-only measurements on the v002 backtest, no strategy change.

Answers the inbox questions of 2026-11-25 and 2026-11-26 about the band between the
SMA200 and the exit level (0.97 x SMA200), where v002 neither buys nor sells on trend.

States of the trend filter on each simulated day (MSCI World ETF close vs SMA200):
  ON   close > SMA                  (entries allowed)
  BAND 0.97 x SMA <= close <= SMA   (no entries, no trend sale)
  EXIT close < 0.97 x SMA           (everything is sold)

A. How often each state occurs, how many separate spells "not ON" there are, and how
   long they last (a spell of 1-3 days is the "flicker" of 2026-11-25/26).
B. Exit windows (first 3 trading days of a month): how many had at least one BAND day,
   whether the simulation sold anything in them, and how many trading days the freed
   slots then stayed empty. Benchmark return over the 21 trading days after the window,
   by the window's state.
C. Slot-days lost: days on which the book had an empty slot and the filter was BAND
   (a buy would have been allowed if the rule were "above the exit level"), split by
   spell length. This is the size of the refill cost the inbox asked about.

    uv run python research/candidates/2026-12-05_study.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from finance import mandate as mandate_mod  # noqa: E402
from strategy import backtest as bt  # noqa: E402
from strategy import data as data_mod  # noqa: E402

WINDOW = 3
FWD = 21


def main() -> int:
    man = mandate_mod.load()
    universe = data_mod.load_universe()
    closes = data_mod.closes_by_isin().sort_index()
    fr = bt.Frictions(fee_eur=man.order_fee_eur, crypto_surcharge=man.crypto_etp_spread_surcharge)
    strategy, _ = bt.load_strategy("current")
    params = strategy.load_params()
    warm = int(params["momentum"]["min_history_days"]) + 5
    start, end = closes.index[warm], closes.index.max()
    sim = bt.simulate(strategy, params, closes, universe, start=start, end=end, initial=1000.0, fr=fr, man=man)
    nav = sim["nav"]
    days = nav.index
    top_n = int(params["selection"]["top_n"])
    band = float(params["trend"]["exit_band"])
    tr = params["trend"]["isin"]
    px = closes[tr].dropna()
    sma = px.rolling(int(params["trend"]["sma_days"])).mean()
    px, sma = px.reindex(days, method="ffill"), sma.reindex(days, method="ffill")
    state = pd.Series("BAND", index=days)
    state[px > sma] = "ON"
    state[px < sma * (1 - band)] = "EXIT"
    print(f"v002 simulation {days[0].date()} -> {days[-1].date()}, {len(days)} days, {len(sim['trades'])} trades")

    # holdings count at the end of each day
    by_day: dict = {}
    for t in sim["trades"]:
        by_day.setdefault(t["date"], []).append(t)
    held: set = set()
    n_end = {}
    for d in days:
        for t in by_day.get(str(d.date()), []):
            (held.add if t["side"] == "buy" else held.discard)(t["isin"])
        n_end[d] = len(held)
    n_end = pd.Series(n_end)

    # A. states and spells
    print("\n## A. filter states")
    for s in ("ON", "BAND", "EXIT"):
        print(f"  {s:4s} {int((state == s).sum()):5d} days ({(state == s).mean():.1%})")
    spells = []
    i = 0
    while i < len(days):
        if state.iloc[i] == "ON":
            i += 1
            continue
        j = i
        while j < len(days) and state.iloc[j] != "ON":
            j += 1
        seg = state.iloc[i:j]
        spells.append({"start": days[i].date(), "days": j - i, "reached_exit": bool((seg == "EXIT").any())})
        i = j
    sp = pd.DataFrame(spells)
    print(f"  spells not ON: {len(sp)}; reached EXIT: {int(sp.reached_exit.sum())}")
    for lo, hi, lab in [(1, 1, "1 day"), (2, 3, "2-3 days"), (4, 10, "4-10 days"), (11, 10**6, "11+ days")]:
        g = sp[(sp.days >= lo) & (sp.days <= hi)]
        print(f"  {lab:9s} {len(g):3d} spells, of which reached EXIT {int(g.reached_exit.sum())}")
    print(f"  spells of 1-3 days per year: {len(sp[sp.days <= 3]) / (len(days) / 252):.1f}")

    # B. exit windows by state
    month_first = [k for k in range(1, len(days)) if days[k].month != days[k - 1].month]
    rows = []
    for k in month_first:
        if k + WINDOW > len(days):
            continue
        wd = days[k:k + WINDOW]
        st = state[wd]
        sells = sum(1 for d in wd for t in by_day.get(str(d.date()), []) if t["side"] == "sell")
        wstate = "EXIT" if (st == "EXIT").any() else ("BAND" if (st == "BAND").any() else "ON")
        # days after the window with an empty slot before the book is full again (or trend exit)
        last = k + WINDOW - 1
        empty = 0
        m = last + 1
        while m < len(days) and n_end.iloc[m - 1] < top_n and state.iloc[m] != "EXIT" and n_end.iloc[m - 1] > 0:
            empty += 1
            m += 1
        fwd_end = min(last + FWD, len(days) - 1)
        rows.append({"window": str(days[k].date()), "state": wstate, "band_days": int((st == "BAND").sum()),
                     "sells": sells, "held_after": int(n_end.iloc[last]), "empty_days_after": empty,
                     "bench_fwd21": px.iloc[fwd_end] / px.iloc[last] - 1})
    w = pd.DataFrame(rows)
    print(f"\n## B. exit windows: {len(w)}")
    for s in ("ON", "BAND", "EXIT"):
        g = w[w.state == s]
        if g.empty:
            print(f"  {s:4s} n=0")
            continue
        print(f"  {s:4s} n={len(g):3d}  with sales {int((g.sells > 0).sum()):3d}  "
              f"bench next 21d mean {g.bench_fwd21.mean():+.2%} median {g.bench_fwd21.median():+.2%}")
    bw = w[w.state == "BAND"]
    if not bw.empty:
        print(bw.round(4).to_string(index=False))

    # C. slot-days lost in BAND
    inv = n_end.shift(1).fillna(0)
    lost = ((top_n - inv).clip(lower=0) * ((state == "BAND") & (inv > 0))).astype(int)
    total_slot_days = int(((top_n - inv).clip(lower=0) * (inv > 0)).sum())
    print(f"\n## C. empty slot-days while partly invested: {total_slot_days}; of which in BAND: {int(lost.sum())} "
          f"({lost.sum() / max(len(days), 1) / top_n:.2%} of all slot-days)")
    # attribute BAND slot-days to the length of their spell
    i = 0
    by_len = {"1-3": 0, "4+": 0}
    while i < len(days):
        if state.iloc[i] == "ON":
            i += 1
            continue
        j = i
        while j < len(days) and state.iloc[j] != "ON":
            j += 1
        key = "1-3" if j - i <= 3 else "4+"
        by_len[key] += int(lost.iloc[i:j].sum())
        i = j
    print(f"  BAND slot-days in spells of 1-3 days: {by_len['1-3']}; in longer spells: {by_len['4+']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
