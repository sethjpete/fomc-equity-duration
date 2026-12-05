import sys; sys.path.insert(0,'/home/user/fomc-equity-duration/var_solve'); from load import *; from states import more_states
import warnings; warnings.filterwarnings('ignore')
P=pd.read_pickle('/tmp/claude-0/P.pkl'); S=more_states()
def E_for(cols, est='tm1', start=None):
    z=S[cols].dropna()
    if start: z=z.loc[start:]
    out={}
    for t in P.index:
        h=z.loc[:t-pd.Timedelta(days=1)] if est=='tm1' else z
        Y=h.iloc[1:].to_numpy(); X=np.column_stack([np.ones(len(h)-1),h.iloc[:-1].to_numpy()])
        B,*_=np.linalg.lstsq(X,Y,rcond=None); p=z.index.get_loc(t)
        out[t]=B[1:,0]@(z.iloc[p].to_numpy()-z.iloc[p-1].to_numpy())
    return pd.Series(out)
for dy in ['dy_sum','ldy_sum','dy_sum365','dy_m']:
    for rr in ['rm','rmx']:
        for est in ['tm1','full']:
            e=E_for([rr,dy,'term','def','hml'],est); k=(e*P.E).sum()/(e*e).sum()
            print(dy, rr, est, 'corr %.3f'%np.corrcoef(e,P.E)[0,1], 'k %.2f'%k)
