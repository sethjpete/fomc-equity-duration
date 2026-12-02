# Duration spread after any large rate jump (FOMC or not)

Generated 2026-12-02. Sample 2003-09 to 2023-12 (industry spread from 2006-08, after 24 meetings). Jump: daily change in the yield above the 90th percentile of |change| over the previous 250 trading days. After a jump on day j, hold -sign(change) x spread over days j+1..j+hold (long high duration after yields fall). Calendar time: the daily position is the average sign of the open jumps, 0 when none is open. Mean and alpha (FF5 + Mom) are annualized % of the daily series over the whole sample, Newey-West t with lags = hold. Gross returns. Industry legs: top 10 minus bottom 10 FF49 industries by 40-minute FOMC duration estimated on meetings up to the latest one before the day.

## 1. Does the FOMC duration show up on other rate jumps? (jump-day return)

D = minus the slope of the spread's same-day return on the yield change x 0.01 (years). D | mkt holds the market return fixed. FOMC 40-min row: the meeting estimate the spreads are built from. Market rows use Mkt-RF (daily) or the 40-min VW market return.

|                                                |       n |     D |   se |   r2 |   D | mkt |   se | mkt |
|:-----------------------------------------------|--------:|------:|-----:|-----:|----------:|-----------:|
| ('B/M 10-1', 'DGS10 jumps, non-FOMC')          |  477.00 | -4.76 | 0.82 | 0.09 |     -2.58 |       0.77 |
| ('B/M 10-1', 'DGS2 jumps, FOMC days')          |   48.00 |  3.87 | 2.11 | 0.07 |      4.00 |       2.17 |
| ('B/M 10-1', 'DGS2 jumps, non-FOMC')           |  485.00 | -2.13 | 0.57 | 0.03 |     -1.31 |       0.57 |
| ('B/M 10-1', 'DGS2 non-jump days')             | 4731.00 | -4.35 | 0.64 | 0.01 |     -2.37 |       0.59 |
| ('B/M 10-1', 'FOMC 40-min window (MPS)')       |  162.00 |  0.44 | 0.71 | 0.01 |     -0.39 |       0.96 |
| ('Industry hi-lo', 'DGS10 jumps, non-FOMC')    |  427.00 | -3.48 | 0.70 | 0.10 |      0.00 |       0.47 |
| ('Industry hi-lo', 'DGS2 jumps, FOMC days')    |   42.00 | -2.23 | 2.32 | 0.04 |     -1.36 |       2.20 |
| ('Industry hi-lo', 'DGS2 jumps, non-FOMC')     |  428.00 | -3.03 | 0.77 | 0.09 |     -0.55 |       0.49 |
| ('Industry hi-lo', 'DGS2 non-jump days')       | 3908.00 | -3.85 | 0.59 | 0.02 |     -0.63 |       0.49 |
| ('Industry hi-lo', 'FOMC 40-min window (MPS)') |  138.00 |  2.85 | 0.71 | 0.22 |      0.47 |       0.43 |
| ('Market', 'DGS2 jumps, FOMC days')            |   48.00 | -3.02 | 2.64 | 0.03 |    nan    |     nan    |
| ('Market', 'DGS2 jumps, non-FOMC')             |  485.00 | -5.24 | 0.87 | 0.14 |    nan    |     nan    |
| ('Market', 'FOMC 40-min window (MPS)')         |  162.00 |  5.16 | 0.85 | 0.30 |    nan    |     nan    |

## 2. Trading after the jump (calendar time)

