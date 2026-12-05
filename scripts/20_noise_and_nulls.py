"""M8 closing module: how noisy the duration estimates are, our regression vs Chen, null ledger.

Seth, 2026-12-05. No new measures and no new trades: this script only measures the noise in
the estimates we already have, compares the two measures, and collects the trades already run.

Universe: Chen's estimator on all 162 meetings (`data/processed/chen_ext_D.parquet`, built by
`make durtrade`), non-micro stocks ex financials and utilities. Three measures:

- Chen D: his ratio 9.75 r / [beta x dER_M + (1 - beta) x dRf] with dER_M = 0.514 x the
  40-minute VW market return, kept in [1, 300]. Portfolio-meeting = VW mean of kept stocks
  (at least 5); portfolio duration = mean over meetings.
- Regression b: minus the slope of the 40-minute VW return on MPS x 0.01 (years). Same
  universe (all non-micro stocks, not only those kept by the trim).
- Beta-neutral delta: the same slope for r - beta x r_M, beta = VW mean of the stocks' Chen
  betas (prior year), r_M = the 40-minute market return in Chen's denominator. So
  delta = b - beta x b_M: the rate response beyond what the stock's normal beta implies.

Noise. Odd vs even meetings (chronological): each measure estimated on each half, correlated
across units (Pearson for portfolios, Spearman for stocks). Spearman-Brown: full-sample
reliability 2c / (1 + c). Single-meeting reliability r1 implied by the split half over m
meetings: c = m r1 / (1 + (m - 1) r1). Meetings for 50% reliability: (1 - r1) / r1. For Chen D,
the direct one-meeting persistence (rank correlation with the next meeting) is shown too.

Comparison. Across portfolios: correlations of Chen D, b, delta, beta and Chen's "relative
event beta" 19 x (event beta / beta), event beta = slope of r_p on r_M across meetings; with
beta partialled out; and corrected for noise, r / sqrt(rel_1 x rel_2).

Null ledger: every trade tried (locked, appendix, post-lock exploratory), from the results
tables where they exist and from the post-lock memo otherwise; minimum detectable effect
2.8 x se (5% two-sided, 80% power).

Run: python scripts/20_noise_and_nulls.py (or `make noise`).
Writes results/tables/m8_noise_and_nulls.md and results/tables/m8_null_ledger.csv.
"""

from __future__ import annotations

import itertools
import warnings

import numpy as np
import pandas as pd

from fomcdur.config import PROCESSED
from fomcdur.data import chen as chen_data
from fomcdur.extension.chen_extended import DER_M_SLOPE
from fomcdur.extension.portfolio_durations import build_inputs
from fomcdur.replication.chen_compare import is_fin_util
from fomcdur.replication.chen_exact import SCALE_40MIN

warnings.filterwarnings("ignore")
ROOT = PROCESSED.parent.parent
TABLES = ROOT / "results" / "tables"
OUT = TABLES / "m8_noise_and_nulls.md"
LEDGER = TABLES / "m8_null_ledger.csv"
SCALE = 0.01
MIN_STOCKS = 5
MIN_HALF_STOCK = 30   # meetings per half for a stock's regression slope
MIN_HALF_CHEN = 10    # kept Chen D per half for a stock's mean
MDE_K = 2.8
LAGS = (1, 2, 4, 8, 16, 40)
CHARS = ["size_dec", "bm_dec", "op_dec", "lev_dec"]
PORTS = {"ind49": "FF49 industries", "size_dec": "size deciles", "bm_dec": "B/M deciles",
         "op_dec": "profitability deciles", "lev_dec": "leverage deciles"}


# ---------------------------------------------------------------- helpers

def slope(y: pd.Series, x: pd.Series) -> float:
    ok = y.notna() & x.notna()
    if ok.sum() < 3:
        return np.nan
    xd = x[ok] - x[ok].mean()
    return float((xd * (y[ok] - y[ok].mean())).sum() / (xd**2).sum())


def duration(y: pd.Series, s: pd.Series) -> float:
    return -slope(y, s * SCALE)


def sb_full(c: float) -> float:
    return 2 * c / (1 + c) if np.isfinite(c) and c > -1 else np.nan


