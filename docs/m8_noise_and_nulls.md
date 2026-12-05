# Why nothing here is tradeable: noise, power, and what the two duration measures capture

M8, the closing module (December 2026). The main results are locked and unchanged. This note
draws together what we learned after the lock. Numbers come from
`results/tables/m8_noise_and_nulls.md` and `results/tables/m8_null_ledger.csv` (`make noise`).

## The short answer

Two different things stop a duration trade, and they apply at different levels.

- **Stocks: the estimate is almost all noise.** One meeting's 40-minute response tells you
  very little about a stock's duration. That holds for Chen's ratio, for his own posted
  estimates and for our regression slope. A sort on it is close to random.
- **Industries: noisy in one meeting, usable only when averaged, and still no return to
  earn.** One meeting's industry estimate is also only about 3% signal, so meeting-to-meeting
  correlations are low (0.14). Averaging cancels the noise: the mean of about 80 meetings
  ranks industries much like the mean of the other 80 (0.68). The real-time sort averages
  the past meetings, so it starts at roughly 40% signal (24 meetings) and reaches 70-80%
  only late in the sample. The sorts built from them still earn nothing. With about 140 meetings and 20-day
  holds, the smallest effect we could reliably detect is roughly 0.7-0.9% per trade. So the
  honest conclusion is "no return effect of that size", not "the signal was too weak to see".

## How noisy the estimates are

We split the 162 meetings into odd and even, estimate each measure on each half, and ask how
well the two halves agree. The Spearman-Brown formula turns that agreement into two numbers.
One is the share of a single meeting's estimate that is stable signal. The other is the
number of meetings you must average before the estimate is half signal.

| | stable signal in one meeting | meetings for 50% reliability |
|---|---|---|
| Stock, Chen D (ours) | about 3% | about 40 |
| Stock, Chen D (his posted, his VAR) | about 2% | about 40 |
| Stock, regression slope on MPS | under 1% | 200+ (more than we have) |
| FF49 industry, Chen D | about 3% | about 30 (ex Gold 45) |
| FF49 industry, regression slope | about 6% | about 17 (ex Gold 45) |

"Reliability" here always means the reliability of an average. The same industry estimate
that is 3% signal in one meeting is about 40% signal averaged over 24 meetings, 70% over 80
and 80% over all 162 (Spearman-Brown).

The often-quoted single-meeting persistence (0.08 for stocks, 0.14 for industries) overstates
the stable part. It falls to about 0.03 (stocks) and 0.06 (industries) once the meetings are
16-40 apart. Part of what nearby meetings share is short-lived, or comes from the prior-year
beta that Chen's denominator reuses meeting after meeting.

For characteristic deciles (size, B/M, profitability, leverage), our regression finds no
reliable differences at all: the two halves disagree (split-half -0.16). Chen's D does
separate the deciles reliably. But Chen's rankings hardly depend on the rate surprise at all:
the industry sort's out-of-sample spread is the same at the zero lower bound, when there were
almost no surprises (M6).

## Do the two measures capture the same thing?

Not in raw form. Across industries (ex Gold) they are slightly negatively related (-0.17;
rank -0.09). The reason is beta: Chen's D falls with beta (-0.50) because beta sits in his
denominator, while our raw slope rises with it (0.82) because high-beta industries move more
with everything.

- **Our regression** answers a causal question: how much does the price move per point of
  policy surprise? Most of the cross-section of that answer is market beta.
- **Chen's D** answers a structural question: how big is the move relative to beta times the
  market's move (his calibrated expected-return change)? It needs CAPM, a VAR we cannot
  reproduce, and a trim that selects on the estimate.

Removing beta brings them closer. With beta partialled out, industries agree at 0.43-0.59.
Chen's D against our beta-neutral slope is 0.5-0.6, or 0.7-0.8 after correcting for noise. So
on industries they share a beta-neutral "rate sensitivity" component, but Chen's levels and
rankings are driven mostly by the beta scaling. On characteristic deciles they share
essentially nothing (0.05-0.15).

## The null ledger

