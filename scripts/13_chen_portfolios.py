"""Main replication: Chen's estimator aggregated to portfolios, ours vs his posted estimates.

Usage: python scripts/13_chen_portfolios.py   (or `make chenports`)
Needs data/processed/chen_exact_D.parquet (`python scripts/07_chen_exact.py`), Chen's files,
CRSP daily 2003-2016, Compustat + CCM, French files, and results/tables/
m3_portfolio_durations.csv (`make portfolios`) for the regression backstop.
Writes results/tables/m2_chen_portfolios.md, m2_chen_portfolios.csv and
results/figures/m2_chen_portfolios.png, m2_chen_backstop.png.

Main comparison: our Chen-exact stock estimates vs his posted table2 estimates, same 25
announcements (2004-2016, those with Millisecond TAQ), each value-weighted into the same
portfolios (`fomcdur.replication.chen_portfolios`). Backstop: our portfolio-regression
durations (40-min TAQ returns on MPS, 162 meetings 2003-2023, M3) vs his aggregated estimates.
"""

from __future__ import annotations

from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fomcdur.clean.characteristics import compustat_characteristics, link_to_permno
from fomcdur.config import PROCESSED, RESULTS, raw_dir
from fomcdur.data import chen, french
from fomcdur.extension import portfolio_durations as pdur
from fomcdur.replication import chen_compare as cc
from fomcdur.replication import chen_portfolios as cp

SORTS = {"FF49 industry": "ind49", "Size": "size_dec", "Book-to-market": "bm_dec",
         "Profitability": "op_dec", "Leverage": "lev_dec"}
M3_SORT = {"FF49 industry": "FF49 industry", "Size": "Size (ME)",
           "Book-to-market": "Book-to-market", "Profitability": "Operating profitability",
           "Leverage": "Leverage"}
OURS, HIS = "#1f5fa8", "#c2571a"


def monthly_panel(days: pd.DatetimeIndex) -> pd.DataFrame:
    years = list(range(days.min().year - 1, days.max().year + 1))
    monthly, _ = cc.load_panels(days, years)
    funda = pd.read_parquet(raw_dir("compustat") / "funda.parquet")
    link = pd.read_parquet(raw_dir("compustat") / "ccm_link.parquet")
    monthly = pdur.add_characteristics(monthly,
                                       link_to_permno(compustat_characteristics(funda), link))
    finutil = cc.is_fin_util(monthly["siccd"])
    monthly["ind49"] = french.assign_ff49(monthly["siccd"]).astype(float)
    monthly.loc[finutil, "ind49"] = np.nan
    monthly["size_dec"] = cc.add_size_decile(monthly, french.load_me_breakpoints())
    monthly.loc[finutil, "size_dec"] = np.nan
    return pdur.add_deciles(monthly, {"bm_dec": "bm", "op_dec": "op_prof",
                                      "lev_dec": "leverage"}, exclude=finutil)


def load_estimates() -> dict[str, pd.DataFrame]:
    """Stock-level inputs, each [permno, date, D] (beta: D = the stock's beta).

    ours / his: ex microcaps (his table2), same announcements; ours_micro / his_micro: incl.
    microcaps (his 'all' file); his47: table2 on all his announcements; beta: our betas, ex
    microcaps, before the trim; match: stock-level outer merge (ours kept vs his 'all')."""
    dd = pd.read_parquet(PROCESSED / "chen_exact_D.parquet")
    dd["D"] = dd["D"].astype(float)
    kept = dd[dd["kept"].fillna(False).astype(bool)]
    events = pd.DatetimeIndex(sorted(dd["date"].unique()))

    def his(which: str) -> pd.DataFrame:
        h = chen.load(which)
        h["date"] = cc._sas_date(h["eventdate"])
        h["permno"] = h["permno"].astype("int64")
        return h.rename(columns={"duration": "D"})[["permno", "date", "D"]].dropna()

    t2, allf = his("table2"), his("all")
    allf = allf[allf["date"].isin(events)]
    cols = ["permno", "date", "D"]
    match = kept[cols].merge(allf, on=["permno", "date"], how="outer",
                             suffixes=("_ours", "_his"), indicator=True)
    nomicro = dd[~dd["micro"].astype(bool)]
    return {"ours": kept[~kept["micro"].astype(bool)][cols],
            "his": t2[t2["date"].isin(events)], "his47": t2,
            "ours_micro": kept[cols], "his_micro": allf,
            "beta": nomicro.assign(D=nomicro["beta"])[cols], "match": match}