def r1_from_half(c: float, m: float) -> float:
    """Single-meeting reliability implied by split-half corr c over m meetings per half."""
    if not np.isfinite(c) or c <= 0:
        return np.nan
    return c / (m - (m - 1) * c)


def n50(r1: float) -> float:
    return (1 - r1) / r1 if np.isfinite(r1) and r1 > 0 else np.nan


def partial_corr(a: pd.Series, b: pd.Series, z: pd.Series) -> float:
    d = pd.concat([a, b, z], axis=1).dropna()
    X = np.column_stack([np.ones(len(d)), d.iloc[:, 2]])

    def res(v):
        return v - X @ np.linalg.lstsq(X, v, rcond=None)[0]
    ra, rb = res(d.iloc[:, 0].to_numpy()), res(d.iloc[:, 1].to_numpy())
    return float(np.corrcoef(ra, rb)[0, 1])


def persistence(df: pd.DataFrame, unit: str, col: str = "D", by: str = "date") -> float:
    """Mean over meetings of the cross-sectional Spearman corr of col with the next meeting."""
    return persistence_wide(df.pivot_table(index=by, columns=unit, values=col))


def persistence_wide(w: pd.DataFrame) -> float:
    w = w.sort_index()
    out = []
    for a, b in itertools.pairwise(w.index):
        x = pd.concat([w.loc[a], w.loc[b]], axis=1).dropna()
        if len(x) >= 5:
            out.append(x.iloc[:, 0].rank().corr(x.iloc[:, 1].rank()))
    return float(np.mean(out))


def f2(x, nd=2) -> str:
    return "" if x is None or not np.isfinite(x) else f"{x:.{nd}f}"


def f0(x) -> str:
    return "" if not np.isfinite(x) else ("> 500" if x > 500 else f"{x:.0f}")


# ---------------------------------------------------------------- data

def load():
    cache = PROCESSED / "m8_inputs.pkl"  # scratch cache of build_inputs (delete to rebuild)
    if cache.exists():
        s, monthly = pd.read_pickle(cache)
    else:
        s, _, monthly = build_inputs()
        pd.to_pickle((s, monthly), cache)
    d = pd.read_parquet(PROCESSED / "chen_ext_D.parquet")
    d["date"] = pd.to_datetime(d["date"])
    d = d[~d["micro"].fillna(True).astype(bool)].copy()
    d["permno"] = d["permno"].astype("int64")
    d["rm"] = d["der_m"] / DER_M_SLOPE
    d["ab"] = d["ret"] - d["beta"] * d["rm"]
    d["month"] = d["date"] + pd.offsets.MonthEnd(0) - pd.offsets.MonthEnd(1)
    m = monthly[["permno", "month", "siccd"] + list(PORTS)].copy()
    m.loc[is_fin_util(m["siccd"]), list(PORTS)] = np.nan
    d = d.merge(m.drop(columns="siccd"), on=["permno", "month"], how="left")
    rm = d.groupby("date")["rm"].first().reindex(s.index)
    return s, d, rm


def portfolio_panel(d: pd.DataFrame, port: str) -> dict[str, pd.DataFrame]:
    """meetings x portfolios: VW return, VW abnormal return, VW beta, VW kept Chen D."""
    x = d.dropna(subset=[port, "me", "ret"]).copy()
    x = x[x["me"] > 0]
    g = x.assign(wr=x["ret"] * x["me"], wa=x["ab"] * x["me"], wb=x["beta"] * x["me"]
                 ).groupby(["date", port])
    me = g["me"].sum()
    out = {"ret": (g["wr"].sum() / me).unstack(), "ab": (g["wa"].sum() / me).unstack(),
           "beta": (g["wb"].sum() / me).unstack()}
    k = x[x["kept"].fillna(False).astype(bool)]
    gk = k.assign(wd=k["D"] * k["me"]).groupby(["date", port])
    D = gk["wd"].sum() / gk["me"].sum()
    D = D[gk.size() >= MIN_STOCKS]
    out["chen"] = D.unstack()
    return out


