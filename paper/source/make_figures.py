"""Figures for "Effective Equity Duration and Post-FOMC Drift".

Usage (from the repository root):
    python paper/source/make_figures.py results/tables results/exports paper/source/figures

Inputs are the result tables in results/tables, two files in results/exports
(events.csv, one row per announcement, and equity_curve.csv, the per-trade value
of the duration-sorted strategy) and paper/source/data/strategy_list.csv, the
list of 40 strategies as printed in the paper. Its column `changed` marks the
six rows that differ from results/exports/null_ledger_complete.csv and says why.
"""
import sys
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager

TABLES = Path(sys.argv[1])
EXPORTS = Path(sys.argv[2])
OUT = Path(sys.argv[3])
OUT.mkdir(parents=True, exist_ok=True)
HERE = Path(__file__).resolve().parent

# ----------------------------------------------------------------- style
# Latin Modern (the Computer Modern family used by LaTeX), if it is installed.
for folder in ("/usr/share/texmf/fonts/opentype/public/lm",
               "/usr/local/texlive/2026/texmf-dist/fonts/opentype/public/lm",
               "/usr/local/texlive/2025/texmf-dist/fonts/opentype/public/lm",
               "/usr/local/texlive/2024/texmf-dist/fonts/opentype/public/lm",
               "/Library/TeX/Root/texmf-dist/fonts/opentype/public/lm"):
    for f in sorted(Path(folder).glob("lmroman10-*.otf")) if Path(folder).is_dir() else []:
        font_manager.fontManager.addfont(str(f))

# Keep only the 10-point design size so that every figure uses the same face.
font_manager.fontManager.ttflist = [f for f in font_manager.fontManager.ttflist
                                    if not (Path(f.fname).name.startswith("lmroman")
                                            and not Path(f.fname).name.startswith("lmroman10-"))]

plt.style.use("seaborn-v0_8-whitegrid")
mpl.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Latin Modern Roman", "CMU Serif", "Computer Modern Roman", "DejaVu Serif"],
    "mathtext.fontset": "cm",
    "axes.unicode_minus": False,
    "font.size": 14,
    "axes.labelsize": 12,
    "axes.titlesize": 12,
    "legend.fontsize": 13,
    "xtick.labelsize": 13,
    "ytick.labelsize": 13,
    "axes.linewidth": 1.2,
    "lines.linewidth": 2.2,
    "lines.markersize": 4,
    "figure.dpi": 300,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
    "legend.frameon": False,
    "axes.spines.top": True,
    "axes.spines.right": True,
    "axes.spines.left": True,
    "axes.spines.bottom": True,
    "xtick.direction": "in",
    "ytick.direction": "in",
    "xtick.top": True,
    "ytick.right": True,
    "axes.edgecolor": "black",
    "axes.labelcolor": "black",
    "xtick.color": "black",
    "ytick.color": "black",
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.03,
})

# One color per measure, used in every figure (colorblind-safe Okabe-Ito hues).
BLUE, RED, GREEN, GRAY = "#0072B2", "#D55E00", "#009E73", "#555555"

FF49 = {1: "Agriculture", 2: "Food", 3: "Soft drinks", 4: "Beer", 5: "Tobacco", 6: "Recreation",
        7: "Entertainment", 8: "Publishing", 9: "Household", 10: "Apparel", 11: "Healthcare",
        12: "Medical eq.", 13: "Pharma", 14: "Chemicals", 15: "Rubber", 16: "Textiles",
        17: "Building mat.", 18: "Construction", 19: "Steel", 20: "Fabricated", 21: "Machinery",
        22: "Electrical eq.", 23: "Autos", 24: "Aerospace", 25: "Shipbuilding", 26: "Defense",
        27: "Gold", 28: "Mining", 29: "Coal", 30: "Oil and gas", 31: "Utilities", 32: "Telecom",
        33: "Personal serv.", 34: "Business serv.", 35: "Computers", 36: "Software",
        37: "Electronic eq.", 38: "Lab eq.", 39: "Paper", 40: "Containers", 41: "Transport",
        42: "Wholesale", 43: "Retail", 44: "Restaurants", 45: "Banks", 46: "Insurance",
        47: "Real estate", 48: "Trading", 49: "Other"}


def corr(a, b):
    return float(np.corrcoef(a, b)[0, 1])


def fitline(ax, x, y):
    s, i = np.polyfit(x, y, 1)
    xs = np.array([x.min(), x.max()])
    ax.plot(xs, i + s * xs, color=GRAY, linestyle="--", linewidth=1.4, zorder=2)


