import sys, warnings; warnings.filterwarnings('ignore'); sys.path.insert(0,'var_solve'); from load import *
def deciles(t, val='duration', w='size', ret='ret'):
    t=t.copy(); t['p']=t.groupby('date')[val].transform(lambda s: pd.qcut(s.rank(method='first'),10,labels=False)+1)
    vw=t.groupby(['date','p']).apply(lambda g: np.average(g[ret],weights=g[w])).unstack()*100
    return vw
def summ(vw, label):
    r={'label':label,'n':len(vw)}; r.update({f'P{k}':round(vw[k].mean(),2) for k in vw})
    for nm,x in [('10-4',vw[10]-vw[4]),('10-1',vw[10]-vw[1])]:
        r[nm]=round(x.mean(),2); r['t'+nm]=round(x.mean()/x.std(ddof=1)*np.sqrt(len(x)),2)
    return r
t=chen('t2'); 
rows=[summ(deciles(t),'his, all 47'), summ(deciles(t[t.date<'2003-09-01']),'his, 22 pre-TAQ'), summ(deciles(t[t.date>='2003-09-01']),'his, 25 TAQ-era')]
print(pd.DataFrame(rows).to_string())

b=base(); ev=sorted(b.date.unique())
X=pd.read_csv('results/tables/var_denominator_events.csv',index_col=0,parse_dates=True)['X']
nm={}
for t0 in ev:
    m=(pd.Timestamp(t0)+pd.offsets.MonthEnd(0)+pd.offsets.MonthBegin(1))
    f=R/f'raw/crsp/dsf_{m.year}.parquet'
    if not f.exists(): print('skip',t0); continue
    d=pd.read_parquet(f,columns=['permno','date','ret']); d['date']=pd.to_datetime(d.date)
    d=d[d.date.dt.to_period('M')==m.to_period('M')]; d['ret']=pd.to_numeric(d.ret,errors='coerce')
    nm[t0]=d.groupby('permno').ret.apply(lambda s:(1+s.fillna(0)).prod()-1)
b=b[b.date.isin(nm.keys())].copy()
b['nret']=[nm[t].get(p,np.nan) for t,p in zip(b.date,b.permno)]
b=b.dropna(subset=['nret','me'])
b['D_cal']=9.75*b.ret/(b.beta*b.der_m_cal+(1-b.beta)*b.drf)
b['D_orc']=9.75*b.ret/(b.beta*b.date.map(X)+(1-b.beta)*b.drf)
t2=chen('t2'); t2=t2[t2.date.isin(nm.keys())]
rows=[summ(deciles(t2),'his D, his returns (same events)')]
c=t2[['permno','date','duration']].copy(); c['permno']=c.permno.astype(int)
hb=b.merge(c,on=['permno','date'])
rows.append(summ(deciles(hb,'duration','me','nret'),'his D, our CRSP returns'))
for col,lab in [('D_cal','our D (0.514 calibration)'),('D_orc','our D (his implied dER_M)')]:
    k=b[b[col].between(1,300) & ~b.micro.astype(bool)]
    rows.append(summ(deciles(k,col,'me','nret'),lab))
print(pd.DataFrame(rows).to_string())
