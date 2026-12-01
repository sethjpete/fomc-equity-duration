# M3 step 2: characteristic model of FOMC day-0 duration

Generated 2026-11-30. Pooled over FF49 industries and meetings: r_pt = a_p + (b0 + b' zbar_p) (-MPS_t x 0.01) + e. zbar = VW average of within-month rank z-scores at the prior month end (size for all stocks; B/M, profitability, leverage ex financials and utilities, missing = 0). Industry fixed effects; se clustered by meeting. b in years of duration per 1 sd of the characteristic. Day-0 return: TAQ midpoints [-30, +10] min.

## 1. Pooled fit (7,834 industry-meetings, 162 meetings)

|                      | all          | ex top-5 \|MPS\|   | ex 2008-09, 2020   | 2003-2007    | 2008-2023   |
|:---------------------|:-------------|:-----------------|:-------------------|:-------------|:------------|
| constant (avg stock) | 5.37 (1.44)  | 6.59 (1.50)      | 6.64 (1.16)        | 6.79 (1.93)  | 4.64 (1.76) |
| size (log ME)        | 0.13 (0.54)  | -0.01 (0.65)     | -0.28 (0.60)       | -0.42 (1.14) | 0.40 (0.59) |
| B/M                  | 0.58 (0.51)  | 0.22 (0.45)      | 0.06 (0.37)        | -0.12 (0.57) | 1.04 (0.50) |
| profitability        | 0.11 (0.49)  | -0.23 (0.49)     | -0.37 (0.44)       | -0.54 (0.71) | 0.58 (0.49) |
| leverage             | -0.15 (0.41) | -0.34 (0.58)     | -0.04 (0.42)       | -0.99 (0.54) | 0.29 (0.51) |

## 2. How much of the industry duration spread do characteristics explain?

Across the 49 industries (full sample): corr(D, D_hat) = 0.38, rank corr = 0.36; sd of D = 1.7, sd of D_hat = 0.2. Share of the cross-industry variance of D explained = 0.07, against a ceiling (signal share, the part that is not sampling noise) of 0.63. Industry characteristics vary much less than stocks' (sd of the industry means of zbar: size (log ME) 0.23, B/M 0.36, profitability 0.34, leverage 0.32).

Largest misses (D - D_hat, years): under-predicted ind 27 +8.9, ind 18 +3.1, ind 28 +2.2, ind 19 +1.5, ind 29 +1.3; over-predicted ind 1 -1.7, ind 2 -1.5, ind 8 -1.3, ind 25 -1.3, ind 11 -1.2.

## 3. Out of sample: quintiles of real-time D_hat

Coefficients re-estimated at each month end on meetings up to then (first fit after 24 meetings, 2006-08); every stock gets D_hat = b0 + b'z, sorted into quintiles (NYSE breakpoints, all common stocks), VW, held over the next month's meeting. 138 out-of-sample meetings, 2006-09 to 2023-12. Realized D (se) by sample; 'avg D_hat' is the VW predicted duration averaged over months.

|       |   avg D_hat | all        | ex top-5 \|MPS\|   | ex 2008-09, 2020   | 2003-2007   | 2008-2023   |   median stocks |
|:------|------------:|:-----------|:-----------------|:-------------------|:------------|:------------|----------------:|
| Q1    |         3.9 | 5.4 (0.9)  | 6.0 (1.1)        | 6.5 (0.8)          | 7.0 (1.0)   | 5.0 (1.0)   |             902 |
| Q2    |         4.5 | 5.5 (1.0)  | 6.2 (1.2)        | 6.3 (0.8)          | 6.4 (1.4)   | 5.4 (1.1)   |             730 |
| Q3    |         5   | 5.4 (1.1)  | 6.2 (1.3)        | 6.3 (0.9)          | 8.6 (2.4)   | 4.8 (1.1)   |             622 |
| Q4    |         5.4 | 5.0 (1.1)  | 5.8 (1.3)        | 5.9 (0.8)          | 7.7 (1.7)   | 4.5 (1.2)   |             486 |
| Q5    |         5.8 | 5.1 (1.0)  | 5.6 (1.2)        | 5.6 (0.8)          | 7.8 (1.4)   | 4.6 (1.1)   |             624 |
| Q5-Q1 |         1.9 | -0.3 (0.3) | -0.5 (0.6)       | -0.9 (0.4)         | 0.7 (0.6)   | -0.5 (0.4)  |                 |

Expanding-window coefficients, first and last fit: constant (avg stock) 3.44 -> 5.37; size (log ME) 0.82 -> 0.13; B/M -0.51 -> 0.58; profitability -1.30 -> 0.11; leverage 0.37 -> -0.15.
