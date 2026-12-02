# Main trade: industries sorted on FOMC duration (Chen's estimator)

Generated 2026-12-02. 162 scheduled meetings 2003-09 to 2023-12. Chen's estimator on every meeting: median 2,670 stocks per meeting, 57% kept in [1, 300]; 43 industries ex financials and utilities.

Check: on the 25 meetings shared with the replication, industry durations with dRf = ED1 vs Chen's own dRf correlate 0.52 (rank 0.62), mean gap -6.1 years.

Real-time sorts start 2006-10 (after 24 meetings). Rank correlation of the two sorts across industries, averaged over meetings: -0.26 (last meeting -0.19).

At the last meeting: Chen sort long Gold, Food, Hshld, Drugs, Soda, Hlth, Other, MedEq, Rtail, PerSv; short Guns, Boxes, Toys, Coal, Aero, Clths, Rubbr, Mines, Autos, Beer. Regression sort long Gold, Cnstr, Mines, Steel, Coal, BldMt, Chems, Txtls, Chips, Other; short Agric, Food, Guns, Drugs, Hlth, Soda, Meals, Beer, PerSv, Ships.

## Trade

Equal-weighted top 10 minus bottom 10 FF49 industries by real-time duration; enter at the day-0 close, long after easing (MPS < 0), short after tightening; gross % per trade; alpha on FF5 + Mom compounded over days 1..h (HC1).

|                                 |      n |   mean % |    t |   hit % |   alpha % |   alpha t |   t 2003-07 |   t 2008-23 |
|:--------------------------------|-------:|---------:|-----:|--------:|----------:|----------:|------------:|------------:|
| ('Chen sort', '0c -> 5')        | 137.00 |     0.03 | 0.22 |   53.28 |      0.10 |      0.65 |       -0.32 |        0.28 |
| ('Chen sort', '0c -> 20')       | 137.00 |     0.11 | 0.37 |   52.55 |     -0.02 |     -0.05 |       -1.76 |        0.74 |
| ('Regression sort', '0c -> 5')  | 138.00 |     0.05 | 0.27 |   49.28 |     -0.05 |     -0.28 |        0.21 |        0.24 |
| ('Regression sort', '0c -> 20') | 138.00 |     0.08 | 0.27 |   51.45 |      0.13 |      0.39 |        1.23 |        0.06 |

### Robustness, hold to day 20

|                                         |      n |   mean % |     t |   alpha % |   alpha t |
|:----------------------------------------|-------:|---------:|------:|----------:|----------:|
| ('Chen sort', 'all')                    | 137.00 |     0.11 |  0.37 |     -0.02 |     -0.05 |
| ('Chen sort', 'ex top-5 |MPS|')         | 133.00 |     0.10 |  0.34 |     -0.04 |     -0.13 |
| ('Chen sort', 'ex 2008-09, 2020')       | 114.00 |     0.07 |  0.23 |     -0.03 |     -0.10 |
| ('Chen sort', '2003-2007')              |  10.00 |    -1.47 | -1.76 |      1.22 |      0.81 |
| ('Chen sort', '2008-2023')              | 127.00 |     0.23 |  0.74 |      0.08 |      0.23 |
| ('Regression sort', 'all')              | 138.00 |     0.08 |  0.27 |      0.13 |      0.39 |
| ('Regression sort', 'ex top-5 |MPS|')   | 134.00 |     0.13 |  0.41 |      0.21 |      0.63 |
| ('Regression sort', 'ex 2008-09, 2020') | 115.00 |     0.24 |  0.77 |      0.32 |      1.08 |
| ('Regression sort', '2003-2007')        |  11.00 |     0.80 |  1.23 |      1.20 |      1.01 |
| ('Regression sort', '2008-2023')        | 127.00 |     0.02 |  0.06 |      0.08 |      0.23 |

## Does the sort predict duration out of sample?

At each meeting, the spread between the real-time top-10 and bottom-10 industries in (a) Chen's D measured at that meeting (mean across meetings, se) and (b) the 40-minute return regressed on MPS (years, HC1).

| sort            |   meetings | realized Chen D, hi - lo   | realized regression D(0), hi - lo   |
|:----------------|-----------:|:---------------------------|:------------------------------------|
| Chen sort       |        137 | 9.4 (1.3)                  | -0.4 (0.4)                          |
| Regression sort |        138 | -7.3 (1.5)                 | 3.0 (0.7)                           |

## Horizon durations and drift

D(h): regression of the cumulative return from 30 minutes before the statement to horizon h on MPS x 0.01 (years, HC1). Drift: D(20) minus D(0) (or the day-0 close), with a 999-draw meeting-bootstrap CI; it is the headline in place of the D(0)/D(20) ratio, which is unstable when D(20) is near zero. Spreads: from the first real-time sort.

|                            | Market           | Chen sort         | Regression sort   |
|:---------------------------|:-----------------|:------------------|:------------------|
| D(0)                       | 5.2 (0.8)        | -0.4 (0.4)        | 2.9 (0.6)         |
| D(0c)                      | 6.2 (2.2)        | -1.9 (1.1)        | 4.6 (1.3)         |
| D(1)                       | 11.2 (2.8)       | -6.7 (1.8)        | 10.1 (2.6)        |
| D(5)                       | 3.6 (3.9)        | -0.9 (3.1)        | 0.3 (5.3)         |
| D(20)                      | 13.3 (7.9)       | -3.3 (5.9)        | 8.1 (7.4)         |
| drift D(20)-D(0) [95% CI]  | 8.2 [-4.6, 24.1] | -2.9 [-15.3, 7.3] | 5.2 [-7.3, 21.8]  |
| drift D(20)-D(0c) [95% CI] | 7.1 [-7.3, 25.8] | -1.4 [-15.0, 8.9] | 3.5 [-9.8, 21.1]  |

## Characteristics test on Chen durations (redo of M3 step 2)

Per-meeting industry Chen D on the industry's VW rank-z characteristics at the prior month end, meeting fixed effects, se clustered by meeting. 5,430 industry-meetings, 162 meetings, 43 industries.

|        |   b (years per sd) |   se |     t |
|:-------|-------------------:|-----:|------:|
| z_size |              -2.43 | 1.67 | -1.46 |
| z_bm   |              -0.94 | 0.82 | -1.14 |
| z_prof |               0.60 | 1.11 |  0.54 |
| z_lev  |               3.86 | 0.92 |  4.18 |

Share of the cross-industry variance of mean Chen D explained by the characteristics: 0%.
