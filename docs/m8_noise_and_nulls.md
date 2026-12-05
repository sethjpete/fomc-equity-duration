# Why nothing here is tradeable: noise, power, and what the two duration measures capture

M8, the closing module (December 2026). The main results are locked and unchanged. This note
draws together what we learned after the lock. Numbers come from
`results/tables/m8_noise_and_nulls.md` and `results/tables/m8_null_ledger.csv` (`make noise`).

## The short answer

Two different things stop a duration trade, and they apply at different levels.

- **Stocks: the estimate is almost all noise.** One meeting's 40-minute response tells you
  very little about a stock's duration. That holds for Chen's ratio, for his own posted
  estimates and for our regression slope. A sort on it is close to random.
- **Industries: the estimate is reliable, but there is no return to earn.** Averaged over
  many meetings, industry durations are stable: odd and even meetings rank industries much
  the same. The sorts built from them still earn nothing. With about 140 meetings and 20-day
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

## What we would say in the paper

Duration estimated from FOMC announcements is a real pricing fact at the industry level, and
it is stable enough to sort on. It is not a trading signal. At the stock level, the estimates
are too noisy to rank on with any 20-year sample. At the industry level, they are reliable,
but no post-announcement, monthly or pre-announcement return pattern larger than about 1% per
trade exists to exploit. Chen's measure and the simple regression answer different questions,
and much of the difference is how each treats beta.
