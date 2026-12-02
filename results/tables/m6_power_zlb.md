# Power and the zero lower bound

Generated 2026-12-02. **Power.** Minimum detectable effect (MDE): the smallest true mean or FF5 + Mom alpha per trade that a two-sided 5% test detects with 80% power, 2.80 x its standard error (`stats.power`). Per year: x trades per year in the sample. Entry at the day-0 close, signed by the surprise.

|                            |      n |   mean % |   MDE mean % |   alpha % |   MDE alpha % |   MDE alpha % per year |   MDE Sharpe (ann.) |
|:---------------------------|-------:|---------:|-------------:|----------:|--------------:|-----------------------:|--------------------:|
| ('Chen sort', 5)           | 137.00 |     0.03 |         0.44 |      0.10 |          0.41 |                   3.30 |                0.68 |
| ('Chen sort', 20)          | 137.00 |     0.11 |         0.84 |     -0.02 |          0.90 |                   7.20 |                0.68 |
| ('Regression sort', 5)     | 138.00 |     0.05 |         0.50 |     -0.05 |          0.47 |                   3.77 |                0.67 |
| ('Regression sort', 20)    | 138.00 |     0.08 |         0.89 |      0.13 |          0.92 |                   7.37 |                0.67 |
| ('B/M 10-1 (ex-post)', 5)  | 162.00 |     0.10 |         0.80 |      0.03 |          0.72 |                   5.76 |                0.62 |
| ('B/M 10-1 (ex-post)', 20) | 162.00 |     0.64 |         1.95 |      0.48 |          2.19 |                  17.50 |                0.62 |

**Zero lower bound.** Meetings with the target range at 0-0.25% going in (2008-12-17 to 2015-12-16 and 2020-03-16 to 2022-03-16) vs the rest. Market D in years (HC1 se); trades start 2006-10 except B/M.

|                                                 | all                       | zero bound (2009-15, 2020-22)   | off zero bound             | zero bound 2009-15 only    |
|:------------------------------------------------|:--------------------------|:--------------------------------|:---------------------------|:---------------------------|
| meetings                                        | 162                       | 72                              | 90                         | 56                         |
| mean |MPS| bp                                   | 3.3                       | 2.1                             | 4.3                        | 2.1                        |
| market D(0)                                     | 5.2 (0.8)                 | 5.6 (2.2)                       | 5.1 (0.9)                  | 6.5 (2.9)                  |
| market D(20)                                    | 13.3 (7.9)                | 6.5 (13.6)                      | 15.3 (9.0)                 | 13.5 (18.1)                |
| market drift D(20)-D(0)                         | 8.2                       | 0.9                             | 10.2                       | 7.1                        |
| Chen estimator: share kept                      | 57%                       | 59%                             | 56%                        | 59%                        |
| Chen sort: realized Chen D spread               | 9.4 (1.3)                 | 9.4 (1.8)                       | 9.3 (2.0)                  | 9.9 (1.8)                  |
| Regression sort: realized Chen D spread         | -7.3 (1.5)                | -7.4 (2.0)                      | -7.2 (2.4)                 | -7.9 (2.3)                 |
| Chen sort 0c->20: mean % (t) / alpha t          | 0.11 (0.4) / -0.0 [n 137] | 0.36 (0.9) / 0.4 [n 72]         | -0.17 (-0.4) / -0.6 [n 65] | -0.08 (-0.2) / -0.7 [n 56] |
| Regression sort 0c->20: mean % (t) / alpha t    | 0.08 (0.3) / 0.4 [n 138]  | -0.20 (-0.5) / -0.0 [n 72]      | 0.39 (0.8) / 0.8 [n 66]    | 0.40 (0.8) / 0.9 [n 56]    |
| B/M 10-1 (ex-post) 0c->20: mean % (t) / alpha t | 0.64 (0.9) / 0.6 [n 162]  | 0.51 (0.4) / -0.1 [n 72]        | 0.76 (1.4) / 1.1 [n 90]    | 1.43 (1.2) / 1.1 [n 56]    |
