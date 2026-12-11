# Roadmap

Milestones are in dependency order. Each ends with a concrete check so we know it is done.
Tick boxes as work lands; open a GitHub issue per bullet when someone picks it up.

## M0. Infrastructure (done in the initial commit)
- [x] Package layout, settings, `.gitignore` for data and secrets, tests (`make test`,
      run locally before each PR; no CI)
- [x] Estimators with synthetic-data tests: event duration, D(h) curve, same-day share
      bootstrap, pooled model, quintile/VW portfolios, event strategy
- [ ] Everyone runs `pip install -e ".[wrds,dev]"` and `pytest` locally
- [ ] Decide where shared data lives (shared drive path for `FOMCDUR_DATA_DIR`)

## M1. Data pipeline
- [x] SF Fed surprises: download URL and column names confirmed (sheet "FOMC (update 2023)",
      MPS / MPS_ORTH in pp). Coverage 1988 to 2023-12-13: **239 scheduled meetings 1994-2023**
- [x] **SF Fed coverage gap:** no surprises for 2024-2025 yet. Decided 2026-11-17: the main
      sample ends 2023-12-31 (`sample.end`); CRSP/Compustat still pulled to 2025
      (`sample.data_end`). Extend when the SF Fed updates the file
- [x] FRED and Ken French parsers checked against the real files (2026-09 French vintage)
- [x] Chen's posted estimates located: three stock-level SAS files on his HKUST page
      (`data/chen.py`); schema printed by the data report