Forty trades are in the ledger: the locked M5 trades and variants, the equity-curve
appendix, and every post-lock exploration (Chen's Table 2 premium, monthly characteristic,
pre-FOMC drift, residual drift, signal windows, payrolls, beta-neutral EWMA, Fama-MacBeth).

- 3 of 40 raw t-statistics exceed 1.96, against about 2 expected by chance. None of the 29
  factor-adjusted alphas does.
- The largest |t| is 2.5, a payroll row already chosen as the best of several windows.
  Among 40 independent null tests, the largest |t| is typically 2.4.
- The one robust new fact is not a trade. On payroll days, high-duration industries fall when
  the 2-year yield jumps (t about -3). That move is already in the opening price.

### Every trade we tried

Status: **locked** = main results (M5); **appendix** = the equity-curve extension (PR 19);
**post-lock exploratory** = work after the lock (PRs 20-21). Mean is gross: % per trade for
event trades, % per month for monthly sorts. Alpha t is against FF5 + Mom. MDE is the
minimum detectable effect, 2.8 x se (5% two-sided, 80% power), with se backed out from mean
and t. It is blank where the mean is not reported or |t| < 0.2, because there the
back-out is unstable. Rows marked "best" are already the best of several horizons or
windows. Sources: the results tables named in `m8_null_ledger.csv` and the post-lock memo.

