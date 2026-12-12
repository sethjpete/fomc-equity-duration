PY ?= python

.PHONY: install data data-free data-wrds report replicate data-taq intraday portfolios horizons charmodel headline variants chenports durtrade calcheck vardenom explore noise beta export test lint

install:            ## editable install (includes wrds) + dev tools
	$(PY) -m pip install -e ".[dev]"

data: data-free data-wrds

data-free:          ## FRED, Ken French, SF Fed surprises, Chen estimates (no credentials)
	$(PY) scripts/01_pull_data.py fred french sffed chen

data-wrds:          ## CRSP daily (legacy to 2024, CIZ after) + 2024 CIZ overlap + Compustat
	$(PY) scripts/01_pull_data.py crsp crsp_overlap compustat

report:             ## data report and event calendar -> results/tables/
	$(PY) scripts/02_data_report.py

replicate:          ## M2 Chen (2022) replication -> results/tables/m2_*, results/figures/m2_*
	$(PY) scripts/03_replicate_chen.py

data-taq:           ## intraday NBBO midpoints at FOMC meetings from WRDS Millisecond TAQ (2003-09 on)
	$(PY) scripts/01_pull_data.py taq

intraday:           ## intraday vs daily vs Chen day-0 durations -> results/tables/m2_intraday.md
	$(PY) scripts/06_intraday_durations.py

portfolios:         ## M3 day-0 durations of FF49 industry and characteristic-decile portfolios (intraday, 2003-2023)
	$(PY) scripts/08_portfolio_durations.py

horizons:           ## M4 D(h) curves anchored at the pre-announcement TAQ price, h = 0..20
	$(PY) scripts/09_horizon_durations.py

charmodel:          ## M3 step 2 pooled characteristic duration model + out-of-sample quintiles
	$(PY) scripts/10_char_model.py

headline:           ## M4 headline (market, B/M 10-1), M5 trade, M6 robustness table
	$(PY) scripts/11_headline.py

variants:           ## M5 follow-up: trade variants (entry, hold, surprise sizing, industry trade)
	$(PY) scripts/12_trade_variants.py

chenports:          ## M2 main replication: Chen's estimator, ours vs his, aggregated to portfolios
	$(PY) scripts/13_chen_portfolios.py

durtrade:           ## M5 main trade: industries sorted on real-time Chen duration (vs regression)
	$(PY) scripts/14_duration_trade.py

calcheck:           ## Validity: leave-one-out dER_M calibration and k sensitivity of the Chen sort
	$(PY) scripts/15_calibration_check.py

vardenom:           ## Research (not a main result): can Chen's VAR dER_M be reproduced? (--pull first for minute ETF data)
	$(PY) scripts/16_var_denominator.py

explore:            ## Exploratory (not part of the locked results): duration persistence and four cheap industry trades
	$(PY) scripts/18_explore_portfolios.py

noise:              ## M8 closing module: estimate noise, regression vs Chen, null ledger
	$(PY) scripts/20_noise_and_nulls.py

beta:               ## Extension (post-presentation): market-beta loading of Chen D vs regression D, decomposition
	$(PY) scripts/21_beta_loading.py

export:             ## Post-freeze data exports for the final paper -> results/exports/ (+ checks.csv)
	$(PY) scripts/22_export_paper_data.py

test:
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check src tests scripts