- [x] Free downloads run end to end on a local machine (2026-11-17)
- [x] CRSP daily 1994-2024 via legacy `crsp.dsf` (pulled 2026-11-17); delisting returns
      attached to the last trading day with Shumway imputation (PR #4)
- [x] **CRSP CIZ migration:** 2025 comes from `crsp.dsf_v2`, renamed to the legacy schema
      (`wrds_pull.normalize_ciz`). First run OK; 2024 overlap: ret corr 1.0, max diff 15bp
- [ ] Compustat annual + CCM link; book equity, profitability, leverage, FF49 industries
- [ ] Monthly stock panel: ME, microcap flag (NYSE 20th pct), lagged z-scored characteristics
- **Check:** a data report (counts by year, missingness, event calendar) in `results/tables/`
  (`make report` writes `data_report.md` and `fomc_calendar.csv`)

## M2. Replication of Chen (2022) (done 2026-11-20, PRs #5-#6)
- [x] Read Chen's method (2026-11-19). His durations are per stock and per announcement:
      a 40-minute TAQ return over a CAPM/VAR discount-rate change built from the fed funds
      futures surprise, 47 announcements 1995-2016, trimmed to [1, 300] years, portfolios
      value-weighted. Ours are regressions of daily day-0 returns on MPS, so levels differ;
      M2 compares **rankings**. Details in `replication/chen_compare.py`
- [x] Code: market, size deciles (French NYSE breakpoints) and B/M deciles (NYSE
      breakpoints), ex financials/utilities; Chen's stock-level estimates placed in the same
      portfolios and value-weighted (`make replicate`)
- [x] Variants: MPS 1994-2023 (main), MPS_ORTH (Bauer-Swanson), Chen's 1995-2016 window,
      and only the meetings in Chen's file
- [x] Run on real data (2026-11-19). **B/M agrees**: value > growth in both, decile
      Spearman 0.66 (0.81 on Chen's medians), our 10-1 = 4.8 (t 2.6). **Size does not**: ours
      flat (10-1 = -0.5, t -0.5); Chen's is U-shaped (decile 1 48y, middle ~32y, decile 10 36y)
- [x] Size gap diagnosed (`scripts/04_size_gap_diagnostics.py`, 2026-11-19). Chen's file is
      truncated, not clipped (no mass at 1 or 300): out-of-range ratios are dropped. His
      coverage of our universe rises from 19% (decile 1) to 62% (decile 10). Applying his
      keep-if-in-[1, 300] rule to our own daily ratio -r/MPS at his 47 meetings turns a flat
      untrimmed profile (7.6-11.9) into a falling one (80 to 47), because small stocks are
      noisier (day-0 sd 6.4% vs 2.0%) and ~40% of ratios are negative in every decile. So
      his high small-stock durations (and much of his level) come from the trimming. His
      upturn in decile 10 is not reproduced and stays unexplained
- [x] Intraday day-0 returns from Millisecond TAQ (NBBO midpoints, Chen's [-30, +10] min
      window; `make data-taq intraday`), 162 scheduled meetings 2003-09 to 2023 (Monthly TAQ
      for 1994-2003 is not licensed). Results 2026-11-19: market D 5.2 (se 0.85, R2 0.30)
      vs 6.7 (se 3.1, R2 0.07) daily on the same meetings. Size 10-1 +1.8 (t 3.6): small
      stocks react less within 10 minutes (daily: flat). B/M 10-1 0.4 intraday vs 7.8 daily,
      so the value spread builds after the window. Chen's trim applied to intraday ratios
      gives 49 -> 24 years by size decile (his 48 -> 36). Press conferences (since 2011,
      ~30 min after the statement) fall outside the window: a longer window is a variant to add
- [x] Chen-exact mode (`scripts/07_chen_exact.py`, 2026-11-20): his own estimator on his 25
      announcements with TAQ (2004-2016), matched to his posted estimates stock by stock.
      His dRf and dER_M must be read as decreases (sign flip). No VAR we built (daily,
      intraday-updated, monthly) reproduces his dER_M; the dER_M his estimates imply is
      ~0.514 x the 40-min VW market return (corr 0.75). With that **calibrated** dER_M
      (fitted to his output, not derived) we keep 77% of his stock-events, decile counts
      match his, the size shape matches (decile 1 highest, upturn at 9-10, Spearman 0.43),
      levels run ~10 years high, B/M is flat in both. Seth accepted this as the replication
      (2026-11-20). Note for the extension: with dER_M proportional to the market return, a
      beta-one stock's duration is close to mechanical (9.75 / 0.514 ~ 19 years)
- [x] **Main replication = Chen's estimator aggregated to portfolios** (Seth, 2026-12-02;
      `make chenports`, `scripts/13_chen_portfolios.py`). Our Chen-exact stock estimates and
      his posted table2 estimates, same 25 announcements (2004-2016), each VW into the same
      portfolios (FF49 industries ex fin/util, size/B/M/profitability/leverage deciles).
      Agreement: industries corr 0.37 (rank 0.42), B/M 0.57, profitability 0.49, leverage
      0.60, size incl. microcaps 0.81 (same U shape); pooled demeaned 0.38. Ours run ~9 years
      higher in level (industries +2.6). His 25-announcement subset tracks his full 47
      (corr 0.89-0.99), so the subset is not the issue. Stock level restated: 77% recovered,
      corr 0.36. **Backstop (M3 regression) disagrees with Chen** (industries corr -0.20,
      rank -0.60; size -0.59), because his ratio divides each return by a beta-weighted
      denominator: his portfolio D falls with beta (industries -0.57, size -0.92) while
      the regression D rises with beta (+0.57 industries). Level: regression ~5 vs his ~40
- **Check:** Spearman of decile durations ours vs Chen clearly positive, and 10-1 spreads
  have the same sign; gaps explainable by daily vs intraday returns
- **Outcome:** B/M ranking agrees with Chen. The size shape agrees only once his own
  estimator and [1, 300] trim are applied. Stock by stock, our Chen-exact estimates
  correlate only 0.36 with his (calibrated dER_M). We read this as a **low signal-to-noise
  ratio in stock-level announcement durations**: one 40-minute return per stock per
  announcement is mostly noise. That drives the design choice below.
- **Research note, 2026-12-04 (does not change any main result; `make vardenom`,
  `scripts/16_var_denominator.py`, `results/tables/var_denominator.md`):** the 0.36 is not
  return noise. Backing out his dER_M per announcement from his posted D and plugging it
  into our pipeline gives stock-level corr(log D) 0.89 and 87% of his stock-events, so our
  returns, betas, dRf and trim already reproduce his. The whole gap is the event-level
  dER_M. His estimates satisfy D = 9.75 r / [beta X + (1 - beta) dRf] (no minus sign, X
  rising with the market). No daily VAR variant (144 specs; any daily-dz VAR bounded by R2
  0.49), no intraday market window (minute SPY, best corr 0.83 at [s-30, s+60]), no VAR
  applied to the intraday shock, and not the Chabi-Yo-Loudis series (V.B) reproduces X.
  The 0.514 calibration stays the replication. The only route left is asking Chen for code
  or his dER_M series.
- **Exploratory, 2026-12-05 (not part of the locked results; `make explore`,
  `scripts/18_explore_portfolios.py`, `results/tables/explore_portfolios.md`):** a single
  meeting's stock D is ~90% noise (rank persistence 0.09; Chen's own posted D 0.07, so not the
  dER_M term). On FF49 industries, sorted on real-time D (`--signal` expanding, roll8,
  roll16, ewm8), monthly holding, post-FOMC drift, residual drift and payroll drift are null;
  payroll-day hi-lo falls with the 2-year yield (t about -3) but that move is already in the
  opening price. Everything tried and what not to retry:
  https://claude.ai/artifact/Wcaa5HiK8KvhSMWSUHe8pS

