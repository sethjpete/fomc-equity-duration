"""Data exports for the final paper (Kenzo's request, Seth 2026-12-12). Post-freeze.

Writes portfolio- and event-level aggregates behind the paper's figures and tables to
results/exports/ (no stock-level rows, no identifiers). Every export is re-derived from the
same code paths as the locked tables, and the locked numbers it sits behind are re-checked;
results/exports/checks.csv lists each check. Nothing in results/tables/ is touched.

Parts (run all, or pick with --part):
  1  trade_returns.csv, trade_membership.csv, equity_curve.csv   (scripts/14 trade)
  2  chen_decile_premium.csv, null_ledger_complete.csv, payroll_days.csv,
     payroll_regressions.csv                                       (post-lock exploratory)
  3  events.csv, industry_events.csv, beta_decile_events.csv,
     char_decile_events.csv                                         (event panels)
  5  post_freeze_*.csv                                             (new analyses, Seth OK'd)

Run: python scripts/22_export_paper_data.py [--part 1 2 3 5]   (or `make export`)
Inputs: those of `make durtrade` (CRSP, TAQ, Compustat, French, SF Fed, FRED) plus the
payroll-day CRSP open prices in ../_varstage/open/ (pulled once for the PR 20 exploration).
Caches: data/processed/chen_ext_D.parquet, data/processed/export_inputs.pkl.
"""

from __future__ import annotations

import argparse
import importlib.util
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

from fomcdur.config import PROCESSED, RESULTS, raw_dir
from fomcdur.data import chen, fred, french, taq
from fomcdur.extension import chen_extended as ce
from fomcdur.extension import horizon_returns as hr
from fomcdur.extension import portfolio_durations as pdur
from fomcdur.extension import trade
from fomcdur.extension.horizon import bootstrap_drift, horizon_durations
from fomcdur.replication import chen_compare as cc
from fomcdur.replication import chen_portfolios as cp
from fomcdur.stats.power import mde

warnings.filterwarnings("ignore")


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


dt = _load("durtrade", "14_duration_trade.py")
beta = _load("beta21", "21_beta_loading.py")

OUT = RESULTS / "exports"
SCALE = 0.01
HOLDS = (5, 20)
FACTORS = ["Mkt_RF", "SMB", "HML", "RMW", "CMA", "Mom"]
FAC_OUT = {"Mkt_RF": "mktrf", "SMB": "smb", "HML": "hml", "RMW": "rmw", "CMA": "cma",
           "Mom": "mom", "RF": "rf"}
COST = 0.004  # per round trip, as in scripts/11 (10bp per side on each leg)
MAXH = 20
CHECKS: list[dict] = []


def check(part: str, item: str, locked, exported, tol: float, note: str = "") -> None:
    """Record a locked-vs-exported comparison. `locked` is the number as printed (rounded)."""
    try:
        ok = abs(float(locked) - float(exported)) <= tol + 1e-12
    except (TypeError, ValueError):
        ok = str(locked) == str(exported)
    CHECKS.append({"part": part, "item": item, "locked": locked,
                   "exported": exported if isinstance(exported, str) else round(float(exported), 4),
                   "match": "yes" if ok else "NO", "note": note})


def write(df: pd.DataFrame, name: str, **kw) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / name, index=False, float_format=kw.get("fmt", "%.6g"),
              date_format="%Y-%m-%d")
    print(f"[export] {name}: {len(df):,} rows", flush=True)


def ind_names() -> dict:
    t = french.load_siccodes49().drop_duplicates("ind49")
    return dict(zip(t["ind49"].astype(int), t["ind_name"]))


# ---------------------------------------------------------------- shared inputs

class Ctx:
    """Everything `make durtrade` builds, computed once."""

    def __init__(self) -> None:
        cache = PROCESSED / "export_inputs.pkl"
        if cache.exists():
            self.s, self.ev, self.monthly = pd.read_pickle(cache)
        else:
            self.s, self.ev, self.monthly = pdur.build_inputs()
            pd.to_pickle((self.s, self.ev, self.monthly), cache)
        self.s = self.s.sort_index()
        s, ev, monthly = self.s, self.ev, self.monthly
        self.dd = dt.chen_stock_D(ev, s)
        self.kept = self.dd[self.dd["kept"].fillna(False).astype(bool)
                            & ~self.dd["micro"].fillna(True).astype(bool)]
        ind = monthly.copy()
        ind.loc[cc.is_fin_util(ind["siccd"]), "ind49"] = np.nan
        self.ind = ind
        pe = cp.per_event(self.kept, ind, "ind49")["vw"].unstack("port").sort_index()
        pe.columns = pe.columns.astype(int)
        self.pe = pe
        r0, _ = pdur.event_portfolio_returns(ev, ind, "ind49", min_stocks=5)
        self.r0 = r0.reindex(s.index)
        self.sorts = {"chen": ce.realtime_mean(pe), "regression": ce.realtime_ols(self.r0, s)}
        self.legs = {k: ce.legs(v) for k, v in self.sorts.items()}
        self.days = french.trading_days()
        self.win = hr.event_windows(s.index, self.days, MAXH)
        anchor = hr.anchor_prices(taq.load_nbbo(), taq.load_link())
        self.anchor = anchor[anchor["date"].isin(s.index)]
        print("[export] stock cumulative returns ...", flush=True)
        self.stock = hr.stock_cumulative(self.anchor, dt.headline.load_daily(self.win),
                                         self.win, MAXH)
        icum = hr.portfolio_cumulative(self.stock, ind, "ind49")
        icum.columns = icum.columns.astype(int)
        self.icum = icum
        self.mkt = hr.portfolio_cumulative(self.stock, monthly, None)["MKT"]
        F = french.load_factors()
        self.fac = hr.cumulative_factors(F[FACTORS + ["RF"]], self.win)
        self.pos = trade.position(s, "sign")
        self.names = ind_names()


# ---------------------------------------------------------------- part 1

def max_drawdown(v: pd.Series) -> float:
    path = pd.concat([pd.Series([1.0]), v.reset_index(drop=True)])
    return float((path / path.cummax() - 1).min())