def label_points(ax, df, xcol, ycol, offsets):
    for _, r in df.iterrows():
        if r["name"] in offsets:
            ax.annotate(r["name"], (r[xcol], r[ycol]), xytext=offsets[r["name"]],
                        textcoords="offset points", fontsize=10.5, color="black")


# ----------------------------------------------------------------- Figure 1
# 40-minute market return against the policy surprise, one point per announcement.
ev = pd.read_csv(EXPORTS / "events.csv")
x_bp, y_pct = ev["mps"].values * 100.0, ev["mkt_ret_40m"].values * 100.0
X = np.column_stack([np.ones(len(ev)), ev["mps"].values * 0.01])
yv = ev["mkt_ret_40m"].values
coef = np.linalg.solve(X.T @ X, X.T @ yv)
res = yv - X @ coef
XtXi = np.linalg.inv(X.T @ X)
V = XtXi @ (X.T * res**2) @ X @ XtXi * len(yv) / (len(yv) - 2)      # HC1
D0, se0 = -coef[1], float(np.sqrt(V[1, 1]))
r2 = 1 - (res @ res) / ((yv - yv.mean()) @ (yv - yv.mean()))
fig, ax = plt.subplots(figsize=(5.6, 3.9))
ax.axhline(0, color="black", linewidth=0.8, zorder=1)
ax.axvline(0, color="black", linewidth=0.8, zorder=1)
ax.plot(x_bp, y_pct, "s", color=RED, ms=4.5, alpha=0.75, markeredgecolor="white", markeredgewidth=0.4, zorder=3)
xs = np.array([x_bp.min() - 1, x_bp.max() + 1])
ax.plot(xs, 100 * (coef[0] + coef[1] * xs * 1e-4), "-", color="black", linewidth=1.6, zorder=4)
ax.text(0.04, 0.06, "Slope: $D_M = %.1f$ years (s.e. %.1f)\n$R^2 = %.2f$" % (D0, se0, r2), transform=ax.transAxes,
        ha="left", va="bottom", fontsize=12)
ax.set_xlabel("Policy surprise (basis points)")
ax.set_ylabel("Market return, 40 minutes (%)")
fig.tight_layout()
fig.savefig(OUT / "fig1_market_response.pdf")
plt.close(fig)
print("Fig 1: n = %d, D_M %.2f (%.2f), R2 %.2f" % (len(ev), D0, se0, r2))

# ----------------------------------------------------------------- Figure 2
# 40-minute regression duration of the 49 industries.
m = pd.read_csv(TABLES / "m3_portfolio_durations.csv")
mkt = m[(m["sample"] == "all") & (m["portfolio"] == "MKT")].iloc[0]
d = m[(m["sample"] == "all") & (m["sort"] == "FF49 industry")].copy()
d["name"] = d["portfolio"].astype(int).map(FF49)
d = d.sort_values("D", ascending=False).reset_index(drop=True)
fig, ax = plt.subplots(figsize=(9.6, 4.2))
pos = np.arange(len(d))
ax.errorbar(pos, d["D"], yerr=1.96 * d["se"], fmt="s", ms=4.5, color=RED, ecolor=RED,
            elinewidth=1.2, capsize=0, zorder=3)
ax.axhline(mkt["D"], color="black", linestyle="--", linewidth=1.3, zorder=2)
ax.text(len(d) - 0.6, mkt["D"] + 0.35, "Market: %.1f years" % mkt["D"], ha="right", va="bottom", fontsize=12)
ax.set_xticks(pos)
ax.set_xticklabels(d["name"], rotation=90, fontsize=10)
ax.set_xlim(-0.8, len(d) - 0.2)
ax.set_ylim(0, None)
ax.set_ylabel("Duration (years)")
ax.grid(axis="x", visible=False)
ax.tick_params(axis="x", which="both", top=False)
fig.tight_layout()
fig.savefig(OUT / "fig2_industry_durations.pdf")
plt.close(fig)
print("Fig 2: n =", len(d), "market %.2f (%.2f); top %s %.1f, bottom %s %.1f" % (mkt["D"], mkt["se"], d["name"].iloc[0], d["D"].iloc[0], d["name"].iloc[-1], d["D"].iloc[-1]))

# ----------------------------------------------------------------- Figures 2-4 (market beta)
ind = pd.read_csv(TABLES / "ext_beta_industries.csv")
ind["name"] = ind["ind49"].astype(int).map(FF49)
dec = pd.read_csv(TABLES / "ext_beta_deciles.csv")
ex = ind[ind["name"] != "Gold"].copy()
assert len(ind) == 40 and len(ex) == 39

