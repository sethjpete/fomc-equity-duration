import sys; sys.path.insert(0,'/home/user/fomc-equity-duration/var_solve'); from load import *
import glob
from fomcdur.replication.intraday import match_permno
link=pd.read_parquet(R/'raw/taq/taqmclink.parquet')
nb=pd.concat([pd.read_parquet(f) for f in glob.glob(str(R/'raw/taq_chen/*.parquet'))])
nb['n_quotes']=nb.n_pre+nb.n_post
m=match_permno(nb,link)
b=base()[['permno','date','ret','me','beta']]
r=pd.read_pickle('/tmp/claude-0/r2.pkl')
rows={}
for t in r.index:
    f=R/f'raw/crsp/dsf_{t.year}.parquet'
    d=pd.read_parquet(f, columns=['permno','date','prc','ret']); d['date']=pd.to_datetime(d.date)
    days=np.sort(d.date.unique()); i=np.searchsorted(days,np.datetime64(t)); prev=days[i-1]
    pc=d[d.date==prev].set_index('permno').prc.abs().astype(float); cl=d[d.date==t].set_index('permno')
    x=m[m.date==t].set_index('permno')[['avg_pre','avg_post']].astype(float).join(b[b.date==t].set_index('permno')[['me','ret']],how='inner')
    x['pc']=pc; x['cl']=cl.prc.abs().astype(float); x['dret']=cl.ret.astype(float)
    x=x.dropna(); x=x[(x.pc>0)&(x.cl>0)]
    # adjust: price-change based; ignore dividends/splits on day (rare)
    x['r_pre']=x.avg_pre/x.pc-1; x['r_post']=x.cl/x.avg_post-1; x['r_cc']=x.cl/x.pc-1
    x=x[(x.r_pre.abs()<.2)&(x.r_post.abs()<.2)]
    w=x.me
    rows[t]=dict(r_pre=np.average(x.r_pre,weights=w), r40=np.average(x.ret,weights=w), r_post=np.average(x.r_post,weights=w), r_cc=np.average(x.r_cc,weights=w), r_pre_to_post=np.average(x.avg_post/x.pc-1,weights=w), r_s30_close=np.average(x.cl/x.avg_pre-1,weights=w))
P=pd.DataFrame(rows).T; P['E']=r.E
print(P.mul(1e4).round(1).to_string()); print(P.corr()['E'].round(3))
import statsmodels.api as sm
for xs in [['r40'],['r_pre','r40'],['r40','r_post'],['r_pre','r40','r_post'],['r_pre_to_post'],['r_s30_close']]:
    mm=sm.OLS(P.E,P[xs]).fit(); print(xs, mm.params.round(3).to_dict(), mm.tvalues.round(1).to_dict(), 'R2 %.3f'%mm.rsquared)
P.to_pickle('/tmp/claude-0/P.pkl')