def pooled_panel(d: pd.DataFrame, ports: list[str]) -> dict[str, pd.DataFrame]:
    """Characteristic deciles of several sorts as one set of portfolios ('size_dec:3', ...)."""
    out = {}
    for port in ports:
        P = portfolio_panel(d, port)
        for k, w in P.items():
            w = w.rename(columns=lambda c, port=port: f"{port}:{int(c)}")
            out[k] = w if k not in out else out[k].join(w, how="outer")
    return out


def lag_profile(w: pd.DataFrame, lags=LAGS) -> dict:
    """Mean cross-sectional Spearman corr between meeting t and meeting t + k."""
    w = w.sort_index()
    R = w.rank(axis=1, pct=True)
    out = {}
    for k in lags:
        cs = []
        for i in range(len(R) - k):
            x = pd.concat([R.iloc[i], R.iloc[i + k]], axis=1).dropna()
            if len(x) >= 5:
                cs.append(x.iloc[:, 0].corr(x.iloc[:, 1]))
        out[k] = float(np.mean(cs)) if cs else np.nan
    return out


# ---------------------------------------------------------------- noise

def split_halves(idx: pd.DatetimeIndex):
    idx = idx.sort_values()
    return idx[0::2], idx[1::2]


def portfolio_noise(P: dict, s: pd.Series) -> tuple[list[dict], dict]:
    odd, even = split_halves(s.index)
    rows, rel = [], {}
    meas = {
        "Chen D": lambda h: P["chen"].reindex(h).mean(),
        "regression b": lambda h: P["ret"].reindex(h).apply(lambda c: duration(c, s.reindex(h))),
        "beta-neutral delta": lambda h: P["ab"].reindex(h).apply(
            lambda c: duration(c, s.reindex(h))),
    }
    for name, fn in meas.items():
        a, b = fn(odd), fn(even)
        c = float(pd.concat([a, b], axis=1).dropna().corr().iloc[0, 1])
        m = len(odd)
        if name == "Chen D":
            m = float(P["chen"].notna().sum().mean()) / 2
        r1 = r1_from_half(c, m)
        rel[name] = sb_full(c)
        rows.append({"measure": name, "units": int(pd.concat([a, b], axis=1).dropna().shape[0]),
                     "split-half corr": c,
                     "split-half, beta partialled out": partial_corr(a, b, P["beta"].mean()), "full-sample reliability": sb_full(c),
                     "implied 1-meeting reliability": r1, "meetings for 50%": n50(r1),
                     "1-meeting persistence": (persistence_wide(P["chen"])
                                               if name == "Chen D" else np.nan)})
    return rows, rel


def stock_noise(d: pd.DataFrame, s: pd.Series) -> list[dict]:
    odd, _ = split_halves(s.index)
    x = d[d["date"].isin(s.index)].copy()
    x["mps"] = x["date"].map(s)
    x["half"] = np.where(x["date"].isin(odd), 0, 1)
    rows = []
    # Chen D: mean of kept D per half
    k = x[x["kept"].fillna(False).astype(bool)].copy()
    k["pr"] = k.groupby("date")["D"].rank(pct=True)  # heavy-tailed ratio: average ranks
    g = k.groupby(["permno", "half"])["pr"].agg(["mean", "size"]).unstack()
    ok = (g["size"] >= MIN_HALF_CHEN).all(axis=1)
    c = float(g.loc[ok, "mean"][0].rank().corr(g.loc[ok, "mean"][1].rank()))
    m = float(g.loc[ok, "size"].mean().mean())
    r1 = r1_from_half(c, m)
    pers = persistence(k, "permno")
    rows.append({"measure": "Chen D (ours)", "units": int(ok.sum()), "split-half corr": c,
                 "full-sample reliability": sb_full(c), "implied 1-meeting reliability": r1,
                 "meetings for 50%": n50(r1), "1-meeting persistence": pers})
    # regression slopes per stock and half
    for name, col in (("regression b", "ret"), ("beta-neutral delta", "ab")):
        def sl(gr, col=col):
            if len(gr) < MIN_HALF_STOCK:
                return np.nan
            return duration(gr[col], gr["mps"])
        b = x.groupby(["permno", "half"]).apply(sl).unstack().dropna()
        n = x.groupby(["permno", "half"]).size().unstack().reindex(b.index)
        c = float(b[0].rank().corr(b[1].rank()))
        r1 = r1_from_half(c, float(n.mean().mean()))
        rows.append({"measure": name, "units": len(b), "split-half corr": c,
                     "full-sample reliability": sb_full(c), "implied 1-meeting reliability": r1,
                     "meetings for 50%": n50(r1), "1-meeting persistence": np.nan})
    # Chen's own posted stock estimates (his VAR, his 47 announcements)
    p = chen_data.load("table2")
    p = p.rename(columns={"eventdate": "date", "duration": "D"})
    p["date"] = pd.to_datetime(p["date"])
    p = p.dropna(subset=["D"])
    pers = persistence(p, "permno")
    ev = np.sort(p["date"].unique())
    p["half"] = p["date"].map({e: i % 2 for i, e in enumerate(ev)})
    p["pr"] = p.groupby("date")["D"].rank(pct=True)
    g = p.groupby(["permno", "half"])["pr"].agg(["mean", "size"]).unstack()
    ok = (g["size"] >= 5).all(axis=1)
    c = float(g.loc[ok, "mean"][0].rank().corr(g.loc[ok, "mean"][1].rank()))
    r1 = r1_from_half(c, float(g.loc[ok, "size"].mean().mean()))
    rows.append({"measure": "Chen D (his posted, 47 announcements 1995-2016)",
                 "units": int(ok.sum()), "split-half corr": c,
                 "full-sample reliability": sb_full(c), "implied 1-meeting reliability": r1,
                 "meetings for 50%": n50(r1), "1-meeting persistence": pers})
    return rows


