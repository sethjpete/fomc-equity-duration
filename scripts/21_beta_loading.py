"""Extension (post-presentation, professor's request): the market-beta loading of the durations.

Seth, 2026-12-11. Locked results are untouched; this module only re-reads the inputs of
`make durtrade` (data/processed/chen_ext_D.parquet) and asks four questions:

1. Does Chen's duration load systematically AGAINST market beta?
2. Does our regression duration load LONG beta?
3. If the regression controls for the market's own 40-minute return (beta held fixed),
   do the industry rankings start to look like Chen's, net of beta?
4. How much of each measure is industry, size and market beta (variance shares), and why?

Measures, for a portfolio p over the 162 scheduled meetings t (non-micro stocks ex
financials/utilities, VW 40-minute TAQ returns r_pt, MPS surprise s_t in pp x 0.01, r_Mt =
the 40-minute VW market return in Chen's denominator):

- Chen D: mean over meetings of the VW mean of kept stock D (9.75 r / [beta dER_M + (1 -
  beta) dRf], dER_M = 0.514 r_M, kept in [1, 300]), as in M5/M8.
- Regression b ("plain regression D"): b_p = - slope of r_pt on s_t.
- Beta-controlled regression D: r_pt = a + c_p s_t + g_p r_Mt + e;  D_ctrl = - c_p.
  g_p is the portfolio's event beta. OLS algebra gives the exact identity
      b_p = D_ctrl_p + g_p x b_M,     b_M = - slope of r_Mt on s_t,
  so the plain regression is a beta channel (g b_M) plus a rate channel net of the market.
- delta (M8, for reference): b_p - beta_p x b_M with the ex-ante (prior-year) beta.

Beta deciles: each meeting, stocks sorted on Chen's prior-year beta (NYSE-free, within the
non-micro universe). Inference: bootstrap over meetings (1,000 draws), so the cross-portfolio
correlations carry the estimation noise of every measure.

Variance decomposition (stock level): one full-sample estimate per stock (>= 60 meetings;
Chen D needs >= 20 kept meetings and is the mean within-meeting percentile rank of kept D, as
in M8), regressed on modal FF49 industry dummies, modal NYSE size decile dummies and
decile dummies of the stock's mean beta. Shapley (average over orderings) split of the
adjusted R2 into the three groups. The ceiling is the measure's split-half reliability
(mean over 20 random halves of the meetings, Spearman-Brown): the share of the cross-stock
variance that is signal. Cross-portfolio agreement is also shown with the two measures taken
from different random halves of the meetings, so shared same-meeting noise cannot create it.

Run: python scripts/21_beta_loading.py (or `make beta`).
Writes results/tables/ext_beta_loading.md, ext_beta_*.csv and results/figures/ext_beta_*.png.
"""

from __future__ import annotations

import itertools
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fomcdur.config import PROCESSED
from fomcdur.data import french
from fomcdur.extension.chen_extended import DER_M_SLOPE
from fomcdur.extension.portfolio_durations import build_inputs
from fomcdur.replication.chen_compare import is_fin_util
from fomcdur.replication.chen_exact import HI, LO, SCALE_40MIN

warnings.filterwarnings("ignore")
ROOT = PROCESSED.parent.parent
TABLES = ROOT / "results" / "tables"
FIGS = ROOT / "results" / "figures"
OUT = TABLES / "ext_beta_loading.md"
SCALE = 0.01
MIN_STOCKS = 5
B_BOOT = 1000
SEED = 20261211
MIN_MEET_STOCK = 60
MIN_KEPT_STOCK = 20
STOCK_SPLITS = 20
GOLD = 27
BLUME_A, BLUME_B = 0.33, 0.67
K19 = SCALE_40MIN / DER_M_SLOPE  # 9.75 / 0.514 = 19.0

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
GRAY, INK, SEC = "#8a8a8a", "#191919", "#666666"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": "#bbbbbb",
    "axes.labelcolor": INK, "xtick.color": SEC, "ytick.color": SEC,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": "#e6e6e6", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "savefig.dpi": 200, "savefig.bbox": "tight"})
ODB = "daily beta, 60 ordinary days after"
MEAS = {"chen": ("Chen D", BLUE), "b": ("Regression D (plain)", ORANGE),
        "dctrl": ("Regression D, market-controlled", AQUA)}


# ---------------------------------------------------------------- data

def load():
    cache = PROCESSED / "m8_inputs.pkl"  # same scratch cache as `make noise`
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
    d["month"] = d["date"] + pd.offsets.MonthEnd(0) - pd.offsets.MonthEnd(1)
    m = monthly[["permno", "month", "siccd", "ind49", "size_dec"]].copy()
    m.loc[is_fin_util(m["siccd"]), ["ind49", "size_dec"]] = np.nan
    d = d.merge(m.drop(columns="siccd"), on=["permno", "month"], how="left")
    d = d.dropna(subset=["ind49", "me", "ret", "beta"])
    d = d[d["me"] > 0]
    d["kept"] = d["kept"].fillna(False).astype(bool)
    d["beta_dec"] = d.groupby("date")["beta"].transform(
        lambda x: pd.qcut(x.rank(method="first"), 10, labels=False) + 1)
    # Chen's ratio without the (1 - beta) dRf term: isolates the beta x dER_M denominator
    with np.errstate(divide="ignore", invalid="ignore"):
        d["D_nodrf"] = SCALE_40MIN * d["ret"] / (d["beta"] * d["der_m"])
    d["kept_nodrf"] = d["D_nodrf"].between(LO, HI)
    # Chen's ratio with a Blume (1975)-shrunk beta in the denominator: 0.33 + 0.67 beta
    bb = BLUME_A + BLUME_B * d["beta"]
    with np.errstate(divide="ignore", invalid="ignore"):
        d["D_blume"] = SCALE_40MIN * -d["ret"] / -(bb * d["der_m"] + (1 - bb) * d["drf"])
    d["kept_blume"] = d["D_blume"].between(LO, HI)
    s = s.reindex(sorted(d["date"].unique())).dropna()
    rm = d.groupby("date")["rm"].first().reindex(s.index)
    return s, d, rm


