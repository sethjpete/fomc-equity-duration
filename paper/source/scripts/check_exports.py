"""Recompute the main market, industry and trade numbers of the paper from results/exports
and compare the industry measures with results/tables/ext_beta_industries.csv.
Usage (from the repository root):
    python paper/source/scripts/check_exports.py results/exports results/tables"""
import sys, pandas as pd, numpy as np
E, T = sys.argv[1].rstrip('/')+'/', sys.argv[2].rstrip('/')+'/'
def ols(y, X, hc1=True):
    y=np.asarray(y,float); X=np.column_stack([np.ones(len(y))]+[np.asarray(x,float) for x in X])
    b=np.linalg.solve(X.T@X, X.T@y); e=y-X@b; n,k=X.shape; XtXi=np.linalg.inv(X.T@X)
    V=XtXi@(X.T*(e**2))@X@XtXi*n/(n-k) if hc1 else XtXi*(e@e)/(n-k)
    r2=1-(e@e)/((y-y.mean())@(y-y.mean()))
    return b, np.sqrt(np.diag(V)), r2
ev=pd.read_csv(E+'events.csv'); s=ev.mps*0.01
b,se,r2=ols(ev.mkt_ret_40m,[s]); print('market D0 %.3f se %.3f R2 %.3f n %d'%(-b[1],se[1],r2,len(ev)))
b,se,_=ols(ev.mkt_cum_d20,[s]); print('D20 %.2f se %.2f'%(-b[1],se[1]))
b,_,_=ols(ev.mkt_ret_40m_ext,[s]); print('b_M (ext universe) %.3f'%(-b[1]))
print('mps bp: mean abs %.2f sd %.2f min %.1f max %.1f'%(ev.mps.abs().mean()*100, ev.mps.std()*100, ev.mps.min()*100, ev.mps.max()*100))
print('zlb', int(ev.zlb.sum()), 'rep25', int(ev.rep25.sum()), 'chen47', int(ev.chen47.sum()), 'median stocks', ev.n_stocks_40m.median())
ie=pd.read_csv(E+'industry_events.csv').merge(ev[['date','mps','mkt_ret_40m_ext']],on='date')
rows=[]
for (k,name),g in ie.groupby(['ind49','industry']):
    g=g.dropna(subset=['ret_40m'])
    b1,_,_=ols(g.ret_40m,[g.mps*0.01]); b2,_,_=ols(g.ret_40m,[g.mps*0.01,g.mkt_ret_40m_ext])
    rows.append(dict(ind49=k,industry=name,b=-b1[1],dctrl=-b2[1],gamma=b2[2],chen=g.chen_d.mean(),beta=g.beta_prior_year.mean(),n_chen=int(g.chen_d.notna().sum()),n=len(g)))
R=pd.DataFrame(rows); L=pd.read_csv(T+'ext_beta_industries.csv')
M=R.merge(L,on='ind49',suffixes=('','_L'))
for c in ['b','dctrl','gamma','chen','beta']: print(c,'max gap vs locked %.4f'%(M[c]-M[c+'_L']).abs().max())
S=M[M.industry!='Gold']
print('locked industries',len(L),'matched',len(M),'ex gold',len(S))
print('corr with beta: chen %.2f b %.2f dctrl %.2f | chen vs b %.2f | chen vs dctrl %.2f'%(S.chen.corr(S.beta),S.b.corr(S.beta),S.dctrl.corr(S.beta),S.chen.corr(S.b),S.chen.corr(S.dctrl)))
z=S.dctrl_L/S.dctrl_se; print('beyond 1.96:',S.loc[z.abs()>1.96,'industry'].tolist(),'| beyond 2.58:',int((z.abs()>2.58).sum()))
print('industries in panel',ie.ind49.nunique(),'| any Chen D',int((R.n_chen>0).sum()),'| Chen D on >=24',int((R.n_chen>=24).sum()))
tr=pd.read_csv(E+'trade_returns.csv')
for (so,h),g in tr.groupby(['sort','hold_days']):
    r=g.ret_trade.values*100
    b,se,_=ols(r,[g[c].values*100 for c in ['mktrf','smb','hml','rmw','cma','mom']])
    print('%-10s %2d n %d mean %.3f t %.3f alpha %.3f t %.3f MDE %.3f first %s'%(so,h,len(g),r.mean(),r.mean()/(r.std(ddof=1)/np.sqrt(len(g))),b[0],b[0]/se[0],2.8*se[0],g.date.min()))
ec=pd.read_csv(E+'equity_curve.csv')
for c,g in ec.groupby('curve'):
    v=np.r_[1.0,g.value.values]; print('%-14s trades %d end %.3f maxDD %.3f'%(c,len(g),v[-1],(v/np.maximum.accumulate(v)-1).min()))
