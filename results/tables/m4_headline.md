# M4 headline: post-FOMC horizon durations, market and B/M 10-1

Generated 2026-12-02. D(h) in years (HC1 se): minus the slope of the cumulative VW return from the TAQ midpoint 30 minutes before the statement to horizon h, on MPS x 0.01. h = 0: 40-minute window; 0c: day-0 close; 1, 5, 20: close of trading day h. Yield controls: 2y and 10y Treasury changes from the day-0 close to day h. B/M deciles: NYSE breakpoints, ex financials and utilities. 162 scheduled meetings, 2003-09 to 2023-12.

| h   | Market     | Market, yield controls   | B/M 10-1    | B/M 10-1, yield controls   |
|:----|:-----------|:-------------------------|:------------|:---------------------------|
| 0   | 5.2 (0.8)  | 5.2 (0.8)                | 0.4 (0.7)   | 0.4 (0.7)                  |
| 0c  | 6.2 (2.2)  | 6.2 (2.2)                | 4.4 (1.7)   | 4.4 (1.7)                  |
| 1   | 11.2 (2.8) | 11.6 (3.2)               | 7.9 (3.1)   | 9.1 (3.5)                  |
| 5   | 3.6 (3.9)  | 2.3 (4.5)                | 5.9 (4.7)   | 8.9 (5.7)                  |
| 20  | 13.3 (7.9) | 15.4 (7.6)               | 21.0 (13.4) | 31.9 (16.2)                |

### Drift D(20) - D(0), headline (no controls, 999 meeting-bootstrap draws, 95% interval lo-hi); the same-day share is kept for reference

| portfolio   |   drift D(20)-D(0) |    lo |    hi |   drift D(20)-D(0c) |   lo  |   hi  |   D(0)/D(20) | share 95% CI   |
|:------------|-------------------:|------:|------:|--------------------:|------:|------:|-------------:|:---------------|
| Market      |               8.18 | -4.64 | 24.07 |                7.14 | -7.30 | 25.78 |         0.39 | [-0.53, 1.84]  |
| B/M 10-1    |              20.61 | -4.76 | 51.22 |               16.61 | -8.29 | 46.90 |         0.02 | [-0.15, 0.17]  |

The drift is the headline since the 2026-12-02 design audit: the ratio is unstable when D(20) is close to zero in a draw. B/M was chosen after seeing its full-sample drift, so it is an ex-post comparison; the main traded spread is the duration sort in `m5_duration_trade.md`.