def ind_names() -> dict:
    t = french.load_siccodes49().drop_duplicates("ind49")
    return dict(zip(t["ind49"].astype(int), t["ind_name"]))


def portfolio_panel(d: pd.DataFrame, port: str) -> dict[str, pd.DataFrame]:
    """meetings x portfolios: VW return, VW beta, VW kept Chen D (and no-dRf variant)."""
    x = d.dropna(subset=[port])
    g = x.assign(wr=x["ret"] * x["me"], wb=x["beta"] * x["me"]).groupby(["date", port])
    me = g["me"].sum()
    out = {"ret": (g["wr"].sum() / me).unstack(), "beta": (g["wb"].sum() / me).unstack()}
    for col, keep in (("D", "kept"), ("D_nodrf", "kept_nodrf"), ("D_blume", "kept_blume")):
        k = x[x[keep]]
        gk = k.assign(wd=k[col] * k["me"]).groupby(["date", port])
        D = gk["wd"].sum() / gk["me"].sum()
        key = {"D": "chen", "D_nodrf": "chen_nodrf", "D_blume": "chen_blume"}[col]
        out[key] = D[gk.size() >= MIN_STOCKS].unstack()
    kept = x.groupby(["date", port])["kept"].mean().unstack()
    out["kept"] = kept
    return out


# ---------------------------------------------------------------- portfolio measures

def _ols_cols(Y: np.ndarray, X: np.ndarray) -> np.ndarray:
    """Column-wise OLS with NaNs in Y: returns k x N coefficients (X has a constant)."""
    out = np.full((X.shape[1], Y.shape[1]), np.nan)
    for j in range(Y.shape[1]):
        ok = np.isfinite(Y[:, j])
        if ok.sum() > X.shape[1] + 2:
            out[:, j] = np.linalg.lstsq(X[ok], Y[ok, j], rcond=None)[0]
    return out


def measures(P: dict, s: pd.Series, rm: pd.Series, idx=None) -> pd.DataFrame:
    """Per-portfolio measures on the meetings `idx` (positions; default all, may repeat)."""
    T = len(s)
    idx = np.arange(T) if idx is None else idx
    cols = P["ret"].columns
    P = {k: v.reindex(columns=cols) for k, v in P.items()}
    R = P["ret"].reindex(s.index).to_numpy(dtype=float)[idx]
    sv, mv = s.to_numpy(dtype=float)[idx] * SCALE, rm.to_numpy(dtype=float)[idx]
    one = np.ones(len(idx))
    b = -_ols_cols(R, np.column_stack([one, sv]))[1]
    c = _ols_cols(R, np.column_stack([one, sv, mv]))
    bM = -np.polyfit(sv, mv, 1)[0]
    beta = np.nanmean(P["beta"].reindex(s.index).to_numpy(dtype=float)[idx], axis=0)
    eb = _ols_cols(R, np.column_stack([one, mv]))[1]
    out = pd.DataFrame({
        "chen": np.nanmean(P["chen"].reindex(s.index).to_numpy(dtype=float)[idx], axis=0),
        "chen_nodrf": np.nanmean(P["chen_nodrf"].reindex(s.index).to_numpy(dtype=float)[idx], axis=0),
        "chen_blume": np.nanmean(P["chen_blume"].reindex(s.index).to_numpy(dtype=float)[idx], axis=0),
        "beta": beta, "b": b, "dctrl": -c[1], "gamma": c[2], "event_beta": eb,
        "beta_channel": c[2] * bM, "delta": b - beta * bM,
        "kept": np.nanmean(P["kept"].reindex(s.index).to_numpy(dtype=float)[idx], axis=0),
    }, index=P["ret"].columns)
    out["rel_eb19"] = K19 * out["event_beta"] / out["beta"]
    out.attrs["b_M"] = bM
    return out


def resid(y: pd.Series, x: pd.Series) -> pd.Series:
    ok = y.notna() & x.notna()
    bb = np.polyfit(x[ok], y[ok], 1)
    return (y - np.polyval(bb, x)).where(ok)


def corr_set(M: pd.DataFrame) -> dict:
    C, b, dc, be = M["chen"], M["b"], M["dctrl"], M["beta"]
    Cn = resid(C, be)
    rk = M.rank()
    return {
        "Chen D vs beta": C.corr(be),
        "regression D vs beta": b.corr(be),
        "controlled D vs beta": dc.corr(be),
        "Chen D vs regression D": C.corr(b),
        "Chen D vs controlled D": C.corr(dc),
        "Chen D vs controlled D (rank)": rk["chen"].corr(rk["dctrl"]),
        "Chen D net of beta vs controlled D": Cn.corr(dc),
        "Chen D vs delta (ex-ante beta, M8)": C.corr(M["delta"]),
        "regression D vs event beta x b_M": b.corr(M["beta_channel"]),
        "Chen D vs 19 x event beta / beta": C.corr(M["rel_eb19"]),
        "Chen D vs Chen D without dRf term": C.corr(M["chen_nodrf"]),
        "Chen D with Blume beta vs beta": M["chen_blume"].corr(be),
        "Chen D with Blume beta vs controlled D": M["chen_blume"].corr(dc),
    }


