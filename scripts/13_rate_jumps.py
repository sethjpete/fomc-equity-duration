"""Trade the FOMC-estimated duration spread after any large rate jump (Seth, 2026-12-02).

Usage: python scripts/13_rate_jumps.py   (or `make jumps`)
Inputs: TAQ midpoints, CRSP daily 2003-2024, Compustat, FRED DGS2/DGS10, French factors.
Writes results/tables/m5_rate_jumps.{md,csv}.

Design in `fomcdur.extension.rate_jumps`. One small set of variants, all reported:
- jumps: DGS2 daily change above its rolling 90th percentile (main); DGS10 as a check;
- jump set: all jumps, non-FOMC jumps only, FOMC-day jumps only (FOMC = day 0 of any
  scheduled or unscheduled announcement);
- spread: B/M 10-1, or industry hi-lo (top 10 - bottom 10 FF49 by real-time 40-min duration);
- hold: 1, 5, 20 trading days after the jump-day close, calendar time.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from fomcdur.clean.events import build_calendar
from fomcdur.config import RESULTS, settings
from fomcdur.data import fred, french, sffed, wrds_pull
from fomcdur.extension import portfolio_durations as pdur
from fomcdur.extension import rate_jumps as rj

FACTORS = ["Mkt_RF", "SMB", "HML", "RMW", "CMA", "Mom"]
HOLDS = (1, 5, 20)
SCALE = settings()["duration"]["surprise_scale"]


def daily_portfolios(monthly: pd.DataFrame, last_day: pd.Timestamp) -> dict[str, pd.DataFrame]:
    cols = ["permno", "date", "ret", "prc", "shrout"]
    first = monthly["month"].min()
    out = {"ind49": [], "bm_dec": []}
    for y in range(first.year, last_day.year + 1):
        d = wrds_pull.load_crsp([y], columns=cols)
        d["permno"] = d["permno"].astype("int64")
        d[["ret", "prc", "shrout"]] = d[["ret", "prc", "shrout"]].astype(float)
        d = d[d["date"] <= last_day]
        for port, parts in out.items():
            parts.append(rj.daily_vw_returns(d, monthly, port))
    return {k: pd.concat(v).sort_index() for k, v in out.items()}


def fomc_days(td: pd.DatetimeIndex) -> pd.DatetimeIndex:
    allann = sffed.load(scheduled_only=False, drop_missing=False)
    return pd.DatetimeIndex(build_calendar(allann, td)["day0"].dropna().unique())


def main() -> None:
    s, ev, monthly = pdur.build_inputs()
    s = s.sort_index()
    td = french.trading_days()
    fac = french.load_factors()[FACTORS]
    mkt = fac["Mkt_RF"]
    last_day = monthly["month"].max() + pd.offsets.MonthEnd(1)  # last holding month end
    daily = daily_portfolios(monthly, last_day)

    r0, _ = pdur.event_portfolio_returns(ev, monthly, "ind49")
    legs = rj.legs_after_meetings(r0, s)
    spreads = {"B/M 10-1": (daily["bm_dec"][10] - daily["bm_dec"][1]).dropna(),
               "Industry hi-lo": rj.industry_spread(daily["ind49"], legs)}
    # 40-minute FOMC durations of the two spreads (meetings), for the transfer table
    bm0, _ = pdur.event_portfolio_returns(ev, monthly, "bm_dec")
    mkt0, _ = pdur.event_portfolio_returns(ev, monthly, None)
    mkt0 = mkt0["MKT"]
    fomc40 = {"B/M 10-1": rj.transfer_duration((bm0[10] - bm0[1]), s, SCALE, mkt0)}
    ind0 = pd.Series({t: r0.loc[t, legs[u][0]].mean() - r0.loc[t, legs[u][1]].mean()
                      for t in s.index for u in [max([m for m in legs if m < t], default=None)]
                      if u is not None and t in r0.index})
    fomc40["Industry hi-lo"] = rj.transfer_duration(ind0, s, SCALE, mkt0)

    y = fred.load(("DGS2", "DGS10"))
    y.index = pd.to_datetime(y.index)
    y = y.reindex(td).ffill()
    dy = y.diff()
    start = pd.Timestamp(settings()["sample"]["start"])
    end = pd.Timestamp(settings()["sample"]["end"])
    fdays = fomc_days(td)

    rows, trows = [], []
    trows.append({"spread": "Market", "days": "FOMC 40-min window (MPS)",
                  **rj.transfer_duration(mkt0, s, SCALE)})
    for ser in ("DGS2", "DGS10"):
        jumps = rj.jump_days(dy[ser])
        jumps = jumps[(jumps.index >= start) & (jumps.index <= end)]
        is_f = jumps.index.isin(fdays)
        sets = {"all": jumps, "non-FOMC": jumps[~is_f], "FOMC days": jumps[is_f]}
        if ser == "DGS2":
            for jset, jj in (("non-FOMC", jumps[~is_f]), ("FOMC days", jumps[is_f])):
                trows.append({"spread": "Market", "days": f"DGS2 jumps, {jset}",
                              **rj.transfer_duration(mkt, dy[ser].reindex(jj.index), SCALE)})
        for sig, sp in spreads.items():
            days = sp.index
            sp_start = days.min()
            for jset, j in sets.items():
                j = j[j.index >= sp_start]
                if ser == "DGS10" and jset != "non-FOMC":
                    continue
                for h in HOLDS:
                    pos = rj.positions(j, days, h)
                    r = (pos * sp).loc[:last_day]
                    r = r[r.index >= sp_start]
                    st = rj.calendar_stats(r, pos != 0, fac, lags=h)
                    early = r[r.index.year <= 2007]
                    late = r[r.index.year >= 2008]
                    rows.append({"yield": ser, "jumps": jset, "spread": sig, "hold": h,
                                 "n jumps": len(j), **st,
                                 "alpha t 03-07": rj.calendar_stats(
                                     early, pos != 0, fac, h)["alpha t"],
                                 "alpha t 08-23": rj.calendar_stats(
                                     late, pos != 0, fac, h)["alpha t"]})
                # transfer check: spread on the jump day itself vs the yield change
                if jset in ("non-FOMC", "FOMC days"):
                    tr = rj.transfer_duration(sp, dy[ser].reindex(j.index), SCALE, mkt)
                    trows.append({"spread": sig, "days": f"{ser} jumps, {jset}", **tr})
            if ser == "DGS2":
                nonj = days[~days.isin(jumps.index) & (days <= end)]
                tr = rj.transfer_duration(sp, dy[ser].reindex(nonj), SCALE, mkt)
                trows.append({"spread": sig, "days": "DGS2 non-jump days", **tr})
                trows.append({"spread": sig, "days": "FOMC 40-min window (MPS)",
                              **fomc40[sig]})
    tab = pd.DataFrame(rows)
    ttab = pd.DataFrame(trows).sort_values(["spread", "days"], kind="stable")
    n_sig = int((tab["alpha t"].abs() > 1.96).sum())
    first_ind = spreads["Industry hi-lo"].index.min()

    intro = (f"\nGenerated {date.today()}. Sample {start:%Y-%m} to {end:%Y-%m} "  # noqa: DTZ011
             f"(industry spread from {first_ind:%Y-%m}, after 24 meetings). "
             "Jump: daily change in the yield above the 90th percentile of |change| over the "
             "previous 250 trading days. After a jump on day j, hold -sign(change) x spread "
             "over days j+1..j+hold (long high duration after yields fall). Calendar time: "
             "the daily position is the average sign of the open jumps, 0 when none is open. "
             "Mean and alpha (FF5 + Mom) are annualized % of the daily series over the whole "
             "sample, Newey-West t with lags = hold. Gross returns. Industry legs: top 10 "
             "minus bottom 10 FF49 industries by 40-minute FOMC duration estimated on "
             "meetings up to the latest one before the day.\n")
    t1 = ("D = minus the slope of the spread's same-day return on the yield change x 0.01 "
          "(years). D | mkt holds the market return fixed. FOMC 40-min row: the meeting "
          "estimate the spreads are built from. Market rows use Mkt-RF (daily) or the "
          "40-min VW market return.\n")
    note = (f"\n**Multiple testing.** {len(tab)} variants; {n_sig} have |alpha t| > 1.96 "
            f"(about {0.05 * len(tab):.1f} by chance if independent; these overlap heavily).")
    out = ["# Duration spread after any large rate jump (FOMC or not)", intro,
           "## 1. Does the FOMC duration show up on other rate jumps? (jump-day return)\n",
           t1, ttab.set_index(["spread", "days"]).to_markdown(floatfmt=".2f"),
           "\n## 2. Trading after the jump (calendar time)\n",
           tab.set_index(["yield", "jumps", "spread", "hold"]).to_markdown(floatfmt=".2f"),
           note]
    (RESULTS / "tables").mkdir(parents=True, exist_ok=True)
    tab.to_csv(RESULTS / "tables" / "m5_rate_jumps.csv", index=False, float_format="%.4f")
    ttab.to_csv(RESULTS / "tables" / "m5_rate_jumps_transfer.csv", index=False,
                float_format="%.4f")
    path = RESULTS / "tables" / "m5_rate_jumps.md"
    path.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    print(f"\nWrote {path}")


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
