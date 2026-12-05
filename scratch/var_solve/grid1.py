import sys; sys.path.insert(0,'/home/user/fomc-equity-duration/var_solve'); from load import *; from states import raw_states
import itertools
r=pd.read_pickle('/tmp/claude-0/r.pkl'); dates=r.index
S=raw_states()
# extra dy definitions
d=pd.read_parquet(R/'raw/crsp/dsi.parquet'); d['date']=pd.to_datetime(d.date); d=d.set_index('date').astype(float)
lvl=(1+d.vwretx).cumprod(); div=(d.vwretd-d.vwretx)*lvl.shift(1)
S['dy_mean']=div.rolling(252,min_periods=200).mean()/lvl   # same as dy/252
S['dy_lag']=div.rolling(252,min_periods=200).sum()/lvl.shift(1)
S['ldy_daily']=np.log((d.vwretd-d.vwretx).clip(lower=1e-7))
S['lrm']=np.log1p(S.rm)
S['exr']=S.rm-S.rf
S['dp_ratio']=lvl/div.rolling(252,min_periods=200).sum()   # price-dividend
def E_for(cols, start='1990-01-01', est='tm1'):
    z=S[cols].loc[start:].dropna()
    out={}
    for t in dates:
        hist = z.loc[:t-pd.Timedelta(days=1)] if est=='tm1' else (z.loc[:t] if est=='t' else z)
        Y=hist.iloc[1:].to_numpy(); X=np.column_stack([np.ones(len(hist)-1), hist.iloc[:-1].to_numpy()])
        B,*_=np.linalg.lstsq(X,Y,rcond=None); g=B[1:,0]
        p=z.index.get_loc(t); out[t]=g@(z.iloc[p].to_numpy()-z.iloc[p-1].to_numpy())
    return pd.Series(out)
def score(e):
    k=(e*r.E).sum()/(e*e).sum(); res=r.E-k*e
    return k, np.corrcoef(e,r.E)[0,1], 1-(res**2).sum()/(r.E**2).sum()
rows=[]
rets=['rm','rmx','lrm','exr']; dys=['dy','ldy','dy_daily','ldy_daily','dy_lag','dp_ratio',None]
for rr, dy in itertools.product(rets, dys):
    cols=[rr]+([dy] if dy else [])+['term','def','hml']
    for est in ['tm1','full']:
        e=E_for(cols, est=est); k,c,r2=score(e)
        rows.append(dict(ret=rr, dy=dy, est=est, k=k, k_over_252=k/252, corr=c, R2_noint=r2))
out=pd.DataFrame(rows).sort_values('corr',ascending=False); print(out.round(3).to_string())
