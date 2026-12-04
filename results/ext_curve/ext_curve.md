# Appendix extension: equity yield-curve loadings and a steepener trade

Generated 2026-12-04. Separate module (`fomcdur.ext_curve`, `make extcurve`); the main results are unchanged. Plan fixed before running (Seth, 2026-12-04).

**Caveat.** The slope signal is the day-0 change in DGS10 - DGS2 from FRED constant-maturity yields (previous close to the day-0 close, read about 3:30 pm ET). It is a full-day change, not an intraday window around the statement, so it also contains the morning's moves before the announcement.

## The signal

162 scheduled meetings 2003-09 to 2023-12. Day-0 2s10s change: mean -0.1 bp, sd 5.5 bp; steepened at 72, flattened at 84, unchanged at 6. Correlation with MPS -0.30 (slope on MPS -0.34, t -2.6): a tightening surprise flattens the curve. 2y change sd 7.1 bp, 10y 7.6 bp.

Does the curve keep moving? Correlation of the day-0 slope change with the change from the day-0 close to day 20: -0.16 (n 162).

Market: 0c D_L 6.7 (2.2), S -1.6 (1.7); 40-min D_L 5.5 (1.1), S -1.0 (1.3) (years, HC1).

## Step 1: do industries differ in slope loading?

r_pt = a + bL (MPS x 0.01) + S (dSlope x 0.01), per FF49 industry (all 49, VW, formed at the prior month end), HC1. S is the return per 1 pp of steepening x 0.01, in years like duration. Reliability as in M3; the permutation test (5,000 draws) permutes the part of dSlope orthogonal to MPS, on returns in excess of the market.

|                                     |   0c (primary) |   40-min (check) |
|:------------------------------------|---------------:|-----------------:|
| industries                          |          49.00 |            49.00 |
| sd of S across industries           |           1.78 |             0.53 |
| mean se of S                        |           2.05 |             1.42 |
| signal share, S                     |          -0.33 |            -6.17 |
| split-half corr, S                  |           0.49 |            -0.02 |
| Spearman-Brown, S                   |           0.66 |            -0.04 |
| permutation p, equal S              |           0.02 |             0.42 |
| industries with |t(S)| > 1.96       |           1.00 |             0.00 |
| signal share, D_L (for reference)   |           0.53 |             0.45 |
| Spearman-Brown, D_L (for reference) |           0.92 |             0.94 |

Highest S (0c): Hardw 0.5 (1.6), Hlth 0.3 (1.4), Other 0.1 (1.9), LabEq -0.1 (1.6), Softw -0.1 (1.8), Chips -0.3 (1.9).  
Lowest S: Gold -10.3 (4.9), Banks -5.5 (3.4), Coal -5.1 (2.6), Mines -4.6 (2.9), Insur -3.9 (2.3), Fin -3.5 (2.9).


## Step 2: real-time level-neutral curve portfolio

At each meeting from the 25th on, loadings on earlier meetings only; weights = cross-sectional residual of S on [1, D_L], scaled to $1 long / $1 short (first portfolio 2006-09, 138 meetings). Ex ante (past data) w'D_L = 1.0e-13 by construction and w'S averages 2.9. Below: realized loadings at the meeting itself (out of sample, 0c window, HC1) and the beta on the market's 0c return. Duration trades: equal-weighted top 10 minus bottom 10 industries, as in `m5_duration_trade.md`.

|                                 |   meetings | realized level D_L   | realized slope S   | market beta (0c)   |
|:--------------------------------|-----------:|:---------------------|:-------------------|:-------------------|
| Curve portfolio                 |        138 | 0.2 (1.0)            | 0.6 (0.7)          | 0.10 (0.05)        |
| Duration trade, Chen sort       |        137 | -2.3 (1.1)           | 1.2 (0.8)          | -0.27 (0.03)       |
| Duration trade, regression sort |        138 | 5.0 (1.3)            | -1.6 (1.3)         | 0.40 (0.05)        |

