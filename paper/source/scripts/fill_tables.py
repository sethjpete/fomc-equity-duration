"""Build the strategy list used in the paper and regenerate the tables that come from data files.
Usage (from the repository root):
    python paper/source/scripts/fill_tables.py results/exports results/tables paper/source

1. data/strategy_list.csv = results/exports/null_ledger_complete.csv with six rows updated
   (column `changed` says what and why).
2. Rows of the trade table (sections.tex) from post_freeze_trade_sorts.csv.
3. Rows of the decile-premium table and of the strategy table (appendix.tex)."""
import sys, math
from pathlib import Path
import numpy as np, pandas as pd
E, T, P = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
def num(x, nd):
    s = f"{abs(x):.{nd}f}"
    return f"$-${s}" if round(x, nd) < 0 else s
def between(s, label, new_rows):
    i = s.index("\\label{%s}" % label); a = s.index("\\midrule\n", i) + len("\\midrule\n"); b = s.index("\\bottomrule", a)
    return s[:a] + new_rows + "\n" + s[b:]
def ols_hc1(y, X):
    y = np.asarray(y, float); X = np.column_stack([np.ones(len(y))] + [np.asarray(x, float) for x in X])
    b = np.linalg.solve(X.T @ X, X.T @ y); e = y - X @ b; n, k = X.shape; XtXi = np.linalg.inv(X.T @ X)
    V = XtXi @ (X.T * e**2) @ X @ XtXi * n / (n - k)
    return b, np.sqrt(np.diag(V))

# ---------------------------------------------------------------- 1. strategy list
L = pd.read_csv(E / "null_ledger_complete.csv"); assert len(L) == 40
L["changed"] = ""
tr = pd.read_csv(E / "trade_returns.csv")
F = ["mktrf", "smb", "hml", "rmw", "cma", "mom"]
for i, (so, h) in zip(range(18, 22), [("chen", 5), ("chen", 20), ("regression", 5), ("regression", 20)]):
    g = tr[(tr["sort"] == so) & (tr["hold_days"] == h)]; r = g["ret_trade"].values * 100
    se = r.std(ddof=1) / np.sqrt(len(r)); b, sb = ols_hc1(r, [g[c].values * 100 for c in F])
    assert L.loc[i, "test"].lower().startswith(so[:4]) and str(h) in L.loc[i, "test"], L.loc[i, "test"]
    L.loc[i, ["n", "mean", "t", "alpha t", "MDE"]] = [len(r), r.mean(), r.mean() / se, b[0] / sb[0], 2.8 * se]
    L.loc[i, "changed"] = "recomputed from results/exports/trade_returns.csv; MDE = 2.8 x standard error of the mean"
i = 30; assert "stocks, best horizon" in L.loc[i, "test"]
L.loc[i, ["t", "alpha t", "MDE"]] = [1.52, 1.59, 2.8 * 0.62 / 1.52]
L.loc[i, "changed"] = "t of the mean is 1.52; the ledger's 1.6 was the alpha t (note in null_ledger_complete.csv)"
i = 33; assert "drift days 1-20, industries" in L.loc[i, "test"]
ep = (T / "explore_portfolios.md").read_text()
row = [x for x in ep.split("\n") if x.startswith("| signed by -sign(dDGS2) | 20 |")]
assert len(row) == 1, row
c = [x.strip() for x in row[0].strip("|").split("|")]          # sign, h, n, mean, t, alpha, alpha t
L.loc[i, ["n", "mean", "t", "alpha t", "MDE"]] = [int(c[2]), float(c[3]), float(c[4]), float(c[6]), 2.8 * abs(float(c[3]) / float(c[4]))]
L.loc[i, "changed"] = "industry design at 20 days from results/tables/explore_portfolios.md, section 4; the ledger's 0.8 belonged to the stock design"
(P / "data").mkdir(exist_ok=True)
L.to_csv(P / "data" / "strategy_list.csv", index=False)

labels = []
for sig in ("B/M spread", "Industry spread"):
    for hold in (5, 10, 20):
        for rule in ("signed", "proportional", "largest third"):
            labels.append(f"{sig}, {hold} days, {rule}")
