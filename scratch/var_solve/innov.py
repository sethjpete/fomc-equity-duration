import sys; sys.path.insert(0,'/home/user/fomc-equity-duration/var_solve'); from load import *; from states import raw_states
import warnings; warnings.filterwarnings('ignore')
P=pd.read_pickle('/tmp/claude-0/P.pkl'); S=raw_states()
def run(cols, est='tm1'):
    z=S[cols].dropna(); out={}
    for t in P.index:
        h=z.loc[:t-pd.Timedelta(days=1)] if est=='tm1' else z.loc[:t]
        Y=h.iloc[1:].to_numpy(); X=np.column_stack([np.ones(len(h)-1),h.iloc[:-1].to_numpy()])
        B,*_=np.linalg.lstsq(X,Y,rcond=None); a=B[0]; G=B[1:].T
        p=z.index.get_loc(t); zt=z.iloc[p].to_numpy(); z1=z.iloc[p-1].to_numpy(); z2=z.iloc[p-2].to_numpy()
        u=zt-a-G@z1
        out[t]=dict(Gu=(G@u)[0], u_rm=u[0], fc=a[0]+G[0]@zt, fc_prev=a[0]+G[0]@z1, G2u=(G@G@u)[0])
    o=pd.DataFrame(out).T
    for c in o: print(cols[1], est, c, 'corr %.2f'%np.corrcoef(o[c],P.E)[0,1])
for cols in [['rm','dy','term','def','hml'],['rm','ldy','term','def','hml'],['rm','dy_daily','term','def','hml']]:
    for est in ['tm1','t']: run(cols,est)