def bootstrap(P: dict, s: pd.Series, rm: pd.Series, drop=()) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    rows = []
    for _ in range(B_BOOT):
        M = measures(P, s, rm, rng.integers(0, len(s), len(s))).drop(index=list(drop),
                                                                      errors="ignore")
        rows.append(corr_set(M))
    return pd.DataFrame(rows)


def boot_se(P: dict, s: pd.Series, rm: pd.Series, cols=("chen", "b", "dctrl")) -> pd.DataFrame:
    rng = np.random.default_rng(SEED + 1)
    draws = [measures(P, s, rm, rng.integers(0, len(s), len(s)))[list(cols)]
             for _ in range(300)]
    return pd.concat(draws).groupby(level=0).std()


def split_half(P: dict, s: pd.Series, rm: pd.Series, drop=(), reps: int = 200) -> dict:
    """Spearman-Brown reliability from the mean split-half corr over random halves."""
    cs = {k: [] for k in MEAS}
    for ia, ib in random_halves(len(s), reps, SEED + 2):
        a = measures(P, s, rm, ia).drop(index=list(drop), errors="ignore")
        b = measures(P, s, rm, ib).drop(index=list(drop), errors="ignore")
        for k in MEAS:
            cs[k].append(a[k].corr(b[k]))
    out = {}
    for k in MEAS:
        c = float(np.mean(cs[k]))
        out[k] = 2 * c / (1 + c) if c > -1 else np.nan
    return out


