# Data exports for the final paper (post-freeze, 2026-12-12)

Built by `scripts/22_export_paper_data.py` (`make export`, about 4 minutes on Seth's Mac) for
Kenzo's rewrite of the paper. Every file is a portfolio- or event-level aggregate: no
stock-level rows and no stock identifiers from CRSP, TAQ or Compustat. Nothing in
`results/tables/` was changed. `checks.csv` compares each export with the locked number it
sits behind (78 checks, 73 match; the 5 that do not are explained in "Reproduction" below).

Conventions for every file: dates are ISO (`YYYY-MM-DD`), and `date` is the announcement's
day 0 (the trading day of the statement). Returns are decimals (0.01 = 1%). The surprise
`mps` is the Bauer-Swanson MPS in percentage points, positive = tightening. Durations are in
years: the slope on `-mps x 0.01`, so 10 bp x D = 10 is a 1% move. The sample is 162
scheduled FOMC announcements, 2003-09-16 to 2023-12-13. Only the files whose names start
with `post_freeze_` are new analyses (Part 5). Everything else re-exports numbers that already
exist.

## Reproduction: read this first

The pipeline was re-run on 2026-12-12, and the cached stock-level Chen estimates
(`data/processed/chen_ext_D.parquet`) were rebuilt from the raw data. Every input file is
unchanged since November. Yet `scripts/14_duration_trade.py`, re-run as committed, no longer
reproduces `m5_duration_trade.md` exactly. All rows for the regression sort match. The Chen
sort moves in the second decimal: 5-day t 0.21 (locked 0.22), alpha 0.09 (0.10), alpha t 0.63
(0.65), 20-day t 0.36 (0.37). The 2026-12-02 tables were built in the cloud container with
other library versions. The likeliest cause is tie-breaking in the 100 beta portfolios behind
Chen's denominator, which can move a few stocks across the [1, 300] trim and change a few
industry leg memberships. Nothing was tuned. The exports use today's rebuild. The same cache
explains the gaps of 0.004 years or less in the industry and beta-decile measures in Part 3.

## Files

| File | Rows | One row per |
|---|---|---|
| `trade_returns.csv` | 550 | sort x announcement x holding period (Part 1) |
| `trade_membership.csv` | 5,500 | sort x announcement x industry in a leg (Part 1) |
| `equity_curve.csv`, `equity_curve_summary.csv` | 412, 3 | curve x trade; curve (Part 1) |
| `chen_decile_premium.csv` | 17 | decile or 10-1 spread x sample (Part 2a) |
| `null_ledger_complete.csv` | 40 | strategy, same order as `m8_null_ledger.csv` (Part 2b) |
| `payroll_days.csv` | 193 | first-Friday employment report day (Part 2c) |
| `payroll_regressions.csv` | 80 | regression x signal window (Part 2c) |
| `events.csv` | 162 | announcement (Part 3a) |
| `industry_events.csv` | 7,119 | announcement x FF49 industry (Part 3b) |
| `beta_decile_events.csv` | 1,620 | announcement x beta decile (Part 3c) |
| `char_decile_events.csv` | 6,158 | announcement x sort x decile (size, B/M, profitability, leverage; optional part of 3c) |
| `post_freeze_*.csv` | | Part 5, see below |
| `checks.csv` | 78 | check: part, item, locked value, exported value, match, note |

### trade_returns.csv (the main trade, `scripts/14_duration_trade.py`)

`sort` (chen = real-time mean of the industry's Chen D over all earlier announcements;
regression = regression duration on all earlier announcements), `date`, `hold_days` (5 or
20), `mps` (pp, the surprise as used), `position_sign` (+1 = long the high-duration leg,
= -sign(mps)), `ret_high` and `ret_low` (equal-weighted mean of the 10 industries' VW
buy-and-hold returns from the day-0 close to the close of day h), `ret_trade` =
position_sign x (ret_high - ret_low), `n_prior_meetings` (announcements in the sample before
this one; the sort itself uses industries with at least 24 earlier estimates),
`mktrf, smb, hml, rmw, cma, mom, rf` (Ken French daily factors compounded over days 1..h,
decimals), `zlb` (1 if in a zero-lower-bound spell, defined below).

Reproduces with `trade.stats`: mean, t (mean / (sd / sqrt n)), and the alpha on
FF5 + Mom over days 1..h with an HC1 t. MDE alpha = 2.80 x the se of the alpha.

### trade_membership.csv

`sort`, `date`, `ind49` (FF49 number), `industry` (FF49 short name), `leg` (high or low),
`duration_realtime` (the duration used for the ranking, in years, from earlier
announcements only).

### equity_curve.csv and equity_curve_summary.csv (20-day holds)

- **Compounding:** one trade after another, with a zero return between trades (cash). 20
  trading days is shorter than the gap between announcements, so trades never overlap.
  `value` = cumulative product of (1 + ret_trade_net), starting from $1 before the first
  trade. The curve is plotted at each trade's entry date.
- **Annual return** = end_value^(1 / years) - 1, with years = (last trade date - first trade
  date) / 365.25.
- **Sharpe** = mean / sd of the per-trade return x sqrt(trades per year), with trades per
  year = n / years. One period = one trade. There is no risk-free adjustment: the trade is a
  long-short spread.
- **Max drawdown** = the minimum over trades of value / running maximum - 1, with the
  starting $1 included in the running maximum.
- **40 basis points:** 0.004 subtracted from every trade's return, once per round trip
  (10 bp per side on each of the two legs, as `COST` in `scripts/11_headline.py`).
- **Zero lower bound:** announcements with the target range at 0-0.25% going in, from
  2008-12-17 to 2015-12-16 and from 2020-03-16 to 2022-03-16, both inclusive
  (`portfolio_durations.ZLB_SPELLS`). For gray bands, shade from 2008-12-16 (the cut to
  0-0.25%) to 2015-12-16 (the first hike), and from 2020-03-15 to 2022-03-16.

| curve | trades | end value | per year | Sharpe | max drawdown |
|---|---|---|---|---|---|
| chen | 137 | 1.067 | 0.38% | 0.088 | -27.4% |
| regression | 138 | 1.021 | 0.12% | 0.064 | -32.5% |
| chen, net of 40 bp | 137 | 0.616 | -2.79% | -0.234 | -53.6% |

The Chen-sort drawdown is -27.4%, not the -26% in the ledger. Kenzo's trace of the old figure
also gave 27%. The ledger number came from `v5_scripts/`, which is not in the repo or the
project files, so the difference cannot be traced further. All other ledger numbers match.

### chen_decile_premium.csv (Part 2a)

Chen's Table 2 design on our sample. At each of the 162 announcements, the kept, non-micro
stocks (Chen D in [1, 300], ex financials and utilities) are sorted into deciles on that
announcement's D. VW (ME at the last pre-meeting close) return over the next calendar month,
compounded from CRSP daily returns (a missing day counts as zero).

Columns: `sample`, `portfolio` (1-10 or 10-1), `avg_duration` (years), `mean` (% per month:
excess over the one-month rf for deciles, raw for 10-1), `t_raw`, `alpha_capm`, `t_capm`,
`alpha_ff3`, `t_ff3`, `alpha_ff5mom`, `t_ff5mom` (alphas in % per month on monthly-compounded
French factors), `n` (announcements). All t-statistics are Newey-West with 6 lags.

The last six rows are the comparison on the announcements both samples share (Chen's 47
announcements, of which 25 fall in our TAQ sample): his posted D with his returns, his D with
our CRSP returns, and our D. Here `t_raw` is mean / (sd / sqrt n), as in the 2026-12-05 run,
and `t_raw_nw6` is the Newey-West version. The paper's "24 months" were the 25 shared
announcements minus 2016-12-14: that run had no January 2017 returns. On those 24, ours is
-1.10% (t -2.11) and his is -0.63% (t -0.99), so both numbers are confirmed. With all 25, ours
is -1.14% (t -2.28) and his is -0.67% (t -1.09).

### null_ledger_complete.csv (Part 2b)

Same 40 rows, same order and same columns as `results/tables/m8_null_ledger.csv`, plus `note`.
No existing value was changed (the script asserts this). Blank cells were filled from the
committed outputs of the exploratory scripts, which are now only in git history:
`scripts/17_explore_trades.py` and `explore_trades.md` at commit `aed79da`; the roll8, roll16
and ewm8 variants of `explore_portfolios.md` and `explore_payrolls_open.md` at `de8a29a^`;
and `scripts/18_explore_portfolios.py` on main. The `note` column gives the source of every
filled cell and the reason a cell stays blank. The usual reasons are that the window ends
intraday, so there is no factor alpha, or that the source reports no standard error, so
there is no MDE. Filled MDEs are 2.8 x |mean / t|, as `scripts/20` computes them.

- "Payrolls, drift days 1-20, industries" stays blank. Its ledger t of 0.8 does not match the
  industry design, whose largest |t| is 1.52. It matches the stock-decile design (t -0.78,
  n 198). This needs a decision: relabel the row as stocks, or replace its t.
- "Residual drift, stocks": the ledger's 1.6 is the alpha t (1.59). The mean t is 1.52.
- Counts: 3 of 40 raw |t| above 1.96 (pre-FOMC industries -2.3, payroll open-to-close with
  the 8-meeting window 2.5, Fama-MacBeth -1.97). 0 of the 29 alpha t's in the locked ledger.
  After filling there are 33 alpha t's, and still none above 1.96. The largest |t| is 2.50.

### payroll_days.csv and payroll_regressions.csv (Part 2c)

First Fridays from 2006-10 (the first real-time sort) to 2023-12 that traded and have a FRED
DGS2 change: 193 days. Industries are FF49 ex financials and utilities. The legs are the top
10 and bottom 10 on real-time Chen D at the latest announcement on or before the day
(`scripts/18`, expanding window). Each leg is the EW mean of the industries' VW returns, with
ME at the previous close.

`payroll_days.csv`: `date`, `signal_meeting`, `d2y_bp` (day change in the 2-year yield, bp),
`hl_close_close`, `hl_overnight` (previous close to today's open), `hl_open_close` (high
minus low legs, decimals), `mkt_close_close`, `mkt_overnight`, `mkt_open_close` (VW mean of
the same stock universe over the same intervals), `shy_overnight`, `ief_overnight` (Treasury
ETF return from the previous close to the open, decimals; this is the signal in
`scripts/19`). Opening prices come from a one-off WRDS pull of `crsp.dsf.openprc` on
first Fridays, kept in `_varstage/open/` next to the repo.

`payroll_regressions.csv`: `signal_window` (expanding, roll8, roll16, ewm8), `y`, `x`,
`market_control`, `se` (nonrobust or HC1), `slope` (y in %, d2y in bp; ETF returns in %),
`t`, `r2`, `n`. The rows `trade: ...` give the mean (%) and t of the open-to-close trade
signed by the overnight bond move.

**Which open-to-close t is the main specification?** The paper's numbers come from two
different regressions:
- The yield sentence uses close-to-close high minus low on d2y, with OLS (nonrobust) se,
  as in `scripts/18`: t -2.88 (expanding). The other windows give -2.70 (roll8), -3.28
  (roll16) and -3.23 (ewm8).
- The timing sentence uses each leg return on the **IEF overnight return** (not on d2y), with
  HC1 se, as in `scripts/19`: overnight t 4.16, open-to-close t 0.48, close-to-close t 2.90.
  The ledger's 0.5 is this open-to-close regression t (0.48), and it belongs with the
  overnight t of 4.2.
- The knowledge base's 0.3 is a different test: the t of the open-to-close **trade**
  positioned on the sign of the IEF overnight return (0.31; 0.32 in the 2026-12-05 output).
- On d2y directly (HC1), the overnight leg gives t -2.37 and open-to-close t -1.58. The
  full-day yield change also contains the afternoon's news, so the IEF overnight return is
  the cleaner timing test.

### events.csv (Part 3a)

`date` (day 0), `meeting_date` (statement date in the SF Fed file; equal to day 0 for all
162), `release_time_et` (statement time, ET), `mps` (pp), `ed1` (front Eurodollar
surprise, pp, SF Fed), `ff1` (current-month fed funds futures surprise, pp; missing on 51
announcements before 2010), `chen47` (1 if one of Chen's 47 announcements; 25 of them are in
our 2003-2023 sample), `rep25` (1 if one of the 25 replication announcements: the same 25),
`zlb`, `mkt_ret_40m` (VW 40-minute TAQ midpoint return, s - 30 to s + 10, all CRSP common
stocks with ME at the prior month end, the M4 market behind D(0) = 5.16),
`mkt_ret_40m_ext` (VW 40-minute return of the non-micro universe ex financials and
utilities, the r_M in Chen's dER_M = 0.514 r_M and in the market control of the beta
section), `mkt_cum_0c` and `mkt_cum_d1`..`mkt_cum_d20` (cumulative VW market return from the
pre-announcement midpoint to the day-0 close and to the close of day h),
`d2y_bp_d0/_d1/_d5/_d20` (change in the 2-year yield from the close of day -1 to the close of
day h, bp, FRED DGS2), `chen_der_m_implied` (Chen's implied dER_M from his posted durations,
decimals; 25 announcements, `var_denominator_events.csv` column X), `chen_drf_table_a1`
(his dRf from Table A.1, decimals), `n_stocks_40m` (stocks with a 40-minute return),
`n_stocks_chen` (stocks with a Chen estimate) and `n_kept_chen` (kept in [1, 300], non-micro).

### industry_events.csv, beta_decile_events.csv, char_decile_events.csv (Part 3b, 3c)

These use the same stock panel as `make beta` (`scripts/21_beta_loading.py`): non-micro
stocks ex financials and utilities, with weights = ME at the last close before the
announcement. Industries: 44 of the FF49 appear. Utilities, Banks, Insurance, Real Estate and
Finance contain only financial or utility SIC codes, so they drop out entirely.

`ret_40m` (VW 40-minute return), `beta_prior_year` (VW mean of Chen's 100-portfolio
post-ranking betas from the year before), `chen_d` (VW Chen D of the kept stocks, at least 5
of them, else blank), `chen_d_blume` (same, with the beta in the denominator replaced by
0.33 + 0.67 beta and the [1, 300] trim applied again), `share_kept` (share of the
portfolio's stocks with Chen D in [1, 300]), `n_stocks`, `n_kept`, `n_kept_blume`,
`cum_0c`, `cum_d1`, `cum_d5`, `cum_d20` (VW buy-and-hold return from the pre-announcement
midpoint to the day-0 close and to the close of days 1, 5 and 20, same stocks and weights).

`beta_decile_events.csv` adds `beta_realized_60d`: the slope of the decile's daily VW return
(members and weights fixed at the announcement) on the French market return over the next 60
trading days, excluding FOMC day 0s. It is estimated per announcement. Its mean over
announcements runs from 0.58 to 1.77 across deciles. The pooled version in
`ext_beta_deciles.csv` stacks all announcements into one regression (0.58 to 1.69).

`char_decile_events.csv` adds `sort` (size, bm, profitability, leverage) and `decile` (NYSE
breakpoints at the prior month end; size deciles 1-2 are microcaps and are not in the panel).

The portfolio measures are rebuilt from these files as: b = -slope of ret_40m on mps x 0.01;
dctrl and gamma from ret_40m on [1, mps x 0.01, mkt_ret_40m_ext] (dctrl = -coefficient on
the surprise); chen = mean of chen_d; beta = mean of beta_prior_year.

## Checks

Full list: `checks.csv`. Summary:

| Part | Check | Locked | Exported | Match |
|---|---|---|---|---|
| 1 | Chen sort, 5 days: n, mean, t | 137, 0.03, 0.22 | 137, 0.03, 0.21 | t off by 0.01 |
| 1 | alpha (t), MDE | 0.10 (0.65), 0.41 | 0.09 (0.63), 0.41 | alpha off by 0.01 |
| 1 | Chen sort, 20 days: n, mean, t | 137, 0.11, 0.37 | 137, 0.11, 0.36 | t off by 0.01 |
| 1 | alpha (t), MDE | -0.02 (-0.05), 0.90 | -0.02 (-0.05), 0.90 | yes |
| 1 | Regression sort, 5 days: n, mean, t, alpha (t), MDE | 138, 0.05, 0.27, -0.05 (-0.28), 0.47 | same | yes |
| 1 | Regression sort, 20 days | 138, 0.08, 0.27, 0.13 (0.39), 0.92 | same | yes |
| 1 | End values Chen, regression, Chen net | 1.07, 1.02, 0.62 | 1.067, 1.021, 0.616 | yes |
| 1 | Chen: % per year, Sharpe | 0.4, 0.09 | 0.38, 0.088 | yes |
| 1 | Max drawdown Chen, regression | -26%, -32% | -27.4%, -32.5% | Chen no |
| 2a | 10-1 raw, CAPM, FF3, FF5+Mom (t) | -0.39 (-1.57), -0.32 (-1.14), -0.29 (-1.04), -0.49 (-1.70) | -0.39 (-1.57), -0.32 (-1.14), -0.29 (-1.04), -0.49 (-1.70) | yes |
| 2a | Shared months, ours and his | -1.10 (t -2.1), -0.63 (t -1.0) | -1.10 (-2.11), -0.63 (-0.99) on 24 | yes |
| 2b | raw abs(t) > 1.96, alphas, largest abs(t) | 3 of 40, 0 of 29, 2.50 | 3, 0, 2.50 | yes |
| 2c | Payroll t, window range, overnight t, open-to-close t | -2.9, -2.7 to -3.3, 4.2, 0.5 / 0.3 | -2.88, -2.70 to -3.28, 4.16, 0.48 / 0.31 | yes |
| 3a | Market D(0), se, R2 | 5.16, 0.85, 0.30 | 5.16, 0.85, 0.30 | yes |
| 3a | D(20), se, drift [CI] | 13.35, 7.88, 8.2 [-4.6, 24.1] | 13.35, 7.88, 8.2 [-4.6, 24.1] | yes |
| 3b | b, dctrl, gamma, chen, beta vs `ext_beta_industries.csv` | | max gaps 0.0001, 0.0001, 0.0000, 0.0026, 0.0000 | to 0.003 |
| 3b | Correlations ex Gold (39 industries) | -0.56, +0.83, -0.01, +0.45 | -0.56, +0.83, -0.01, +0.45 | yes |
| 3c | Beta deciles vs `ext_beta_deciles.csv` | | max gaps 0.0004 (b, dctrl), 0.0039 (chen) | to 0.004 |

## Part 4: answers

1. **Yes, 4 of 39, and none beyond 2.58.** Among the 39 industries ex Gold, |dctrl / dctrl_se| > 1.96
   for Books (printing and publishing, z -2.27), Hshld (+2.16), Autos (-2.14) and Aero
   (-2.32). But **`dctrl_se` is the standard deviation over 300 bootstrap draws of
   announcements** (`boot_se`, seed 20261212), not 1,000. The 1,000-draw bootstrap is used
   only for the correlation intervals. The joint test in Part 5 is a better summary than
   the count: equality of dctrl across the 39 industries is **not rejected** (p = 0.16).
2. **Yes, 8.0 is fine.** 8.0495 rounds to 8.0. The 8.1 in `docs/ext_beta_loading.md` (point 2
   and its decile table) is a rounding slip in that note.
3. **Yes on both readings.** `gamma` is the coefficient on the 40-minute market return in r = a + c s + gamma r_M
   + e, and `event_beta` is the slope on r_M alone, without the surprise. The identity is exact
   with the unrounded b_M: b = dctrl + gamma x b_M, with b_M = -slope of r_M on s = 5.19
   (`ext_beta_loading.md`). With b_M rounded to 5.19, the identity holds to 0.03. The two
   betas differ when an industry's response to the surprise is not explained by its market
   beta, so adding the surprise changes the slope on r_M. Gold, with gamma 1.50 and
   event_beta 1.92, is the extreme case.
4. **Correct.** Ex Gold: 87.8%, 28.7%, -16.3%, R2 0.685. With Gold: 34.0% and R2 0.126.
5. **Which industries drop out where:**
   - Financial and utility SICs (6000-6999, 4900-4999) remove Util, Banks, Insur, RlEst and
     Fin entirely, which leaves 44.
   - The trade's "43 industries" in `m5_duration_trade.md` is the count of industries with
     a Chen D at some announcement (at least 5 kept stocks). Txtls never has one, which
     leaves 43.
   - The regression sort can use all 44 (40-minute returns with at least 5 stocks).
   - The replication table (25 announcements) has 42: it also loses Agric, which has no
     announcement with 5 kept stocks among the 25.
   - The beta section keeps industries with Chen D on at least 24 announcements, which drops
     Agric (5 announcements), Ships (16) and FabPr (17) from the 43, leaving 40.
   - Over the sample, 37 distinct industries enter a Chen-sort leg and 35 enter a
     regression-sort leg (`trade_membership.csv`).
6. **The first sort date.** At 2006-09-20 (the 25th announcement, the first sort date), only 19 industries
   have a Chen D on at least 24 earlier announcements. Two legs of 10 need 20, so the Chen
   sort starts one announcement later (2006-10-25). The regression sort starts on
   2006-09-20.
7. **Different draw counts for different statistics.** Correlation intervals: 1,000 bootstrap draws of announcements with
   replacement, percentile 2.5/97.5. Standard errors of the industry and decile measures:
   300 draws. Drift D(20) - D(0): 999 draws, percentile. "Halves": 200 random splits of
   the announcements for the portfolio split-half and cross-half correlations, and 20
   splits at the stock level (decomposition and stock reliability).
8. **Yes.** `horizon_durations` uses `stats/ols.py`, which is HC1. The check above reproduces
   se 0.85 and 7.88 with HC1.

## Part 5: new post-freeze analyses (Seth approved them on 2026-12-12; not in the list of 40)

- `post_freeze_equal_dctrl_test.csv`: joint test that the market-controlled duration is
  equal across the 39 industries ex Gold. Each industry's return is taken as a deviation
  from the cross-industry mean, on the 153 announcements where all 39 have a return. The
  statistic is the sum of squared HC1 t's on the surprise, with the market return as a
  control. The p-value comes from a Freedman-Lane permutation (5,000 draws).
  **Statistic 56.6, null mean 44.3, p = 0.16: equality is not rejected.** In the same design
  without the control, the plain regression durations reject (statistic 204, p = 0.0002), as
  in M3.
- `post_freeze_trade_sorts.csv` (and per-trade returns in `post_freeze_trade_sorts_returns.csv`):
  the main trade with two new real-time sorts. Same design: at least 24 earlier
  announcements, top 10 minus bottom 10, entry at the day-0 close.
  - Chen D with the Blume beta: 5-day -0.02% (t -0.18), 20-day -0.05% (t -0.24),
    alpha t -0.01 and -0.55, MDE 0.28 and 0.67.
  - Market-controlled duration: 5-day 0.16% (t 1.52, alpha t 1.41), 20-day 0.15% (t 0.89,
    alpha t 0.70), MDE 0.28 and 0.48.
  - Both are nulls. Their mean rank correlation with the Chen sort is 0.79 for the Blume
    sort and 0.45 for the market-controlled sort.
- `post_freeze_payroll_market_control.csv`: the payroll regressions with the market return
  over the same interval as a control. **The control absorbs most of the result.**
  - Close-to-close on d2y goes from t -2.88 to -1.46 (other windows: -1.59 to -1.97).
  - Overnight on IEF goes from t 4.16 to 1.84 (HC1).
  - The market coefficient is strongly negative (close to close t -9.3): the high-minus-low
    spread is short market beta.
  - So the payroll "validation" mostly reflects the legs' beta (cyclicality), not exposure
    to rates.
- `post_freeze_market_horizon_bands.csv`: market D(h) for h = 0 (40 minutes), 0c and 1..20.
  Columns are the HC1 se, a meeting-bootstrap 95% percentile band (1,000 draws, seed
  20261212), and the drift D(h) - D(0) with its band. D(20) = 13.3 [0.3, 31.1]. Drift 8.2
  [-4.0, 25.5]; the locked 999-draw interval is [-4.6, 24.1]. The drift band includes zero at
  every horizon except h = 18.

## Provenance

- Code: `scripts/22_export_paper_data.py` (`make export`). It imports the committed
  pipeline (`scripts/14`, `18`, `21`, `src/fomcdur`) and does not modify it.
- Inputs: CRSP daily (WRDS), Millisecond TAQ NBBO midpoints, Compustat, Ken French, the SF
  Fed surprise file, FRED DGS2, Chen's posted files, and `_varstage/open/` (opening prices on
  first Fridays). All are on Seth's Mac and none are committed.
- Ledger: row of 2026-12-12 in `docs/post_freeze_ledger.md`.
