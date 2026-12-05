import sys; sys.path.insert(0,'/home/user/fomc-equity-duration/var_solve'); from load import *; from states import raw_states
import warnings; warnings.filterwarnings('ignore')
r=pd.read_pickle('/tmp/claude-0/r.pkl'); f=pd.read_pickle('/tmp/claude-0/f40.pkl'); r=r.join(f)
S=raw_states()
def forecast_path(cols, start='1990-01-01'):
    z=S[cols].loc[start:].dropna()
    # one fit per event year-ish: fit through t-1 of each event, compute forecast series around event
    out={}
    for t in r.index:
        hist=z.loc[:t-pd.Timedelta(days=1)]
        Y=hist.iloc[1:].to_numpy(); X=np.column_stack([np.ones(len(hist)-1), hist.iloc[:-1].to_numpy()])
        B,*_=np.linalg.lstsq(X,Y,rcond=None)
        p=z.index.get_loc(t); fc=B[0,0]+z.iloc[p-3:p+4].to_numpy()@B[1:,0]
        out[t]=dict(zip(range(-3,4),fc))
    return pd.DataFrame(out).T
def sc(e):
    e=e.astype(float); k=(e*r.E).sum()/(e*e).sum(); return round(k,3), round(np.corrcoef(e,r.E)[0,1],3)
for cols in [['rm','dy','term','def','hml'],['rm','ldy','term','def','hml'],['rm','dy_daily','term','def','hml']]:
    fp=forecast_path(cols)
    print(cols)
    for sh in range(-2,3):
        print('  diff at', sh, sc(fp[sh]-fp[sh-1]), ' level',sh, sc(fp[sh]))
