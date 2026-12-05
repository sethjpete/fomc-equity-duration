import sys, warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, statsmodels.api as sm
from fomcdur.config import PROCESSED, raw_dir
from fomcdur.data import french
dd=pd.read_parquet(PROCESSED/'chen_ext_D.parquet'); dd['date']=pd.to_datetime(dd.date)
k=dd[dd.kept.fillna(False).astype(bool) & ~dd.micro.fillna(True).astype(bool)].copy()
# next-calendar-month returns
k['nm']=(k.date+pd.offsets.MonthEnd(0)+pd.offsets.MonthBegin(1)).dt.to_period('M')
rets={}
for y in sorted(k.nm.dt.year.unique()):
    f=raw_dir('crsp')/f'dsf_{y}.parquet'
    if not f.exists(): continue
    d=pd.read_parquet(f,columns=['permno','date','ret']); d['date']=pd.to_datetime(d.date); d['ret']=pd.to_numeric(d.ret,errors='coerce')
    d['m']=d.date.dt.to_period('M'); d=d[d.m.isin(k.nm.unique())]
    rets[y]=d.groupby(['permno','m']).ret.apply(lambda s:(1+s.fillna(0)).prod()-1)
R=pd.concat(rets.values()); R.index.names=['permno','nm']
k=k.join(R.rename('nret'),on=['permno','nm']).dropna(subset=['nret','me'])
k['p']=k.groupby('date').D.transform(lambda s: pd.qcut(s.rank(method='first'),10,labels=False)+1)
vw=k.groupby(['date','p']).apply(lambda g: np.average(g.nret,weights=g.me)).unstack()*100
Dp=k.groupby(['date','p']).apply(lambda g: np.average(g.D,weights=g.me)).unstack()
# monthly factors
f=french.load_factors(); f.index=pd.to_datetime(f.index)
fm=(1+f).groupby(f.index.to_period('M')).prod()-1
nmonth=k.groupby('date').nm.first()
X=fm.reindex(nmonth.values)[['Mkt_RF','SMB','HML','RMW','CMA','Mom']].set_axis(vw.index)*100
rf=fm.reindex(nmonth.values)['RF'].set_axis(vw.index)*100
def stats(y, lab):
    y=y.dropna(); n=len(y)
    raw=sm.OLS(y,np.ones(n)).fit(cov_type='HAC',cov_kwds={'maxlags':6})
    ff=sm.OLS(y,sm.add_constant(X.loc[y.index])).fit(cov_type='HAC',cov_kwds={'maxlags':6})
    capm=sm.OLS(y,sm.add_constant(X.loc[y.index,['Mkt_RF']])).fit(cov_type='HAC',cov_kwds={'maxlags':6})
    return dict(spread=lab,n=n,raw=raw.params.iloc[0],t_raw=raw.tvalues.iloc[0],capm=capm.params['const'],t_capm=capm.tvalues['const'],ff5mom=ff.params['const'],t_ff5mom=ff.tvalues['const'])
print('meetings',len(vw), vw.index.min().date(), vw.index.max().date())
print('VW D by decile', Dp.mean().round(1).to_dict())
print('VW next-month excess-ish raw return by decile', vw.mean().round(2).to_dict())
rows=[stats(vw[10]-vw[1],'10-1 (all)'), stats(vw[10]-vw[4],'10-4 (all)')]
for lab,msk in [('2003-2009',vw.index<'2010'),('2010-2016',(vw.index>='2010')&(vw.index<'2017')),('2017-2023',vw.index>='2017')]:
    rows.append(stats((vw[10]-vw[1])[msk],'10-1 '+lab))
print(pd.DataFrame(rows).round(2).to_string())
pd.to_pickle(dict(vw=vw,Dp=Dp,X=X),'/tmp/claude-0/prem.pkl')
