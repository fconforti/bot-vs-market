"""Candidate 2026-12-26_smooth_endpoints: v002 with each momentum endpoint averaged over 5 closes.

    generate(state, market, params) -> list[ProposedOrder]

Identical to strategy/current.py (v002) except for one rule, parameter in [momentum]:
- The score used everywhere v002 uses "momentum" (ranking, the negative-momentum exit
  at the monthly check, the positive-momentum entry condition) is
      mean(close[t-21-k+1 .. t-21]) / mean(close[t-252-k+1 .. t-252]) - 1
  with k = `endpoint_avg_days` (5). The recent end uses only closes up to t-21, as in
  v002. k was fixed before the first run and is not swept.

Question it answers (research inbox 2026-12-21/22/23): the 12-1 score jumps by 10-20
points in a day when a large one-day move sits at the t-21 (or t-252) point. Does
removing that single-day dependence reduce turnover without costing return?
"""
from __future__ import annotations

import math
import sys
import tomllib
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from finance.models import MarketData, PortfolioState, ProposedOrder  # noqa: E402

VERSION = "v002-smooth_endpoints"
PARAMS_PATH = Path(__file__).resolve().with_suffix(".toml")


def load_params(path: Path | None = None) -> dict:
    with (path or PARAMS_PATH).open("rb") as fh:
        return tomllib.load(fh)


def _trading_days_this_month(index: pd.DatetimeIndex, as_of: pd.Timestamp) -> int:
    month = index[(index.year == as_of.year) & (index.month == as_of.month) & (index <= as_of)]
    return len(month)


def signals(market: MarketData, params: dict) -> dict:
    """Everything the decision needs, as plain numbers, so the journal can show them."""
    hist = market.history()
    p_tr, p_mo, p_sel = params["trend"], params["momentum"], params["selection"]
    as_of = pd.Timestamp(market.as_of)
    out: dict = {"as_of": market.as_of.isoformat(), "version": params.get("version", VERSION)}

    bench = p_tr["isin"]
    if bench not in hist.columns or hist[bench].dropna().shape[0] < p_tr["sma_days"]:
        out["trend_on"] = False
        out["trend_exit"] = True
        out["trend_note"] = f"trend series {bench} missing or shorter than {p_tr['sma_days']} days: treated as trend OFF"
        out["ranking"] = []
        return out
    b = hist[bench].dropna()
    sma = b.rolling(p_tr["sma_days"]).mean().iloc[-1]
    last = b.iloc[-1]
    band = float(p_tr.get("exit_band", 0.0))
    out["trend_on"] = bool(last > sma)                      # entries allowed
    out["trend_exit"] = bool(last < sma * (1.0 - band))      # everything is sold
    out["trend_close"] = round(float(last), 4)
    out["trend_sma"] = round(float(sma), 4)
    out["trend_last_date"] = b.index[-1].strftime("%Y-%m-%d")

    sleeve = market.universe[market.universe["type"].isin(p_sel["sleeve_types"])]
    look, skip, min_hist = p_mo["lookback_days"], p_mo["skip_days"], p_mo["min_history_days"]
    k = int(p_mo["endpoint_avg_days"])
    rows = []
    for row in sleeve.itertuples():
        if row.isin not in hist.columns:
            continue
        s = hist[row.isin].dropna()
        if len(s) < max(min_hist, look + k):
            continue
        # The strategy runs after the close, so the last row is "today".
        # Recent end: rows -1-skip-(k-1) .. -1-skip; far end: rows -1-look-(k-1) .. -1-look.
        recent = s.iloc[len(s) - 1 - skip - (k - 1): len(s) - skip].mean()
        far = s.iloc[len(s) - 1 - look - (k - 1): len(s) - look].mean()
        mom = float(recent / far - 1.0)
        if not math.isfinite(mom):
            continue
        rows.append({"isin": row.isin, "name": row.name, "type": row.type, "momentum": mom,
                     "last_close": float(s.iloc[-1]), "last_date": s.index[-1].strftime("%Y-%m-%d")})
    rows.sort(key=lambda r: (-r["momentum"], r["isin"]))
    for i, r in enumerate(rows, start=1):
        r["rank"] = i
        r["momentum"] = round(r["momentum"], 4)
    out["ranking"] = rows
    out["rebalance_window"] = _trading_days_this_month(hist.index, as_of) <= p_sel["rebalance_window_days"]
    out["trading_day_of_month"] = _trading_days_this_month(hist.index, as_of)
    return out