fig, axes = plt.subplots(1, 3, figsize=(11, 3.7))
panels = [("chen", "(a) Chen's duration", BLUE, "o",
           {"Food": (5, 1), "Household": (5, 2), "Soft drinks": (5, -11), "Construction": (-30, 7), "Coal": (-30, 6)}),
          ("b", "(b) Regression duration", RED, "s",
           {"Construction": (-74, -3), "Mining": (-44, 2), "Steel": (-34, 2), "Coal": (-10, -14), "Food": (5, -9)}),
          ("dctrl", "(c) Net of the market", GREEN, "^",
           {"Household": (6, -1), "Soft drinks": (-4, -14), "Construction": (-74, -3), "Autos": (6, -2),
            "Aerospace": (-62, 3), "Publishing": (6, -6)})]
for ax, (col, title, color, mk, offs) in zip(axes, panels):
    ax.scatter(ex["beta"], ex[col], s=26, color=color, marker=mk, zorder=3)
    fitline(ax, ex["beta"], ex[col])
    label_points(ax, ex, "beta", col, offs)
    ax.set_title(r"%s, $\rho = %+.2f$" % (title, corr(ex["beta"], ex[col])))
    ax.set_xlabel("Industry prior-year beta")
axes[0].set_ylabel("Duration (years)")
fig.tight_layout(w_pad=1.3)
fig.savefig(OUT / "fig3_beta_loadings.pdf")
plt.close(fig)

dd = ex.sort_values("dctrl", ascending=False).reset_index(drop=True)
tstat = dd["dctrl"] / dd["dctrl_se"]
sig = (tstat.abs() > 1.96).to_numpy()
fig, ax = plt.subplots(figsize=(9.6, 4.2))
pos = np.arange(len(dd))
ax.errorbar(pos[~sig], dd["dctrl"][~sig], yerr=1.96 * dd["dctrl_se"][~sig], fmt="^", ms=5, color=GREEN,
            ecolor=GREEN, elinewidth=1.2, capsize=0, zorder=3, label="Within 1.96 standard errors of zero")
ax.errorbar(pos[sig], dd["dctrl"][sig], yerr=1.96 * dd["dctrl_se"][sig], fmt="D", ms=4.5, color="black",
            ecolor="black", elinewidth=1.2, capsize=0, zorder=3, label="More than 1.96 standard errors from zero")
ax.axhline(0, color="black", linewidth=1.0, zorder=2)
ax.set_xticks(pos)
ax.set_xticklabels(dd["name"], rotation=90, fontsize=10.5)
ax.set_xlim(-0.8, len(dd) - 0.2)
ax.set_ylabel("Duration net of the market (years)")
ax.grid(axis="x", visible=False)
ax.tick_params(axis="x", which="both", top=False)
ax.legend(loc="upper right", fontsize=11.5, handletextpad=0.2)
fig.tight_layout()
fig.savefig(OUT / "fig4_net_of_market.pdf")
plt.close(fig)
print("Fig 4: beyond 1.96 s.e.:", ", ".join(dd["name"][sig]))

AFTER = "daily beta, 60 ordinary days after"
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.9))
lo, hi = 0.45, 2.1
a1.plot([lo, hi], [lo, hi], color=GRAY, linestyle="--", linewidth=1.4, label="45-degree line")
a1.plot(dec["beta"], dec["event_beta"], "-o", color=BLUE, ms=5, label="40-minute FOMC window")
a1.plot(dec["beta"], dec[AFTER], "-s", color=RED, ms=4.5, label="Next 60 non-FOMC days")
a1.set_xlabel("Prior-year beta")
a1.set_ylabel("Realized beta")
a1.set_title("(a) Realized and prior-year betas")
a1.legend(loc="upper left", fontsize=11.5)
a2.errorbar(dec["beta"], dec["chen"], yerr=1.96 * dec["chen_se"], fmt="-o", color=BLUE, ms=5,
            elinewidth=1.2, label="Prior-year beta (Chen)")
a2.plot(dec["beta"], dec["chen_blume"], "--D", color="black", ms=4.5, linewidth=1.6, label="Blume-adjusted beta")
a2.set_ylim(0, None)
a2.set_xlabel("Prior-year beta")
a2.set_ylabel("Chen's duration (years)")
a2.set_title("(b) Duration by beta decile")
a2.legend(loc="lower left", fontsize=11.5)
fig.tight_layout(w_pad=2.0)
fig.savefig(OUT / "fig5_beta_mechanism.pdf")
plt.close(fig)

# ----------------------------------------------------------------- Figure 6
# Market duration by horizon.
h = pd.read_csv(TABLES / "m4_horizon_durations.csv", dtype={"h": str})
h = h[(h["portfolio"] == "MKT") & (h["spec"] == "no controls")].copy()
h["x"] = h["h"].map(lambda v: 0.5 if v == "0c" else float(v))
h = h.sort_values("x")
fig, ax = plt.subplots(figsize=(5.6, 3.9))
ax.fill_between(h["x"], h["D"] - 1.96 * h["se"], h["D"] + 1.96 * h["se"], color=RED, alpha=0.18, linewidth=0,
                label="95% confidence band")