## Design decisions after M2 (2026-11-20 and 2026-11-24, Seth)
- **Estimate on portfolios, not stocks.** From M3 on, durations are estimated for
  portfolios that average out idiosyncratic noise: Ken French **49 industries** (VW, SIC map
  from `french.load_siccodes49`) as the base cross-section, plus characteristic deciles.
  Stock-level ratios are used only to replicate Chen.
- **Sample and measure (2026-11-24): 2003 onward, intraday only.** Main sample = the 162
  scheduled meetings from 2003-09-10 (first Millisecond TAQ day) to 2023-12 with an SF Fed
  surprise (`sample.start`). Day-0 return = TAQ NBBO midpoints [-30, +10] min. The daily
  day-0 measure and the 1994-2003 meetings are dropped. M2 scripts keep their 1994 start
  (`sample.m2_start`); CRSP/Compustat pulls start in 2002 (`sample.data_start`).
- **Main measure:** regression of portfolio returns on the surprise (HC1 se), not per-stock
  ratios.
- **Robustness set with every result:** all meetings, without the 5 largest |MPS|, without
  2008-09 and 2020, 2003-2007 vs 2008-2023 (`portfolio_durations.robustness_samples`).
- **Critique of Chen's metric goes in the extension (M6):** the [1, 300] trim selects on
  noise, and with dER_M roughly proportional to the market return, a beta-one stock's
  duration is close to mechanical (~19 years). The untrimmed intraday measure is our
  alternative.

## Design audit (Seth, 2026-12-02)
Seth found that the replication was not carried forward: from M3 on we used the portfolio
regression, and the M5 trade sorted on B/M, not on any duration. Audit of M2-M6 and the
fixes Seth approved (all seven):
1. **Replication not used downstream** -> Chen's estimator extended to all 162 meetings
   (`extension.chen_extended`, `make durtrade`) and used as the main sort; the regression
   is the comparison.
2. **The two measures are different objects.** The regression D is the move per unit of
   MPS and rises with beta; Chen's divides by beta x (0.514 x the market's 40-minute move),
   so it ranks by how much more a portfolio moves than beta predicts, and its level in years
   is close to mechanical. Use rankings only.
3. **Different surprises** (Chen: fed funds futures; ours: MPS). The extended Chen
   estimator uses the SF Fed ED1 surprise as dRf (FF1 is missing before 2010; ED1 vs his
   dRf corr 0.79). Check on his 25 TAQ announcements: industry D with ED1 vs his dRf corr
   0.52 (rank 0.62).
4. **M3 characteristics test and M4 D(h) were on the regression measure** -> characteristics
   test redone on Chen D; D(h) and drift reported for the traded duration spreads.
5. **B/M was chosen in-sample** after seeing its drift -> kept only as a labeled ex-post
   comparison.
6. **Same-day share D(0)/D(20) uninformative** (market CI [-0.53, 1.84]) -> headline is the
   drift D(20) - D(0) with a meeting-bootstrap CI (`horizon.bootstrap_drift`).
