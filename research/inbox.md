# Research inbox

Observations and ideas from the daily sessions for the next weekly research session.
Append dated items at the end. The research session clears this file after addressing
each item in its entry.

cleared on 2026-12-26 by the research session

## 2026-12-29: repeated closes not flagged as stale

Two days in a row, one instrument's Xetra close in `data/prices/closes.csv` equalled
its previous close to six decimals: VVSM.DE on 2026-12-28 (79.510002, same as 23 Dec,
on a day ASML rose 2.8%) and ASME.DE on 2026-12-29 (1297.000000, same as 28 Dec).
VVSM.DE moved again on 29 Dec. `data.py --refresh` reported neither as stale, and
`--check-live` samples only some instruments. Neither affected an order (no window,
no free slot). Question for research: should the stale check flag an exactly
unchanged close for an instrument, and should `--check-live` always cover the top
ranks plus holdings on window days (4–6 Jan), when a repeated bar could change a rank?