| # | family | trade | status | n | mean | unit | t | alpha t | MDE |
|---|---|---|---|---|---|---|---|---|---|
| 1 | M5 variants | B/M 10-1, hold 5, sign | locked | 162 | 0.10 | % per trade | 0.35 | 0.13 | 0.80 |
| 2 | M5 variants | B/M 10-1, hold 5, scaled | locked | 146 | 0.03 | % per trade | 0.11 | 0.08 |  |
| 3 | M5 variants | B/M 10-1, hold 5, top third | locked | 40 | 0.24 | % per trade | 0.48 | 0.98 | 1.38 |
| 4 | M5 variants | B/M 10-1, hold 10, sign | locked | 162 | 0.09 | % per trade | 0.23 | 0.13 | 1.10 |
| 5 | M5 variants | B/M 10-1, hold 10, scaled | locked | 146 | 0.25 | % per trade | 0.69 | 0.63 | 1.02 |
| 6 | M5 variants | B/M 10-1, hold 10, top third | locked | 40 | 0.63 | % per trade | 1.08 | 1.05 | 1.65 |
| 7 | M5 variants | B/M 10-1, hold 20, sign | locked | 162 | 0.64 | % per trade | 0.93 | 0.61 | 1.95 |
| 8 | M5 variants | B/M 10-1, hold 20, scaled | locked | 146 | 0.77 | % per trade | 0.97 | 1.25 | 2.23 |
| 9 | M5 variants | B/M 10-1, hold 20, top third | locked | 40 | 1.74 | % per trade | 1.00 | 1.06 | 4.89 |
| 10 | M5 variants | Industry hi-lo, hold 5, sign | locked | 138 | 0.05 | % per trade | 0.29 | -0.25 | 0.51 |
| 11 | M5 variants | Industry hi-lo, hold 5, scaled | locked | 138 | -0.17 | % per trade | -0.46 | -0.96 | 1.00 |
| 12 | M5 variants | Industry hi-lo, hold 5, top third | locked | 38 | -0.04 | % per trade | -0.10 | -0.11 |  |
| 13 | M5 variants | Industry hi-lo, hold 10, sign | locked | 138 | 0.10 | % per trade | 0.47 | 0.66 | 0.59 |
| 14 | M5 variants | Industry hi-lo, hold 10, scaled | locked | 138 | -0.06 | % per trade | -0.19 | -0.20 |  |
| 15 | M5 variants | Industry hi-lo, hold 10, top third | locked | 38 | -0.03 | % per trade | -0.07 | -0.08 |  |
| 16 | M5 variants | Industry hi-lo, hold 20, sign | locked | 138 | -0.02 | % per trade | -0.08 | -0.12 |  |
| 17 | M5 variants | Industry hi-lo, hold 20, scaled | locked | 138 | -0.15 | % per trade | -0.31 | -0.32 | 1.37 |
| 18 | M5 variants | Industry hi-lo, hold 20, top third | locked | 38 | 0.02 | % per trade | 0.04 | -0.52 |  |
| 19 | M5 main: duration-sorted industries | Chen sort, 0c->5 | locked | 137 | 0.03 | % per trade | 0.22 | 0.65 | 0.38 |
| 20 | M5 main: duration-sorted industries | Chen sort, 0c->20 | locked | 137 | 0.11 | % per trade | 0.37 | -0.05 | 0.83 |
| 21 | M5 main: duration-sorted industries | Regression sort, 0c->5 | locked | 138 | 0.05 | % per trade | 0.27 | -0.28 | 0.52 |
| 22 | M5 main: duration-sorted industries | Regression sort, 0c->20 | locked | 138 | 0.08 | % per trade | 0.27 | 0.39 | 0.83 |
| 23 | Equity curve (steepener) | curve trade 0c->5 | appendix (PR 19) | 133 | 0.07 | % per trade | 0.70 | 0.67 | 0.28 |
| 24 | Equity curve (steepener) | curve trade 0c->20 | appendix (PR 19) | 133 | 0.01 | % per trade | 0.07 | 0.16 |  |
| 25 | Chen Table 2 premium | decile 10-1, next month, 162 meetings | post-lock exploratory | 154 | -0.39 | % per month | -1.60 | -1.70 | 0.68 |
| 26 | Chen Table 2 premium | holding curve days 1-21 (largest, day 20) | post-lock exploratory | 137 | -0.39 | % per trade | -1.40 | -1.20 | 0.78 |
| 27 | Monthly characteristic | stocks, avg of last 4 meetings | post-lock exploratory |  | -0.32 | % per month | -1.40 | -0.70 | 0.64 |
| 28 | Monthly characteristic | industries, mean of past meetings | post-lock exploratory |  | 0.01 | % per month | 0.00 |  |  |
| 29 | Pre-FOMC drift by duration | stocks | post-lock exploratory |  | -0.07 | % per trade | -1.00 |  | 0.20 |
| 30 | Pre-FOMC drift by duration | industries hi-lo | post-lock exploratory |  | -0.13 | % per trade | -2.30 |  | 0.16 |
| 31 | Residual (underreaction) drift | stocks, best horizon | post-lock exploratory |  |  | % per trade | 1.60 |  |  |
| 32 | Residual (underreaction) drift | industries, best horizon | post-lock exploratory |  |  | % per trade | -1.90 |  |  |
| 33 | Industry signal windows | main trade, best of 8/16/EWMA | post-lock exploratory |  |  | % per trade | 1.70 |  |  |
| 34 | Payrolls | drift days 1-20, industries | post-lock exploratory |  |  | % per trade | 0.80 |  |  |
| 35 | Payrolls | open to close, industries | post-lock exploratory |  |  | % per trade | 0.30 |  |  |
| 36 | Payrolls | open to close, best window (8 meetings) | post-lock exploratory |  |  | % per trade | 2.50 |  |  |
| 37 | Beta-neutral EWMA stock D | decile 10-1, next month | post-lock exploratory | 154 | 0.19 | % per month | 0.43 | -0.18 | 1.24 |
| 38 | Beta-neutral EWMA stock D | decile 10-1, every month | post-lock exploratory | 232 | 0.16 | % per month | 0.43 | 0.59 | 1.04 |
| 39 | Fama-MacBeth | Chen D (EWMA fit) slope | post-lock exploratory | 232 | 0.08 | % per month | 0.60 |  | 0.37 |
| 40 | Fama-MacBeth | Chen D (EWMA of trimmed D) slope, + size | post-lock exploratory | 235 | -0.26 | % per month | -1.97 |  | 0.37 |

## What we would say in the paper

Duration estimated from FOMC announcements is a real pricing fact at the industry level once
it is averaged over many meetings, and the average is stable enough to sort on. It is not a trading signal. At the stock level, the estimates
are too noisy to rank on with any 20-year sample. At the industry level, averages over many meetings are
usable, but no post-announcement, monthly or pre-announcement return pattern larger than about 1% per
trade exists to exploit. Chen's measure and the simple regression answer different questions,
and much of the difference is how each treats beta.