7. **Look-ahead in the 40-minute-entry variants** (MPS is measured to s + 20 min, entry at
   s + 10) -> day-0-close entry only; the variant grid is now 18 cells.
Not issues: Chen's 25-of-47 subset (tracks his 47, corr 0.89-0.99); market D(0) (4.9-5.9
in every sample).

## Internal-validity sweep (Seth, 2026-12-02)
Fresh pass over the code after the design audit. Checked and fine: announcement timing
(incl. the 12:30 statements of 2011-12), portfolio formation at the prior month end,
characteristics with a 6-month lag, real-time sorts on strictly earlier meetings,
non-overlapping 20-day windows, meeting-clustered or HC1 errors.
- [x] **Replication circularity** (`make calcheck`, `m2_calibration_check.md`): the 0.514
      dER_M constant was fitted to Chen's own estimates. Fitting it leave-one-announcement-out
      (slopes 0.41-0.57) leaves the agreement unchanged (stock corr 0.34 vs 0.36; size incl.
      microcaps 0.82 vs 0.81; industries 0.40 vs 0.37). The match is not an artifact of it.
- [x] **Look-ahead in the Chen sort** (same table): with k = 0.40 or 0.60 instead of 0.514
      the real-time industry sort has rank corr 0.96-0.97 with the main one and 89-92% of
      the long leg is unchanged.
- **Caveats to state, not fix:** (3) the B/M day-1 result (7.9, t 2.5) was picked among
  four characteristic spreads and several horizons, so it is exploratory; (4) post-meeting
  yield changes and window factor returns respond to the surprise, so "with controls"
  D(h) numbers are descriptive, not causal (main results use no controls); (5) the day-0
  close is a CRSP trade price against a TAQ midpoint anchor (bid-ask noise, VW limits it);
  (6) missing daily returns inside a window count as zero; (7) MPS is a full-sample
  principal component, which matters only for the scaled-size variant; (8) the Chen sort
  excludes microcaps but the VW trade legs include them; (9) many trade specifications
  were tried over the project; the null is unaffected, any positive side result is
  exploratory.

## M3. Duration model (industry and characteristic portfolios)
- [x] Day-0 durations for the 49 industry portfolios and size, B/M, profitability and
      leverage deciles, with the robustness set (`make portfolios`, 2026-11-24; tables in
      `results/tables/m3_portfolio_durations.md`, figure `m3_industry_durations.png`).
      Market D 5.2 (se 0.8), 4.9-5.9 across the robustness set. **Industry durations are
      mostly signal:** they range from 3.6 (Agric, Food) to 14.5 (Gold); 63% of their
      cross-sectional variance is not sampling noise, odd vs even meetings correlate 0.65
      (Spearman-Brown 0.79), and a permutation test rejects equal durations (p < 0.001) in
      every robustness sample. The top of the ranking is commodities and cyclicals (Gold,
      Construction, Mines, Steel, Coal), the bottom is staples and health (Food, Drugs,
      Soda, Meals), so a 40-minute FOMC response looks more like a real-rate / dollar /
      growth exposure than textbook cash-flow duration. Banks and Fin fell from ~8.7
      (2003-07) to ~3.3 (2008-23). **Characteristic deciles are flat** except size
      (10-1 = +1.8, se 0.5, stable across samples: small stocks react less within 10
      minutes). B/M 10-1 = 0.4 (0.7), profitability -0.2 (0.5), leverage -0.3 (0.4)
- [x] Step 2 (code, `make charmodel`, `scripts/10_char_model.py`,
      `fomcdur.extension.char_model`): pooled industry-meeting panel, duration =
      b0 + b' (VW rank z of size, B/M, profitability, leverage at the prior month end),
      industry intercepts, se clustered by meeting, robustness set. Reports the share of the
      cross-industry duration spread the characteristics explain, and the out-of-sample
      check below. Characteristics only (Seth, 2026-12-01: no industry-history predictor).
      Results (2026-11-30, `results/tables/m3_char_model.md`): **characteristics do not
      predict FOMC duration.** No coefficient is significant in the full sample (B/M 0.6,
      se 0.5; only B/M in 2008-23, 1.0, se 0.5); signs flip across the robustness set.
      They explain 7% of the cross-industry variance of D against a 63% ceiling (Gold alone
      misses by +8.9 years).
