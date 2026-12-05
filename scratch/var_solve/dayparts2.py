import sys; sys.path.insert(0,'/home/user/fomc-equity-duration/var_solve'); from load import *
import glob, statsmodels.api as sm, itertools
from fomcdur.replication.intraday import match_permno
from fomcdur.clean.characteristics import compustat_characteristics, link_to_permno
link=pd.read_parquet(R/'raw/taq/taqmclink.parquet')
nb=pd.concat([pd.read_parquet(f) for f in glob.glob(str(R/'raw/taq_chen/*.parquet'))]); nb['n_quotes']=nb.n_pre+nb.n_post
m=match_permno(nb,link)
b=base()[['permno','date','ret','me','beta']]
funda=pd.read_parquet(R/'raw/compustat/funda.parquet'); lk=pd.read_parquet(R/'raw/compustat/ccm_link.parquet')
ch=link_to_permno(compustat_characteristics(funda),lk)[['permno','available','be']].dropna(); ch['permno']=ch.permno.astype('int64'); ch['available']=pd.to_datetime(ch.available)
P=pd.read_pickle('/tmp/claude-0/P.pkl')
rows={}
for t in P.index:
    d=pd.read_parquet(R/f'raw/crsp/dsf_{t.year}.parquet', columns=['permno','date','prc','ret']); d['date']=pd.to_datetime(d.date)
    days=np.sort(d.date.unique()); i=np.searchsorted(days,np.datetime64(t)); prev=days[i-1]
    pc=d[d.date==prev].set_index('permno').prc.abs().astype(float); cl=d[d.date==t].set_index('permno').prc.abs().astype(float)
    x=m[m.date==t].set_index('permno')[['avg_pre','avg_post']].astype(float).join(b[b.date==t].set_index('permno')[['me','ret','beta']],how='inner')
    x['pc']=pc; x['cl']=cl; x=x.dropna(); x=x[(x.pc>0)&(x.cl>0)]
    x['r_pre']=x.avg_pre/x.pc-1; x['r_post']=x.cl/x.avg_post-1; x['r_sc']=x.cl/x.avg_pre-1; x['r_cc']=x.cl/x.pc-1
    x=x[(x.r_pre.abs()<.2)&(x.r_post.abs()<.2)].reset_index()
    x['date']=t
    x=pd.merge_asof(x.sort_values('date'), ch.sort_values('available'), left_on='date', right_on='available', by='permno')
    x['bm']=x.be/x.me
    y=x[(x.bm>0)&((x.date-x.available).dt.days<550)]
    big=y.me>=y.me.median(); lo,hi=y.bm.quantile([.3,.7])
    def fac(col):
        vw=lambda s: np.average(s[col],weights=s.me)
        H=(vw(y[big&(y.bm>=hi)])+vw(y[~big&(y.bm>=hi)]))/2; L=(vw(y[big&(y.bm<=lo)])+vw(y[~big&(y.bm<=lo)]))/2
        Sm=(vw(y[~big&(y.bm>=hi)])+vw(y[~big&(y.bm<=lo)]))/2-(vw(y[big&(y.bm>=hi)])+vw(y[big&(y.bm<=lo)]))/2
        return H-L, Sm
    row={}
    for col in ['r_pre','ret','r_post','r_sc','r_cc']:
        h,s=fac(col); row['hml_'+col]=h; row['smb_'+col]=s; row['mkt_'+col]=np.average(x[col],weights=x.me)
        row['ew_'+col]=x[col].mean()
        # beta-weighted: low-beta minus high-beta
        q=x.beta.quantile([.3,.7]); row['bab_'+col]=np.average(x[x.beta<=q.iloc[0]][col],weights=x[x.beta<=q.iloc[0]].me)-np.average(x[x.beta>=q.iloc[1]][col],weights=x[x.beta>=q.iloc[1]].me)
    rows[t]=row
F=pd.DataFrame(rows).T; F['E']=P.E
F.to_pickle('/tmp/claude-0/F.pkl')
print(F.corr()['E'].sort_values().round(2).to_string())
cands=[c for c in F if c!='E']
for k in (1,2,3):
    res=[]
    for xs in itertools.combinations(cands,k):
        mm=sm.OLS(F.E,F[list(xs)].astype(float)).fit(); res.append((mm.rsquared,xs,mm.params.round(3).to_dict()))
    res.sort(key=lambda t:-t[0]); print(k); [print('  %.3f'%a,bb,c) for a,bb,c in res[:5]]