def stock_level(m: pd.DataFrame) -> dict:
    both = m[m["_merge"] == "both"]
    return {"his stock-events": int((m["_merge"] != "left_only").sum()),
            "ours kept": int((m["_merge"] != "right_only").sum()),
            "matched": len(both),
            "share of his matched": len(both) / (m["_merge"] != "left_only").sum(),
            "corr log D": np.log(both["D_ours"]).corr(np.log(both["D_his"])),
            "Spearman": both["D_ours"].rank().corr(both["D_his"].rank())}


def scatter_industries(ax, x, y, names, xlabel, ylabel, diag=True, label_n=4,
                       text_at=(0.03, 0.97, "left")):
    xy = pd.concat([x.rename("x"), y.rename("y")], axis=1, join="inner").dropna()
    ax.scatter(xy["x"], xy["y"], s=70, color=OURS, alpha=0.8, edgecolor="white", lw=0.8)
    lo = min(xy.min()) - 2
    hi = max(xy.max()) + 2
    if diag:
        ax.plot([lo, hi], [lo, hi], color="0.45", lw=1.5, ls="--")
        ax.text(hi, hi, " 45°", fontsize=15, color="0.45", va="bottom", ha="right")
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
    b = np.polyfit(xy["x"], xy["y"], 1)
    xs = np.linspace(xy["x"].min(), xy["x"].max(), 10)
    ax.plot(xs, np.polyval(b, xs), color=OURS, lw=2)
    resid = (xy["y"] - np.polyval(b, xy["x"])).abs().nlargest(label_n).index
    for p in resid:
        ax.annotate(names.get(int(p), str(p)), (xy.loc[p, "x"], xy.loc[p, "y"]),
                    xytext=(6, 4), textcoords="offset points", fontsize=14, color="0.25")
    r = xy["x"].corr(xy["y"])
    rs = xy["x"].rank().corr(xy["y"].rank())
    ax.text(text_at[0], text_at[1], f"corr {r:.2f}\nrank corr {rs:.2f}\n{len(xy)} industries",
            transform=ax.transAxes, va="top", ha=text_at[2], fontsize=16)
    ax.set_xlabel(xlabel, fontsize=16)
    ax.set_ylabel(ylabel, fontsize=16)


def decile_panel(ax, ours: pd.DataFrame, his: pd.DataFrame, title: str, lo_hi: tuple):
    d = [i for i in range(1, 11) if i in ours.index and i in his.index]
    # No error bars: the across-announcement se (~8 years) is mostly a common level shift
    # shared by all deciles, so it would overstate the noise in the decile profile.
    ax.plot(d, ours.loc[d, "vw"], color=OURS, lw=3.5, marker="o", ms=9, label="Ours")
    ax.plot(d, his.loc[d, "vw"], color=HIS, lw=3.5, marker="s", ms=9, ls="--", label="Chen")
    ax.set_xticks(range(1, 11))
    ax.set_xticklabels([f"1\n{lo_hi[0]}"] + [str(i) for i in range(2, 10)]
                       + [f"10\n{lo_hi[1]}"], fontsize=14)
    ax.set_xlim(0.5, 10.5)
    r = ours.loc[d, "vw"].corr(his.loc[d, "vw"])
    rs = ours.loc[d, "vw"].rank().corr(his.loc[d, "vw"].rank())
    ax.set_title(f"{title} deciles\ncorr {r:.2f}, rank corr {rs:.2f}", fontsize=17)