- **Check failed:** out of sample (138 meetings, 2006-09 to 2023-12) the fitted-D quintiles
  are flat; Q5-Q1 = -0.3 (0.3), and -0.9 to +0.7 across the robustness set, although the
  predicted spread is 1.9. Consequence: M4/M5 use the B/M 10-1 spread directly (its signal
  is post-window drift, not 40-minute duration), and the paper reports this as a negative
  result: FOMC-day duration is an industry (commodity / cyclical) exposure, not a
  characteristic one.
- [x] **Redo on Chen durations (audit fix 4, `m5_duration_trade.md`):** per-meeting
      industry Chen D on industry characteristics with meeting effects. Leverage loads
      (3.9 years per sd, t 4.2), size, B/M and profitability do not, and the
      characteristics explain 0% of the cross-industry differences in mean Chen D. The
      negative result holds under Chen's measure too.
- Dropped in the simplification (2026-12-01): stock-level panel, industry-neutral variant.

## M4. Horizon durations D(h) (headline)
Design (Seth, 2026-11-24): every horizon is anchored at the TAQ midpoint 30 minutes before
the statement. h = 0 is the 40-minute response (= M3), "0c" runs to the day-0 close, h >= 1
adds daily CRSP closes. VW buy-and-hold portfolios (`make horizons`,
`fomcdur.extension.horizon_returns`, `scripts/09_horizon_durations.py`).
- [x] Cumulative returns for h = 0..20 after each scheduled meeting (2026-11-24)
- [x] D(h) with and without 2y/10y post-event yield controls; spreads also with FF5 + Mom
      controls (caution: HML over the window may itself respond to the surprise)
- [x] Robustness set at h = 0, 0c, 5, 20; same-day share D(0)/D(20) with a meeting bootstrap
- [x] First results (2026-11-24, `results/tables/m4_horizon_durations.md`,
      `results/figures/m4_dh_curves.png`):
  - **Market:** D(0) 5.2 (0.8), D(0c) 6.2 (2.2), D(1) 11.2 (2.8), D(20) 13.3 (7.9). Same-day
    share D(0)/D(20) = 0.39; with yield controls 0.33, bootstrap CI [0.16, 1.32]. The drift
    is strong in 2003-07 (D(20) 22.5, se 7.5) and weak after 2008 (9.2, se 10.3). Yields
    also keep moving: the 2y moves 0.72pp per pp of MPS on day 0 and ~1.0 by day 20.
  - **B/M 10-1:** 0.4 (0.7) at 40 minutes, 4.4 (1.7) at the close, 21 (13) at h = 20; with
    FF5 + Mom controls 21.8 (7.4). The value spread is almost all post-window drift.
  - **Size 10-1:** +1.8 (0.5) at 40 minutes, then reverses: -0.9 at the close, -14.9 (7.8)
    at h = 20 (-9.9, se 4.2 with factors). Small stocks react late, then more.
  - **Industries:** D(0) ranks carry over (corr with D(0c) 0.93, with D(20) 0.58), but
    D(20) is too noisy industry by industry (mean se 10.7).
- [x] Headline (Seth, 2026-12-01): **market and the B/M 10-1 spread** (`make headline`,
      `scripts/11_headline.py`, `results/tables/m4_headline.md`, figure
      `results/figures/m4_headline.png`). Market: D(0) 5.2 (0.8), D(1) 11.2 (2.8), D(5) 3.6
      (3.9), D(20) 13.3 (7.9); same-day share 0.39, bootstrap CI [-0.53, 1.84]. B/M 10-1:
      0.4 (0.7) at 40 min, 7.9 (3.1) at h = 1, 21.0 (13.4) at h = 20; share 0.02 [-0.16,
      0.17]. Reading: the market's 40-minute response is precise, but the 20-day total is
      too noisy to pin the share; the value spread reacts only after the window, strongly
      by day 1, insignificantly by day 20.
