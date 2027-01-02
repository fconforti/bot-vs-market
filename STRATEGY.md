# Strategy

Current version: **v002** (2026-10-19). Live algorithm: `strategy/current.py`, parameters:
`strategy/params.toml`, universe: `strategy/universe.csv`. Frozen copy:
`strategy/versions/v002_2026-10-19.py` / `.toml`. Backtest: `research/backtests/v002.json`.

## v002 in plain language

A slow, trend-filtered momentum rotation over a fixed list of 42 liquid instruments
(24 ETFs, 2 gold ETCs, 1 bitcoin ETP, 15 large-cap stocks). Everything is priced in
EUR on Xetra/gettex listings. When the trend is off, the account holds cash at the
broker; there is no cash-like instrument on the list.

1. **Trend filter with a band.** New positions are only opened while the MSCI World
   ETF (`IE00B4L5Y983`) closes above its 200-day simple moving average. Everything is
   sold once it closes more than 3% *below* that average. In between, nothing changes.
   The band exists because the index crosses its average many times a year; without
   it the strategy sold and re-bought the whole book on every wobble.
2. **Ranking.** 12-1 month momentum: `close[t-21] / close[t-252] - 1`, computed after
   each close on every instrument in the list. Instruments with fewer than 260 days
   of history are not ranked.
3. **Holding rule.** Hold up to 4 positions, equal target weight 25% of NAV each.
   Free slots are filled, any day, with the best-ranked instruments not already held,
   provided their momentum is positive.
4. **Exits.** Only in the first 3 trading days of each month: a held instrument is sold
   if its momentum is negative or its rank is worse than 7. Outside that window, only
   the trend filter can sell. This hysteresis (enter at rank 4 or better, leave at rank
   8 or worse) is what keeps turnover down.
5. **Sizing, in whole shares.** The broker fills one-off orders in whole shares only.
   Each buy gets a budget of `min(target - current, 24% of NAV, spendable cash)` and
   buys as many whole shares as fit at the last close plus 1%. An instrument whose
   single share costs more than the budget is passed over for the next one in the
   ranking (at EUR 1,000 that rules out about a quarter of the list, from ASML to the
   S&P 500 ETF). Buys under EUR 100 are skipped (the mandate allows EUR 25, but at
   EUR 0.99 per order that is a 4% fee). Sells are whole positions. There are no top-ups.
6. **Two orders a day**, sells first. A full rotation takes a few days by design.

What it is not: it does not use volatility targeting (pointless on four positions and
EUR 1,000), it does not short, it does not use limit orders (the CLI cannot list open
orders), and it does not look at news. The daily session reads news and may refuse to
trade, but may not change the orders.

## Costs assumed

Scalable FREE plan on EIX: EUR 0.99 per order. Spread model: 0.25% for ETFs/ETCs,
0.50% for single stocks, plus 0.99% on the bitcoin ETP. Execution at the same day's
close plus half the spread, which is closer to an 18:15 fill on EIX than the usual
"next open" assumption.

## Backtest, 2013-01-18 to 2026-10-16 (EUR 1,000 start)

| | v002 | v001 (fractional) | MSCI World buy-and-hold |
|---|---|---|---|
| CAGR | 17.0% | 17.5% | 13.0% |
| Max drawdown | -25.1% | -30.1% | -33.6% |
| Sharpe (daily, rf 0) | 0.84 | 0.82 | 0.87 |
| Volatility | 21% | 21% | 15% |
| Trades | 262 | 262 | 1 |
| Fees paid | EUR 259 | EUR 259 | EUR 1 |
| Turnover per year | 3.4x NAV | 3.7x NAV | 0 |
| In-sample CAGR (first 70%) | 15.9% | 16.9% | 12.2% |
| Out-of-sample CAGR (last 30%) | 20.0% | 19.5% | 15.1% |

Chart: `research/backtests/v002.png`. The period ends 2026-10-19 for v002 and
2026-10-16 for v001.

### Why these numbers should not be trusted much

