import pandas as pd, numpy as np, sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'var_solve'); from states import more_states
S=more_states(); F=pd.read_pickle('/tmp/claude-0/F.pkl'); E=F.E
for cols in [['rm','dy','term','def','hml'],['rm','ldy','term','def','hml'],['rm']]:
  for start in ['1990-01-01','1995-01-01']:
    z=S[cols].loc[start:].dropna(); rows={}
    for t in E.index:
        h=z.loc[:t-pd.Timedelta(days=1)]
        Y=h.iloc[1:].to_numpy(); X=np.column_stack([np.ones(len(h)-1),h.iloc[:-1].to_numpy()])
        B,*_=np.linalg.lstsq(X,Y,rcond=None); g=dict(zip(cols,B[1:,0]))
        r=F.mkt_ret[t]; dy=S.dy[t]
        shock={'rm':r,'dy':-dy*r,'ldy':-r,'term':0,'def':0,'hml':F.hml_ret[t]}
        rows[t]=dict(pred=9.75*sum(g[c]*shock[c] for c in cols), g_rm=g['rm'])
    o=pd.DataFrame(rows).T
    print(cols[:2],start,'corr %.3f'%np.corrcoef(o.pred,E)[0,1],'slope E on pred %.2f'%((o.pred*E).sum()/(o.pred**2).sum()),'g_rm %.3f..%.3f'%(o.g_rm.min(),o.g_rm.max()))
