# Research inbox

Observations and ideas from the daily sessions for the next weekly research session.
Append dated items at the end. The research session clears this file after addressing
each item in its entry.

cleared on 2026-12-19 by the research session

- 2026-12-21 (daily session): from 18 to 21 Dec the 12-1 momentum of nearly every
  instrument fell sharply with almost no price change (VanEck Semiconductor 56.0% →
  35.1%, rank 1 → 4; ASML 43.6% → 30.7%; benchmark 14.8% → 10.6%; value fund's margin
  over rank 7 from 8.0 to 3.4 points). The cause appears to be the `t-21` point moving
  onto or next to 20 Nov 2026, a broad sell-off (EUNL.DE -3.2%, ASML -9.2%). So the
  rank at an exit check depends heavily on which single day sits at `t-21`. Question,
  not a proposal: how often in the backtest does a holding's exit/keep outcome at a
  window flip if the check is shifted by one or two trading days? If often, that is
  noise the strategy pays fees for. (The v001→v002 skip-month and blend tests in
  `STRATEGY.md` are related; this one is about single-day sensitivity, not lookback.)
- 2026-12-22 (daily session), follow-up to the item above: one day later the jump
  reversed. On a -3.95% day the VanEck Semiconductor score went 35.1% → 48.8% (rank
  4 → 2), ASML 30.7% → 41.6%, benchmark 10.6% → 13.9%; the value fund's margin over
  rank 7 went back from 3.4 to 6.7 points. This supports the `t-21` explanation: one
  day's move at the reference point outweighed the day's own price move.
- 2026-12-23 (daily session), second follow-up: the swing went the other way again.
  On a +1.05% day the VanEck Semiconductor score fell 48.8% → 34.7% (rank 2 → 4),
  ASML 41.6% → 32.7%, benchmark 13.9% → 11.8%; the value fund's margin over rank 7
  (iShares S&P 500 Health Care) shrank from 6.7 to 1.4 points. Three sessions in a row
  scores moved by 10+ points with little price change. With the 4–6 Jan window close,
  whether the value fund is kept may come down to which single day sits at `t-21`.
