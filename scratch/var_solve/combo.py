import pandas as pd, numpy as np, itertools, statsmodels.api as sm, sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'var_solve'); from states import more_states, fred
exec(open('var_solve/windows.py').read().split("paths={")[0])
def ret(sym,t,a,b):
    p=path(sym,t); s=s_min[t]; ib=960 if b=='close' else min(960,s+b); return p[ib]/p[max(570,s+a)]-1
S=more_states(); dS=S.diff()
D=pd.DataFrame(index=E.index)
D['spy']=[ret('SPY',t,-30,60) for t in E.index]; D['spy40']=[ret('SPY',t,-30,10) for t in E.index]
D['spy_pre']=[ret('SPY',t,-390,-30) for t in E.index]
for c in ['dy','ldy','dy_daily','dy_sum','term','def','hml','rm']:
    D['d_'+c]=dS[c].reindex(E.index); D['l_'+c]=S[c].reindex(E.index)
D['dyd_lag']=S.dy_daily.shift(1).reindex(E.index); D['dyd_252']=S.dy_daily.shift(252).reindex(E.index)
# dividend-flow part of d_ldy: d_ldy + log(1+rmx)
D['divflow']=D.d_ldy+np.log1p(S.rmx.reindex(E.index))
D['ycl']=[np.nan]*len(D)
cands=[c for c in D if c not in('spy','ycl')]
res=[]
for k in (1,2):
    for xs in itertools.combinations(cands,k):
        X=D[['spy']+list(xs)].astype(float)
        if X.isna().any().any(): continue
        m=sm.OLS(E,X).fit(); res.append((m.rsquared,xs,m.params.round(3).to_dict()))
res.sort(key=lambda z:-z[0]); [print('%.3f'%r,x,p) for r,x,p in res[:10]]
print(D[['divflow','d_ldy','spy']].corrwith(E))
