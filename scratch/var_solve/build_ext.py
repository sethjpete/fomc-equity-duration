import sys, importlib.util, warnings; warnings.filterwarnings('ignore')
from pathlib import Path
import pandas as pd
from fomcdur.data import taq
from fomcdur.replication import intraday
spec=importlib.util.spec_from_file_location('dt','scripts/14_duration_trade.py'); dt=importlib.util.module_from_spec(spec); spec.loader.exec_module(dt)
meet=taq.fomc_meetings().set_index('day0')
ev=intraday.event_returns(taq.load_nbbo(), taq.load_link())
days=pd.DatetimeIndex(sorted(ev['date'].unique()))
s=meet.loc[meet.index.isin(days),'mps'].dropna().sort_index()
print(len(s), s.index.min(), s.index.max())
dd=dt.chen_stock_D(ev,s); print(dd.shape, dd.date.nunique())
