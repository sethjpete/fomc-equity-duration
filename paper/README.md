# Final paper

"Effective Equity Duration and Post-FOMC Drift: A Replication and Extension of Chen (2022)",
Seth Peterson, Kenzo Ota von Steun and Grigorios Chatziandreou, December 2026.

- `fomc_duration_paper_twocolumn.pdf`: two-column layout (REVTeX 4.2), 14 pages.
- `fomc_duration_paper_onecolumn.pdf`: single-column layout, 23 pages. Same text.
- `Effective_Equity_Duration_and_Post-FOMC_Drift.pdf`: the earlier document that was already in this folder. Not changed.

## Source (`source/`)

- `abstract.tex`, `sections.tex`, `appendix.tex`, `references.bib`: the text, shared by both layouts.
- `fomc_duration_paper_twocolumn.tex`, `fomc_duration_paper_onecolumn.tex`: the two wrappers.
  Build either one with `pdflatex`, `bibtex`, `pdflatex`, `pdflatex` from inside `source/`.
- `figures/`: the eight figures, drawn by `make_figures.py` from `results/tables` and `results/exports`.
- `data/strategy_list.csv`: the list of 40 strategies as printed in the appendix (see below).
- `scripts/fill_tables.py`: writes `data/strategy_list.csv` and regenerates the rows of the trade table,
  the decile-premium table and the strategy table from `results/exports` and `results/tables`.
- `scripts/check_exports.py`: recomputes the main market, industry and trade numbers from the exported panels.

From the repository root:

    python paper/source/scripts/fill_tables.py results/exports results/tables paper/source
    python paper/source/make_figures.py results/tables results/exports paper/source/figures
    python paper/source/scripts/check_exports.py results/exports results/tables

Nothing here needs the licensed data. The scripts read only the committed tables and exports.

## Where the paper departs from the locked tables

The paper takes its numbers from `results/tables`, with these exceptions. All use `results/exports`
(the rebuild of 2026-12-12) or other committed files, and none changes a file outside `paper/`.

1. Main duration-sorted trade. The table, the text and the cumulative-value figure use the exported
   per-trade returns. For the sort on Chen's duration this gives a 5-day t of 0.21, alpha 0.09 (t 0.63)
   and a 20-day t of 0.36, where `m5_duration_trade.md` has 0.22, 0.10 (0.65) and 0.37. The 2003-2007
   subsample alpha is 1.24 (t 0.83), where `m6_robustness.md` has 1.22 (0.81). The regression sort is unchanged.
2. List of 40 strategies. `source/data/strategy_list.csv` is `results/exports/null_ledger_complete.csv`
   with six rows updated. The column `changed` gives the reason for each: the four main rows are
   recomputed from the per-trade returns (their minimum detectable effects had been computed from
   rounded inputs); "Residual drift, stocks" shows the t of the mean, 1.52 (1.6 was the alpha t);
   "Payrolls, drift days 1-20, industries" shows the industry result at 20 days from
   `results/tables/explore_portfolios.md` (t 0.70). The counts are unchanged: 3 of 40 above 1.96,
   largest 2.50, no significant alpha.
3. Decile-premium table. Regenerated from `results/exports/chen_decile_premium.csv`. The 10 minus 1 row
   is unchanged; a few second decimals of the single deciles moved with the rebuild.
4. Largest of 40 null t-statistics. The paper uses the exact median, 2.38. The 2.39 in
   `m8_noise_and_nulls.md` comes from a simulation.

New results in the paper that come from `results/exports/post_freeze_*.csv`: the joint test that the
durations net of the market are equal across industries (p = 0.16), the two additional sorts in the
trade table, and the employment-report regression with the market return as a control.