def random_halves(n: int, reps: int, seed: int):
    rng = np.random.default_rng(seed)
    for _ in range(reps):
        p = rng.permutation(n)
        yield np.sort(p[: n // 2]), np.sort(p[n // 2:])


def cross_half(P: dict, s: pd.Series, rm: pd.Series, drop=(), reps: int = 200) -> pd.DataFrame:
    """Correlations across portfolios with the two measures taken from DIFFERENT random
    halves of the meetings (averaged over both directions and `reps` random splits).
    Shared same-meeting noise cannot create these; only stable differences can.
    Diagonal rows (X vs X) are split-half correlations."""
    same = measures(P, s, rm).drop(index=list(drop), errors="ignore")
    beta = same["beta"]
    pairs = [("chen", "b"), ("chen", "dctrl"), ("b", "dctrl"), ("chen", "chen"),
             ("b", "b"), ("dctrl", "dctrl")]
    acc = {f"{MEAS[x][0]} vs {MEAS[y][0]}": [] for x, y in pairs}
    acc.update({f"{MEAS[k][0]} vs beta": [] for k in MEAS})
    for ia, ib in random_halves(len(s), reps, SEED + 2):
        A = measures(P, s, rm, ia).drop(index=list(drop), errors="ignore")
        B = measures(P, s, rm, ib).drop(index=list(drop), errors="ignore")
        for x, y in pairs:
            acc[f"{MEAS[x][0]} vs {MEAS[y][0]}"].append((A[x].corr(B[y]) + B[x].corr(A[y])) / 2)
        for k in MEAS:
            acc[f"{MEAS[k][0]} vs beta"].append((A[k].corr(beta) + B[k].corr(beta)) / 2)
    rows = {}
    for key, v in acc.items():
        x, y = key.split(" vs ")
        inv = {lab: k for k, (lab, _) in MEAS.items()}
        sm = (same[inv[x]].corr(beta) if y == "beta" else
              same[inv[x]].corr(same[inv[y]]) if x != y else np.nan)
        rows[key] = {"same meetings": sm, "different halves (mean)": np.mean(v),
                     "5th pct over splits": np.quantile(v, 0.05),
                     "95th pct over splits": np.quantile(v, 0.95)}
    return pd.DataFrame(rows).T


def ordinary_day_betas(d: pd.DataFrame, s: pd.Series, window: int = 60) -> pd.DataFrame:
    """Is the flattening of event betas FOMC-specific? For each meeting, the same beta-decile
    portfolios (members and ME weights at the meeting) are held over the next `window`
    ordinary trading days (FOMC day-0s excluded); their daily VW returns, stacked over
    meetings, are regressed on the market (French Mkt-RF + RF). Also over the `window` days
    BEFORE the meeting (inside the year that produced the prior-year beta)."""
    from fomcdur.config import raw_dir
    mkt = french.load_factors()
    mkt = (mkt["Mkt_RF"] + mkt["RF"]).rename("mkt")
    years = range(s.index.min().year - 1, s.index.max().year + 2)
    daily = pd.concat([pd.read_parquet(raw_dir("crsp") / f"dsf_{y}.parquet",
                                       columns=["permno", "date", "ret"])
                       for y in years if (raw_dir("crsp") / f"dsf_{y}.parquet").exists()])
    daily["date"] = pd.to_datetime(daily["date"])
    daily = daily.dropna(subset=["ret"])
    days = pd.DatetimeIndex(sorted(daily["date"].unique()))
    days = days[~days.isin(s.index)]
    daily = daily.set_index("date").sort_index()
    out = {"after": [], "before": []}
    for t, g in d.groupby("date"):
        if t not in s.index:
            continue
        i = days.searchsorted(t)
        mem = g[["permno", "beta_dec", "me"]]
        for side, win in (("after", days[i: i + window]), ("before", days[max(i - window, 0): i])):
            x = daily.loc[win[0]: win[-1]].reset_index().merge(mem, on="permno")
            x["w"] = x["ret"] * x["me"]
            gg = x.groupby(["date", "beta_dec"])
            out[side].append((gg["w"].sum() / gg["me"].sum()).unstack())
    rows = {}
    for side, parts in out.items():
        R = pd.concat(parts)
        m = mkt.reindex(R.index)
        rows[f"daily beta, {window} ordinary days {side}"] = R.apply(
            lambda c, m=m: np.polyfit(m[c.notna() & m.notna()], c[c.notna() & m.notna()], 1)[0])
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- stock level

def stock_measures(d: pd.DataFrame, s: pd.Series, rm: pd.Series, half=None) -> pd.DataFrame:
    x = d[d["date"].isin(s.index)].copy()
    if half is not None:
        x = x[x["date"].isin(s.index[half])]
    x["sv"] = x["date"].map(s) * SCALE
    x["mv"] = x["date"].map(rm)
    k = x[x["kept"]].copy()
    k["pr"] = k.groupby("date")["D"].rank(pct=True)
    g = x.groupby("permno")
    n = g.size()
    mu = g[["ret", "sv", "mv"]].transform("mean")
    y, s1, m1 = x["ret"] - mu["ret"], x["sv"] - mu["sv"], x["mv"] - mu["mv"]
    t = pd.DataFrame({"permno": x["permno"], "ss": s1 * s1, "mm": m1 * m1, "sm": s1 * m1,
                      "ys": y * s1, "ym": y * m1}).groupby("permno").sum()
    det = t["ss"] * t["mm"] - t["sm"] ** 2
    out = pd.DataFrame({
        "n": n,
        "b": -t["ys"] / t["ss"],
        "dctrl": -(t["mm"] * t["ys"] - t["sm"] * t["ym"]) / det,
        "chen": k.groupby("permno")["pr"].mean(),
        "n_kept": k.groupby("permno").size(),
        "beta": g["beta"].mean(),
        "logme": np.log(x["me"]).groupby(x["permno"]).mean(),
        "ind49": g["ind49"].agg(lambda v: v.mode().iloc[0]),
        "size_dec": g["size_dec"].agg(lambda v: v.mode().iloc[0] if v.notna().any() else np.nan),
    })
    out["n_kept"] = out["n_kept"].fillna(0)
    return out


def winsor(v: pd.Series, q=0.01) -> pd.Series:
    lo, hi = v.quantile([q, 1 - q])
    return v.clip(lo, hi)


def adj_r2(y: np.ndarray, X: np.ndarray) -> float:
    n, k = X.shape
    e = y - X @ np.linalg.lstsq(X, y, rcond=None)[0]
    r2 = 1 - (e @ e) / ((y - y.mean()) @ (y - y.mean()))
    return 1 - (1 - r2) * (n - 1) / (n - k)


def shapley(y: pd.Series, groups: dict[str, pd.DataFrame]) -> dict:
    names = list(groups)
    cache = {}

    def r2(sub):
        key = frozenset(sub)
        if key not in cache:
            mats = [np.ones((len(y), 1))] + [groups[g].to_numpy(float) for g in sub]
            cache[key] = adj_r2(y.to_numpy(float), np.column_stack(mats)) if sub else 0.0
        return cache[key]

    out = {g: 0.0 for g in names}
    perms = list(itertools.permutations(names))
    for p in perms:
        for i, g in enumerate(p):
            out[g] += (r2(p[: i + 1]) - r2(p[:i])) / len(perms)
    out["total"] = r2(names)
    out.update({f"{g} alone": r2((g,)) for g in names})
    return out


def decompose(st: pd.DataFrame, rel: dict) -> pd.DataFrame:
    ok = (st["n"] >= MIN_MEET_STOCK) & (st["n_kept"] >= MIN_KEPT_STOCK) & st["size_dec"].notna()
    x = st[ok].copy()
    x["beta_bin"] = pd.qcut(x["beta"], 10, labels=False)
    groups = {"industry": pd.get_dummies(x["ind49"].astype(int), drop_first=True),
              "size": pd.get_dummies(x["size_dec"].astype(int), drop_first=True),
              "beta": pd.get_dummies(x["beta_bin"], drop_first=True)}
    rows = {}
    for k in MEAS:
        y = winsor(x[k]) if k != "chen" else x[k]
        r = shapley(y, groups)
        r["reliability"] = rel[k]
        r["stocks"] = len(x)
        r["corr with beta"] = y.corr(x["beta"])
        rows[MEAS[k][0]] = r
    return pd.DataFrame(rows).T


def cross_half_signal(st: pd.DataFrame, a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    """Share of each measure's reliable (signal) variance captured by the groups, out of
    sample: group means fitted on one half of the meetings, correlated with the stock's
    estimate from the other half. corr(fit_A, y_B)^2 / c, c = split-half corr of y; averaged
    over both directions. Shared within-industry noise at a meeting cannot inflate it."""
    ok = (st["n"] >= MIN_MEET_STOCK) & (st["n_kept"] >= MIN_KEPT_STOCK) & st["size_dec"].notna()
    x = st[ok].copy()
    x["beta_bin"] = pd.qcut(x["beta"], 10, labels=False)
    G = {"industry": ["ind49"], "size": ["size_dec"], "beta": ["beta_bin"],
         "all three": ["ind49", "size_dec", "beta_bin"]}
    rows = {}
    for k in MEAS:
        ya, yb = a[k].reindex(x.index), b[k].reindex(x.index)
        if k != "chen":
            ya, yb = winsor(ya), winsor(yb)
        m = ya.notna() & yb.notna()
        c = ya[m].corr(yb[m])
        r = {"split-half corr": c}
        for g, cols in G.items():
            X = np.column_stack([np.ones(m.sum())] + [
                pd.get_dummies(x.loc[m, cc].astype(int), drop_first=True).to_numpy(float)
                for cc in cols])
            fa = X @ np.linalg.lstsq(X, ya[m].to_numpy(float), rcond=None)[0]
            fb = X @ np.linalg.lstsq(X, yb[m].to_numpy(float), rcond=None)[0]
            rr = (np.corrcoef(fa, yb[m])[0, 1] ** 2 + np.corrcoef(fb, ya[m])[0, 1] ** 2) / 2
            r[g] = rr / c if c > 0 else np.nan
        rows[MEAS[k][0]] = r
    return pd.DataFrame(rows).T


def stock_reliability(d, s, rm, a, b) -> dict:
    out = {}
    for k in MEAS:
        need = "n_kept" if k == "chen" else "n"
        lim = MIN_KEPT_STOCK / 2 if k == "chen" else MIN_MEET_STOCK / 2
        ok = (a[need] >= lim) & (b.reindex(a.index)[need] >= lim)
        ya, yb = a.loc[ok, k], b.reindex(a.index).loc[ok, k]
        if k != "chen":
            ya, yb = winsor(ya), winsor(yb)
        c = ya.corr(yb)
        out[k] = 2 * c / (1 + c)
    return out


# ---------------------------------------------------------------- formatting

def f2(x, nd=2) -> str:
    return "" if x is None or not np.isfinite(x) else f"{x:.{nd}f}"


def md(df: pd.DataFrame, nd=2) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(f2(v, nd) if isinstance(v, float | np.floating)
                                       else str(v) for v in r) + " |")
    return "\n".join(lines)


def ci_table(M: pd.DataFrame, boot: pd.DataFrame) -> pd.DataFrame:
    pt = pd.Series(corr_set(M))
    lo, hi = boot.quantile(0.025), boot.quantile(0.975)
    return pd.DataFrame({"estimate": pt, "95% CI low": lo, "95% CI high": hi,
                         "share of draws > 0": (boot > 0).mean()})


# ---------------------------------------------------------------- figures

def fig_deciles(Mb: pd.DataFrame, se: pd.DataFrame) -> None:
    fig, axs = plt.subplots(1, 3, figsize=(13, 4.1))
    for ax, (k, (lab, c)) in zip(axs, MEAS.items()):
        ax.errorbar(Mb["beta"], Mb[k], yerr=1.96 * se[k], fmt="o-", color=c, lw=2, ms=7,
                    ecolor=c, elinewidth=1.2, alpha=0.95, capsize=0)
        r = Mb[k].corr(Mb["beta"])
        ax.set_title(f"{lab}\ncorrelation with beta {r:+.2f}", loc="left", fontsize=11.5,
                     color=INK)
        ax.set_xlabel("Average prior-year beta of the decile")
        ax.axhline(0, color="#999999", lw=0.8)
        if k == "chen":
            ax.plot(Mb["beta"], Mb["chen_blume"], "s--", color=GRAY, lw=1.5, ms=5,
                    label="Chen D with Blume-shrunk beta")
            ax.legend(frameon=False, loc="upper right", fontsize=9.5)
    axs[0].set_ylabel("Years")
    fig.suptitle("Beta deciles: Chen's duration falls with beta, the plain regression rises; "
                 "net of the market, the regression is within about 1 year of zero (note the "
                 "scales)", x=0.01, ha="left", fontsize=12.5,
                 color=INK)
    fig.tight_layout()
    fig.savefig(FIGS / "ext_beta_1_deciles.png")
    plt.close(fig)


def fig_industries(M: pd.DataFrame, names: dict) -> None:
    lab = {27: "Gold", 2: "Food", 3: "Soda", 5: "Smoke", 13: "Drugs", 29: "Coal",
           19: "Steel", 36: "Chips", 35: "Hardw", 30: "Oil", 8: "Books", 22: "ElcEq",
           9: "Hshld", 18: "Cnstr", 24: "Aero"}
    fig, axs = plt.subplots(1, 3, figsize=(13, 4.3))
    for ax, (k, (t, c)) in zip(axs, MEAS.items()):
        x = M.drop(index=[GOLD], errors="ignore")
        ax.scatter(x["beta"], x[k], s=46, color=c, edgecolor="white", linewidth=1.1, zorder=3)
        bb = np.polyfit(x["beta"], x[k], 1)
        xs = np.linspace(x["beta"].min(), x["beta"].max(), 10)
        ax.plot(xs, np.polyval(bb, xs), color=GRAY, lw=1.3, ls="--")
        for i, row in x.iterrows():
            if int(i) in lab:
                ax.annotate(names.get(int(i), lab[int(i)]), (row["beta"], row[k]),
                            xytext=(4, 3), textcoords="offset points", fontsize=8.5, color=SEC)
        ax.set_title(f"{t}\ncorr with beta {x[k].corr(x['beta']):+.2f} (ex Gold)", loc="left",
                     fontsize=11.5, color=INK)
        ax.set_xlabel("Industry prior-year beta")
    axs[0].set_ylabel("Years")
    fig.tight_layout()
    fig.savefig(FIGS / "ext_beta_2_industries.png")
    plt.close(fig)


def fig_agreement(ct: pd.DataFrame, M: pd.DataFrame, names: dict) -> None:
    rows = [("Chen D vs regression D", "Plain regression D", ORANGE),
            ("Chen D vs controlled D", "Market-controlled regression D", AQUA),
            ("Chen D net of beta vs controlled D", "Controlled D vs Chen D net of beta", AQUA)]
    fig, axs = plt.subplots(1, 2, figsize=(13, 4.4), gridspec_kw={"width_ratios": [1, 1.1]})
    ax = axs[0]
    y = np.arange(len(rows))[::-1]
    for yi, (key, lab, c) in zip(y, rows):
        e, lo, hi = ct.loc[key, ["estimate", "95% CI low", "95% CI high"]]
        ax.plot([lo, hi], [yi, yi], color=c, lw=3, alpha=0.45, solid_capstyle="round")
        ax.plot(e, yi, "o", color=c, ms=9)
        ax.text(hi + 0.03, yi, f"{e:+.2f}", va="center", color=INK, fontsize=10.5)
    ax.set_yticks(y)
    ax.set_yticklabels([r[1] for r in rows])
    ax.axvline(0, color="#999999", lw=1)
    ax.set_xlim(-1, 1.15)
    ax.set_xlabel("Correlation with Chen D across FF49 industries ex Gold (95% bootstrap CI)")
    ax.grid(axis="y", visible=False)
    ax = axs[1]
    x = M.drop(index=[GOLD], errors="ignore")
    ax.scatter(x["dctrl"], x["chen"], s=46, color=AQUA, edgecolor="white", linewidth=1.1,
               zorder=3)
    bb = np.polyfit(x["dctrl"], x["chen"], 1)
    xs = np.linspace(x["dctrl"].min(), x["dctrl"].max(), 10)
    ax.plot(xs, np.polyval(bb, xs), color=GRAY, lw=1.3, ls="--")
    ext = pd.concat([x["dctrl"].nlargest(3), x["dctrl"].nsmallest(3),
                     x["chen"].nlargest(2), x["chen"].nsmallest(2)]).index.unique()
    for i in ext:
        ax.annotate(names.get(int(i), str(i)), (x.loc[i, "dctrl"], x.loc[i, "chen"]),
                    xytext=(4, 3), textcoords="offset points", fontsize=8.5, color=SEC)
    ax.set_xlabel("Market-controlled regression D (years)")
    ax.set_ylabel("Chen D (years)")
    ax.set_title("Industries: Chen D vs market-controlled regression D", loc="left",
                 fontsize=11.5, color=INK)
    fig.tight_layout()
    fig.savefig(FIGS / "ext_beta_3_agreement.png")
    plt.close(fig)


def fig_shapley(dec: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(11, 3.6))
    cols = [("industry", "Industry", BLUE), ("size", "Size", "#f2a600"),
            ("beta", "Market beta", ORANGE)]
    y = np.arange(len(dec))[::-1]
    for yi, (lab, r) in zip(y, dec.iterrows()):
        left = 0.0
        for k, _, c in cols:
            w = max(r[k], 0) * 100
            ax.barh(yi, w, left=left, color=c, height=0.55, edgecolor="white", linewidth=2)
            if w > 2.5:
                ax.text(left + w / 2, yi, f"{w:.0f}", ha="center", va="center", color="white",
                        fontsize=9.5, fontweight="bold")
            left += w
        rel = r["reliability"] * 100
        ax.barh(yi, max(rel - left, 0), left=left, color="#d9d9d9", height=0.55,
                edgecolor="white", linewidth=2)
        ax.plot([rel, rel], [yi - 0.36, yi + 0.36], color=INK, lw=2)
        ax.text(rel + 1, yi, f"signal {rel:.0f}%", va="center", fontsize=9.5, color=INK)
    ax.set_yticks(y)
    ax.set_yticklabels(dec.index)
    ax.set_xlim(0, 100)
    ax.set_xlabel("% of cross-stock variance (adjusted R2, Shapley split); gray = reliable "
                  "but unexplained; right of the black tick = noise")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=c, label=lab) for _, lab, c in cols]
              + [Patch(color="#d9d9d9", label="Signal not explained")],
              loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4, frameon=False)
    ax.grid(axis="y", visible=False)
    fig.savefig(FIGS / "ext_beta_4_decomposition.png")
    plt.close(fig)