|                                             |   n jumps |   days open % |   mean % ann. |     t |   Sharpe |   alpha % ann. |   alpha t |   alpha t 03-07 |   alpha t 08-23 |
|:--------------------------------------------|----------:|--------------:|--------------:|------:|---------:|---------------:|----------:|----------------:|----------------:|
| ('DGS2', 'all', 'B/M 10-1', 1)              |    533.00 |         10.09 |         -0.68 | -0.42 |    -0.09 |          -0.73 |     -0.44 |            1.08 |           -0.66 |
| ('DGS2', 'all', 'B/M 10-1', 5)              |    533.00 |         29.71 |         -5.98 | -2.27 |    -0.53 |          -5.95 |     -2.26 |            0.42 |           -2.42 |
| ('DGS2', 'all', 'B/M 10-1', 20)             |    533.00 |         56.06 |          1.84 |  0.59 |     0.15 |           1.63 |      0.54 |            1.81 |            0.17 |
| ('DGS2', 'non-FOMC', 'B/M 10-1', 1)         |    485.00 |          9.18 |         -1.51 | -0.99 |    -0.22 |          -1.55 |     -0.97 |            0.35 |           -1.09 |
| ('DGS2', 'non-FOMC', 'B/M 10-1', 5)         |    485.00 |         27.91 |         -5.83 | -2.25 |    -0.52 |          -5.66 |     -2.17 |           -0.19 |           -2.21 |
| ('DGS2', 'non-FOMC', 'B/M 10-1', 20)        |    485.00 |         54.72 |         -0.89 | -0.32 |    -0.07 |          -1.05 |     -0.37 |            0.82 |           -0.61 |
| ('DGS2', 'FOMC days', 'B/M 10-1', 1)        |     48.00 |          0.91 |          0.83 |  1.50 |     0.33 |           0.82 |      1.52 |            2.09 |            1.16 |
| ('DGS2', 'FOMC days', 'B/M 10-1', 5)        |     48.00 |          4.45 |          0.27 |  0.20 |     0.05 |           0.19 |      0.14 |            2.31 |           -0.09 |
| ('DGS2', 'FOMC days', 'B/M 10-1', 20)       |     48.00 |         16.78 |          4.74 |  1.95 |     0.47 |           4.79 |      2.04 |            2.63 |            1.59 |
| ('DGS2', 'all', 'Industry hi-lo', 1)        |    470.00 |         10.68 |          1.14 |  0.83 |     0.20 |           1.07 |      0.76 |           -0.96 |            0.94 |
| ('DGS2', 'all', 'Industry hi-lo', 5)        |    470.00 |         30.30 |          2.27 |  1.18 |     0.28 |           2.26 |      1.14 |            1.03 |            0.87 |
| ('DGS2', 'all', 'Industry hi-lo', 20)       |    470.00 |         55.47 |          1.23 |  0.63 |     0.14 |           0.94 |      0.47 |           -0.78 |            0.57 |
| ('DGS2', 'non-FOMC', 'Industry hi-lo', 1)   |    428.00 |          9.73 |         -0.10 | -0.08 |    -0.02 |          -0.07 |     -0.05 |           -1.03 |            0.14 |
| ('DGS2', 'non-FOMC', 'Industry hi-lo', 5)   |    428.00 |         28.60 |          1.66 |  0.85 |     0.20 |           1.58 |      0.79 |            0.99 |            0.53 |
| ('DGS2', 'non-FOMC', 'Industry hi-lo', 20)  |    428.00 |         53.44 |          0.84 |  0.43 |     0.09 |           0.45 |      0.23 |           -1.07 |            0.40 |
| ('DGS2', 'FOMC days', 'Industry hi-lo', 1)  |     42.00 |          0.95 |          1.24 |  2.26 |     0.54 |           1.14 |      2.16 |           -0.07 |            2.23 |
| ('DGS2', 'FOMC days', 'Industry hi-lo', 5)  |     42.00 |          4.66 |          0.55 |  0.60 |     0.12 |           0.77 |      0.78 |            0.15 |            0.76 |
| ('DGS2', 'FOMC days', 'Industry hi-lo', 20) |     42.00 |         17.44 |          0.62 |  0.45 |     0.09 |           1.13 |      0.75 |            1.20 |            0.53 |
| ('DGS10', 'non-FOMC', 'B/M 10-1', 1)        |    477.00 |          9.03 |         -2.25 | -1.24 |    -0.27 |          -2.52 |     -1.35 |            0.01 |           -1.38 |
| ('DGS10', 'non-FOMC', 'B/M 10-1', 5)        |    477.00 |         32.22 |         -3.73 | -1.14 |    -0.26 |          -3.76 |     -1.13 |           -1.40 |           -0.88 |
| ('DGS10', 'non-FOMC', 'B/M 10-1', 20)       |    477.00 |         60.47 |          2.77 |  0.66 |     0.18 |           1.90 |      0.46 |           -1.55 |            0.79 |
| ('DGS10', 'non-FOMC', 'Industry hi-lo', 1)  |    427.00 |          9.71 |         -1.80 | -1.30 |    -0.31 |          -2.09 |     -1.40 |           -0.97 |           -1.28 |
| ('DGS10', 'non-FOMC', 'Industry hi-lo', 5)  |    427.00 |         33.64 |         -0.57 | -0.24 |    -0.06 |          -0.96 |     -0.40 |            0.59 |           -0.48 |
| ('DGS10', 'non-FOMC', 'Industry hi-lo', 20) |    427.00 |         62.08 |          1.75 |  0.78 |     0.18 |           0.96 |      0.42 |           -0.75 |            0.55 |

**Multiple testing.** 24 variants; 4 have |alpha t| > 1.96 (about 1.2 by chance if independent; these overlap heavily).
