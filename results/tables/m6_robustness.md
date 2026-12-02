# M6: robustness of the headline results

Generated 2026-12-02. Each row re-estimates the M4 headline and the M5 trade (hold to day 20, gross) on a subset of meetings. D in years (se); trade mean and alpha in % per trade (t).

|                     | all         | ex top-5 |MPS|   | ex 2008-09, 2020   | 2003-2007   | 2008-2023   |
|:--------------------|:------------|:-----------------|:-------------------|:------------|:------------|
| meetings            | 162         | 157              | 139                | 35          | 127         |
| Market D(0)         | 5.2 (0.8)   | 5.9 (1.0)        | 5.7 (0.7)          | 5.7 (1.0)   | 4.9 (1.1)   |
| Market D(20)        | 13.3 (7.9)  | 21.6 (9.5)       | 18.2 (5.3)         | 22.5 (7.5)  | 9.2 (10.3)  |
| Market D(0)/D(20)   | 0.39        | 0.27             | 0.31               | 0.25        | 0.53        |
| B/M 10-1 D(0)       | 0.4 (0.7)   | 0.1 (0.6)        | -0.6 (0.5)         | -0.7 (0.5)  | 0.9 (0.9)   |
| B/M 10-1 D(20)      | 21.0 (13.4) | 27.2 (20.0)      | 6.2 (9.5)          | 9.1 (12.7)  | 26.2 (17.8) |
| B/M 10-1 D(0)/D(20) | 0.02        | 0.00             | -0.09              | -0.07       | 0.03        |
| trade mean % (t)    | 0.64 (0.9)  | 0.67 (0.9)       | 0.45 (0.9)         | 0.78 (1.3)  | 0.61 (0.7)  |
| trade alpha % (t)   | 0.48 (0.6)  | 0.49 (0.6)       | 0.17 (0.4)         | 0.88 (1.7)  | 0.42 (0.4)  |

## Note on Chen's [1, 300] trim (from M2)

Chen (2022) keeps a stock-meeting only if its duration ratio -r / MPS lies in [1, 300] years
and drops the rest. That rule selects on noise. About 40% of stock-level ratios are negative
in every size decile, and small stocks' day-0 returns are about three times as volatile
(sd 6.4% vs 2.0%). So the trim drops more small stocks, and the small stocks it keeps
are the ones with extreme positive ratios. Applied
to our own daily ratios at his 47 meetings, it turns a flat untrimmed size profile (7.6 to
11.9 years) into a falling one (80 to 47). Applied to our intraday ratios it gives 49 to 24
(his file: 48 to 36). His coverage of our universe rises from 19% of decile-1 stocks to 62%
of decile-10 stocks. The high durations of small stocks, and much of the level, therefore
come from the trim, not from cash-flow timing. Without the trim, on 40-minute intraday
returns and value-weighted portfolios, small stocks react *less* than large ones (size
10-1 = +1.8, se 0.5). A second, mechanical issue: the dER_M his estimates imply is about
0.514 x the 40-minute market return, so a beta-one stock's duration is close to
9.75 / 0.514 = 19 years by construction, so Chen's measure ranks stocks by how much more
they move than beta x the market's move. Since the 2026-12-02 design audit the main trade
sorts on Chen's estimator (`m5_duration_trade.md`) with the untrimmed regression as the
comparison; the two rank industries in nearly opposite orders. We do not propose a new
measure.

