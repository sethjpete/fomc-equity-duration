import pandas as pd, numpy as np, itertools, statsmodels.api as sm
exec(open('var_solve/windows.py').read().split("paths={")[0])
syms=['SPY','IWM','IWD','IWF','TLT','IEF','SHY','LQD','DIA','IVV']
def ret(sym,t,a,b):
    p=path(sym,t); s=s_min[t]; ib=960 if b=='close' else min(960,s+b)
    return p[ib]/p[max(570,s+a)]-1
for (a,b) in [(-30,10),(-30,60),(-30,'close'),(-1,1)]:
    D=pd.DataFrame({sy:[ret(sy,t,a,b) for t in E.index] for sy in syms},index=E.index)
    D['VAL']=D.IWD-D.IWF; D['SZ']=D.IWM-D.SPY; D['TERM']=D.SHY-D.TLT; D['CRED']=D.LQD-D.IEF
    print((a,b), D.corrwith(E).round(2).to_dict())
    cands=['SPY','VAL','SZ','TERM','CRED','TLT','IEF','SHY']
    best=[]
    for k in (2,3):
        for xs in itertools.combinations(cands,k):
            m=sm.OLS(E,D[list(xs)]).fit(); best.append((m.rsquared,xs,m.params.round(3).to_dict()))
    best.sort(key=lambda z:-z[0]); [print('   %.3f'%r,x,p) for r,x,p in best[:4]]