# ---------------------------------------------------------------- comparison

def portfolio_measures(P: dict, s: pd.Series, rm: pd.Series) -> pd.DataFrame:
    bM = duration(rm, s)
    out = pd.DataFrame({
        "Chen D": P["chen"].mean(),
        "b": P["ret"].apply(lambda c: duration(c, s)),
        "delta": P["ab"].apply(lambda c: duration(c, s)),
        "beta": P["beta"].mean(),
        "event beta": P["ret"].apply(lambda c: slope(c, rm)),
    })
    out["rel. event beta x 19"] = SCALE_40MIN / DER_M_SLOPE * out["event beta"] / out["beta"]
    out.attrs["b_M"] = bM
    return out


def compare(M: pd.DataFrame, rel: dict) -> dict:
    C, b, dl, be = M["Chen D"], M["b"], M["delta"], M["beta"]
    r = {}
    r["Chen D vs b"] = C.corr(b)
    r["Chen D vs b (rank)"] = C.rank().corr(b.rank())
    r["Chen D vs b, beta partialled out"] = partial_corr(C, b, be)
    den = np.sqrt(rel["Chen D"] * rel["regression b"])
    r["Chen D vs b, corrected for noise"] = C.corr(b) / den if den > 0 else np.nan
    r["Chen D vs delta"] = C.corr(dl)
    r["Chen D vs delta, corrected for noise"] = (
        C.corr(dl) / np.sqrt(rel["Chen D"] * rel["beta-neutral delta"])
        if rel["beta-neutral delta"] > 0 else np.nan)
    r["b vs delta"] = b.corr(dl)
    r["Chen D vs beta"] = C.corr(be)
    r["b vs beta"] = b.corr(be)
    r["delta vs beta"] = dl.corr(be)
    r["Chen D vs relative event beta x 19"] = C.corr(M["rel. event beta x 19"])
    r["b vs relative event beta x 19"] = b.corr(M["rel. event beta x 19"])
    return r


# ---------------------------------------------------------------- null ledger

