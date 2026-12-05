import sys; sys.path.insert(0,'/home/user/fomc-equity-duration/var_solve'); from load import *; from states import raw_states
import statsmodels.api as sm, warnings; warnings.filterwarnings('ignore')
P=pd.read_pickle('/tmp/claude-0/P.pkl'); S=raw_states()
ev=pd.read_csv('/home/user/fomc-equity-duration/config/chen_table_a1.csv',comment='#',parse_dates=['date'])
evd=list(ev.date)
prev={t: evd[evd.index(t)-1] for t in P.index}
cols=['rm','dy','ldy','term','def','hml']
D=pd.DataFrame({c: [S[c].get(t)-S[c].get(prev[t]) for t in P.index] for c in cols}, index=P.index)
D['E']=P.E
print(D.corr()['E'].round(2))
for xs in [['rm','dy','term','def','hml'],['rm','ldy','term','def','hml'],['rm'],['dy'],['rm','dy']]:
    m=sm.OLS(D.E,D[xs]).fit(); print(xs, m.params.round(4).to_dict(), 'R2 %.3f'%m.rsquared)