COMPARE = {  # label: (series a, series b); every row reports corr(a, b) and mean(a - b)
    "Ours vs Chen (VW)": ("ours", "his", "vw"),
    "Ours vs Chen (EW)": ("ours", "his", "ew"),
    "Ours vs Chen, incl. microcaps (VW)": ("ours_micro", "his_micro", "vw"),
    "Chen, 25 vs all 47 announcements (VW)": ("his", "his47", "vw"),
    "Backstop: regression vs Chen (VW)": ("reg", "his", "vw"),
    "Backstop: regression vs ours (VW)": ("reg", "ours", "vw"),
    "Portfolio beta vs Chen (VW)": ("beta", "his", "vw"),
    "Portfolio beta vs regression": ("beta", "reg", "vw"),
}


def main() -> None:
    est = load_estimates()
    events = pd.DatetimeIndex(sorted(est["ours"]["date"].unique()))
    monthly = monthly_panel(pd.DatetimeIndex(sorted(set(est["his47"]["date"]))))
    names = french.load_siccodes49().drop_duplicates("ind49").set_index("ind49")["ind_name"]
    m3 = pd.read_csv(RESULTS / "tables" / "m3_portfolio_durations.csv")
    m3 = m3[m3["sample"] == "all"]

    sl = stock_level(est["match"])
    out = ["# Main replication: Chen's estimator aggregated to portfolios",
           (f"\nGenerated {date.today()}. Ours = our Chen-exact stock estimates (calibrated "
           "dER_M, [1, 300] trim, ex microcaps); Chen = his posted table2 estimates on the "
           f"same {len(events)} announcements ({events.min():%Y-%m} to {events.max():%Y-%m}, "
           "those with Millisecond TAQ). Both value-weighted (VW) or equal-weighted (EW) "
           "within each announcement and portfolio (portfolios formed at the prior month end, "
           "ex financials and utilities, at least 5 stocks), then averaged across "
           "announcements; se = across-announcement standard error. 'incl. microcaps' uses "
           "all our kept estimates and his unfiltered file. Backstop = our M3 portfolio "
           "regression (40-min returns on MPS x 0.01, 162 meetings 2003-2023). Portfolio "
           "beta = VW mean of our stock betas (Chen's beta method), same announcements."),
           "\n## Stock level (restated from M2)\n",
           (f"Of his {sl['his stock-events']:,} stock-events on these announcements, ours "
           f"recover {sl['matched']:,} ({sl['share of his matched']:.0%}); stock-by-stock "
           f"correlation of log D {sl['corr log D']:.2f}, Spearman {sl['Spearman']:.2f}.")]

    rows, tabs, store = [], [], {}
    for title, col in SORTS.items():
        S_ = {k: cp.summarize(cp.per_event(est[k], monthly, col))
              for k in ("ours", "his", "his47", "ours_micro", "his_micro", "beta")}
        reg = (m3[(m3["sort"] == M3_SORT[title]) & (m3["portfolio"] != "10-1")]
               .assign(port=lambda x: x["portfolio"].astype(float).astype(int))
               .set_index("port")["D"])
        S_["reg"] = pd.DataFrame({"vw": reg, "ew": reg})
        store[title] = S_
        for lab, (ka, kb, w) in COMPARE.items():
            rows.append({"portfolios": title, "comparison": lab,
                         **cp.agreement(S_[ka][w], S_[kb][w])})
        t = pd.DataFrame({"ours VW": S_["ours"]["vw"], "se": S_["ours"]["vw_se"],
                          "Chen VW": S_["his"]["vw"], "se ": S_["his"]["vw_se"],
                          "ours EW": S_["ours"]["ew"], "Chen EW": S_["his"]["ew"],
                          "ours incl. micro": S_["ours_micro"]["vw"],
                          "Chen incl. micro": S_["his_micro"]["vw"],
                          "regression D": reg, "beta": S_["beta"]["vw"],
                          "stocks (ours)": S_["ours"]["n_stocks"],
                          "stocks (Chen)": S_["his"]["n_stocks"]})
        if col == "ind49":
            t = t.dropna(subset=["ours VW", "Chen VW"])
            t.insert(0, "industry", [names.get(int(p), "") for p in t.index])
            t = t.sort_values("Chen VW", ascending=False)
        else:
            t = t.reindex(range(1, 11)).astype(float)
            t.loc["10-1"] = t.loc[10] - t.loc[1]
            t.loc["10-1", ["se", "se ", "stocks (ours)", "stocks (Chen)"]] = np.nan
        tabs.append((title, t))
        long = t.drop(columns=[c for c in ["industry"] if c in t]).reset_index(names="portfolio")
        long.insert(0, "sort", title)
        store[title + "_long"] = long

    # Pooled across all portfolios, demeaned within sort (removes level differences by sort)
    for lab, (ka, kb, w) in COMPARE.items():
        xs, ys = [], []
        for title in SORTS:
            xy = pd.concat([store[title][ka][w], store[title][kb][w]], axis=1,
                           join="inner").dropna().astype(float)
            xs.append(xy.iloc[:, 0] - xy.iloc[:, 0].mean())
            ys.append(xy.iloc[:, 1] - xy.iloc[:, 1].mean())
        rows.append({"portfolios": "All, demeaned within sort", "comparison": lab,
                     **cp.agreement(pd.concat(xs, ignore_index=True),
                                    pd.concat(ys, ignore_index=True))})
    agr = pd.DataFrame(rows)

    out.append("\n## Agreement across portfolios\n\n'gap a-b' is the mean level difference "
               "(years); 'slope a on b' is the fitted slope of the first series on the second "
               "(1 = same spread).\n")
    for lab in COMPARE:
        out.append(f"\n### {lab}\n")
        out.append(agr[agr["comparison"] == lab].drop(columns="comparison")
                   .to_markdown(index=False, floatfmt=".2f"))
    for title, t in tabs:
        out.append(f"\n## {title}\n")
        out.append(t.to_markdown(floatfmt=".1f"))

    # Figures
    RESULTS.joinpath("figures").mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 15, "axes.spines.top": False,
                         "axes.spines.right": False})
    ind = store["FF49 industry"]
    fig, axes = plt.subplots(1, 3, figsize=(19, 6.8),
                             gridspec_kw={"width_ratios": [1.25, 1, 1]})
    scatter_industries(axes[0], ind["his"]["vw"], ind["ours"]["vw"], names,
                       "Chen's posted estimates (years)", "Our Chen-exact estimates (years)")
    axes[0].set_title("Industries (VW)", fontsize=17)
    size, bm = store["Size"], store["Book-to-market"]
    decile_panel(axes[1], size["ours_micro"], size["his_micro"], "Size (incl. microcaps)",
                 ("small", "big"))
    decile_panel(axes[2], bm["ours"], bm["his"], "Book-to-market", ("growth", "value"))
    for ax in axes[1:]:
        ax.set_ylabel("Duration (years, VW)", fontsize=16)
    axes[1].legend(fontsize=16, frameon=False, loc="upper right")
    fig.suptitle(f"Same estimator, same portfolios: ours vs Chen's posted estimates "
                 f"({len(events)} FOMC announcements, 2004-2016)", fontsize=19)
    fig.tight_layout()
    fig.savefig(RESULTS / "figures" / "m2_chen_portfolios.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(16, 6.8))
    scatter_industries(axes[0], ind["his"]["vw"], ind["reg"]["vw"], names,
                       "Chen's posted estimates (years)", "Our regression duration (years)",
                       diag=False)
    axes[0].set_title("Regression vs Chen, industries", fontsize=17)
    scatter_industries(axes[1], ind["beta"]["vw"], ind["his"]["vw"], names,
                       "Industry beta", "Chen's posted estimates (years)", diag=False,
                       text_at=(0.97, 0.97, "right"))
    axes[1].set_title("Chen's estimates fall with beta", fontsize=17)
    fig.tight_layout()
    fig.savefig(RESULTS / "figures" / "m2_chen_backstop.png", dpi=150)
    plt.close(fig)

    pd.concat([store[t + "_long"] for t in SORTS], ignore_index=True).to_csv(
        RESULTS / "tables" / "m2_chen_portfolios.csv", index=False, float_format="%.4f")
    agr.to_csv(RESULTS / "tables" / "m2_chen_agreement.csv", index=False,
               float_format="%.4f")
    path = RESULTS / "tables" / "m2_chen_portfolios.md"
    path.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