def ledger() -> pd.DataFrame:
    rows = []

    def add(family, test, status, n, mean, t, alpha_t=np.nan, unit="% per trade",
            source=""):
        rows.append({"family": family, "test": test, "status": status, "n": n,
                     "mean": mean, "unit": unit, "t": t, "alpha t": alpha_t, "source": source})

    v = pd.read_csv(TABLES / "m5_trade_variants.csv")
    for _, x in v.iterrows():
        add("M5 variants", f"{x['signal']}, hold {x['hold']}, {x['sizing']}", "locked",
            x["n"], x["mean %"], x["t"], x["alpha t"], source="m5_trade_variants.csv")
    L, A = "locked", "appendix (PR 19)"
    for test, n, m, t, at in [("Chen sort, 0c->5", 137, 0.03, 0.22, 0.65),
                              ("Chen sort, 0c->20", 137, 0.11, 0.37, -0.05),
                              ("Regression sort, 0c->5", 138, 0.05, 0.27, -0.28),
                              ("Regression sort, 0c->20", 138, 0.08, 0.27, 0.39)]:
        add("M5 main: duration-sorted industries", test, L, n, m, t, at,
            source="m5_duration_trade.md")
    add("Equity curve (steepener)", "curve trade 0c->5", A, 133, 0.07, 0.70, 0.67,
        source="ext_curve.md")
    add("Equity curve (steepener)", "curve trade 0c->20", A, 133, 0.01, 0.07, 0.16,
        source="ext_curve.md")
    X, mo = "post-lock exploratory", "% per month"
    src = "memo Wcaa5HiK8KvhSMWSUHe8pS"
    add("Chen Table 2 premium", "decile 10-1, next month, 162 meetings", X, 154, -0.39, -1.6,
        -1.7, mo, src)
    add("Chen Table 2 premium", "holding curve days 1-21 (largest, day 20)", X, 137, -0.39,
        -1.4, -1.2, source=src)
    add("Monthly characteristic", "stocks, avg of last 4 meetings", X, np.nan, -0.32, -1.4,
        -0.7, mo, src)
    add("Monthly characteristic", "industries, mean of past meetings", X, np.nan, 0.01, 0.0,
        unit=mo, source=src)
    add("Pre-FOMC drift by duration", "stocks", X, np.nan, -0.07, -1.0, source=src)
    add("Pre-FOMC drift by duration", "industries hi-lo", X, np.nan, -0.13, -2.3, source=src)
    add("Residual (underreaction) drift", "stocks, best horizon", X, np.nan, np.nan, 1.6,
        source=src)
    add("Residual (underreaction) drift", "industries, best horizon", X, np.nan, np.nan, -1.9,
        source=src)
    add("Industry signal windows", "main trade, best of 8/16/EWMA", X, np.nan, np.nan, 1.7,
        source=src)
    add("Payrolls", "drift days 1-20, industries", X, np.nan, np.nan, 0.8, source=src)
    add("Payrolls", "open to close, industries", X, np.nan, np.nan, 0.3, source=src)
    add("Payrolls", "open to close, best window (8 meetings)", X, np.nan, np.nan, 2.5,
        source=src)
    add("Beta-neutral EWMA stock D", "decile 10-1, next month", X, 154, 0.19, 0.43, -0.18, mo,
        "explore_ewma_duration.md (PR 21)")
    add("Beta-neutral EWMA stock D", "decile 10-1, every month", X, 232, 0.16, 0.43, 0.59, mo,
        "explore_ewma_duration.md (PR 21)")
    add("Fama-MacBeth", "Chen D (EWMA fit) slope", X, 232, 0.08, 0.60, unit=mo,
        source="explore_ewma_duration.md (PR 21)")
    add("Fama-MacBeth", "Chen D (EWMA of trimmed D) slope, + size", X, 235, -0.26, -1.97,
        unit=mo, source="explore_ewma_duration.md (PR 21)")
    df = pd.DataFrame(rows)
    se = (df["mean"] / df["t"]).abs()
    df["MDE"] = np.where(df["t"].abs() >= 0.2, MDE_K * se, np.nan)
    df["max |t|"] = np.fmax(df["t"].abs(), df["alpha t"].abs())
    return df