- [x] **Drift headline (audit fix 6):** D(20) - D(0) with a 999-draw meeting bootstrap.
      Market 8.2 [-4.6, 24.1]; B/M 10-1 (ex-post) 20.6 [-4.8, 51.2]; Chen-sorted industry
      spread -2.9 [-15.3, 7.3]; regression-sorted 5.2 [-7.3, 21.8]. No drift is
      distinguishable from zero.
- **Check:** headline figure and table in `results/`, written into the paper

## M5. Strategy (simplified 2026-12-01)
- [x] One trade (`make headline`, `fomcdur.extension.trade`, `results/tables/m5_trade.md`):
      enter at the day-0 close, hold B/M 10-1 to day 20, long after easing / short after
      tightening surprises
- [x] Results 2026-11-30: **no reliable profit.** 0.64% per trade gross (t 0.9, Sharpe
      0.21, hit 57%), FF5 + Mom alpha 0.47% (t 0.6); net of 40bp 0.24%. 0c -> 5 is flat.
      Best in 2003-07 (alpha t 1.7, 35 meetings). The day-1 drift is mostly priced by the
      day-0 close; what is left over 20 days is too noisy to trade.
- [x] Variants (Seth, 2026-12-01; `make variants`, `results/tables/m5_trade_variants.md`;
      the 40-minute entry was removed 2026-12-02 for look-ahead, leaving 18 cells, none
      significant): entry at the day-0 close or the 40-minute mark, holds 5/10/20, sign / size-scaled /
      top-third surprises, B/M 10-1 and a real-time industry hi-lo trade. **All 36 fail:**
      no |alpha t| above 1.96 (best 1.6, B/M from the 40-min mark, top third or scaled), and
      none consistent across subperiods. The industry trade is flat everywhere.
- [x] **Main trade (audit, 2026-12-02; `make durtrade`, `scripts/14_duration_trade.py`,
      `results/tables/m5_duration_trade.md`):** equal-weighted top 10 minus bottom 10 FF49
      industries (ex fin/util) by real-time duration, estimated on earlier meetings only
      (first sort 2006-10), entered at the day-0 close, held to day 5 or 20, signed by the
      surprise; alpha on FF5 + Mom. Primary sort = mean Chen D over past meetings;
      comparison = regression D on past meetings. The two sorts are nearly opposite (rank
      corr -0.26 on average): Chen's long leg is defensive (Food, Drugs, Soda, Hlth,
      Hshld), the regression's long leg is cyclical (Cnstr, Mines, Steel, Coal).
      - The Chen sort is persistent: the real-time spread has realized Chen D of 9.4 (se
        1.3) at the next meeting, but its 40-minute regression response is -0.4 (0.4).
      - **No trade works:** Chen sort 0c->20 0.11% per trade (t 0.4), alpha t -0.05;
        regression sort 0.08% (t 0.3), alpha t 0.4; holds to day 5 also flat; nothing
        significant in the robustness set.
- **Check:** one strategy table in `results/tables/`

## M6. Robustness (simplified 2026-12-01)
- [x] One table (`results/tables/m6_robustness.md`): market D(0) is 4.9-5.9 in every
      sample; market D(20) 9-23 and B/M D(20) 6-27, never precise; B/M D(0) is zero
      everywhere; the trade is insignificant everywhere
- [x] **Power and zero lower bound** (Seth, 2026-12-02; written by `make durtrade` to
      `results/tables/m6_power_zlb.md`). Minimum detectable effect at 5% / 80% power: the
      duration-sorted trades could detect a 20-day alpha of about 0.9% per trade (about 7%
      a year, Sharpe ~0.7); the B/M trade about 2.2% per trade. Zero bound (2009-15,
      2020-22; 72 meetings, mean |MPS| 2.1bp vs 4.3bp): market D(0) is the same (5.6 vs 5.1)
      but the drift is concentrated off the zero bound (0.9 vs 10.2 years, both imprecise).
      The Chen sort's out-of-sample spread is identical in both (9.4 vs 9.3), showing it
      barely depends on the rate surprise. No trade is significant in either regime.