labels += ["Sort on Chen's duration, 5 days", "Sort on Chen's duration, 20 days",
           "Sort on regression duration, 5 days", "Sort on regression duration, 20 days",
           "Yield-curve slope, 5 days", "Yield-curve slope, 20 days",
           "Duration deciles, next month", "Duration deciles, 1 to 21 days (best)",
           "Monthly characteristic, stocks", "Monthly characteristic, industries",
           "Pre-announcement return, stocks", "Pre-announcement return, industries",
           "Under-reaction, stocks (best)", "Under-reaction, industries (best)",
           "Alternative estimation windows (best)",
           "Employment report, days 1 to 20", "Employment report, open to close",
           "Employment report, short window (best)",
           "Beta-neutral stock duration, next month", "Beta-neutral stock duration, every month",
           "Fama-MacBeth slope on Chen's duration", "Fama-MacBeth slope, truncated duration"]
for name, i in [("B/M 10-1, hold 5, sign", 0), ("Industry hi-lo, hold 20, top third", 17), ("Chen sort, 0c->5", 18),
                ("Regression sort, 0c->20", 21), ("curve trade 0c->5", 22), ("decile 10-1, next month, 162 meetings", 24),
                ("industries hi-lo", 29), ("open to close, best window (8 meetings)", 35), ("Chen D (EWMA of trimmed D) slope, + size", 39)]:
    assert L.loc[i, "test"].replace(" ", "") == name.replace(" ", ""), (i, L.loc[i, "test"])
order = list(range(18, 22)) + list(range(0, 18)) + list(range(22, 40))
group = lambda i: "Main" if 18 <= i <= 21 else ("Variant" if i < 18 else "Further")
f = lambda x, nd=2: "" if (isinstance(x, float) and math.isnan(x)) else num(float(x), nd)
rows = []
for k, i in enumerate(order, 1):
    r = L.loc[i]
    n = "" if math.isnan(r["n"]) else str(int(r["n"]))
    unit = "per month" if "month" in r["unit"] else "per trade"
    rows.append(f"{k} & {group(i)} & {labels[i]} & {n} & {f(r['mean'])} & {unit} & {f(r['t'])} & {f(r['alpha t'])} & {f(r['MDE'])} \\\\")
    if k in (4, 22): rows.append("\\addlinespace")
led_rows = "\n".join(rows)

# ---------------------------------------------------------------- 2. decile premium table
d = pd.read_csv(E / "chen_decile_premium.csv"); d = d[d["sample"] == "162 meetings 2003-2023"]; assert len(d) == 11
rows = []
for _, r in d.iterrows():
    lab = "10 minus 1" if r["portfolio"] == "10-1" else str(r["portfolio"])
    if lab == "10 minus 1": rows.append("\\addlinespace")
    rows.append(f"{lab} & {r['avg_duration']:.1f} & {num(r['mean'],2)} & ({num(r['t_raw'],2)}) & {num(r['alpha_capm'],2)} & ({num(r['t_capm'],2)}) & "
                f"{num(r['alpha_ff3'],2)} & ({num(r['t_ff3'],2)}) & {num(r['alpha_ff5mom'],2)} & ({num(r['t_ff5mom'],2)}) \\\\")
p = P / "appendix.tex"; s = p.read_text()
s = between(s, "tab:deciles", "\n".join(rows)); s = between(s, "tab:ledger", led_rows); p.write_text(s)

# ---------------------------------------------------------------- 3. trade table
t = pd.read_csv(E / "post_freeze_trade_sorts.csv")
ph = lambda x, nd=2: ("$-%s$" % f"{abs(x):.{nd}f}") if round(x, nd) < 0 else ("$\\phantom{-}%s$" % f"{abs(x):.{nd}f}")
rows = []
for key, lab in (("chen", "Chen"), ("regression", "Regression"), ("chen_blume", "Chen, adj.\\ beta"), ("market_controlled", "Net of market")):
    if key == "chen_blume": rows.append("\\addlinespace")
    for h in (5, 20):
        r = t[(t["sort"] == key) & (t["hold_days"] == h)].iloc[0]
        rows.append(f"{lab} & {h} & {int(r['n'])} & {ph(r['mean %'])} & {ph(r['t'])} & {ph(r['alpha %'])} & {ph(r['alpha t'])} & {r['MDE alpha %']:.2f} \\\\")
p = P / "sections.tex"; s = p.read_text(); p.write_text(between(s, "tab:trade", "\n".join(rows)))
print("\n".join(rows))
print("alpha t available:", int(L["alpha t"].notna().sum()), "| abs > 1.96:", int((L["alpha t"].abs() > 1.96).sum()),
      "| raw |t| > 1.96:", [(order.index(i) + 1, round(float(L.loc[i, "t"]), 2)) for i in L[L["t"].abs() > 1.96].index], "| max %.2f" % L["t"].abs().max())
print(L.loc[[18, 19, 20, 21, 30, 33], ["test", "n", "mean", "t", "alpha t", "MDE"]].round(3).to_string())
