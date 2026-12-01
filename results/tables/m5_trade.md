# M5: trading the post-FOMC drift in the B/M 10-1 spread

Generated 2026-11-30. Enter at the day-0 close, hold the B/M 10-1 spread (VW deciles, NYSE breakpoints, ex financials and utilities) to the close of day h. Long after an easing surprise (MPS < 0), short after a tightening one. One trade per scheduled meeting with a nonzero surprise; returns per trade (not annualized), Sharpe annualized with the sample's meetings per year. Alpha: intercept of the trade return on FF5 + Mom compounded over the holding days (HC1). Net: 40bp per trade.

| hold | | n | mean % | t | Sharpe (ann.) | hit % | alpha % | alpha t |
|:--|:--|--:|--:|--:|--:|--:|--:|--:|
| 0c -> 5 | gross | 162 | 0.10 | 0.35 | 0.08 | 52.5 | 0.03 | 0.13 |
| 0c -> 5 | net | 162 | -0.30 | -1.04 | -0.23 | 46.3 | -0.37 | -1.43 |
| 0c -> 20 | gross | 162 | 0.64 | 0.92 | 0.21 | 57.4 | 0.47 | 0.61 |
| 0c -> 20 | net | 162 | 0.24 | 0.35 | 0.08 | 54.3 | 0.07 | 0.10 |

### Robustness, hold to day 20, gross

| sample | n | mean % | t | Sharpe (ann.) | hit % | alpha % | alpha t |
|:--|--:|--:|--:|--:|--:|--:|--:|
| all | 162 | 0.64 | 0.92 | 0.21 | 57.4 | 0.47 | 0.61 |
| ex top-5 \|MPS\| | 157 | 0.67 | 0.94 | 0.21 | 58.0 | 0.49 | 0.62 |
| ex 2008-09, 2020 | 139 | 0.45 | 0.91 | 0.20 | 58.3 | 0.17 | 0.36 |
| 2003-2007 | 35 | 0.77 | 1.33 | 0.65 | 62.9 | 0.88 | 1.66 |
| 2008-2023 | 127 | 0.61 | 0.70 | 0.17 | 55.9 | 0.41 | 0.45 |

### Factor loadings, hold to day 20 (HC1 se)

| | const | Mkt_RF | SMB | HML | RMW | CMA | Mom |
|:--|--:|--:|--:|--:|--:|--:|--:|
| coef | 0.0047 | 0.12 | -0.78 | -0.68 | 0.10 | -0.37 | 0.01 |
| se | 0.0078 | 0.18 | 0.43 | 0.31 | 0.29 | 0.52 | 0.54 |

The alpha is against unsigned factors: it asks whether the drift is a factor premium earned anyway.

Tables transcribed from the 2026-11-30 run on Seth's Mac (`make headline` regenerates them, plus `results/figures/m4_headline.png`).
