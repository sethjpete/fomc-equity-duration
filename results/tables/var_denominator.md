# Can Chen's (2022) VAR dER_M be reproduced?

Generated 2026-12-04 by scripts/16_var_denominator.py. Research module, not used by any main result. Units: decimals unless stated; X (bp in tables) = his dER_M per announcement, in the sign his code used (positive when the market rises).

## 1. His implied dER_M per announcement

X = median over his stocks of (9.75 r / D - (1 - beta) dRf) / beta. Robust across subsets (large stocks, beta near 1). Fitting den = 9.75 r / D = beta X + (1 - beta) c by event gives fit_X close to X and, on the one large surprise, c equal to Table A.1's dRf (2007-09-18: -22.5 vs -22.4 bp; c is noisy when dRf is tiny). So his estimates satisfy D = 9.75 r / [beta X + (1 - beta) dRf], without the minus sign of eq. (14), with X rising when stocks rise: this is the 'sign flip' the repo already applies. Our 40-min returns match his (log |r| vs log(D beta) corr 0.6-0.85 within event).

|                     |      X |   X_large |   X_beta1 |   X_iqr |   fit_X |   fit_c |   dRf_tableA1 |   corr_log_r_vs_logDbeta |   n_his |
|:--------------------|-------:|----------:|----------:|--------:|--------:|--------:|--------------:|-------------------------:|--------:|
| 2004-06-30 00:00:00 |  15.09 |     15.27 |     13.53 |    6.90 |   15.54 |   -0.16 |         -1.00 |                     0.81 | 2110.00 |
| 2004-11-10 00:00:00 | -34.93 |    -37.00 |    -33.96 |   23.09 |  -36.39 |    5.34 |          0.36 |                     0.67 | 1058.00 |
| 2005-02-02 00:00:00 |  15.70 |     16.09 |     15.91 |    8.98 |   15.15 |   -5.10 |         -0.26 |                     0.77 | 2162.00 |
| 2005-03-22 00:00:00 | -34.72 |    -36.04 |    -37.04 |   22.97 |  -34.43 |    3.46 |         -0.78 |                     0.62 | 1740.00 |
| 2006-05-10 00:00:00 |  -1.16 |     -1.24 |     -1.27 |    0.97 |   -1.28 |    0.08 |          0.70 |                     0.75 | 1411.00 |
| 2006-06-29 00:00:00 |  18.27 |     18.28 |     18.21 |    9.41 |   19.36 |   -1.52 |         -1.33 |                     0.79 | 2468.00 |
| 2007-03-21 00:00:00 |  29.00 |     28.32 |     23.66 |   16.30 |   27.30 |   -7.59 |          0.70 |                     0.73 | 2264.00 |
| 2007-09-18 00:00:00 |  71.35 |     73.54 |     69.44 |   27.70 |   73.79 |  -22.53 |        -22.42 |                     0.79 | 2499.00 |
| 2007-12-11 00:00:00 | -43.12 |    -42.44 |    -43.14 |   15.77 |  -45.84 |    9.90 |          4.43 |                     0.79 | 2524.00 |
| 2008-04-30 00:00:00 |  -3.50 |     -3.74 |     -3.46 |    6.75 |   -4.81 |    3.75 |         -5.25 |                     0.58 | 1104.00 |
| 2008-06-25 00:00:00 |  11.65 |     11.16 |     11.24 |    6.74 |   10.98 |   -2.70 |         -1.25 |                     0.77 | 1649.00 |
| 2008-08-05 00:00:00 |  -6.62 |     -6.42 |     -6.42 |    5.61 |   -5.89 |    1.66 |         -0.72 |                     0.69 | 1276.00 |
| 2009-06-24 00:00:00 | -10.51 |     -9.97 |    -10.21 |    6.55 |   -9.85 |    0.07 |          0.25 |                     0.73 | 1482.00 |
| 2009-12-16 00:00:00 | -18.00 |    -17.34 |    -17.72 |   12.76 |  -18.25 |   -1.97 |         -1.57 |                     0.69 | 1280.00 |
| 2010-01-27 00:00:00 |   8.68 |      8.14 |      8.36 |    5.54 |    8.75 |    2.50 |          0.25 |                     0.76 | 1494.00 |
| 2010-09-21 00:00:00 |  16.97 |     16.05 |     16.88 |    9.13 |   16.22 |   -2.02 |         -0.37 |                     0.76 | 1994.00 |
| 2012-03-13 00:00:00 |  24.35 |     24.26 |     22.57 |   11.71 |   24.35 |   -3.95 |         -0.20 |                     0.75 | 1338.00 |
| 2012-06-20 00:00:00 |  -2.25 |     -2.27 |     -2.27 |    1.12 |   -2.79 |    0.57 |          0.68 |                     0.81 | 1733.00 |
| 2012-08-01 00:00:00 |  -2.97 |     -3.16 |     -3.22 |    1.43 |   -3.81 |   -1.05 |          1.25 |                     0.82 | 1734.00 |
| 2015-07-29 00:00:00 |  21.03 |     21.21 |     22.23 |   15.13 |   22.89 |   -9.89 |         -0.25 |                     0.66 | 1115.00 |
| 2016-03-16 00:00:00 |   4.89 |      4.69 |      4.38 |    2.16 |    4.88 |   -0.77 |         -0.73 |                     0.83 | 1928.00 |
| 2016-07-27 00:00:00 |  -4.62 |     -4.91 |     -4.71 |    2.97 |   -4.98 |   -0.53 |         -0.75 |                     0.73 | 1201.00 |
| 2016-09-21 00:00:00 |   4.34 |      4.31 |      4.63 |    3.55 |    5.03 |   -0.21 |         -4.12 |                     0.79 | 2024.00 |
| 2016-11-02 00:00:00 | -10.83 |    -10.70 |    -10.02 |    7.18 |  -11.20 |    2.75 |         -0.52 |                     0.70 | 1374.00 |
| 2016-12-14 00:00:00 | -25.59 |    -25.69 |    -24.08 |   20.75 |  -27.01 |    1.05 |         -0.43 |                     0.61 |  807.00 |

