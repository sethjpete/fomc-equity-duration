# M4 headline: post-FOMC horizon durations, market and B/M 10-1

Generated 2026-11-30. D(h) in years (HC1 se): minus the slope of the cumulative VW return from the TAQ midpoint 30 minutes before the statement to horizon h, on MPS x 0.01. h = 0: 40-minute window; 0c: day-0 close; 1, 5, 20: close of trading day h. Yield controls: 2y and 10y Treasury changes from the day-0 close to day h. B/M deciles: NYSE breakpoints, ex financials and utilities. 162 scheduled meetings, 2003-09 to 2023-12.

| h | Market | Market, yield controls | B/M 10-1 | B/M 10-1, yield controls |
|:--|:--|:--|:--|:--|
| 0 | 5.2 (0.8) | 5.2 (0.8) | 0.4 (0.7) | 0.4 (0.7) |
| 0c | 6.2 (2.2) | 6.2 (2.2) | 4.4 (1.7) | 4.4 (1.7) |
| 1 | 11.2 (2.8) | 11.6 (3.2) | 7.9 (3.1) | 9.1 (3.5) |
| 5 | 3.6 (3.9) | 2.3 (4.5) | 5.9 (4.7) | 8.9 (5.7) |
| 20 | 13.3 (7.9) | 15.4 (7.6) | 21.0 (13.4) | 31.8 (16.2) |

### Same-day share (no controls, 999 meeting-bootstrap draws)

| portfolio | D(0)/D(20) | 95% CI (bootstrap) | D(0c)/D(20) |
|:--|--:|:--|--:|
| Market | 0.39 | [-0.53, 1.84] | 0.46 |
| B/M 10-1 | 0.02 | [-0.16, 0.17] | 0.21 |

The ratio is unstable when D(20) is close to zero in a draw, so read the interval together with the D(20) standard error.

Tables transcribed from the 2026-11-30 run on Seth's Mac (`make headline` regenerates them, plus `results/figures/m4_headline.png`).
