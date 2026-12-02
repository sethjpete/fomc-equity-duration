# M5: trading the post-FOMC drift in the B/M 10-1 spread

Generated 2026-12-02. Enter at the day-0 close, hold the B/M 10-1 spread (VW deciles, NYSE breakpoints, ex financials and utilities) to the close of day h. Long after an easing surprise (MPS < 0), short after a tightening one. One trade per scheduled meeting with a nonzero surprise; returns per trade (not annualized), Sharpe annualized with the sample's meetings per year. Alpha: intercept of the trade return on FF5 + Mom compounded over days 1..20 (HC1). Net: 40bp per trade.

|                       |      n |   mean % |     t |   Sharpe (ann.) |   hit % |   alpha % |   alpha t |
|:----------------------|-------:|---------:|------:|----------------:|--------:|----------:|----------:|
| ('0c -> 5', 'gross')  | 162.00 |     0.10 |  0.35 |            0.08 |   52.47 |      0.03 |      0.13 |
| ('0c -> 5', 'net')    | 162.00 |    -0.30 | -1.04 |           -0.23 |   46.30 |     -0.37 |     -1.42 |
| ('0c -> 20', 'gross') | 162.00 |     0.64 |  0.93 |            0.21 |   57.41 |      0.48 |      0.61 |
| ('0c -> 20', 'net')   | 162.00 |     0.24 |  0.35 |            0.08 |   54.32 |      0.08 |      0.10 |

### Robustness, hold to day 20, gross

| sample           |      n |   mean % |    t |   Sharpe (ann.) |   hit % |   alpha % |   alpha t |
|:-----------------|-------:|---------:|-----:|----------------:|--------:|----------:|----------:|
| all              | 162.00 |     0.64 | 0.93 |            0.21 |   57.41 |      0.48 |      0.61 |
| ex top-5 |MPS|   | 157.00 |     0.67 | 0.94 |            0.21 |   57.96 |      0.49 |      0.63 |
| ex 2008-09, 2020 | 139.00 |     0.45 | 0.92 |            0.20 |   58.27 |      0.17 |      0.36 |
| 2003-2007        |  35.00 |     0.78 | 1.34 |            0.65 |   62.86 |      0.88 |      1.66 |
| 2008-2023        | 127.00 |     0.61 | 0.70 |            0.17 |   55.91 |      0.42 |      0.45 |

The trade is close to a signed HML position, so the alpha above is against unsigned factors (it asks whether the drift is a factor premium earned anyway). Factor betas are in the CSV.