def ledger_md(L: pd.DataFrame) -> str:
    def n(x):
        return "" if pd.isna(x) else f"{int(x)}"
    lines = ["| # | family | trade | status | n | mean | unit | t | alpha t | MDE |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in L.iterrows():
        lines.append(f"| {i + 1} | {r['family']} | {r['test']} | {r['status']} | {n(r['n'])} | "
                     f"{f2(r['mean'])} | {r['unit']} | {f2(r['t'])} | {f2(r['alpha t'])} | "
                     f"{f2(r['MDE'])} |")
    return "\n".join(lines)


def max_abs_t_null(n: int, draws: int = 20000, seed: int = 0) -> tuple[float, float]:
    z = np.abs(np.random.default_rng(seed).standard_normal((draws, n))).max(axis=1)
    return float(np.median(z)), float(np.quantile(z, 0.95))


# ---------------------------------------------------------------- report

def md(df: pd.DataFrame, fmt: dict | None = None) -> str:
    fmt = fmt or {}
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if c in fmt:
                cells.append(fmt[c](v))
            elif isinstance(v, float):
                cells.append(f2(v))
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main() -> None:
    s, d, rm = load()
    out = [("# M8: how noisy the duration estimates are, our regression vs Chen, and the null "
           "ledger"), "",
           ("Generated by `scripts/20_noise_and_nulls.py` (`make noise`); see its docstring. "
           f"{len(s)} scheduled meetings {s.index.min():%Y-%m} to {s.index.max():%Y-%m}, "
           "non-micro stocks ex financials and utilities. Closing module: no new measures, "
           "no new trades."), ""]

    # 1. noise
    nfmt = {"meetings for 50%": f0, "units": lambda v: f"{int(v):,}"}
    out += ["## 1. How noisy is each estimate?", "",
            ("Split-half: each measure estimated on odd and on even meetings and correlated "
            "across units (Spearman for stocks, Pearson for portfolios). Full-sample "
            "reliability by Spearman-Brown. The implied single-meeting reliability is the "
            "share of one meeting's estimate that is signal; meetings for 50% = how many "
            "meetings one must average to make the estimate half signal. 1-meeting "
            "persistence: rank correlation of Chen D with the next meeting (Chen D only; "
            "the regression has no single-meeting estimate)."), "", "### Stocks", ""]
    st = pd.DataFrame(stock_noise(d, s))
    out += [md(st, nfmt), ""]
    ffp = portfolio_panel(d, "ind49")
    sets = {"FF49 industries": ffp,
            "FF49 industries ex Gold": {k: w.drop(columns=27, errors="ignore")
                                        for k, w in ffp.items()},
            "characteristic deciles (size, B/M, prof., lev.; pooled)": pooled_panel(d, CHARS)}
    rels, measures, prow = {}, {}, []
    for lab, P in sets.items():
        rows, rel = portfolio_noise(P, s)
        rels[lab], measures[lab] = rel, portfolio_measures(P, s, rm)
        prow += [{"portfolios": lab, **r} for r in rows]
    out += ["### Portfolios", "", md(pd.DataFrame(prow), nfmt), "",
            ("Size deciles 1-2 are microcaps and drop out, so the pooled set has 38 portfolios. "
            "'Beta partialled out': the split-half correlation after removing each half's "
            "linear relation with the portfolio's average beta. Beta comes from the prior "
            "year of daily returns, not from the meetings, so whatever reliability it carries "
            "is known without any FOMC data. It enters Chen D through his denominator and "
            "delta by construction."), ""]

    # lag profile: is a unit's estimate at meeting t related to meeting t + k?
    sgn = -np.sign(s)
    sgn = sgn[sgn != 0]
    k = d[d["kept"].fillna(False).astype(bool)]
    ind = sets["FF49 industries"]
    lagrows = {
        "stocks: Chen D": lag_profile(k.pivot_table(index="date", columns="permno",
                                                    values="D")),
        "stocks: return net of beta x market, signed by -MPS": lag_profile(
            d.pivot_table(index="date", columns="permno", values="ab")
            .reindex(sgn.index).mul(sgn, axis=0)),
        "industries: Chen D": lag_profile(ind["chen"]),
        "industries: return, signed by -MPS (b per meeting)": lag_profile(
            ind["ret"].reindex(sgn.index).mul(sgn, axis=0)),
        "industries: return net of beta x market, signed (delta per meeting)": lag_profile(
            ind["ab"].reindex(sgn.index).mul(sgn, axis=0)),
    }
    lt = pd.DataFrame(lagrows).T
    lt.columns = [f"lag {c}" for c in lt.columns]
    out += ["### Does one meeting predict a later one? (rank correlation at lag k meetings)", "",
            ("If the true value were fixed and the noise independent across meetings, every lag "
            "would show the same correlation (the single-meeting reliability). A decay with "
            "the lag means the value drifts over time, or the noise is shared by nearby "
            "meetings (for Chen D, the same prior-year beta sits in the denominator of "
            "consecutive meetings)."), "",
            md(lt.reset_index().rename(columns={"index": "estimate"})), ""]

    # 2. comparison
    F = measures["FF49 industries"]
    out += ["## 2. Our regression vs Chen's measure", "",
            ("Across portfolios. b = minus the slope of the 40-minute VW return on MPS "
            "(years); delta = the same for the return net of beta x market return "
            f"(= b - beta x b_M, market b_M = {F.attrs['b_M']:.1f}); Chen D "
            "= mean over meetings of the VW kept Chen D. Relative event beta x 19 = "
            "(9.75 / 0.514) x (slope of the portfolio's 40-minute return on the market's) / "
            "beta. Noise-corrected = corr / sqrt(reliability_1 x reliability_2), using the "
            "full-sample reliabilities in section 1 (blank if a reliability is not positive)."),
            ""]
    gold = [c for c in F.index if str(c) == "27" or c == 27]
    comp = {"FF49": compare(F, rels["FF49 industries"]),
            "FF49 ex Gold": compare(F.drop(index=gold), rels["FF49 industries ex Gold"]),
            "FF49, ranks": compare(F.rank(), rels["FF49 industries"]),
            "char. deciles": compare(measures[list(sets)[2]], rels[list(sets)[2]]),
            "char. deciles, ranks": compare(measures[list(sets)[2]].rank(),
                                            rels[list(sets)[2]])}
    ct = pd.DataFrame(comp)
    ct = ct.drop(index=[i for i in ct.index if "(rank)" in i])
    for c in ("FF49, ranks", "char. deciles, ranks"):
        ct.loc[[i for i in ct.index if "corrected" in i], c] = np.nan
    out += [md(ct.reset_index().rename(columns={"index": "correlation"})), ""]
    tab = F.sort_values("b", ascending=False)
    tab.index = [str(int(i)) for i in tab.index]
    out += ["### FF49 industries, the measures", "",
            md(tab.reset_index().rename(columns={"index": "FF49"})), ""]

    # 3. ledger
    L = ledger()
    L.to_csv(LEDGER, index=False)
    tt = L["t"].dropna()
    at = L["alpha t"].dropna()
    med, q95 = max_abs_t_null(len(L))
    largest = L.loc[L["max |t|"].idxmax()]
    out += ["## 3. Null ledger", "",
            (f"{len(L)} trades (full list `m8_null_ledger.csv`). MDE = {MDE_K} x se "
            "(5% two-sided, 80% power), se backed out from mean / t; left blank where t is "
            "near zero or the mean is not reported."), "",
            (f"- Raw t: {int((tt.abs() > 1.96).sum())} of {len(tt)} exceed 1.96 (chance: about "
            f"{0.05 * len(tt):.1f}); alpha t: {int((at.abs() > 1.96).sum())} of {len(at)} "
            f"(chance: about {0.05 * len(at):.1f}). Several rows are already the best of a "
            "few horizons or windows, and the tests overlap, so chance is a rough benchmark "
            "that, if anything, understates what luck alone produces here."),
            (f"- Largest |t| of any trade: {largest['max |t|']:.2f} ({largest['family']}, "
            f"{largest['test']}). The largest of {len(L)} independent null t-stats has "
            f"median {med:.2f} and 95th percentile {q95:.2f}."), ""]
    show = L.groupby("family").apply(lambda g: pd.Series({
        "trades": len(g), "status": g["status"].iloc[0],
        "best |t|": g["max |t|"].max(), "median |t|": g["t"].abs().median(),
        "median MDE": g["MDE"].median(), "unit": g["unit"].iloc[0]}))
    out += [md(show.reset_index()), "", "### Every trade", "", ledger_md(L), ""]
    OUT.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    print(f"Wrote {OUT} and {LEDGER}")


if __name__ == "__main__":
    main()