- **Survivorship bias, the big one.** The universe is a list written in October 2026.
  It contains NVIDIA, Tesla, Rheinmetall, ASML and a semiconductor ETF because they
  are large *today*. A momentum rule run over the last decade on that list will
  "discover" them. The honest expectation for live performance is far below 17%.
  The ETF-only part of the universe is less affected; a research session should
  measure the strategy on ETFs only.
- **One regime.** 2013 to 2026 was mostly a long equity bull market with two sharp
  crashes (2020, 2022). Trend following looks good in exactly that. It bleeds in
  sideways, choppy markets (2015 to 2016 in this very backtest, in-sample CAGR 7%
  in the first variants).
- **Costs are modelled, not measured.** Spreads at 18:15 on EIX for single stocks may
  be wider than 0.5%. The first weeks of live fills will tell.
- **Variants were looked at.** Before fixing v001 I ran five structural variants on the
  same data (see changelog). v001 is the one with the two mechanism-justified fixes,
  not the one with the best number.

## What the daily session should watch

- Trend filter state and distance from the SMA. A close within 1% of the exit level
  means the whole book may be sold tomorrow.
- Fills versus preview: slippage above 0.5% on an ETF is a data point for the inbox.
- Rejections by the guardrails (`trades/*.json` with status `rejected`): they mean the
  algorithm and the account disagree about something.

## Changelog

### Research 2027-01-02 (no new version)

No hypothesis. The inbox asked whether an exactly repeated close should be flagged as stale
before the January window. Dismissed: the score uses only the closes at `t-21` and `t-252`,
so a repeated latest close cannot change that day's rank, and both reported repeats were
within about 0.25% of the broker's own prices. For the same reason the January scores can be
computed in advance: by hand, the four holdings rank 1st to 5th on 4, 5 and 6 January, each
at least 8 points above 8th place, so no rank-based sale is expected. Live week +1.1% vs
MSCI World +1.1% (23 to 29 Dec); the 2026-12-30 session aborted on an expired login. Year
end: simulated 2026 +4.4% vs +19.3%. The simulation beat the benchmark in 6 of 14 calendar
years, and its whole advantage comes from 2020 and 2024. Weekly check: CAGR 15.9% (15.8%),
out of sample 17.6% (17.3%), max drawdown -25.3% (unchanged). Details:
`research/2027-01-02.md`.

### Research 2026-12-26 (no new version)

Tested one hypothesis, from three daily-session notes (21–23 Dec) that the 12-1 score
jumped by 10–20 points a day with little price change, as a sharp sell-off day (20 Nov)
passed through the `t-21` point: average each endpoint of the score over 5 closes
(`mean(close[t-25..t-21]) / mean(close[t-256..t-252]) - 1`), everything else unchanged.
Width fixed before the run, not swept. The claimed benefit was less churn. Rejected on
the pre-set bar, which required all four: at least 10% fewer trades (failed: 244 vs 264,
-7.6%), CAGR within 0.5 points in every period (passed: 17.9% vs 15.8%, in sample 16.5%
vs 15.2%, out of sample 21.3% vs 17.3%), full-period max drawdown at most 1 point deeper
(failed: -27.4% vs -25.3%, 2022 -18.4% vs -7.6%), worse in at most 8 of 14 years (passed:
6). The higher CAGR is read as path dependence, not edge: two economically equivalent
rules differ by 2–4 points a year in this backtest, which sets the noise floor for future
candidates. Not to be retested with other widths. Live week +1.0% vs MSCI World +0.8%
(18 to 23 Dec); simulation -0.6%. Weekly check: CAGR 15.8% (15.9%), out of sample 17.3%
(17.5%), max drawdown -25.3% (unchanged), simulated 2026 to date +2.9% vs +17.4%. January
window 4–6 Jan; the world value fund is 1.4 points above rank 7. Details:
`research/2026-12-26.md`, `research/candidates/2026-12-26_smooth_endpoints.*`.

### Research 2026-12-19 (no new version)