def part1(c: Ctx) -> None:
    s = c.s
    zlb = pdur.is_zlb(s.index)
    n_prior = pd.Series(np.arange(len(s)), index=s.index)
    rows, mem = [], []
    locked = {("chen", 5): (137, 0.03, 0.22, 0.10, 0.65, 0.41),
              ("chen", 20): (137, 0.11, 0.37, -0.02, -0.05, 0.90),
              ("regression", 5): (138, 0.05, 0.27, -0.05, -0.28, 0.47),
              ("regression", 20): (138, 0.08, 0.27, 0.13, 0.39, 0.92)}
    for name, L in c.legs.items():
        hi, lo = trade.legs_cumulative(c.icum, L)
        for h in HOLDS:
            rh = trade.window_return(hi, hr.CLOSE0, h)
            rl = trade.window_return(lo, hr.CLOSE0, h)
            sp = rh - rl
            r = (c.pos.reindex(sp.index) * sp).dropna()
            f = c.fac.xs(h, level="h").reindex(r.index)
            st = trade.stats(r, f[FACTORS])
            se_a = st["alpha %"] / st["alpha t"] / 100
            lk = locked[(name, h)]
            tag = f"{name} sort, hold {h}"
            check("1", f"{tag}: n", lk[0], st["n"], 0)
            check("1", f"{tag}: mean %", lk[1], st["mean %"], 0.005)
            check("1", f"{tag}: t", lk[2], st["t"], 0.005)
            check("1", f"{tag}: alpha %", lk[3], st["alpha %"], 0.005)
            check("1", f"{tag}: alpha t", lk[4], st["alpha t"], 0.005)
            check("1", f"{tag}: MDE alpha %", lk[5], 100 * mde(se_a), 0.005)
            d = pd.DataFrame({
                "sort": name, "date": r.index, "hold_days": h,
                "mps": s.reindex(r.index).to_numpy(),
                "position_sign": c.pos.reindex(r.index).to_numpy().astype(int),
                "ret_high": rh.reindex(r.index).to_numpy(),
                "ret_low": rl.reindex(r.index).to_numpy(),
                "ret_trade": r.to_numpy(),
                "n_prior_meetings": n_prior.reindex(r.index).to_numpy(),
                **{FAC_OUT[k]: f[k].to_numpy() for k in FACTORS + ["RF"]},
                "zlb": zlb.reindex(r.index).to_numpy().astype(int)})
            rows.append(d)
        for t, (h_ind, l_ind) in L.items():
            D = c.sorts[name][t]
            for leg, members in (("high", h_ind), ("low", l_ind)):
                for i in members:
                    mem.append({"sort": name, "date": t, "ind49": int(i),
                                "industry": c.names.get(int(i), str(i)), "leg": leg,
                                "duration_realtime": float(D[i])})
    tr = pd.concat(rows, ignore_index=True)
    write(tr, "trade_returns.csv")
    write(pd.DataFrame(mem), "trade_membership.csv")

    # equity curves, 20-day hold: one trade after another, cash (zero return) in between
    curves, summ = [], []
    for label, name, cost in (("chen", "chen", 0.0), ("regression", "regression", 0.0),
                              ("chen_net40bp", "chen", COST)):
        r = tr[(tr["sort"] == name) & (tr["hold_days"] == 20)].set_index("date")["ret_trade"]
        rn = r - cost
        v = (1 + rn).cumprod()
        years = (r.index.max() - r.index.min()).days / 365.25
        per_year = len(r) / years
        ann = v.iloc[-1] ** (1 / years) - 1
        sharpe = rn.mean() / rn.std(ddof=1) * np.sqrt(per_year)
        mdd = max_drawdown(v)
        curves.append(pd.DataFrame({"curve": label, "date": r.index, "ret_trade_net": rn.values,
                                    "value": v.values}))
        summ.append({"curve": label, "trades": len(r), "first": r.index.min().date(),
                     "last": r.index.max().date(), "years": years, "end_value": v.iloc[-1],
                     "annual_return": ann, "sharpe_ann": sharpe, "max_drawdown": mdd})
    eq = pd.concat(curves, ignore_index=True)
    write(eq, "equity_curve.csv")
    sm_ = pd.DataFrame(summ)
    write(sm_, "equity_curve_summary.csv")
    g = sm_.set_index("curve")
    check("1", "end value, Chen sort", 1.07, g.loc["chen", "end_value"], 0.005)
    check("1", "end value, regression sort", 1.02, g.loc["regression", "end_value"], 0.005)
    check("1", "end value, Chen sort net of 40bp", 0.62, g.loc["chen_net40bp", "end_value"], 0.005)
    check("1", "Chen sort: % per year", 0.4, 100 * g.loc["chen", "annual_return"], 0.05)
    check("1", "Chen sort: Sharpe", 0.09, g.loc["chen", "sharpe_ann"], 0.005)
    check("1", "Chen sort: max drawdown %", -26, 100 * g.loc["chen", "max_drawdown"], 0.5)
    check("1", "regression sort: max drawdown %", -32,
          100 * g.loc["regression", "max_drawdown"], 0.5)
    check("1", "Chen sort net 40bp: % per year (ledger 2026-12-05)", -2.8,
          100 * g.loc["chen_net40bp", "annual_return"], 0.05)
    # why the Chen sort has one fewer trade
    only = sorted(set(c.legs["regression"]) - set(c.legs["chen"]))
    nq = {t: int((c.pe.loc[:t].iloc[:-1].notna().sum() >= ce.MIN_PAST).sum()) for t in only}
    c.part1_note = {"regression_only_dates": only, "chen_qualifying_industries": nq}
    print("[export] part 1 note:", c.part1_note, flush=True)


# ---------------------------------------------------------------- part 2a: decile premium

def next_month_returns(pairs: pd.DataFrame) -> pd.Series:
    """Compounded CRSP return over the calendar month `nm` for [permno, nm] (missing days
    count as zero, as in the 2026-12-05 scratch code). Index (permno, nm)."""
    out = []
    for y in sorted(pairs["nm"].dt.year.unique()):
        f = raw_dir("crsp") / f"dsf_{y}.parquet"
        if not f.exists():
            continue
        d = pd.read_parquet(f, columns=["permno", "date", "ret"])
        d["date"] = pd.to_datetime(d["date"])
        d["ret"] = pd.to_numeric(d["ret"], errors="coerce")
        d["nm"] = d["date"].dt.to_period("M")
        d = d[d["nm"].isin(pairs["nm"].unique()) & d["permno"].isin(pairs["permno"].unique())]
        out.append(np.expm1(np.log1p(d["ret"].fillna(0.0)).groupby([d["permno"], d["nm"]]).sum()))
    r = pd.concat(out)
    r.index.names = ["permno", "nm"]
    return r


def monthly_factors() -> pd.DataFrame:
    f = french.load_factors()
    f.index = pd.to_datetime(f.index)
    return np.expm1(np.log1p(f).groupby(f.index.to_period("M")).sum())