ax.plot(h["x"], h["D"], "-s", color=RED, ms=4.5, label="Point estimate")
ax.axhline(0, color="black", linewidth=1.0)
ax.set_xticks([0, 5, 10, 15, 20])
ax.set_xticklabels(["40 min", "5", "10", "15", "20"])
ax.set_xlabel("Horizon (trading days after the announcement)")
ax.set_ylabel(r"Market duration $D_M(h)$ (years)")
ax.legend(loc="upper left", fontsize=12)
fig.tight_layout()
fig.savefig(OUT / "fig6_horizon_durations.pdf")
plt.close(fig)
r0, r20 = h[h["h"] == "0"].iloc[0], h[h["h"] == "20"].iloc[0]
print("Fig 6: D(0) %.2f (%.2f), D(20) %.2f (%.2f), points %d" % (r0["D"], r0["se"], r20["D"], r20["se"], len(h)))

# ----------------------------------------------------------------- Figure 7
# Cumulative value of the duration-sorted trade, from per-trade returns.
# value = product of (1 + trade return), one 20-day trade per announcement, cash in between.
e = pd.read_csv(EXPORTS / "equity_curve.csv", parse_dates=["date"])
fig, ax = plt.subplots(figsize=(5.6, 3.9))
for lo_, hi_ in (("2008-12-16", "2015-12-16"), ("2020-03-15", "2022-03-16")):
    ax.axvspan(pd.Timestamp(lo_), pd.Timestamp(hi_), color="0.88", zorder=0, linewidth=0)
styles = {"chen": ("Sorted on Chen's measure", BLUE, "-", 2.0),
          "regression": ("Sorted on the regression measure", RED, "-", 2.0),
          "chen_net40bp": ("Chen's measure, net of costs", BLUE, "--", 1.5)}
for key, (lab, color, ls, lw) in styles.items():
    c = e[e["curve"] == key].sort_values("date")
    start = c["date"].iloc[0] - pd.Timedelta(days=42)
    ax.plot([start] + list(c["date"]), np.r_[1.0, c["value"]], ls, color=color, linewidth=lw, label=lab)
ax.axhline(1.0, color="black", linewidth=1.0)
ax.set_xlim(pd.Timestamp("2006-04-01"), pd.Timestamp("2024-05-01"))
ax.set_ylim(0.4, 1.95)
ax.set_xticks([pd.Timestamp("%d-01-01" % y) for y in range(2008, 2025, 4)])
ax.set_xticklabels([str(y) for y in range(2008, 2025, 4)])
ax.set_ylabel(r"Value of $\$1$ invested")
ax.legend(loc="upper left", fontsize=10.5, handlelength=1.6)
fig.tight_layout()
fig.savefig(OUT / "fig7_cumulative_value.pdf")
plt.close(fig)
for key in styles:
    c = e[e["curve"] == key].sort_values("date")
    v = np.r_[1.0, c["value"]]
    print("Fig 7: %-13s %d trades, ends at %.3f, max drawdown %.1f%%" % (key, len(c), v[-1], 100 * (v / np.maximum.accumulate(v) - 1).min()))

# ----------------------------------------------------------------- Figure 8
# t-statistics of all strategies.
L = pd.read_csv(HERE / "data" / "strategy_list.csv")
L["set"] = np.where(L["status"].str.contains("locked"), "Main strategy and variants", "Further tests")
L = L.sort_values("t").reset_index(drop=True)
fig, ax = plt.subplots(figsize=(5.6, 3.9))
ax.axhspan(-1.96, 1.96, color="0.9", zorder=0, linewidth=0)
for name, color, mk in (("Main strategy and variants", BLUE, "o"), ("Further tests", RED, "s")):
    s = L[L["set"] == name]
    ax.plot(s.index + 1, s["t"], mk, color=color, ms=5.5, label=name, zorder=3)
ax.axhline(0, color="black", linewidth=1.0)
ax.set_xlabel("Strategy (sorted by $t$-statistic)")
ax.set_ylabel("$t$-statistic of the mean return")
ax.set_ylim(-3.2, 3.2)
ax.legend(loc="upper left", fontsize=12)
fig.tight_layout()
fig.savefig(OUT / "fig8_strategy_tstats.pdf")
plt.close(fig)
print("Fig 8: n = %d, |t| > 1.96: %d, max |t| %.2f" % (len(L), (L["t"].abs() > 1.96).sum(), L["t"].abs().max()))