No hypothesis. Live week +3.1% vs MSCI World +2.8% (11 to 18 Dec), after a chip rebound
and higher oil; the simulation gained 3.8% (it holds ASML and more of the semiconductor
fund). No orders were possible (mid-month, all slots full); the 2026-12-16 session aborted
on an expired login. The inbox asked how much of the portfolio-vs-benchmark gap comes from
valuing the holdings at the 18:15 broker mid while the benchmark uses the Xetra close.
Answered: priced at Xetra closes the portfolio was EUR 934.23 on 18 Dec instead of 936.43,
a gap of 6.4 points instead of 6.2. The effect is a few tenths of a point at any date and
does not accumulate; symmetric valuation is a measurement fix for the owner. Weekly check:
CAGR 15.9% (15.6%), out of sample 17.5% (16.5%), max drawdown -25.3% (unchanged),
simulated 2026 to date +3.5% vs +16.4%. Next exit window 4–6 Jan; the broker login must
be renewed by 3 Jan for it to run. Details: `research/2026-12-19.md`.

### Research 2026-12-12 (no new version)

Tested one hypothesis, from the daily sessions' question after oil fell to a four-month
low and both energy funds lost over 4% in a day while their momentum rose: rank on
`0.5 × (12-1) + 0.5 × (6-1)` momentum instead of 12-1 alone, everything else unchanged.
One parameter pair, fixed before the run. Rejected on the pre-set bar, which required
all four conditions: CAGR higher in all periods (passed: 19.7% vs 15.6%, in sample 17.1%
vs 15.3%, out of sample 26.1% vs 16.5%), trading at most 20% higher (passed: 272 vs 264
trades), better in at least 8 of 14 years (passed: 9), full-period max drawdown at most
1 point deeper (failed: -28.4% vs -25.3%, a fall spanning 2022–2023). The bar was not
relaxed after the fact. Three years (2013, 2024, 2025) carry more than the whole CAGR gap,
and the survivor universe likely favours a faster signal. The candidate's simulated book
today holds both energy funds, so it does not address the case that prompted it. The
blend form is closed; faster momentum is reopened only as a pre-registered ETF-only test.
Live week -3.1% vs MSCI World -2.3%; the 2026-12-08 session aborted on an expired login.
Weekly check: CAGR 15.6% (15.8% a week ago), out of sample 16.5% (17.1%), max drawdown
-25.3% (unchanged). Details: `research/2026-12-12.md`,
`research/candidates/2026-12-12_blend_6m.*`.

### Research 2026-12-05 (no new version)

No hypothesis. Covers two weeks: the 2026-11-28 research run left no record (open in
`OPERATIONS.md`). Live +5.4% vs MSCI World +5.7% (20 Nov to 4 Dec). The December window
kept all four holdings (ranks 1, 2, 3, 5 on 2 Dec); the 1 Dec session did not run. The
inbox asked about the band between the SMA200 and the exit level after one close below
the average on 25 Nov. Answered from the code: a slot freed by a window sale is refilled
on the next trading day at the earliest, so a one-day dip on a window day costs nothing.
A k-day spell delays the refill by k-1 days, with no fee cost. How often this happened in
the history is measured by `research/candidates/2026-12-05_study.py`, which the research
runner is not allowed to execute. A change to the band's entry rule is not tested until
that number exists. Weekly check: CAGR 15.8% (15.5% two weeks ago), out of sample 17.1%
(16.0%). The full-period max drawdown is now -25.3%, set in late November 2026, replacing
the in-sample -25.1%. Simulated 2026 to date: +1.8% vs +16.0% for MSCI World. Details:
`research/2026-12-05.md`.

### Research 2026-11-21 (no new version)

