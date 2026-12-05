import pandas as pd, numpy as np, io
txt=open('/home/user/fomc-equity-duration/var_solve/cl_rows.csv').read()
d=pd.read_csv(io.StringIO(txt)); d['date']=pd.to_datetime(d.date)
d=d.set_index('date')
for v in ['','R']:
    d['er'+v]=(d['LB'+v+'_60']+d['UB'+v+'_60'])/2*365/60
P=pd.read_pickle('/tmp/claude-0/P.pkl')
rows={}
for t in P.index:
    i=d.index.get_loc(t)
    rows[t]=dict(dCL=d.er.iloc[i]-d.er.iloc[i-1], dCLR=d.erR.iloc[i]-d.erR.iloc[i-1], dCL_next=d.er.iloc[i+1]-d.er.iloc[i], his=-P.E[t], mkt_sc=P.r_s30_close[t], rcc=P.r_cc[t])
T=pd.DataFrame(rows).T
print(T.mul(1e4).round(1).to_string()); print(T.corr().round(2))
for c in ['dCL','dCLR']:
    k=(T[c]*T.his).sum()/(T[c]**2).sum(); print(c,'scale',round(k,3),'R2noint',round(1-((T.his-k*T[c])**2).sum()/(T.his**2).sum(),3))
