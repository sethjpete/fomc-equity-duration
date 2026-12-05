import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, statsmodels.api as sm
from fomcdur.config import PROCESSED, raw_dir
from fomcdur.data import french
H=21
dd=pd.read_parquet(PROCESSED/'chen_ext_D.parquet'); dd['date']=pd.to_datetime(dd.date)
k=dd[dd.kept.fillna(False).astype(bool) & ~dd.micro.fillna(True).astype(bool)].copy()
k['p']=k.groupby('date').D.transform(lambda s: pd.qcut(s.rank(method='first'),10,labels=False)+1)
k=k[k.p.isin([1,4,10])]
f=french.load_factors(); f.index=pd.to_datetime(f.index)
cache={}
def dsf(y):
    if y not in cache:
        d=pd.read_parquet(raw_dir('crsp')/f'dsf_{y}.parquet',columns=['permno','date','ret']); d['date']=pd.to_datetime(d.date); d['ret']=pd.to_numeric(d.ret,errors='coerce')
        cache[y]=d
        if len(cache)>3: cache.pop(min(cache))
    return cache[y]
rows=[]; facs=[]
for t,g in k.groupby('date'):
    d=pd.concat([dsf(y) for y in (t.year,t.year+1) if (raw_dir('crsp')/f'dsf_{y}.parquet').exists()])
    days=np.sort(d.date[d.date>t].unique())[:H]
    x=d[d.date.isin(days)&d.permno.isin(g.permno)].pivot_table(index='date',columns='permno',values='ret').fillna(0)
    cum=(1+x).cumprod()-1
    for p in (1,4,10):
        gp=g[g.p==p]; w=gp.set_index('permno').me.reindex(cum.columns).fillna(0)
        w=w/w.sum()
        v=cum.mul(w,axis=1).sum(1).values  # buy-and-hold VW
        for h in range(1,len(v)+1): rows.append((t,p,h,v[h-1]))
    ff=f.reindex(days)[['Mkt_RF','SMB','HML','RMW','CMA','Mom']]
    cf=((1+ff).cumprod()-1)
    for h in range(1,len(days)+1): facs.append((t,h,*cf.iloc[h-1].values))
C=pd.DataFrame(rows,columns=['date','p','h','r']).pivot_table(index=['date','h'],columns='p',values='r')*100
F=pd.DataFrame(facs,columns=['date','h','Mkt_RF','SMB','HML','RMW','CMA','Mom']).set_index(['date','h'])*100
out=[]
for h in range(1,H+1):
    s=(C[10]-C[1]).xs(h,level='h'); s4=(C[10]-C[4]).xs(h,level='h'); X=sm.add_constant(F.xs(h,level='h').loc[s.index])
    raw=sm.OLS(s,np.ones(len(s))).fit(); a=sm.OLS(s,X).fit()
    out.append(dict(h=h,n=len(s),r10m1=raw.params.iloc[0],t=raw.tvalues.iloc[0],alpha=a.params['const'],t_alpha=a.tvalues['const'],r10m4=s4.mean(),t10m4=s4.mean()/s4.std()*np.sqrt(len(s4))))
O=pd.DataFrame(out); print(O.round(2).to_string(index=False)); O.to_csv('/tmp/claude-0/prem_h.csv',index=False)