def generate(state: PortfolioState, market: MarketData, params: dict) -> list[ProposedOrder]:
    sig = signals(market, params)
    p_sel, p_sz = params["selection"], params["sizing"]
    top_n, hold_rank = int(p_sel["top_n"]), int(p_sel["hold_rank"])
    rank = {r["isin"]: r for r in sig["ranking"]}
    sleeve_isins = set(market.universe.loc[market.universe["type"].isin(p_sel["sleeve_types"]), "isin"])
    names = dict(zip(market.universe["isin"], market.universe["name"]))

    held = [p for p in state.positions if p.isin in sleeve_isins and p.quantity > 0]
    sells: list[ProposedOrder] = []
    buys: list[ProposedOrder] = []

    if sig.get("trend_exit"):
        note = sig.get("trend_note") or (
            f"trend filter OFF: {params['trend']['isin']} close {sig['trend_close']} is more than "
            f"{float(params['trend'].get('exit_band', 0.0)):.0%} below SMA{params['trend']['sma_days']} {sig['trend_sma']}")
        for p in held:
            sells.append(ProposedOrder(isin=p.isin, side="sell", quantity=p.quantity, name=p.name,
                                       rationale=f"Exit whole position: {note}."))
        sells.sort(key=lambda o: o.isin)
        return sells[: int(p_sz["max_orders_per_day"])]

    window_only = bool(p_sel.get("exits_only_in_rebalance_window", True))
    in_window = sig["rebalance_window"] or not window_only
    keep: list = []
    for p in held:
        r = rank.get(p.isin)
        if r is None:
            sells.append(ProposedOrder(isin=p.isin, side="sell", quantity=p.quantity, name=p.name,
                                       rationale="Exit whole position: instrument no longer rankable (missing data or dropped from universe)."))
            continue
        if in_window and p_sel.get("exit_on_negative_momentum", True) and r["momentum"] < 0:
            sells.append(ProposedOrder(isin=p.isin, side="sell", quantity=p.quantity, name=p.name,
                                       rationale=f"Exit whole position at monthly rebalance: smoothed 12-1 momentum {r['momentum']:+.1%} is negative (rank {r['rank']})."))
            continue
        if in_window and r["rank"] > hold_rank:
            sells.append(ProposedOrder(isin=p.isin, side="sell", quantity=p.quantity, name=p.name,
                                       rationale=f"Exit whole position at monthly rebalance: rank {r['rank']} is worse than hold rank {hold_rank} (momentum {r['momentum']:+.1%})."))
            continue
        keep.append(p)

    keep_isins = {p.isin for p in keep}
    slots = top_n - len(keep)
    nav = state.nav
    spendable = state.cash - float(p_sz["cash_reserve_eur"]) - state.pending_buy_orders_eur
    target_value = nav * float(p_sz["target_weight"])
    order_cap = nav * float(p_sz["order_cap_pct_of_nav"])
    min_order = float(p_sz["min_order_eur"])

    buffer = 1.0 + float(p_sz["price_buffer"])
    candidates = [] if not sig["trend_on"] else \
        [r for r in sig["ranking"] if r["isin"] not in keep_isins and r["momentum"] > 0]
    for r in candidates:
        if len(buys) >= slots:
            break
        current = state.weight(r["isin"]) * nav
        budget = min(target_value - current, order_cap, spendable)
        price = float(r["last_close"])
        shares = math.floor(budget / (price * buffer)) if price > 0 else 0
        est = shares * price
        if shares < 1 or est < min_order:
            continue
        buys.append(ProposedOrder(
            isin=r["isin"], side="buy", quantity=float(shares), name=names.get(r["isin"], r["name"]),
            rationale=(f"Enter: rank {r['rank']} of {len(sig['ranking'])} by smoothed 12-1 momentum ({r['momentum']:+.1%}); "
                       f"trend ON ({params['trend']['isin']} {sig['trend_close']} > SMA{params['trend']['sma_days']} {sig['trend_sma']}); "
                       f"{shares} shares at about {price:.2f} EUR = {est:.2f} EUR, target weight {p_sz['target_weight']:.0%} of NAV {nav:.2f} EUR."),
        ))
        spendable -= est * buffer

    sells.sort(key=lambda o: rank.get(o.isin, {}).get("rank", 10_000), reverse=True)
    orders = sells + buys
    return orders[: int(p_sz["max_orders_per_day"])]
