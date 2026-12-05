import pandas as pd, numpy as np, sys
sys.path.insert(0,'var_solve'); from load import *
exec(open('var_solve/windows.py').read().split("paths={")[0])
def ret(sym,t,a,b):
    p=path(sym,t); s=s_min[t]; ib=960 if b=='close' else min(960,s+b); return p[ib]/p[max(570,s+a)]-1
b=base(); c=chen('all')[['permno','date','duration']]; c['permno']=c.permno.astype(int); c=c[c.date.isin(E.index)]
F=pd.read_pickle('/tmp/claude-0/F.pkl')
spy60=pd.Series({t:ret('SPY',t,-30,60) for t in E.index})
def fitk(x): return (x*E).sum()/(x*x).sum()
cands={'repo: 0.514 x r40 (as used)':b.groupby('date').der_m_cal.first(),
       'k x r40 (all stocks, refit)':F.mkt_ret*fitk(F.mkt_ret),
       'k x SPY[s-30,s+60]':spy60*fitk(spy60),
       'k x mkt[s-30,close]':F.mkt_r_sc*fitk(F.mkt_r_sc),
       'oracle: his implied dER_M':E}
rows=[]
for name,x in cands.items():
    d=b.copy(); d['X']=d.date.map(x)
    d['D']=9.75*d.ret/(d.beta*d.X+(1-d.beta)*(-d.drf))
    k=d[d.D.between(1,300)]
    m=k.merge(c,on=['permno','date'])
    rows.append(dict(spec=name, corr_event=np.corrcoef(x.reindex(E.index),E)[0,1], ours_kept=len(k), chen=len(c), matched=len(m),
        share_chen_matched=len(m)/len(c), share_ours_in_chen=len(m)/len(k), corr_logD=np.corrcoef(np.log(m.D),np.log(m.duration))[0,1],
        med_ratio=(m.D/m.duration).median()))
R=pd.DataFrame(rows); print(R.round(3).to_string()); R.to_csv('/tmp/claude-0/match.csv',index=False)
