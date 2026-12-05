import sys; sys.path.insert(0,'/home/user/fomc-equity-duration/var_solve'); from load import *
from fomcdur.data import french
def fred(s):
    d=pd.read_csv(R/'raw/fred'/f'{s}.csv'); d.columns=['date',s]; d['date']=pd.to_datetime(d.date)
    return d.set_index('date')[s].apply(pd.to_numeric, errors='coerce')
def raw_states():
    d=pd.read_parquet(R/'raw/crsp/dsi.parquet'); d['date']=pd.to_datetime(d.date); d=d.set_index('date').astype(float)
    y=pd.concat([fred(s) for s in ['DGS10','DTB3','DBAA','DAAA']],axis=1).ffill().reindex(d.index).ffill()
    ff=french.load_factors(); ff.index=pd.to_datetime(ff.index)
    out=pd.DataFrame(index=d.index)
    out['rm']=d.vwretd; out['rmx']=d.vwretx
    lvl=(1+d.vwretx).cumprod(); div=(d.vwretd-d.vwretx)*lvl.shift(1)
    out['dy']=div.rolling(252,min_periods=200).sum()/lvl
    out['ldy']=np.log(out.dy)
    out['dy_daily']=d.vwretd-d.vwretx
    out['term']=(y.DGS10-y.DTB3)/100; out['def']=(y.DBAA-y.DAAA)/100
    out['hml']=ff['HML'].reindex(d.index)
    out['mktrf']=ff['Mkt_RF'].reindex(d.index); out['rf']=ff['RF'].reindex(d.index)
    out['tb3']=y.DTB3/100
    return out

def more_states():
    S=raw_states()
    d=pd.read_parquet(R/'raw/crsp/dsi.parquet'); d['date']=pd.to_datetime(d.date); d=d.set_index('date').astype(float)
    dd=d.vwretd-d.vwretx
    S['dy_sum']=dd.rolling(252,min_periods=240).sum()
    S['ldy_sum']=np.log(S.dy_sum)
    S['dy_sum365']=dd.rolling(365,min_periods=300).sum()  # obs-count window
    lvl=(1+d.vwretx).cumprod(); div=dd*lvl.shift(1)
    S['dy_m']=div.rolling(21).sum()/lvl*12  # last-month dividends annualized
    return S