No hypothesis. Worst live week so far (-6.3% vs -5.9% for MSCI World), from an oil fall
hitting both energy funds at once and an 11.6% one-day fall in the semiconductor fund;
the simulation lost the same -6.3% over the same days. The daily sessions' questions
repeat mechanisms already tested and rejected with a no-retest condition: a correlation
cap is another grouping of the 2026-10-24 one-per-group test, and selling a holding after
a sharp fall between windows was tested at the window (2026-10-31) and on any day
(2026-11-14). The benchmark-timing question (Xetra close vs 18:15 broker mid) is a
measurement fix for the owner, not a strategy change. Weekly check: CAGR 15.5% (16.1% a
week ago), out of sample 16.0% (17.9%), out-of-sample max drawdown -23.9% (-21.5%).
Details: `research/2026-11-21.md`.

### Research 2026-11-14 (no new version)

Tested one hypothesis, from the daily sessions' question after the Nvidia CEO exit hit
the semiconductor fund: a per-position stop between monthly checks. On any day, sell a
holding that closes more than 10% below its 21-day high, and do not buy an instrument
in that state. A stop from the purchase price, as asked, cannot be backtested (the
harness gives the strategy no entry price); the 21-day high is the stateless proxy.
Values fixed before the run, not swept. Rejected on the pre-set bar (four of five
conditions failed): CAGR 10.9% vs 16.1%, max drawdown -27.4% vs -25.1%, turnover 12.1x
vs 3.5x NAV per year, 758 vs 264 trades, EUR 750 vs 261 in fees; out of sample 17.1% vs
17.9%. Better in 7 of 14 years (the choppy ones), much worse in the trending years
(2020, 2021, 2024). A 10% fall from a recent high is routine for the instruments this
strategy buys, so a stop fires about 18 extra round trips a year. Not to be retested
with another threshold; reopen only if the harness gains entry prices. Details:
`research/2026-11-14.md`, `research/candidates/2026-11-14_trailing_stop.*`.

### Research 2026-11-07 (no new version)

No hypothesis. The worst live week so far (-7.5% vs -1.8% for MSCI World: oil reversal
on the energy funds, then an 8% one-day fall in the semiconductor fund) raised the
skip-month question again. It was tested and rejected on 2026-10-31, with the condition
that it is reopened only for a new mechanism, not a new threshold; this week gave new
instances, not a new mechanism. The exit window stays defined in calendar trading days,
not "sessions that ran": an uptime-dependent rule cannot be backtested, and the window's
three days already absorb one lost session. The descriptive measurements the daily
sessions asked for are written (`research/candidates/2026-11-07_study.py`) but were not
run. One week moved the backtest's out-of-sample CAGR from 18.7% to 17.0%; differences
between candidates of that size are noise. Details: `research/2026-11-07.md`.

### Research 2026-10-31 (no new version)

Tested one hypothesis, from the daily session's question about the skipped month: at
the monthly check, sell any holding whose last-month return is below -10%, and do not
buy such an instrument on any day. One threshold, fixed before the run. Rejected on the
pre-set bar: full-period CAGR 15.7% vs 16.4%, max drawdown -27.6% vs -25.1%, turnover
5.6x vs 3.4x NAV per year (+63%), 358 vs 262 trades. Out of sample it was higher (24.7%
vs 18.7%, mostly 2023), in sample much lower (12.2% vs 15.6%); worse in 9 of 14 years.
Conclusion recorded so the question is not reopened on every sharp down day: over this
history, acting on the skipped month cost money. Details: `research/2026-10-31.md`,
`research/candidates/2026-10-31_crash_exit.*`.

The stale-instrument ranking fix queued on 2026-10-24 was dismissed: the observed
staleness shifts a 231-day window by 1-2 days, and the obvious fix would sell held
instruments as "no longer rankable" or rank half the universe on partial-day rows.

### Research 2026-10-24 (no new version)

Tested one hypothesis: at most one holding per group of near-duplicate instruments
(two energy ETFs, the tech/semiconductor cluster, and so on), applied at entries only.
Groups and the adoption bar were written before the run. The bar was about risk (max
drawdown at least 3 points better, full period and out of sample) and it failed:
-25.3% vs -25.1% full period, -17.3% vs -20.2% out of sample. CAGR was higher
(17.4% vs 16.7%, out of sample 22.9% vs 18.4%) but lower in sample, mostly from one
year (2024), with 21% more trades. Rejected; not to be retested with other groupings.
Details: `research/2026-10-24.md`, `research/candidates/2026-10-24_one_per_group.*`.