def deciles_vw(k: pd.DataFrame, col: str, w: str, ret: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    k = k.copy()
    k["p"] = k.groupby("date")[col].transform(
        lambda x: pd.qcut(x.rank(method="first"), 10, labels=False) + 1)
    k["wr"], k["wd"] = k[ret] * k[w], k[col] * k[w]
    g = k.groupby(["date", "p"])
    return (g["wr"].sum() / g[w].sum()).unstack(), (g["wd"].sum() / g[w].sum()).unstack()


def hac(y: pd.Series, X: pd.DataFrame | None = None, lags: int = 6):
    y = y.dropna()
    Z = np.ones((len(y), 1)) if X is None else sm.add_constant(X.loc[y.index])
    r = sm.OLS(y, Z).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return float(r.params.iloc[0]), float(r.tvalues.iloc[0]), len(y)


def part2a(c: Ctx) -> None:
    k = c.kept[["permno", "date", "D", "me"]].copy()
    k["permno"] = k["permno"].astype("int64")
    k["nm"] = (k["date"] + pd.offsets.MonthEnd(0) + pd.offsets.MonthBegin(1)).dt.to_period("M")
    R = next_month_returns(k)
    k = k.join(R.rename("nret"), on=["permno", "nm"]).dropna(subset=["nret", "me"])
    vw, Dp = deciles_vw(k, "D", "me", "nret")
    fm = monthly_factors()
    nm = k.groupby("date")["nm"].first().reindex(vw.index)
    F = fm.reindex(nm.values).set_axis(vw.index)
    rf = F["RF"]
    models = {"raw": None, "capm": ["Mkt_RF"], "ff3": ["Mkt_RF", "SMB", "HML"],
              "ff5mom": FACTORS}
    rows = []
    for p in list(range(1, 11)) + ["10-1"]:
        y = (vw[10] - vw[1]) if p == "10-1" else (vw[p] - rf)
        row = {"sample": "162 meetings 2003-2023", "portfolio": str(p),
               "avg_duration": (Dp[10] - Dp[1]).mean() if p == "10-1" else Dp[p].mean()}
        for m, cols in models.items():
            a, t, n = hac(y, None if cols is None else F[cols])
            row[f"{'mean' if m == 'raw' else 'alpha_' + m}"] = a
            row[f"t_{m}"] = t
        row["n"] = n
        rows.append(row)
    tab = pd.DataFrame(rows)
    sp = tab.set_index("portfolio").loc["10-1"]
    for m, lv, lt in (("raw", -0.39, -1.57), ("capm", -0.32, -1.14), ("ff3", -0.29, -1.04),
                      ("ff5mom", -0.49, -1.70)):
        key = "mean" if m == "raw" else f"alpha_{m}"
        check("2a", f"decile 10-1 {m} % per month", lv, 100 * sp[key], 0.005)
        check("2a", f"decile 10-1 {m} t (NW 6)", lt, sp[f"t_{m}"], 0.005)

    # the months our sample shares with Chen's (his 47 announcements, 25 with TAQ data)
    b = pd.read_parquet(PROCESSED / "chen_exact_D.parquet")
    b["date"] = pd.to_datetime(b["date"])
    b["permno"] = b["permno"].astype("int64")
    b["nm"] = (b["date"] + pd.offsets.MonthEnd(0) + pd.offsets.MonthBegin(1)).dt.to_period("M")
    b = b.join(next_month_returns(b).rename("nret"), on=["permno", "nm"])
    b = b.dropna(subset=["nret", "me"])
    with np.errstate(divide="ignore", invalid="ignore"):
        b["D_cal"] = 9.75 * b["ret"] / (b["beta"] * b["der_m_cal"] + (1 - b["beta"]) * b["drf"])
    ours = b[b["D_cal"].between(1, 300) & ~b["micro"].astype(bool)]
    t2 = chen.load("table2").rename(columns={"eventdate": "date"})
    t2["date"] = pd.to_datetime(t2["date"])
    t2 = t2[t2["date"].isin(b["date"].unique())].dropna(subset=["duration", "size", "ret"])
    t2["permno"] = t2["permno"].astype("int64")
    his_our = t2.merge(b[["permno", "date", "nret", "me"]], on=["permno", "date"])
    comp = {"ours (0.514 calibration), our CRSP returns": deciles_vw(ours, "D_cal", "me", "nret"),
            "Chen's posted D, his returns": deciles_vw(t2, "duration", "size", "ret"),
            "Chen's posted D, our CRSP returns": deciles_vw(his_our, "duration", "me", "nret")}
    crow = []
    # The 2026-12-05 run had no next-month (Jan 2017) returns for 2016-12-14, so its "24
    # months" are the 25 shared announcements without that one. Both versions are exported.
    for months, drop in (("24 months (ex 2016-12-14, as in the 2026-12-05 run)",
                          [pd.Timestamp("2016-12-14")]), ("all 25 shared announcements", [])):
        for lab, (v, d) in comp.items():
            x = (v[10] - v[1]).drop(index=drop, errors="ignore").dropna()
            dd_ = (d[10] - d[1]).drop(index=drop, errors="ignore")
            t_simple = x.mean() / x.std(ddof=1) * np.sqrt(len(x))
            _, t_nw, _ = hac(x)
            crow.append({"sample": f"shared months, {months}: {lab}", "portfolio": "10-1",
                         "avg_duration": dd_.mean(), "mean": x.mean(),
                         "t_raw": t_simple, "t_raw_nw6": t_nw, "n": len(x)})
    comp_t = pd.DataFrame(crow)
    cc_ = comp_t.set_index("sample")
    check("2a", "24 shared months: ours 10-1 % per month", -1.10, 100 * cc_.iloc[0]["mean"],
          0.005, "t = mean / sd x sqrt(n); all 25: " f"{100 * cc_.iloc[3]['mean']:.2f} "
          f"(t {cc_.iloc[3]['t_raw']:.2f})")
    check("2a", "24 shared months: ours t", -2.1, cc_.iloc[0]["t_raw"], 0.05)
    check("2a", "24 shared months: Chen 10-1 % per month (his D, his returns)", -0.63,
          100 * cc_.iloc[1]["mean"], 0.005, f"all 25: {100 * cc_.iloc[4]['mean']:.2f} "
          f"(t {cc_.iloc[4]['t_raw']:.2f})")
    check("2a", "24 shared months: Chen t (his D, his returns)", -1.0, cc_.iloc[1]["t_raw"], 0.05)
    out = pd.concat([tab, comp_t], ignore_index=True)
    for col in ["avg_duration"]:
        out[col] = out[col].astype(float)
    pct = [x for x in out.columns if x.startswith(("mean", "alpha_"))]
    out[pct] = out[pct] * 100
    write(out, "chen_decile_premium.csv")


# ---------------------------------------------------------------- part 2b: null ledger

# Cells left blank in results/tables/m8_null_ledger.csv, filled from the committed outputs of
# the post-lock exploratory scripts (all trimmed from main in de8a29a, still in git history).
# Key: row position (0-based) -> {column: value}, note. Existing values are never changed.
SRC17 = "explore_trades.md (scripts/17_explore_trades.py, commit aed79da)"
SRC18 = "explore_portfolios.md (scripts/18_explore_portfolios.py, main)"
SRC18R8 = "explore_portfolios_roll8.md (commit de8a29a^)"
SRC19 = "explore_payrolls_open.md (scripts/19_explore_payrolls_open.py, commit 44ee024)"
SRC19R8 = "explore_payrolls_open_roll8.md (commit de8a29a^)"
LEDGER_FILL = {
    26: ({"n": 242, "mean": -0.32, "t": -1.37, "alpha t": -0.72},
         (f"{SRC17} section 1: 10-1 deciles on avgD, 242 months 2003-11 to 2023-12; MDE from "
         "the rounded mean and t")),
    27: ({"n": 207, "t": 0.03, "alpha t": 1.35},
         (f"{SRC18} section 1: hi-lo industries, 207 months 2006-10 to 2023-12. MDE not "
         "computable from the source (mean 0.01 and t 0.03 are both rounded to ~0)")),
    28: ({"n": 160, "mean": -0.067, "t": -1.02},
         (f"{SRC17} section 2: 10-1 = -6.7 bp, day-(-1) close to s-30; no factor alpha (the "
         "window ends intraday)")),
    29: ({"n": 138, "mean": -0.133, "t": -2.28},
         f"{SRC18} section 2: hi-lo = -13.3 bp; no factor alpha (intraday window)"),
    30: ({"n": 160, "mean": 0.62, "t": 1.52, "alpha t": 1.59},
         (f"{SRC17} section 3, all meetings, h = 20 (largest t across h = 1, 5, 10, 20: mean t "
         "1.52, alpha t 1.59; the ledger's 1.6 is the alpha t rounded)")),
    31: ({"n": 138, "mean": -0.18, "t": -1.91, "alpha t": -1.47},
         f"{SRC18} section 3, all meetings, h = 1 (largest |t| across h = 1, 5, 10, 20)"),
    32: ({"n": 138, "mean": 0.21, "t": 1.74, "alpha t": 1.56},
         (f"{SRC18R8} section 5, h = 5: largest t across the 8-meeting, 16-meeting and EWMA "
         "(half-life 8) windows and h = 1, 5, 10, 20")),
    33: ({},
         ("Ledger t 0.8 does not match the industry design's largest |t| "
         f"({SRC18} section 4: h = 1, t 1.52, n 166). It matches the stock-decile design "
         f"({SRC17} section 4: h = 5, mean -0.12, t -0.78, alpha t -0.85, n 198). Left as is")),
    34: ({"n": 191, "mean": 0.016, "t": 0.32},
         (f"{SRC19}: open-to-close trade, position = sign of the IEF overnight return; no "
         "factor alpha (intraday window)")),
    35: ({"n": 191, "mean": 0.103, "t": 2.46},
         f"{SRC19R8}: same trade with the 8-meeting window; no factor alpha (intraday window)"),
}


def part2b(c: Ctx) -> None:
    L = pd.read_csv(RESULTS / "tables" / "m8_null_ledger.csv")
    out = L.copy()
    out["note"] = ""
    for i, (vals, note) in LEDGER_FILL.items():
        for col, v in vals.items():
            if pd.isna(L.loc[i, col]):
                out.loc[i, col] = v
            elif abs(float(L.loc[i, col]) - v) > 0.051 + 1e-9:
                note += f" [source {col} {v} vs ledger {L.loc[i, col]}]"
        if pd.isna(L.loc[i, "MDE"]) and pd.notna(out.loc[i, "mean"]) and pd.notna(out.loc[i, "t"]) \
                and abs(out.loc[i, "t"]) > 0.1:
            out.loc[i, "MDE"] = 2.8 * abs(out.loc[i, "mean"] / out.loc[i, "t"])
        out.loc[i, "note"] = note
    # notes for blanks that cannot be filled
    for i in out.index:
        miss = [col for col in ("n", "mean", "t", "alpha t", "MDE") if pd.isna(out.loc[i, col])]
        if not miss or i in LEDGER_FILL:
            continue
        why = []
        if "alpha t" in miss:
            why.append("alpha t: no factor regression in the source design")
        if "MDE" in miss:
            why.append("MDE: |mean| is about zero or below its se, so 2.8 x se from mean/t is "
                       "not defined" if pd.notna(out.loc[i, "t"]) and abs(out.loc[i, "t"]) < 0.1
                       else "MDE: the source reports no standard error")
        out.loc[i, "note"] = "; ".join([out.loc[i, "note"]] + why).strip("; ")
    # the M5 variants with a blank MDE: |t| < 0.1 or a negative mean, as in scripts/20
    for i in out.index[out["family"] == "M5 variants"]:
        if pd.isna(out.loc[i, "MDE"]):
            out.loc[i, "note"] = ("MDE left blank by scripts/20 (it fills MDE only for a "
                                  "positive mean)")
    for i in out.index:
        if pd.isna(out.loc[i, "n"]) and not out.loc[i, "note"]:
            out.loc[i, "note"] = "n not reported in the source"
    # max |t| over mean t and alpha t, as in the ledger
    out["max |t|"] = out[["t", "alpha t"]].abs().max(axis=1)
    assert (out[L.columns].iloc[:, :3] == L.iloc[:, :3]).all().all()
    for col in L.columns:  # nothing that existed was changed
        both = L[col].notna()
        assert (out.loc[both, col].astype(str) == L.loc[both, col].astype(str)).all() or \
            col == "max |t|", col
    write(out, "null_ledger_complete.csv")
    check("2b", "rows", 40, len(out), 0)
    check("2b", "raw |t| > 1.96 (of 40)", 3, int((out["t"].abs() > 1.96).sum()), 0)
    check("2b", "alpha |t| > 1.96 (of 29 in the locked ledger)", 0,
          int((L["alpha t"].abs() > 1.96).sum()), 0, f"{int(L['alpha t'].notna().sum())} alphas")
    check("2b", "alpha |t| > 1.96 after filling", 0, int((out["alpha t"].abs() > 1.96).sum()),
          0, f"{int(out['alpha t'].notna().sum())} alphas after filling")
    check("2b", "largest |t|", 2.50, out["max |t|"].max(), 0.005)


# ---------------------------------------------------------------- part 2c: payroll days

OPEN_DIR = Path(__file__).resolve().parents[2] / "_varstage" / "open"


class Payroll:
    """Industry legs on real-time Chen D (scripts/18) evaluated on first Fridays."""

    def __init__(self) -> None:
        self.s18 = s18 = _load("s18", "18_explore_portfolios.py")
        k = s18.universe()
        permnos = k["permno"].unique()
        self.R, self.P, self.ME = s18.crsp(permnos)
        self.SIC = s18.sic_wide(permnos).reindex(self.R.index).ffill()
        self.days = self.R.index
        pe = {}
        for t, g in k.groupby("date"):
            ind = s18.industries(self.SIC.loc[t])
            g = g[g["permno"].isin(ind.index)].assign(ind=g["permno"].map(ind))
            pe[t] = g.groupby("ind").apply(lambda x: s18.vw(x["D"], x["me"]))
        self.pe = pd.DataFrame(pe).T.sort_index()
        y2 = fred.load(("DGS2",))["DGS2"].dropna()
        y2.index = pd.to_datetime(y2.index)
        self.dy = y2.diff() * 100  # bp
        self.fridays = [d for d in pd.date_range("2003-10-01", "2023-12-31", freq="WOM-1FRI")
                        if d in self.days and pd.notna(self.dy.get(d))]
        op = pd.read_parquet(OPEN_DIR / "dsf_open_payroll.parquet")
        op["date"] = pd.to_datetime(op["date"])
        for col in ("openprc", "prc"):
            op[col] = pd.to_numeric(op[col], errors="coerce").abs()
        self.op = op[op["permno"].isin(permnos)]
        names = pd.read_parquet(OPEN_DIR / "etf_names.parquet")
        etf = pd.read_parquet(OPEN_DIR / "etf_daily.parquet")
        s19 = _etf_overnight
        self.etf = pd.concat([s19(etf, names, t) for t in ("SHY", "IEF")], axis=1)

    def panel(self, kind: str) -> pd.DataFrame:
        s18 = self.s18
        rt = s18.realtime_signal(self.pe, kind)
        rtd = pd.Series(rt)
        opg = dict(tuple(self.op.groupby("date")))
        rows = []
        for t in self.fridays:
            prior = [m for m in rtd.index if m <= t]
            if not prior:
                continue
            sig = rt[t] if t in rt else rtd[prior[-1]]
            sig = sig.dropna().sort_values()
            hi, lo = list(sig.index[-10:]), list(sig.index[:10])
            i = self.days.get_indexer([t])[0]
            ind, w = s18.industries(self.SIC.loc[t]), self.ME.iloc[i - 1]
            cc_ = self.R.iloc[i]
            row = {"date": t, "signal_meeting": prior[-1], "d2y_bp": self.dy[t],
                   "hl_close_close": s18.spread(cc_, w, ind, hi, lo),
                   "mkt_close_close": s18.vw(cc_.reindex(ind.index), w.reindex(ind.index))}
            g = opg.get(t)
            if g is not None:
                g = g.set_index("permno")
                on = g["openprc"] / self.P.iloc[i - 1].reindex(g.index) - 1
                oc = g["prc"] / g["openprc"] - 1
                on, oc = on[on.abs() <= 0.5], oc[oc.abs() <= 0.5]
                row["hl_overnight"] = s18.spread(on, w, ind, hi, lo)
                row["hl_open_close"] = s18.spread(oc, w, ind, hi, lo)
                ii = ind.index.intersection(on.index)
                row["mkt_overnight"] = s18.vw(on.reindex(ii), w.reindex(ii))
                ii = ind.index.intersection(oc.index)
                row["mkt_open_close"] = s18.vw(oc.reindex(ii), w.reindex(ii))
            rows.append(row)
        x = pd.DataFrame(rows).set_index("date")
        x = x.join(self.etf.rename(columns={"SHY": "shy_overnight", "IEF": "ief_overnight"}))
        return x


def _etf_overnight(daily: pd.DataFrame, names: pd.DataFrame, ticker: str) -> pd.Series:
    nm = names[names["ticker"] == ticker]
    d = daily[daily["permno"].isin(nm["permno"])].copy()
    d["date"] = pd.to_datetime(d["date"])
    d = d.sort_values("date").drop_duplicates("date").set_index("date")
    return (d["openprc"].abs() / d["prc"].abs().shift(1) - 1).rename(ticker)


def _reg(y: pd.Series, X: pd.DataFrame, cov: str) -> sm.regression.linear_model.RegressionResults:
    d = pd.concat([y, X], axis=1).dropna()
    m = sm.OLS(d.iloc[:, 0], sm.add_constant(d.iloc[:, 1:]))
    return m.fit(cov_type="HC1") if cov == "HC1" else m.fit()


def payroll_regressions(pr: Payroll, controls: bool = False) -> pd.DataFrame:
    rows = []
    panels = {k: pr.panel(k) for k in ("expanding", "roll8", "roll16", "ewm8")}
    pr.panels = panels
    for kind, x in panels.items():
        for y in ("hl_close_close", "hl_overnight", "hl_open_close"):
            for xv in ("d2y_bp", "ief_overnight", "shy_overnight"):
                for cov in ("nonrobust", "HC1"):
                    for ctrl in ((False, True) if controls else (False,)):
                        X = x[[xv]] * (100 if xv != "d2y_bp" else 1)
                        if ctrl:
                            X = X.join(x[y.replace("hl_", "mkt_")] * 100)
                        r = _reg(x[y] * 100, X, cov)
                        rows.append({"signal_window": kind, "y": y, "x": xv,
                                     "market_control": int(ctrl), "se": cov,
                                     "slope": r.params[xv], "t": r.tvalues[xv],
                                     "r2": r.rsquared, "n": int(r.nobs),
                                     **({"market_coef": r.params.iloc[-1],
                                         "market_t": r.tvalues.iloc[-1]} if ctrl else {})})
        # open-to-close trade signed by the overnight bond move (scripts/19)
        for e in ("shy_overnight", "ief_overnight"):
            pos = np.sign(x[e]).replace(0, np.nan)
            r = (pos * x["hl_open_close"] * 100).dropna()
            rows.append({"signal_window": kind, "y": "trade: hl_open_close x sign(" + e + ")",
                         "x": "", "market_control": 0, "se": "iid",
                         "slope": r.mean(), "t": r.mean() / r.std(ddof=1) * np.sqrt(len(r)),
                         "r2": np.nan, "n": len(r)})
    return pd.DataFrame(rows)


def part2c(c: Ctx) -> None:
    pr = Payroll()
    c.payroll = pr
    reg = payroll_regressions(pr, controls=False)
    x = pr.panels["expanding"].reset_index()
    cols = ["date", "signal_meeting", "d2y_bp", "hl_close_close", "hl_overnight",
            "hl_open_close", "mkt_close_close", "mkt_overnight", "mkt_open_close",
            "shy_overnight", "ief_overnight"]
    write(x[cols], "payroll_days.csv")
    write(reg, "payroll_regressions.csv")
    g = reg.set_index(["signal_window", "y", "x", "se"])
    check("2c", "payroll days (n)", 193, g.loc[("expanding", "hl_close_close", "d2y_bp",
                                                "nonrobust"), "n"], 0)
    check("2c", "close-close hi-lo on d2y: t", -2.9,
          g.loc[("expanding", "hl_close_close", "d2y_bp", "nonrobust"), "t"], 0.05)
    for kind, lv in (("roll8", -2.7), ("roll16", -3.3), ("ewm8", -3.2)):
        check("2c", f"close-close hi-lo on d2y: t, {kind} window", lv,
              g.loc[(kind, "hl_close_close", "d2y_bp", "nonrobust"), "t"], 0.05)
    check("2c", "overnight hi-lo on IEF overnight: t (HC1)", 4.2,
          g.loc[("expanding", "hl_overnight", "ief_overnight", "HC1"), "t"], 0.05)
    check("2c", "open-close hi-lo on IEF overnight: t (HC1), ledger", 0.5,
          g.loc[("expanding", "hl_open_close", "ief_overnight", "HC1"), "t"], 0.05)
    tr = reg[(reg["signal_window"] == "expanding")
             & (reg["y"] == "trade: hl_open_close x sign(ief_overnight)")]
    check("2c", "open-close trade on sign(IEF overnight): t, knowledge base", 0.3,
          tr["t"].iloc[0], 0.05)


# ---------------------------------------------------------------- part 3: event panels

PANEL_H = {"cum_0c": hr.CLOSE0, "cum_d1": 1, "cum_d5": 5, "cum_d20": 20}


def beta_inputs(c: Ctx) -> None:
    """The stock panel of `make beta` (scripts/21), with the characteristic deciles added."""
    if hasattr(c, "bd"):
        return
    s, d, rm = beta.load()
    m = c.monthly[["permno", "month", "bm_dec", "op_dec", "lev_dec"]]
    d = d.merge(m, on=["permno", "month"], how="left")
    c.bs, c.bd, c.brm = s, d, rm


def panel_cum(c: Ctx, d: pd.DataFrame, port: str) -> pd.DataFrame:
    """VW cumulative returns from the pre-announcement midpoint, same stocks and weights as
    the 40-minute panel of scripts/21 (non-micro, ex financials/utilities, ME at the last
    pre-meeting close). Index (date, port), columns PANEL_H."""
    mem = d.dropna(subset=[port])[["permno", "date", port, "me"]]
    st = c.stock[c.stock["h"].isin(PANEL_H.values())]
    x = st.merge(mem, left_on=["permno", "event"], right_on=["permno", "date"])
    x = x.dropna(subset=["cum"])
    x["w"] = x["cum"] * x["me"]
    g = x.groupby(["date", port, "h"])
    out = (g["w"].sum() / g["me"].sum()).unstack("h")
    return out.rename(columns={v: k for k, v in PANEL_H.items()})[list(PANEL_H)]


def portfolio_events(c: Ctx, d: pd.DataFrame, port: str, label: str) -> pd.DataFrame:
    P = beta.portfolio_panel(d, port)
    x = d.dropna(subset=[port])
    n = x.groupby(["date", port]).size().rename("n_stocks")
    nk = x[x["kept"]].groupby(["date", port]).size().rename("n_kept")
    nkb = x[x["kept_blume"]].groupby(["date", port]).size().rename("n_kept_blume")
    cols = {"ret": "ret_40m", "beta": "beta_prior_year", "chen": "chen_d",
            "chen_blume": "chen_d_blume", "kept": "share_kept"}
    out = pd.concat({v: P[k].stack() for k, v in cols.items()}, axis=1)
    out.index.names = ["date", port]
    out = out.join([n, nk, nkb]).join(panel_cum(c, d, port))
    out = out.reset_index().rename(columns={port: label})
    out[label] = out[label].astype(int)
    out[["n_kept", "n_kept_blume"]] = out[["n_kept", "n_kept_blume"]].fillna(0).astype(int)
    return out


def realized_betas(c: Ctx, d: pd.DataFrame, port: str, window: int = 60) -> pd.Series:
    """Per meeting and portfolio: slope of the portfolio's daily VW return (members and ME
    weights fixed at the meeting) on the market (French Mkt-RF + RF) over the next `window`
    trading days excluding FOMC day 0s (the per-meeting version of scripts/21's
    ordinary_day_betas, which stacks all meetings)."""
    s = c.bs
    f = french.load_factors()
    mkt = (f["Mkt_RF"] + f["RF"]).rename("mkt")
    years = range(s.index.min().year, s.index.max().year + 2)
    daily = pd.concat([pd.read_parquet(raw_dir("crsp") / f"dsf_{y}.parquet",
                                       columns=["permno", "date", "ret"])
                       for y in years if (raw_dir("crsp") / f"dsf_{y}.parquet").exists()])
    daily["date"] = pd.to_datetime(daily["date"])
    daily["ret"] = pd.to_numeric(daily["ret"], errors="coerce")
    daily = daily.dropna(subset=["ret"])
    days = pd.DatetimeIndex(sorted(daily["date"].unique()))
    days = days[~days.isin(s.index)]
    daily = daily.set_index("date").sort_index()
    out = {}
    for t, g in d.dropna(subset=[port]).groupby("date"):
        if t not in s.index:
            continue
        i = days.searchsorted(t)
        win = days[i: i + window]
        if len(win) < window:
            continue
        x = daily.loc[win[0]: win[-1]].reset_index().merge(g[["permno", port, "me"]],
                                                           on="permno")
        x["w"] = x["ret"] * x["me"]
        gg = x.groupby(["date", port])
        R = (gg["w"].sum() / gg["me"].sum()).unstack()
        m = mkt.reindex(R.index)
        for p in R.columns:
            ok = R[p].notna() & m.notna()
            out[(t, p)] = np.polyfit(m[ok], R[p][ok], 1)[0]
    return pd.Series(out, name="beta_realized_60d").rename_axis(["date", port])


def part3(c: Ctx) -> None:
    s = c.s
    beta_inputs(c)
    meet = taq.fomc_meetings().set_index("day0")
    x = pd.read_excel(raw_dir("sffed") / "monetary_policy_surprises.xlsx",
                      sheet_name="FOMC (update 2023)")
    x["date"] = pd.to_datetime(x["Date"]).dt.normalize()
    x = x.drop_duplicates("date").set_index("date")
    mdate = meet["date"].reindex(s.index)
    ch = chen.load("all")
    chen47 = pd.to_datetime(ch["eventdate"]).dt.normalize().unique()
    rep = pd.to_datetime(pd.read_parquet(PROCESSED / "chen_exact_D.parquet")["date"]).unique()
    vd = pd.read_csv(RESULTS / "tables" / "var_denominator_events.csv", index_col=0,
                     parse_dates=True)
    y2 = fred.load(("DGS2",))[["DGS2"]].dropna()
    y2.index = pd.to_datetime(y2.index)
    dy = hr.level_changes_from(y2, c.win, base_offset=-1)["DGS2"] * 100  # bp
    hour = meet["hour"].reindex(s.index)
    ev = pd.DataFrame({
        "date": s.index, "meeting_date": mdate.to_numpy(),
        "release_time_et": [f"{int(h):02d}:{round(60 * (h % 1)):02d}" for h in hour],
        "mps": s.to_numpy(),
        "ed1": pd.to_numeric(x["ED1"], errors="coerce").reindex(mdate).to_numpy(),
        "ff1": pd.to_numeric(x["FF1"], errors="coerce").reindex(mdate).to_numpy(),
        "chen47": mdate.isin(chen47).astype(int).to_numpy(),
        "rep25": s.index.isin(rep).astype(int),
        "zlb": pdur.is_zlb(s.index).astype(int).to_numpy(),
        "mkt_ret_40m": c.mkt.xs(0, level="h").reindex(s.index).to_numpy(),
        "mkt_ret_40m_ext": c.brm.reindex(s.index).to_numpy(),
    })
    for h in [hr.CLOSE0] + list(range(1, MAXH + 1)):
        col = "mkt_cum_0c" if h == hr.CLOSE0 else f"mkt_cum_d{h}"
        ev[col] = c.mkt.xs(h, level="h").reindex(s.index).to_numpy()
    for h in (0, 1, 5, 20):
        ev[f"d2y_bp_d{h}"] = dy.xs(h, level="h").reindex(s.index).to_numpy()
    ev["chen_der_m_implied"] = vd["X"].reindex(s.index).to_numpy()
    ev["chen_drf_table_a1"] = vd["dRf_tableA1"].reindex(s.index).to_numpy()
    ev["n_stocks_40m"] = c.ev.groupby("date").size().reindex(s.index).to_numpy()
    ev["n_stocks_chen"] = c.dd.groupby("date").size().reindex(s.index).to_numpy()
    ev["n_kept_chen"] = c.kept.groupby("date").size().reindex(s.index).to_numpy()
    write(ev, "events.csv")

    # checks: market horizon durations and drift from the exported columns
    e = ev.set_index("date")
    X = sm.add_constant(-e["mps"] * SCALE)
    r0 = sm.OLS(e["mkt_ret_40m"], X).fit(cov_type="HC1")
    r20 = sm.OLS(e["mkt_cum_d20"], X, missing="drop").fit(cov_type="HC1")
    check("3a", "market D(0)", 5.16, r0.params.iloc[1], 0.005)
    check("3a", "market D(0) se", 0.85, r0.bse.iloc[1], 0.005)
    check("3a", "market D(0) R2", 0.30, r0.rsquared, 0.005)
    check("3a", "market D(20)", 13.35, r20.params.iloc[1], 0.005)
    check("3a", "market D(20) se", 7.88, r20.bse.iloc[1], 0.005)
    cum = e[["mkt_ret_40m", "mkt_cum_d20"]].rename(columns={"mkt_ret_40m": 0,
                                                             "mkt_cum_d20": 20}).stack()
    cum.index.names = ["event", "h"]
    bd = bootstrap_drift(cum, s, 0, 20, 999, scale=SCALE)
    check("3a", "market drift D(20)-D(0)", 8.2, bd["drift"], 0.05)
    check("3a", "drift 95% CI low", -4.6, bd["lo"], 0.05)
    check("3a", "drift 95% CI high", 24.1, bd["hi"], 0.05)

    # industries
    d = c.bd
    ie = portfolio_events(c, d, "ind49", "ind49")
    ie.insert(2, "industry", ie["ind49"].map(c.names))
    write(ie, "industry_events.csv")
    loc = pd.read_csv(RESULTS / "tables" / "ext_beta_industries.csv").set_index("ind49")
    loc.index = loc.index.astype(int)
    M = panel_measures(ie, "ind49", e, loc.index)
    for col in ("b", "dctrl", "gamma", "chen", "beta"):
        diff = (M[col] - loc[col]).abs().max()
        check("3b", f"industries: max |{col} - ext_beta_industries.{col}| (40 industries)", 0,
              diff, 0.005, "within 0.005 years; see README on the rebuilt Chen D cache")
    xg = M.drop(index=[beta.GOLD])
    for a, b_, lv in (("chen", "beta", -0.56), ("b", "beta", 0.83), ("dctrl", "beta", -0.01),
                      ("chen", "dctrl", 0.45)):
        check("3b", f"corr({a}, {b_}) ex Gold, 39 industries", lv, xg[a].corr(xg[b_]), 0.005)

    # beta deciles (+ realized 60-day betas) and characteristic deciles
    be = portfolio_events(c, d, "beta_dec", "beta_decile")
    rb = realized_betas(c, d, "beta_dec").rename_axis(["date", "beta_decile"]).reset_index()
    be = be.merge(rb, on=["date", "beta_decile"], how="left")
    write(be, "beta_decile_events.csv")
    locb = pd.read_csv(RESULTS / "tables" / "ext_beta_deciles.csv").set_index("beta_dec")
    Mb = panel_measures(be, "beta_decile", e, locb.index)
    for col in ("b", "dctrl", "gamma", "chen"):
        check("3c", f"beta deciles: max |{col} - ext_beta_deciles.{col}|", 0,
              (Mb[col] - locb[col]).abs().max(), 0.005,
              "within 0.005 years; see README on the rebuilt Chen D cache")
    parts = []
    for port, lab in (("size_dec", "size"), ("bm_dec", "bm"), ("op_dec", "profitability"),
                      ("lev_dec", "leverage")):
        z = portfolio_events(c, d[d[port].notna()], port, "decile")
        z.insert(1, "sort", lab)
        parts.append(z)
    write(pd.concat(parts, ignore_index=True), "char_decile_events.csv")


def panel_measures(panel: pd.DataFrame, port: str, e: pd.DataFrame, keep) -> pd.DataFrame:
    """b, dctrl, gamma, chen, beta per portfolio from an exported panel (as scripts/21)."""
    rows = {}
    for p, g in panel.groupby(port):
        if p not in keep:
            continue
        g = g.set_index("date").reindex(e.index)
        y = g["ret_40m"]
        ok = y.notna()
        sv, mv = e["mps"][ok] * SCALE, e["mkt_ret_40m_ext"][ok]
        b = -np.polyfit(sv, y[ok], 1)[0]
        cf = np.linalg.lstsq(np.column_stack([np.ones(ok.sum()), sv, mv]), y[ok], rcond=None)[0]
        rows[p] = {"b": b, "dctrl": -cf[1], "gamma": cf[2], "chen": g["chen_d"].mean(),
                   "beta": g["beta_prior_year"].mean()}
    return pd.DataFrame(rows).T


# ---------------------------------------------------------------- part 5 (post-freeze, new)

N_PERM = 5000
N_BOOT5 = 1000
SEED5 = 20261212


def _t_cols(Y: np.ndarray, X: np.ndarray, j: int) -> np.ndarray:
    """HC1 t-stat of coefficient j for each column of Y on X (X has a constant)."""
    T, k = X.shape
    XtXi = np.linalg.inv(X.T @ X)
    B = XtXi @ X.T @ Y
    E = Y - X @ B
    a = (XtXi @ X.T)[j]  # row giving coefficient j
    var = (a[:, None] ** 2 * E**2).sum(axis=0) * T / (T - k)
    return B[j] / np.sqrt(var)


def part5_equal_dctrl(c: Ctx) -> pd.DataFrame:
    """H0: the market-controlled duration is the same for all 39 industries ex Gold.

    y_pt = r_pt - mean_q r_qt (deviation from the cross-industry mean), on meetings where all
    39 have a 40-minute return. Unrestricted: y_pt = a_p + c_p s_t + g_p rm_t + e. H0: c_p = 0
    for all p. Statistic: sum over industries of the squared HC1 t of c_p. Null distribution:
    Freedman-Lane permutation (residuals of the restricted model y = a + g rm + e, permuted
    across meetings jointly for all industries, 5,000 draws). For comparison, the same
    statistic for the plain regression duration (no rm), with s permuted as in the M3 test.
    """
    beta_inputs(c)
    s, d, rm = c.bs, c.bd, c.brm
    P = beta.portfolio_panel(d, "ind49")
    loc = pd.read_csv(RESULTS / "tables" / "ext_beta_industries.csv")["ind49"].astype(int)
    keep = [p for p in loc if p != beta.GOLD]
    R = P["ret"].reindex(columns=keep).reindex(s.index).dropna(how="any")
    Y = R.sub(R.mean(axis=1), axis=0).to_numpy(float)
    sv = s.reindex(R.index).to_numpy(float) * SCALE
    mv = rm.reindex(R.index).to_numpy(float)
    one = np.ones(len(R))
    rng = np.random.default_rng(SEED5)
    rows = []
    # market-controlled (Freedman-Lane)
    Xu = np.column_stack([one, sv, mv])
    Xr = np.column_stack([one, mv])
    stat = float((_t_cols(Y, Xu, 1) ** 2).sum())
    fit = Xr @ np.linalg.lstsq(Xr, Y, rcond=None)[0]
    res = Y - fit
    null = np.array([(_t_cols(fit + res[rng.permutation(len(R))], Xu, 1) ** 2).sum()
                     for _ in range(N_PERM)])
    rows.append({"test": "equal market-controlled duration (dctrl), 39 industries ex Gold",
                 "method": "Freedman-Lane permutation of restricted-model residuals",
                 "stat_sum_t2": stat, "industries": Y.shape[1], "meetings": len(R),
                 "null_mean": null.mean(), "null_95pct": np.quantile(null, 0.95),
                 "p_perm": (1 + (null >= stat).sum()) / (1 + N_PERM), "draws": N_PERM})
    # plain regression duration, same industries and meetings (s permuted, as in M3)
    Xp = np.column_stack([one, sv])
    stat_b = float((_t_cols(Y, Xp, 1) ** 2).sum())
    null_b = np.array([(_t_cols(Y, np.column_stack([one, rng.permutation(sv)]), 1) ** 2).sum()
                       for _ in range(N_PERM)])
    rows.append({"test": "equal plain regression duration (b), same 39 industries and meetings",
                 "method": "permutation of the surprise across meetings (M3 design)",
                 "stat_sum_t2": stat_b, "industries": Y.shape[1], "meetings": len(R),
                 "null_mean": null_b.mean(), "null_95pct": np.quantile(null_b, 0.95),
                 "p_perm": (1 + (null_b >= stat_b).sum()) / (1 + N_PERM), "draws": N_PERM})
    return pd.DataFrame(rows)


def realtime_ctrl(r0: pd.DataFrame, s: pd.Series, rm: pd.Series,
                  min_past: int = ce.MIN_PAST) -> dict:
    """Real-time market-controlled duration: -coef on s of r on [1, s, rm], earlier meetings."""
    out = {}
    s = s.sort_index()
    for i, t in enumerate(s.index):
        if i < min_past:
            continue
        past = s.index[:i]
        R = r0.reindex(past)
        X = np.column_stack([np.ones(i), s[past].to_numpy() * SCALE, rm.reindex(past).to_numpy()])
        D = {}
        for p in R.columns:
            y = R[p].to_numpy(float)
            ok = ~np.isnan(y) & ~np.isnan(X).any(axis=1)
            if ok.sum() >= min_past:
                D[p] = -np.linalg.lstsq(X[ok], y[ok], rcond=None)[0][1]
        out[t] = pd.Series(D)
    return out


def part5_sorts(c: Ctx) -> tuple[pd.DataFrame, pd.DataFrame]:
    beta_inputs(c)
    dd = c.dd.copy()
    bb = beta.BLUME_A + beta.BLUME_B * dd["beta"]
    with np.errstate(divide="ignore", invalid="ignore"):
        dd["D"] = beta.SCALE_40MIN * -dd["ret"] / -(bb * dd["der_m"] + (1 - bb) * dd["drf"])
    kb = dd[dd["D"].between(beta.LO, beta.HI) & ~dd["micro"].fillna(True).astype(bool)]
    peb = cp.per_event(kb, c.ind, "ind49")["vw"].unstack("port").sort_index()
    peb.columns = peb.columns.astype(int)
    rm = c.brm.reindex(c.s.index)
    sorts = {**c.sorts, "chen_blume": ce.realtime_mean(peb),
             "market_controlled": realtime_ctrl(c.r0, c.s, rm)}
    rows, rets = [], []
    for name, srt in sorts.items():
        L = ce.legs(srt)
        hi, lo = trade.legs_cumulative(c.icum, L)
        for h in HOLDS:
            sp = trade.window_return(hi, hr.CLOSE0, h) - trade.window_return(lo, hr.CLOSE0, h)
            r = (c.pos.reindex(sp.index) * sp).dropna()
            f = c.fac.xs(h, level="h").reindex(r.index)
            st = trade.stats(r, f[FACTORS])
            se_a = st["alpha %"] / st["alpha t"] / 100
            rows.append({"sort": name, "hold_days": h, **st, "MDE alpha %": 100 * mde(se_a),
                         "first trade": r.index.min().date(),
                         "status": "locked (M5)" if name in c.sorts else "post-freeze, new"})
            rets.append(pd.DataFrame({"sort": name, "date": r.index, "hold_days": h,
                                      "ret_trade": r.to_numpy()}))
        if name in ("chen_blume", "market_controlled"):
            ag = ce.rank_agreement(sorts["chen"], srt).mean()
            rows[-1]["mean rank corr with Chen sort"] = ag
            rows[-2]["mean rank corr with Chen sort"] = ag
    return pd.DataFrame(rows), pd.concat(rets, ignore_index=True)


def part5_bands(c: Ctx) -> pd.DataFrame:
    """Market D(h), h = 0 (40 min), 0c, 1..20, with HC1 se and meeting-bootstrap percentile
    bands (1,000 draws), plus the drift D(h) - D(0) and its band."""
    s = c.s
    hs = [0, hr.CLOSE0] + list(range(1, MAXH + 1))
    Y = np.column_stack([c.mkt.xs(h, level="h").reindex(s.index).to_numpy() for h in hs])
    x = -s.to_numpy(float) * SCALE
    ok = ~np.isnan(Y).any(axis=1)
    Y, x = Y[ok], x[ok]

    def slopes(i):
        xc = x[i] - x[i].mean()
        return xc @ (Y[i] - Y[i].mean(axis=0)) / (xc @ xc)

    rng = np.random.default_rng(SEED5)
    n = len(x)
    D = slopes(np.arange(n))
    draws = np.array([slopes(rng.integers(0, n, n)) for _ in range(N_BOOT5)])
    hc = [horizon_durations(c.mkt.xs(h, level="h", drop_level=False), s, None, None, SCALE)
          for h in hs]
    rows = []
    for j, h in enumerate(hs):
        dr = draws[:, j] - draws[:, 0]
        rows.append({"h": "0c" if h == hr.CLOSE0 else str(h), "D": D[j],
                     "se_hc1": float(hc[j]["se"].iloc[0]),
                     "boot_lo95": np.percentile(draws[:, j], 2.5),
                     "boot_hi95": np.percentile(draws[:, j], 97.5),
                     "boot_se": draws[:, j].std(ddof=1),
                     "drift_vs_D0": D[j] - D[0], "drift_lo95": np.percentile(dr, 2.5),
                     "drift_hi95": np.percentile(dr, 97.5), "meetings": n})
    return pd.DataFrame(rows)


def part5(c: Ctx) -> None:
    eq = part5_equal_dctrl(c)
    write(eq, "post_freeze_equal_dctrl_test.csv")
    tab, rets = part5_sorts(c)
    write(tab, "post_freeze_trade_sorts.csv")
    write(rets, "post_freeze_trade_sorts_returns.csv")
    if not hasattr(c, "payroll"):
        c.payroll = Payroll()
    reg = payroll_regressions(c.payroll, controls=True)
    write(reg[reg["market_control"] == 1], "post_freeze_payroll_market_control.csv")
    write(part5_bands(c), "post_freeze_market_horizon_bands.csv")


def part2(c: Ctx) -> None:
    part2a(c)
    part2b(c)
    part2c(c)


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", nargs="*", default=["1", "2", "3", "5"])
    parts = ap.parse_args().part
    c = Ctx()
    for p in parts:
        globals()[f"part{p}"](c)
    OUT.mkdir(parents=True, exist_ok=True)
    ck = pd.DataFrame(CHECKS)
    prev = OUT / "checks.csv"
    if prev.exists() and set(parts) != {"1", "2", "3", "5"}:
        old = pd.read_csv(prev, dtype=str)
        ck = pd.concat([old[~old["part"].isin(parts)], ck.astype(str)], ignore_index=True)
    ck.sort_values("part", kind="stable").to_csv(prev, index=False)
    print(ck.to_string())


if __name__ == "__main__":
    main()