def fig_mechanism(Mb: pd.DataFrame, M: pd.DataFrame) -> None:
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.3))
    ax = axs[0]
    ax.plot(Mb["beta"], Mb["event_beta"], "o-", color=BLUE, lw=2, ms=7,
            label="Event beta (40-min FOMC window)")
    ax.plot(Mb["beta"], Mb[ODB], "s-", color=ORANGE, lw=2, ms=6,
            label="Daily beta, next 60 ordinary days")
    lim = [Mb["beta"].min() - 0.05, Mb["beta"].max() + 0.05]
    ax.plot(lim, lim, color=GRAY, ls="--", lw=1.2, label="45-degree line")
    ax.set_xlabel("Prior-year beta (Chen's denominator)")
    ax.set_ylabel("Realized beta of the decile")
    ax.set_title("Beta deciles: realized betas are flatter than the prior-year beta", loc="left",
                 fontsize=11.5, color=INK)
    ax.legend(frameon=False)
    ax = axs[1]
    x = M.drop(index=[GOLD], errors="ignore")
    ax.scatter(x["rel_eb19"], x["chen"], s=46, color=BLUE, edgecolor="white", linewidth=1.1,
               zorder=3, label="FF49 industries (ex Gold)")
    ax.scatter(Mb["rel_eb19"], Mb["chen"], s=46, color=ORANGE, marker="s", edgecolor="white",
               linewidth=1.1, zorder=3, label="Beta deciles")
    ax.set_xlabel("19 x event beta / prior-year beta")
    ax.set_ylabel("Chen D (years)")
    ax.set_title(f"Chen D vs the beta ratio (deciles r = "
                 f"{Mb['chen'].corr(Mb['rel_eb19']):.2f}, industries r = "
                 f"{x['chen'].corr(x['rel_eb19']):.2f})", loc="left", fontsize=11.5, color=INK)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIGS / "ext_beta_5_mechanism.png")
    plt.close(fig)


