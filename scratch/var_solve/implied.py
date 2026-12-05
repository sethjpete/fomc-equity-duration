import sys; sys.path.insert(0,'/home/user/fomc-equity-duration/var_solve'); from load import *
b = base(); c = chen('all')[['permno','date','duration']]; c['permno']=c.permno.astype(int)
m = b.merge(c, on=['permno','date'])
m['imp'] = 9.75*(-m.ret)/m.duration
rows=[]
for d,g in m.groupby('date'):
    X=np.column_stack([np.ones(len(g)), g.beta]); y=g.imp.values
    co,*_=np.linalg.lstsq(X,y,rcond=None); fit=X@co; r2=1-((y-fit)**2).sum()/((y-y.mean())**2).sum()
    # robust: median of implied ER^M given drf (as written)
    er = (g.imp - (1-g.beta)*g.drf)/g.beta
    rows.append(dict(date=d.date(), n=len(g), drf_bp=g.drf.iloc[0]*1e4, a_bp=co[0]*1e4, slope_bp=co[1]*1e4, aplusb_bp=(co[0]+co[1])*1e4, r2=r2,
        med_imp_bp=np.median(g.imp)*1e4, med_erm_bp=np.median(er)*1e4, share_imp_pos=(g.imp>0).mean(),
        mkt40_bp=np.average(g.ret,weights=g.me)*1e4, ew40_bp=g.ret.mean()*1e4, sign_ret_pos=(g.ret>0).mean()))
r=pd.DataFrame(rows); pd.set_option('display.width',250); print(r.round(2).to_string())
