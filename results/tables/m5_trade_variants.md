# M5 follow-up: trade variants (all reported)

Generated 2026-12-02. Gross returns per trade (%), t-stats, annualized Sharpe, hit rate, and alpha on FF5 + Mom compounded over days 1..h (HC1). Positions: +1 = long the high-duration leg after an easing surprise. Sign: -sign(MPS). Scaled: -MPS / mean |MPS| of earlier meetings. Top third: only meetings with |MPS| above the 67th percentile of earlier meetings. Industry legs: equal-weighted top 10 and bottom 10 FF49 industries by 40-minute duration estimated on earlier meetings only (first trade 2006-09 after 24 meetings). Entry at the day-0 close only (the 40-minute entry used a surprise measured until 20 minutes after the statement, so it had look-ahead; dropped 2026-12-02). B/M was chosen after seeing its full-sample drift, so it is an ex-post comparison; the main trade is `m5_duration_trade.md`.

|                                                    |      n |   mean % |     t |   hit % |   alpha % |   alpha t |   t 2003-07 |   t 2008-23 |
|:---------------------------------------------------|-------:|---------:|------:|--------:|----------:|----------:|------------:|------------:|
| ('B/M 10-1', 'day-0 close', 5, 'sign')             | 162.00 |     0.10 |  0.35 |   52.47 |      0.03 |      0.13 |        0.36 |        0.28 |
| ('B/M 10-1', 'day-0 close', 5, 'scaled')           | 146.00 |     0.03 |  0.11 |   52.74 |      0.03 |      0.08 |       -0.77 |        0.55 |
| ('B/M 10-1', 'day-0 close', 5, 'top third')        |  40.00 |     0.24 |  0.48 |   65.00 |      0.54 |      0.98 |       -0.56 |        0.75 |
| ('B/M 10-1', 'day-0 close', 10, 'sign')            | 162.00 |     0.09 |  0.23 |   53.09 |      0.05 |      0.13 |        0.91 |        0.05 |
| ('B/M 10-1', 'day-0 close', 10, 'scaled')          | 146.00 |     0.25 |  0.69 |   52.74 |      0.23 |      0.63 |       -0.61 |        0.98 |
| ('B/M 10-1', 'day-0 close', 10, 'top third')       |  40.00 |     0.63 |  1.08 |   62.50 |      0.65 |      1.05 |       -0.58 |        1.41 |
| ('B/M 10-1', 'day-0 close', 20, 'sign')            | 162.00 |     0.64 |  0.93 |   57.41 |      0.48 |      0.61 |        1.34 |        0.70 |
| ('B/M 10-1', 'day-0 close', 20, 'scaled')          | 146.00 |     0.77 |  0.97 |   57.53 |      1.07 |      1.25 |        0.15 |        0.97 |
| ('B/M 10-1', 'day-0 close', 20, 'top third')       |  40.00 |     1.74 |  1.00 |   57.50 |      1.68 |      1.06 |        0.22 |        0.97 |
| ('Industry hi-lo', 'day-0 close', 5, 'sign')       | 138.00 |     0.05 |  0.29 |   46.38 |     -0.04 |     -0.25 |        0.69 |        0.18 |
| ('Industry hi-lo', 'day-0 close', 5, 'scaled')     | 138.00 |    -0.17 | -0.46 |   46.38 |     -0.31 |     -0.96 |        0.69 |       -0.60 |
| ('Industry hi-lo', 'day-0 close', 5, 'top third')  |  38.00 |    -0.04 | -0.10 |   42.11 |     -0.03 |     -0.11 |        1.31 |       -0.43 |
| ('Industry hi-lo', 'day-0 close', 10, 'sign')      | 138.00 |     0.10 |  0.47 |   47.83 |      0.13 |      0.66 |       -0.18 |        0.51 |
| ('Industry hi-lo', 'day-0 close', 10, 'scaled')    | 138.00 |    -0.06 | -0.19 |   47.83 |     -0.06 |     -0.20 |        0.13 |       -0.21 |
| ('Industry hi-lo', 'day-0 close', 10, 'top third') |  38.00 |    -0.03 | -0.07 |   42.11 |     -0.03 |     -0.08 |        0.46 |       -0.17 |
| ('Industry hi-lo', 'day-0 close', 20, 'sign')      | 138.00 |    -0.02 | -0.08 |   52.90 |     -0.04 |     -0.12 |        1.13 |       -0.24 |
| ('Industry hi-lo', 'day-0 close', 20, 'scaled')    | 138.00 |    -0.15 | -0.31 |   52.90 |     -0.17 |     -0.32 |        0.99 |       -0.49 |
| ('Industry hi-lo', 'day-0 close', 20, 'top third') |  38.00 |     0.02 |  0.04 |   55.26 |     -0.29 |     -0.52 |        1.56 |       -0.28 |

**Multiple testing.** 18 variants on the same 162 meetings; 0 have |alpha t| > 1.96. With independent tests about 0.9 would by chance; these variants overlap heavily, so a lone significant cell is weak evidence. A variant counts only if it is significant and has the same sign in both subperiods.