# ---------------------------------------------------------------- main

def main() -> None:
    FIGS.mkdir(parents=True, exist_ok=True)
    s, d, rm = load()
    names = ind_names()
    Pi, Pb = portfolio_panel(d, "ind49"), portfolio_panel(d, "beta_dec")
    Pz = portfolio_panel(d[d["size_dec"].notna()], "size_dec")
    keep = Pi["chen"].columns[Pi["chen"].notna().sum() >= 24]  # as in M5: 43 industries
    Pi = {k: v.reindex(columns=keep) for k, v in Pi.items()}
    Mi, Mb, Mz = measures(Pi, s, rm), measures(Pb, s, rm), measures(Pz, s, rm)
    odb = ordinary_day_betas(d, s)
    Mb = Mb.join(odb)
    print("[beta] ordinary-day betas done", flush=True)
    bM = Mi.attrs["b_M"]
    se_b = boot_se(Pb, s, rm)
    se_i = boot_se(Pi, s, rm)
    boot = bootstrap(Pi, s, rm, drop=[GOLD])
    boot_all = bootstrap(Pi, s, rm)
    ct = ci_table(Mi.drop(index=[GOLD]), boot)
    ct_all = ci_table(Mi, boot_all)
    rel_i = split_half(Pi, s, rm, drop=[GOLD])
    print("[beta] portfolio measures done", flush=True)

    st = stock_measures(d, s, rm)
    rels, sigs = [], []
    for ia, ib in random_halves(len(s), STOCK_SPLITS, SEED + 3):
        a, b = stock_measures(d, s, rm, ia), stock_measures(d, s, rm, ib)
        rels.append(stock_reliability(d, s, rm, a, b))
        sigs.append(cross_half_signal(st, a, b))
    rel_s = pd.DataFrame(rels).mean().to_dict()
    sig = sum(sigs) / len(sigs)
    dec = decompose(st, rel_s)
    xh = cross_half(Pi, s, rm, drop=[GOLD])
    xh_all = cross_half(Pi, s, rm)
    print("[beta] stock decomposition done", flush=True)

    # beta-channel share of the plain regression across industries (ex Gold)
    x = Mi.drop(index=[GOLD])
    vb = x["b"].var()
    chan = {"var(beta channel g x b_M) / var(b)": x["beta_channel"].var() / vb,
            "var(controlled D) / var(b)": x["dctrl"].var() / vb,
            "2 cov / var(b)": 2 * x["beta_channel"].cov(x["dctrl"]) / vb,
            "R2 of b on prior-year beta": x["b"].corr(x["beta"]) ** 2,
            "R2 of Chen D on prior-year beta": x["chen"].corr(x["beta"]) ** 2,
            "R2 of controlled D on prior-year beta": x["dctrl"].corr(x["beta"]) ** 2}
    chan.update({f"split-half reliability, {MEAS[k][0]}": v for k, v in rel_i.items()})

    # tables to csv
    tabi = Mi.copy()
    tabi.insert(0, "industry", [names.get(int(i), str(i)) for i in tabi.index])
    tabi = tabi.join(se_i.add_suffix("_se"))
    tabi.to_csv(TABLES / "ext_beta_industries.csv", float_format="%.4f")
    Mb.join(se_b.add_suffix("_se")).to_csv(TABLES / "ext_beta_deciles.csv",
                                           float_format="%.4f")
    dec.to_csv(TABLES / "ext_beta_decomposition.csv", float_format="%.4f")

    # figures
    fig_deciles(Mb, se_b)
    fig_industries(Mi, names)
    fig_agreement(ct, Mi, names)
    fig_shapley(dec)
    fig_mechanism(Mb, Mi)

    # markdown
    show = ["beta", "event_beta", "chen", "b", "beta_channel", "dctrl", "kept"]
    hdr = {"beta": "prior-yr beta", "event_beta": "event beta g", "chen": "Chen D",
           "b": "regression D", "beta_channel": "g x b_M", "dctrl": "controlled D",
           "kept": "share kept [1,300]", "rel_eb19": "19 g / beta"}
    Mb["rel_od19"] = K19 * Mb[ODB] / Mb["beta"]
    hdr.update({ODB: "daily beta next 60 days", "rel_od19": "19 x daily beta / beta"})
    hdr["chen_blume"] = "Chen D, Blume beta"
    bd = Mb[show + ["rel_eb19", ODB, "rel_od19", "chen_blume"]].rename(columns=hdr)
    bd.insert(0, "beta decile", [str(int(i)) for i in bd.index])
    sz = Mz[show].rename(columns=hdr)
    sz.insert(0, "size decile", [str(int(i)) for i in sz.index])
    it = Mi.sort_values("dctrl", ascending=False)[show].rename(columns=hdr)
    it.insert(0, "industry", [names.get(int(i), str(i)) for i in it.index])
    for k in ("chen", "b", "dctrl"):
        it.insert(len(it.columns), f"rank {MEAS[k][0]}", Mi[k].rank(ascending=False)
                  .reindex(it.index).astype(int).astype(str))

    out = ["# Extension: the market-beta loading of the duration measures", "",
           ("Generated by `scripts/21_beta_loading.py` (`make beta`); method in its docstring "
            f"and in `docs/ext_beta_loading.md`. {len(s)} scheduled meetings "
            f"{s.index.min():%Y-%m} to {s.index.max():%Y-%m}, non-micro stocks ex financials "
            f"and utilities. Market regression duration b_M = {bM:.2f} years. Post-lock "
            "extension: locked tables are unchanged."), "",
           "## 1-2. Beta deciles (stocks sorted each meeting on prior-year beta)", "",
           md(bd), "",
           ("Mechanism columns: g = slope of the decile's 40-minute return on the market's "
            "across meetings (event beta); 19 g / beta approximates Chen D's ranking (his "
            "ratio with dER_M = 0.514 r_M and the dRf term dropped). 'Daily beta next 60 "
            "days' holds the same decile (members, ME weights at the meeting) over the next "
            "60 ordinary trading days (FOMC days excluded) and regresses its daily return on "
            "the market: the ordinary out-of-sample flattening of betas, with no FOMC news in "
            "it. Over the 60 days BEFORE the meeting the same regression gives "
            + ", ".join(f"{v:.2f}" for v in Mb["daily beta, 60 ordinary days before"])
            + " (deciles 1-10), close to the prior-year beta, as it should. 'Chen D, Blume "
            "beta': his ratio with the textbook shrunk beta 0.33 + 0.67 x beta in the "
            "denominator (same [1, 300] trim)."), "",
           ("Bootstrap standard errors (300 meeting resamples) are in "
            "`ext_beta_deciles.csv`; figure `ext_beta_1_deciles.png`."), "",
           "## Size deciles (NYSE breakpoints, deciles 1-2 are microcaps and drop out)", "",
           md(sz), "",
           "## 3. Industries: does controlling for the market make the regression look like Chen?",
           "", "FF49 industries ex Gold (bootstrap over meetings, 1,000 draws):", "",
           md(ct.reset_index().rename(columns={"index": "correlation"})), "",
           "All FF49 industries including Gold:", "",
           md(ct_all.reset_index().rename(columns={"index": "correlation"})), "",
           ("Same meetings vs different halves. Correlating two measures estimated on the same "
            "meetings lets common noise (one industry's surprise move at one meeting enters "
            "both) look like agreement. 'Different halves' takes one measure from one random half of "
            "the meetings and the other from the other half (both ways, 200 random splits); only stable differences "
            "between industries survive. Diagonal rows (X vs X) are the split-half "
            "correlations."), "", "Ex Gold:", "",
           md(xh.reset_index().rename(columns={"index": "pair"})), "", "With Gold:", "",
           md(xh_all.reset_index().rename(columns={"index": "pair"})), "",
           "Plain regression = beta channel + controlled D (exact identity b = D_ctrl + g b_M):",
           "", md(pd.Series(chan).rename("value").reset_index()
                  .rename(columns={"index": "quantity"})), "",
           "### FF49 industries, sorted on the market-controlled regression D", "",
           md(it), "",
           "## 4. Variance decomposition (stock level)", "",
           ("One full-sample estimate per stock; regression measures winsorized 1/99; Chen D = "
            "mean within-meeting percentile rank of kept D. Adjusted R2 of industry, size-decile "
            "and beta-decile dummies, split by Shapley values; 'alone' = that group by itself. "
            "Reliability = split-half (mean over 20 random halves of the meetings, Spearman-Brown): the share of the "
            "cross-stock variance that is signal, i.e. the most any model could explain."), "",
           md(dec.reset_index().rename(columns={"index": "measure"})), "",
           ("Out of sample (signal only): group means fitted on one half of the meetings, "
            "correlated with the stock estimate from the other half; corr^2 / split-half corr "
            "= share of the measure's stable cross-stock variance the groups capture "
            "(averaged both directions and over 20 random splits; conservative, since half-sample group means are "
            "noisy too)."), "",
           md(sig.reset_index().rename(columns={"index": "measure"})), "",
           "Figure `ext_beta_4_decomposition.png`.", ""]
    sig.to_csv(TABLES / "ext_beta_signal_shares.csv", float_format="%.4f")
    xh.to_csv(TABLES / "ext_beta_cross_half.csv", float_format="%.4f")
    OUT.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