Last portfolio (2023-12-13), weights in % of $1: largest long Steel +9, LabEq +7, Softw +7, Cnstr +6, ElcEq +6, Hardw +6; largest short Banks -14, Insur -10, Smoke -10, Util -9, Guns -7, Fin -7.

## Step 3: one pre-specified trade

At the day-0 close, long the curve portfolio if the 2s10s slope rose on day 0, short if it fell; hold to the close of day 5 or day 20. Gross % per trade; alpha on FF5 + Mom compounded over days 1..h (HC1). The duration trades (signed by MPS) are shown for reference on the same meetings' windows.

|                                                                                |      n |   mean % |    t |   hit % |   alpha % |   alpha t |   Mkt beta |   t 2003-07 |   t 2008-23 |
|:-------------------------------------------------------------------------------|-------:|---------:|-----:|--------:|----------:|----------:|-----------:|------------:|------------:|
| ('Curve trade (signed by day-0 dSlope)', '0c -> 5')                            | 133.00 |     0.07 | 0.70 |   49.62 |      0.07 |      0.67 |       0.04 |       -0.59 |        0.82 |
| ('Duration trade, Chen sort (signed by MPS, for reference)', '0c -> 5')        | 137.00 |     0.04 | 0.24 |   53.28 |      0.10 |      0.67 |       0.06 |       -0.32 |        0.30 |
| ('Duration trade, regression sort (signed by MPS, for reference)', '0c -> 5')  | 138.00 |     0.06 | 0.31 |   49.28 |     -0.03 |     -0.21 |      -0.07 |        0.22 |        0.28 |
| ('Curve trade (signed by day-0 dSlope)', '0c -> 20')                           | 133.00 |     0.01 | 0.07 |   55.64 |      0.03 |      0.16 |      -0.07 |       -0.22 |        0.12 |
| ('Duration trade, Chen sort (signed by MPS, for reference)', '0c -> 20')       | 137.00 |     0.11 | 0.38 |   52.55 |     -0.01 |     -0.04 |       0.12 |       -1.76 |        0.76 |
| ('Duration trade, regression sort (signed by MPS, for reference)', '0c -> 20') | 138.00 |     0.10 | 0.30 |   51.45 |      0.12 |      0.38 |      -0.11 |        1.24 |        0.10 |

### Curve trade, hold to day 20: robustness set

| sample           |      n |   mean % |     t |   alpha % |   alpha t |
|:-----------------|-------:|---------:|------:|----------:|----------:|
| all              | 133.00 |     0.01 |  0.07 |      0.03 |      0.16 |
| ex top-5 |MPS|   | 129.00 |    -0.01 | -0.03 |      0.01 |      0.04 |
| ex 2008-09, 2020 | 110.00 |     0.03 |  0.17 |      0.15 |      0.78 |
| 2003-2007        |  11.00 |    -0.11 | -0.22 |     -0.94 |     -0.71 |
| 2008-2023        | 122.00 |     0.02 |  0.12 |      0.06 |      0.29 |

### Power

Minimum detectable effect: 2.80 x se (5% two-sided, 80% power), as in `m6_power_zlb.md`.

|                                                                        |   MDE mean % |   MDE alpha % |   MDE alpha % per year |
|:-----------------------------------------------------------------------|-------------:|--------------:|-----------------------:|
| ('Curve trade (signed by day-0 dSlope)', 5)                            |         0.30 |          0.29 |                   2.24 |
| ('Duration trade, Chen sort (signed by MPS, for reference)', 5)        |         0.44 |          0.41 |                   3.30 |
| ('Duration trade, regression sort (signed by MPS, for reference)', 5)  |         0.49 |          0.47 |                   3.74 |
| ('Curve trade (signed by day-0 dSlope)', 20)                           |         0.53 |          0.52 |                   4.05 |
| ('Duration trade, Chen sort (signed by MPS, for reference)', 20)       |         0.84 |          0.90 |                   7.20 |
| ('Duration trade, regression sort (signed by MPS, for reference)', 20) |         0.88 |          0.91 |                   7.26 |
