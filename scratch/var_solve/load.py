import numpy as np, pandas as pd, pyreadstat
from pathlib import Path
R = Path('/home/user/fomc-equity-duration/data')
def sas_date(s):
    s = pd.Series(s)
    if not np.issubdtype(s.dtype, np.number): return pd.to_datetime(s)
    return pd.to_datetime('1960-01-01') + pd.to_timedelta(s.astype(float), unit='D')
def chen(name='all'):
    f = {'all':'duration_all_estimates','t1':'duration_table1','t2':'duration_size_return_table2'}[name]
    df, _ = pyreadstat.read_sas7bdat(str(R/'raw/chen'/f'{f}.sas7bdat'))
    if 'eventdate' in df: df['date'] = sas_date(df['eventdate']).values
    return df
def base():
    d = pd.read_parquet(R/'processed/chen_exact_D.parquet'); d['date']=pd.to_datetime(d['date']); return d
