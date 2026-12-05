import pandas as pd, numpy as np
mp=pd.read_parquet('data/raw/minute_paths.parquet'); mp['date']=pd.to_datetime(mp.date)
P=pd.read_pickle('/tmp/claude-0/P.pkl'); E=P.E
ev=pd.read_csv('config/chen_table_a1.csv',comment='#',parse_dates=['date']).set_index('date')
s_min={t:int(ev.time[t][:2])*60+int(ev.time[t][3:5]) for t in E.index}
def path(sym,t):
    x=mp[(mp.sym_root==sym)&(mp.date==t)].set_index('minute').mid.astype(float)
    return x.reindex(range(570,961)).ffill().bfill()
paths={t:path('SPY',t) for t in E.index}
res=[]
offs_a=[-390,-120,-60,-45,-30,-20,-10,-5,-1,0]
offs_b=[1,5,10,15,20,30,45,60,90,120,'close']
for a in offs_a:
    for b in offs_b:
        r=[]
        for t in E.index:
            p=paths[t]; s=s_min[t]
            ia=max(570,s+a) if a!=-390 else 570
            ib=960 if b=='close' else min(960,s+b)
            r.append(p[ib]/p[ia]-1)
        r=np.array(r); k=(r*E).sum()/(r*r).sum()
        res.append(dict(a=a,b=b,corr=np.corrcoef(r,E)[0,1],k=k,R2=1-((E-k*r)**2).sum()/(E**2).sum()))
R=pd.DataFrame(res); print(R.pivot(index='a',columns='b',values='corr').round(2).to_string())