- [x] Paragraph on Chen's [1, 300] trim (end of `m6_robustness.md`)
- Dropped: orthogonalized surprises, EW/microcaps, placebo days, non-FOMC yield moves,
  press-conference windows, pre-2003 intraday.

## M7. Paper
- [ ] Move the writeup to LaTeX in `paper/`, tables generated from `results/`

## M8. Noise and the null ledger (closing module, Seth 2026-12-05)
Locked results are unchanged. M8 closes the project: it measures how noisy the duration
estimates are, compares our simple regression with Chen's measure, and collects every trade
we tried in one table. No new measures and no new trades. `make noise`,
`scripts/20_noise_and_nulls.py`, `results/tables/m8_noise_and_nulls.md`,
`results/tables/m8_null_ledger.csv`. Needs `data/processed/chen_ext_D.parquet` (`make durtrade`).
- [x] **Noise.** Odd vs even meetings, Spearman-Brown. Stocks: the stable signal in one
      meeting's estimate is about 2-3% (Chen D ours and his posted); lag-1 persistence 0.08
      decays to 0.03 by 16-40 meetings, so most of it is short-lived. Reaching 50%
      reliability takes about 40 meetings for Chen D and 200+ for a stock's regression slope
      (we have 162). FF49 industries: full-sample reliability 0.81 (Chen), 0.90 (b), 0.93
      (delta); ex Gold 0.75 / 0.79 / 0.53; 50% reliability after about 17-45 meetings.
      Characteristic deciles: Chen D reliable (0.79), regression b not at all (split-half
      -0.16): the deciles do not differ in their rate response beyond noise.
- [x] **Regression vs Chen.** Not the same thing. FF49 ex Gold: corr -0.17 (rank -0.09);
      Chen D falls with beta (-0.50), b rises with it (0.82). With beta partialled out they
      agree moderately on industries (0.43-0.59; Chen vs delta 0.5-0.6, 0.7-0.8 corrected for
      noise), not on characteristic deciles (Chen vs delta 0.05-0.15).
- [x] **Null ledger.** 40 trades: 3 raw t > 1.96 (chance about 2), 0 of 29 alpha t;
      largest |t| 2.5 (a best-of-windows payroll row), below the 2.4 median maximum of 40
      null t-stats. 20-day industry trades could detect about 0.7-0.9% per trade.
- [x] Write-up: `docs/m8_noise_and_nulls.md`. Stock sorts
      fail on noise; industry estimates are also ~3% signal per meeting but
      usable when averaged (~0.4 at 24 meetings, ~0.8 at 162); still no return effect above
      the MDE.

## Extension: market-beta loading (post-presentation, Seth 2026-12-11)
Professor's request after the class presentation. Locked results unchanged. `make beta`,
`scripts/21_beta_loading.py`, `results/tables/ext_beta_loading.md`, write-up
`docs/ext_beta_loading.md`, figures `results/figures/ext_beta_*.png`.
- [x] Chen D loads against beta: beta deciles 59 -> 35 years; FF49 ex Gold corr -0.56
      (CI -0.69, -0.32); stocks -0.52.
- [x] Plain regression D loads long beta: deciles 3.8 -> 8.1; industries +0.83. Identity
      b = D_ctrl + g b_M; beta channel = 88% of cross-industry variance of b.
- [x] Market-controlled regression (r_M as control): corr with beta -0.01; corr with Chen flips
      -0.29 -> +0.45 (CI 0.03-0.58; +0.31 across meeting halves). But ex Gold its own
      reliability is ~0.1: little stable rate exposure beyond beta except Gold.
- [x] Stock-level Shapley decomposition (industry / size / beta): Chen 22/4/24 of 63% signal;
      plain regression 12/0/13 of 38%; controlled 7/1/2 of 18%. Size ~orthogonal throughout.
- [x] Why: realized betas are flatter than prior-year betas (FOMC window slope 0.64, ordinary
      days 0.75 = ~57% of the gap), so Chen's ratio favors low-beta stocks. Blume-shrunk beta
      in his denominator removes the loading (industries -0.56 -> +0.06).
