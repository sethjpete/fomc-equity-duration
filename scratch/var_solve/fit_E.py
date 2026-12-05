import sys; sys.path.insert(0,'/home/user/fomc-equity-duration/var_solve'); from load import *; from states import raw_states
exec(open('/home/user/fomc-equity-duration/var_solve/implied.py').read().split("r=pd.DataFrame")[0])
r=pd.DataFrame(rows); r['date']=pd.to_datetime(r.date); r=r.set_index('date')
r['E']=-r.med_erm_bp/1e4  # his VAR dER_M (flip convention), decimal
S=raw_states(); dS=S.diff()
for c in ['rm','dy','ldy','term','def','hml']: r['dz_'+c]=dS[c].reindex(r.index); r['z_'+c]=S[c].reindex(r.index)
r['rm_lag']=S.rm.shift(1).reindex(r.index)
r['mkt40']=r.mkt40_bp/1e4
print(r[['E','mkt40','z_rm','rm_lag','dz_dy','dz_ldy','dz_term','dz_def','z_hml']].mul(1e4).round(1).to_string())
print(r[['E','mkt40','z_rm','dz_rm','dz_dy','dz_ldy','dz_term','dz_def','z_hml','dz_hml']].corr()['E'].round(2))
import statsmodels.api as sm
for xs in [['mkt40'],['z_rm'],['dz_rm'],['z_rm','rm_lag'],['dz_rm','dz_dy','dz_term','dz_def','dz_hml'],['dz_rm','dz_ldy','dz_term','dz_def','dz_hml']]:
    m=sm.OLS(r.E, r[xs]).fit(); print(xs, m.params.round(4).to_dict(), 'R2 %.3f'%m.rsquared)
r.to_pickle('/tmp/claude-0/r.pkl')
