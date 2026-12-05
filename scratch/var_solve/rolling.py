import sys; sys.path.insert(0,'/home/user/fomc-equity-duration/var_solve'); from load import *; from states import raw_states
import warnings; warnings.filterwarnings('ignore')
r=pd.read_pickle('/tmp/claude-0/r2.pkl'); S=raw_states()
r['ratio']=r.E/r.mkt40
def g_for(cols, win, start='1990-01-01'):
    z=S[cols].loc[start:].dropna(); out={}
    for t in r.index:
        h=z.loc[:t-pd.Timedelta(days=1)]
        if win: h=h.iloc[-win:]
        Y=h.iloc[1:].to_numpy(); X=np.column_stack([np.ones(len(h)-1), h.iloc[:-1].to_numpy()])
        B,*_=np.linalg.lstsq(X,Y,rcond=None); out[t]=B[1:,0]
    return pd.DataFrame(out,index=cols).T
for cols in [['rm'],['rm','dy','term','def','hml'],['rm','ldy','term','def','hml']]:
  for win in [126,252,504,756,1260,None]:
    g=g_for(cols,win)
    gr=g['rm']
    gdy = g[cols[1]] if len(cols)>1 else 0
    print(cols[:2], win, 'corr(ratio, g_rm)=%.2f'%np.corrcoef(r.ratio,gr)[0,1], 'corr(ratio,-g_rm)rank=%.2f'%(-gr).rank().corr(r.ratio.rank()), 'g_rm range %.3f..%.3f'%(gr.min(),gr.max()), 'share neg %.2f'%(gr<0).mean())
