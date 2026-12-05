"""One-off pull (not part of the pipeline): CRSP daily opening prices on payroll (first-Friday) days,
plus SHY/IEF/TLT names and daily prices. Writes open/*.parquet next to this file.
Run from the repo root with the project venv:  .venv/bin/python ../_varstage/pull_open_prices.py
"""
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path.cwd() / "src"))
from fomcdur.data.wrds_pull import connect

DATES = [d.strftime("%Y-%m-%d") for d in pd.date_range("2003-10-01", "2023-12-31", freq="WOM-1FRI")]
out_dir = Path(__file__).parent / "open"
out_dir.mkdir(exist_ok=True)


def summarize(name, df):
    d = pd.to_datetime(df["date"]) if "date" in df else None
    cov = f", dates {d.min().date()}..{d.max().date()}, {d.nunique()} distinct" if d is not None and len(df) else ""
    print(f"{name}: {len(df)} rows{cov}", flush=True)


db = connect()
date_list = ",".join(f"'{d}'" for d in DATES)

dsf = db.raw_sql(f"select permno, date, openprc, prc, ret from crsp.dsf "
                 f"where date in ({date_list}) and openprc is not null", date_cols=["date"])
dsf.to_parquet(out_dir / "dsf_open_payroll.parquet", index=False)
summarize("dsf_open_payroll", dsf)
cnt = db.raw_sql(f"select count(*) as n_all, count(openprc) as n_open from crsp.dsf where date in ({date_list})")
print(f"openprc non-null share on these dates (all dsf rows): {cnt.n_open[0]}/{cnt.n_all[0]} "
      f"= {cnt.n_open[0] / cnt.n_all[0]:.3f}", flush=True)

names = db.raw_sql("select permno, ticker, namedt, nameenddt from crsp.stocknames "
                   "where ticker in ('SHY','IEF','TLT')", date_cols=["namedt", "nameenddt"])
names.to_parquet(out_dir / "etf_names.parquet", index=False)
print(names.to_string(), flush=True)

permnos = ",".join(str(int(p)) for p in names["permno"].unique())
etf = db.raw_sql(f"select permno, date, prc, openprc from crsp.dsf where permno in ({permnos}) "
                 f"and date between '2003-09-01' and '2023-12-31'", date_cols=["date"])
etf.to_parquet(out_dir / "etf_daily.parquet", index=False)
summarize("etf_daily", etf)
print(f"first Fridays requested: {len(DATES)}; etf_daily openprc non-null share: {etf.openprc.notna().mean():.3f}")
print("done")
