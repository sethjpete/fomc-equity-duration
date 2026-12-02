import numpy as np
import pandas as pd

from fomcdur.replication import chen_portfolios as cp


def test_per_event_and_summarize():
    d = pd.Timestamp("2010-03-16")
    stocks = pd.DataFrame({"permno": [1, 2, 3, 4, 5, 6], "date": [d] * 6,
                           "D": [10.0, 20.0, 30.0, 40.0, 50.0, 60.0]})
    monthly = pd.DataFrame({"permno": [1, 2, 3, 4, 5, 6],
                            "month": [pd.Timestamp("2010-02-28")] * 6,
                            "me": [1.0, 3.0, 1.0, 1.0, 1.0, 1.0],
                            "p": [1, 1, 2, 2, 2, 2]})
    pe = cp.per_event(stocks, monthly, "p", min_stocks=2)
    assert np.isclose(pe.loc[(d, 1), "vw"], 17.5)
    assert np.isclose(pe.loc[(d, 2), "ew"], 45.0)
    assert len(cp.per_event(stocks, monthly, "p", min_stocks=3)) == 1
    s = cp.summarize(pe)
    assert list(s.index) == [1, 2] and (s["n_events"] == 1).all()


def test_agreement():
    a = pd.Series([1.0, 2.0, 3.0, 4.0])
    r = cp.agreement(a + 10, a)
    assert np.isclose(r["pearson"], 1) and np.isclose(r["gap a-b"], 10)
    assert np.isclose(r["slope a on b"], 1)
