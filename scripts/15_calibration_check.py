"""Validity checks on the calibrated dER_M (Seth, 2026-12-02).

Usage: python scripts/15_calibration_check.py   (or `make calcheck`)
Needs data/processed/chen_exact_D.parquet (scripts/07), chen_ext_D.parquet (scripts/14),
Chen's files, CRSP/Compustat/French as `make chenports`.
Writes results/tables/m2_calibration_check.md.

1. Circularity. The replication's dER_M = 0.514 x the 40-minute market return, where 0.514
   is the slope of the dER_M implied by Chen's own estimates on that market return across
   his 25 TAQ announcements. Comparing our estimates with his therefore uses his output
   twice. Here each announcement's slope is fitted on the other 24 only (leave one out), and
   the stock- and portfolio-level agreement is recomputed.
2. Look-ahead in the real-time Chen sort. The constant comes from 2004-16 but drives sorts
   from 2006. We recompute the industry Chen durations with k = 0.40 and 0.60 and report the
   rank correlation of the real-time sorts with the k = 0.514 sort.
"""

from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from fomcdur.config import PROCESSED, RESULTS
from fomcdur.data import chen
from fomcdur.extension import chen_extended as ce
from fomcdur.extension import portfolio_durations as pdur
from fomcdur.replication import chen_compare as cc
from fomcdur.replication import chen_exact as cx
from fomcdur.replication import chen_portfolios as cp

_spec = importlib.util.spec_from_file_location(
    "chenports", Path(__file__).with_name("13_chen_portfolios.py"))
chenports = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chenports)

K = ce.DER_M_SLOPE
SORTS = chenports.SORTS


def his_file(which: str) -> pd.DataFrame:
    h = chen.load(which)
    h["date"] = cc._sas_date(h["eventdate"])
    h["permno"] = h["permno"].astype("int64")
    return h.rename(columns={"duration": "D"})[["permno", "date", "D"]].dropna()


def implied_der(dd: pd.DataFrame, his_all: pd.DataFrame) -> pd.Series:
    """His implied dER_M per announcement (flipped sign, as in scripts/07)."""
    m = dd.merge(his_all.rename(columns={"D": "duration"}), on=["permno", "date"])
    imp = cx.implied_denominators(m)
    return -imp["a+b (dER_M?)"].astype(float)


def loo_slopes(der_his: pd.Series, mkt: pd.Series) -> pd.Series:
    out = {}
    for t in der_his.index:
        o = der_his.index != t
        out[t] = float(np.polyfit(mkt[der_his.index[o]], der_his[o], 1)[0])
    return pd.Series(out)


def recompute(dd: pd.DataFrame, k_by_event: pd.Series) -> pd.DataFrame:
    b = dd[["permno", "date", "ret", "beta", "me", "micro", "drf"]].copy()
    mkt = dd.groupby("date")["der_m_cal"].first() / K
    b["der_m"] = b["date"].map(k_by_event * mkt)
    return cx.durations(b, 1.0, -1)


def main() -> None:
    out = ["# Calibration checks: circularity and look-ahead of dER_M = k x market return",
           f"\nGenerated {date.today()}.\n"]  # noqa: DTZ011
    dd = pd.read_parquet(PROCESSED / "chen_exact_D.parquet")
    dd["D"] = dd["D"].astype(float)
    his_all, t2 = his_file("all"), his_file("table2")
    events = pd.DatetimeIndex(sorted(dd["date"].unique()))
    his_all, t2 = his_all[his_all["date"].isin(events)], t2[t2["date"].isin(events)]
    mkt = (dd.groupby("date")["der_m_cal"].first() / K).astype(float)
    der_his = implied_der(dd, his_all).reindex(mkt.index).dropna()
    full = float(np.polyfit(mkt[der_his.index], der_his, 1)[0])
    loo = loo_slopes(der_his, mkt)
    out.append(f"Full-sample slope k = {full:.3f} (the replication uses {K}). Leave-one-out "
               f"slopes range {loo.min():.3f} to {loo.max():.3f} (median {loo.median():.3f}).\n")

    variants = {"in-sample k (replication)": dd,
                "leave-one-out k": recompute(dd, loo.reindex(events).fillna(full))}
    monthly = chenports.monthly_panel(events)
    rows = []
    for lab, x in variants.items():
        kept = x[x["kept"].fillna(False).astype(bool)]
        m = kept[["permno", "date", "D"]].merge(his_all, on=["permno", "date"], how="outer",
                                                suffixes=("_ours", "_his"), indicator=True)
        sl = chenports.stock_level(m)
        ours = kept[~kept["micro"].astype(bool)][["permno", "date", "D"]]
        row = {"variant": lab, "share of his stock-events recovered": sl["share of his matched"],
               "stock corr log D": sl["corr log D"]}
        for title, col in SORTS.items():
            a = cp.summarize(cp.per_event(ours, monthly, col))["vw"]
            b = cp.summarize(cp.per_event(t2, monthly, col))["vw"]
            row[f"{title} corr"] = cp.agreement(a, b)["pearson"]
        if "Size" in SORTS:
            a = cp.summarize(cp.per_event(kept[["permno", "date", "D"]], monthly, "size_dec"))
            b = cp.summarize(cp.per_event(his_all, monthly, "size_dec"))
            row["Size incl. microcaps corr"] = cp.agreement(a["vw"], b["vw"])["pearson"]
        rows.append(row)
    out.append("## 1. Circularity: replication agreement with k fitted in or out of sample\n")
    out.append(pd.DataFrame(rows).set_index("variant").T.to_markdown(floatfmt=".2f"))

    # 2. Look-ahead: sensitivity of the real-time industry sort to k
    ext = pd.read_parquet(PROCESSED / "chen_ext_D.parquet")
    _, _, monthly_ext = pdur.build_inputs()
    ind = monthly_ext.copy()
    ind.loc[cc.is_fin_util(ind["siccd"]), "ind49"] = np.nan
    base_mkt = (ext.groupby("date")["der_m"].first() / K).astype(float)
    sorts = {}
    for k in (0.40, K, 0.60):
        x = recompute(ext.assign(der_m_cal=ext["date"].map(base_mkt * K)),
                      pd.Series(k, index=base_mkt.index))
        kept = x[x["kept"].fillna(False).astype(bool) & ~x["micro"].fillna(True).astype(bool)]
        pe = cp.per_event(kept, ind, "ind49")["vw"].unstack("port").sort_index()
        sorts[k] = ce.realtime_mean(pe)
    rows = []
    for k in (0.40, 0.60):
        rc = ce.rank_agreement(sorts[k], sorts[K])
        lg_k, lg_0 = ce.legs(sorts[k]), ce.legs(sorts[K])
        same = np.mean([len(set(lg_k[t][0]) & set(lg_0[t][0])) / 10
                        for t in lg_0 if t in lg_k])
        rows.append({"k": k, "mean rank corr with k = 0.514 sort": rc.mean(),
                     "min": rc.min(), "share of long leg unchanged": same})
    out.append("\n## 2. Look-ahead: real-time Chen industry sort with other k\n")
    out.append(pd.DataFrame(rows).set_index("k").to_markdown(floatfmt=".2f"))
    path = RESULTS / "tables" / "m2_calibration_check.md"
    path.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
