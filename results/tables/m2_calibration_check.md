# Calibration checks: circularity and look-ahead of dER_M = k x market return

Generated 2026-12-02.

Full-sample slope k = 0.514 (the replication uses 0.514). Leave-one-out slopes range 0.407 to 0.567 (median 0.514).

## 1. Circularity: replication agreement with k fitted in or out of sample

|                                     |   in-sample k (replication) |   leave-one-out k |
|:------------------------------------|----------------------------:|------------------:|
| share of his stock-events recovered |                        0.77 |              0.77 |
| stock corr log D                    |                        0.36 |              0.34 |
| FF49 industry corr                  |                        0.37 |              0.40 |
| Size corr                           |                        0.22 |              0.25 |
| Book-to-market corr                 |                        0.57 |              0.58 |
| Profitability corr                  |                        0.49 |              0.49 |
| Leverage corr                       |                        0.60 |              0.60 |
| Size incl. microcaps corr           |                        0.81 |              0.82 |

## 2. Look-ahead: real-time Chen industry sort with other k

|    k |   mean rank corr with k = 0.514 sort |   min |   share of long leg unchanged |
|-----:|-------------------------------------:|------:|------------------------------:|
| 0.40 |                                 0.96 |  0.87 |                          0.89 |
| 0.60 |                                 0.97 |  0.92 |                          0.92 |
