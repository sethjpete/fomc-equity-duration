import sys; sys.path.insert(0,'/home/user/fomc-equity-duration/var_solve'); from load import *
from fomcdur.clean.characteristics import compustat_characteristics, link_to_permno
b=base()
funda=pd.read_parquet(R/'raw/compustat/funda.parquet'); link=pd.read_parquet(R/'raw/compustat/ccm_link.parquet')
ch=link_to_permno(compustat_characteristics(funda),link)[['permno','available','be']].dropna()
ch['permno']=ch.permno.astype('int64'); ch['available']=pd.to_datetime(ch.available)
b=b.sort_values('date'); b['permno']=b.permno.astype('int64')
x=pd.merge_asof(b, ch.sort_values('available'), left_on='date', right_on='available', by='permno', direction='backward')
x=x[(x.date-x.available).dt.days<550]
x['bm']=x.be/x.me; x=x[x.bm>0]
rows={}
for d,g in x.groupby('date'):
    big=g.me>=g.me.median()
    lo,hi=g.bm.quantile([.3,.7])
    def vw(s): return np.average(s.ret,weights=s.me) if len(s) else np.nan
    H=(vw(g[big&(g.bm>=hi)])+vw(g[~big&(g.bm>=hi)]))/2; L=(vw(g[big&(g.bm<=lo)])+vw(g[~big&(g.bm<=lo)]))/2
    S=(vw(g[~big&(g.bm>=hi)])+vw(g[~big&(g.bm<=lo)]))/2-(vw(g[big&(g.bm>=hi)])+vw(g[big&(g.bm<=lo)]))/2
    rows[d]=dict(hml40=H-L, smb40=S, n_bm=len(g))
pd.DataFrame(rows).T.to_pickle('/tmp/claude-0/f40.pkl'); print(pd.DataFrame(rows).T.mul(1e4).round(1))