## 2. Stock-level match if X were known

With his X plugged in, everything else in our pipeline (returns, betas, dRf, sign, [1,300] trim) reproduces his estimates. The gap is entirely the event-level dER_M.

| dER_M                                 |   event corr with X |   ours kept |   his |   matched |   share of his matched |   share of ours in his |   corr(log D) |   median D ours/his |
|:--------------------------------------|--------------------:|------------:|------:|----------:|-----------------------:|-----------------------:|--------------:|--------------------:|
| repo: 0.514 x 40-min market (current) |               0.743 |       41996 | 43923 |     33813 |                  0.770 |                  0.805 |         0.358 |               1.245 |
| k x SPY [s-30, s+60] (best window)    |               0.826 |       37876 | 43923 |     30308 |                  0.690 |                  0.800 |         0.582 |               1.003 |
| oracle: his implied X                 |               1.000 |       42467 | 43923 |     38301 |                  0.872 |                  0.902 |         0.891 |               1.023 |

## 3. Daily VAR(1), extending window from 1990

dER_M = e1' G dz on the event day (day 0) or the day before/after, 144 specifications. Top 10 and bottom 3 by correlation with X. Any daily VAR's dER_M is linear in the day's dz, so an unrestricted regression of X on dz bounds every such specification: R2 0.48 (dz of rm, dy, term, def, hml), R2 0.78 (dz of rm, ldy, dy_daily, term, def, hml).

| return   | dividend yield   | estimation   |   day |   corr with X |
|:---------|:-----------------|:-------------|------:|--------------:|
| rm       | dy_sum           | full         |     1 |         0.364 |
| rmx      | dy_sum           | full         |     1 |         0.364 |
| exr      | dy_sum           | full         |     1 |         0.363 |
| lrm      | dy_sum           | full         |     1 |         0.351 |
| lrm      | dy_daily         | tm1          |     0 |         0.347 |
| exr      | dy_daily         | tm1          |     0 |         0.343 |
| rm       | dy_daily         | tm1          |     0 |         0.342 |
| rmx      | ldy              | full         |     1 |         0.341 |
| rm       | ldy              | full         |     1 |         0.341 |
| rmx      | dy               | full         |     1 |         0.341 |
| rmx      | dy_sum           | full         |     0 |        -0.352 |
| exr      | dy_sum           | full         |     0 |        -0.353 |
| rm       | dy_sum           | full         |     0 |        -0.353 |

## 4. Intraday: does X follow the market over some window?

Correlation of X with the SPY midpoint return from s+a (rows) to s+b (columns), minutes. No window gets above about 0.83, and the ratio X / return ranges from below 0.1 to above 2 across announcements (e.g. 2015-07-29: market flat, X = 21 bp; 2016-03-16: market +0.9%, X = 5 bp), which no slowly moving VAR coefficient can produce.

|      |    1 |   10 |   30 |   60 |   120 |   close |
|:-----|-----:|-----:|-----:|-----:|------:|--------:|
| open | 0.54 | 0.59 | 0.74 | 0.79 |  0.78 |    0.78 |
| -60  | 0.71 | 0.68 | 0.77 | 0.82 |  0.81 |    0.81 |
| -30  | 0.72 | 0.70 | 0.77 | 0.83 |  0.81 |    0.81 |
| -10  | 0.76 | 0.73 | 0.78 | 0.83 |  0.81 |    0.81 |
| -1   | 0.77 | 0.75 | 0.78 | 0.83 |  0.81 |    0.80 |

Adding intraday value, size, Treasury-curve and credit ETF moves (searched, so optimistic) barely helps:

|               |   R2 SPY alone | best 3 regressors incl. SPY   |
|:--------------|---------------:|:------------------------------|
| [s-30, s+10]  |           0.49 | 0.57 (SPY, size, credit)      |
| [s-30, s+60]  |           0.68 | 0.72 (SPY, value, SHY)        |
| [s-30, close] |           0.65 | 0.71 (SPY, credit, SHY)       |

X on the VW market return before the window (close t-1 to s-30), in the window and after it (s+10 to close): coefficients {'mkt_pre': 0.0, 'mkt_ret': 0.295, 'mkt_post': 0.161}, t {'mkt_pre': 0.0, 'mkt_ret': 2.7, 'mkt_post': 2.9}, R2 0.68. The pre-announcement move gets no weight, so X is not a close-to-close daily quantity.

## 5. Daily VAR applied to the 40-min shock (x 9.75)

Our extending-window own-return coefficient changes sign over 2004-2016, while X's relation to the market move is positive throughout, so this route fails too.

| VAR states             |   corr with X | own-return coefficient range   |
|:-----------------------|--------------:|:-------------------------------|
| rm                     |         0.681 | -0.026 to 0.044                |
| rm, dy, term, def, hml |         0.272 | -0.032 to 0.027                |

## 6. Section V.B alternative: option-implied dER_M (Chabi-Yo & Loudis)

Daily change in the annualized midpoint of their 60-day bounds (2023 update). corr with X -0.71 (with the opposite sign, as expected: his X is in the flipped convention); jointly with the market move, t(dCL) = -0.6, R2 0.67 vs 0.67 for the market alone. It is not what his main estimates use.
