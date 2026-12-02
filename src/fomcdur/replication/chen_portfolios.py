"""Main replication: Chen's stock-level estimator aggregated to portfolios (Seth, 2026-12-02).

Chen (2022) reports durations as value-weighted averages of stock-level estimates. We do the
same twice, on the same announcements and the same portfolios:

- ours: our Chen-exact stock estimates (`chen_exact.py`, calibrated dER_M, kept in [1, 300],
  ex NYSE-20th-percentile microcaps like his table2 file);
- his: his posted table2 estimates for the same announcements.

Portfolios are formed at the end of the month before the announcement (weights = ME then):
the 49 French industries and NYSE-breakpoint deciles of size, B/M, profitability and leverage
(ex financials and utilities, which his file also excludes). For each announcement and
portfolio we take the VW and EW mean of the stock estimates; a portfolio's duration is the
mean across announcements, with the standard error of that mean across announcements.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MIN_STOCKS = 5  # portfolio-announcements with fewer stock estimates are dropped


def per_event(stocks: pd.DataFrame, monthly: pd.DataFrame, port: str,
              min_stocks: int = MIN_STOCKS) -> pd.DataFrame:
    """VW and EW mean of stock durations per (announcement, portfolio).

    stocks: [permno, date, D]; monthly: [permno, month, me, <port>] (month = month end).
    """
    c = stocks[["permno", "date", "D"]].dropna().copy()
    c["permno"] = c["permno"].astype("int64")
    c["month"] = c["date"] + pd.offsets.MonthEnd(0) - pd.offsets.MonthEnd(1)
    h = monthly[["permno", "month", "me", port]].dropna()
    h = h.rename(columns={port: "port"})
    m = c.merge(h, on=["permno", "month"], how="inner")
    m["wd"] = m["D"] * m["me"]
    g = m.groupby(["date", "port"])
    out = pd.DataFrame({"vw": g["wd"].sum() / g["me"].sum(), "ew": g["D"].mean(),
                        "n": g["D"].size()})
    return out[out["n"] >= min_stocks]


def summarize(pe: pd.DataFrame) -> pd.DataFrame:
    """Mean across announcements and its standard error, per portfolio."""
    g = pe.groupby(level="port")
    out = pd.DataFrame({
        "vw": g["vw"].mean(), "vw_se": g["vw"].std(ddof=1) / np.sqrt(g.size()),
        "ew": g["ew"].mean(), "ew_se": g["ew"].std(ddof=1) / np.sqrt(g.size()),
        "n_events": g.size(), "n_stocks": g["n"].median(),
    })
    out.index = out.index.astype(int)
    return out


def agreement(a: pd.Series, b: pd.Series) -> dict:
    """Pearson and Spearman correlation and the level gap of two portfolio-duration series."""
    ab = pd.concat([a, b], axis=1, join="inner").dropna().astype(float)
    x, y = ab.iloc[:, 0], ab.iloc[:, 1]
    slope = float(np.polyfit(y, x, 1)[0]) if len(ab) > 2 else np.nan
    return {"n": len(ab), "pearson": x.corr(y), "spearman": x.rank().corr(y.rank()),
            "mean a": x.mean(), "mean b": y.mean(), "gap a-b": (x - y).mean(),
            "slope a on b": slope}