Correction to the v002 entry below: share-count buys are checked against a preview
value within **3%** of quantity x quote (`SELL_VOLUME_TOLERANCE = 0.03` in
`bin/guardrails.py`), not 2%. The code was right; the text was wrong.

### Universe trim (2026-10-20, no new version)

Two cash-like ETFs (Xtrackers II EUR Overnight Rate Swap, iShares eb.rexx Government
Germany 0-1yr) were removed from `strategy/universe.csv` and from the CLI allow-list.
They were left over from the brief's idea of parking cash in a short-duration bond ETF
when the trend is off; v001 dropped that rule (the account simply holds cash) and no
version ranked or bought them. On EUR 1,000 the idea is not worth revisiting: a few
months at about 2% a year is roughly EUR 5, which two EUR 0.99 fees nearly eat. The
backtest is unchanged (it never traded them; `research/backtests/v002.json` still
records 44 instruments as of its run date).

### v002 (2026-10-19) whole-share sizing

Not a research result: a correction found before the first live order. The first
previews against the real account showed that Scalable fills one-off orders in whole
shares, rounded down at the ask. v001's EUR-amount buys came back 24% short (2 shares
of the semiconductor ETF, EUR 182 instead of 240, rejected by the guardrails'
1% amount check) or not at all (ASML: "below one share at current askPrice 1486").

v002 changes only the sizing: buys are share counts, `floor(budget / (close * 1.01))`,
and a candidate whose one share does not fit the budget is passed over for the next
in the ranking instead of leaving the slot empty. The guardrails already handled
share-count buys (preview shares must match exactly, value within 2% of quantity x
quote). Signals, ranking, exits and every other parameter are unchanged. Same data,
same frictions: CAGR 17.0% vs 17.5%, max drawdown -25% vs -30%, 262 trades in both.
The lower drawdown is a side effect of skipping the most expensive names, not a
reason for the change.

### v001 universe fix (2026-10-19, before the first live order)

`strategy/universe.csv` paired the Xtrackers MSCI World Financials prices (`XDWF.DE`)
with the ISIN of the Consumer Staples ETF (`IE00BM67HN09`). Found by the first
`data.py --check-live` against the real account (23% close-vs-quote gap). The ISIN is
now `IE00BM67HL84`, which Scalable quotes at the `XDWF.DE` price. The backtest already
used the Financials prices, so its numbers do not change and this is not a new version.

### v001 (2026-10-18) initial version

Written by the build session. Design history, in order, all on the same data and
frictions (CAGR / max drawdown / trades / out-of-sample CAGR):

| Variant | Change | CAGR | MaxDD | Trades | OOS CAGR |
|---|---|---|---|---|---|
| A | exits checked daily, trend filter without band | 8.8% | -40% | 582 | 20.0% |
| B | exits only in the monthly window | 10.6% | -35% | 506 | 18.9% |
| **C = v001** | B plus 3% trend exit band | **17.5%** | **-30%** | **262** | **19.5%** |
| D | C with 3 positions, hold rank 6 | 13.9% | -29% | 201 | 20.3% |
| E | C with hold rank 10 | 23.0% | -28% | 196 | 22.6% |

A and B showed that the trend filter, not the ranking, caused most of the churn: the
index crossed its 200-day average dozens of times and each cross sold and re-bought
four positions. The band (C) halved the number of trades. D and E are parameter
choices made after seeing results, so they are *not* adopted; E is the first
candidate for the research loop, with the explicit warning that a wider hold band
mostly means "hold the winners longer", which on a survivor universe is exactly
where look-ahead hides. Benchmark over the same period: 13.1% CAGR, -33.6% max drawdown.
