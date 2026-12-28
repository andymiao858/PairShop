"""Descriptive instance bootstrap for the purposive panel. No claim of population coverage."""
from pathlib import Path
import pandas as pd,numpy as np
p=Path(__file__).resolve().parent
z=pd.read_csv(p/'precision_cells.csv')
rng=np.random.default_rng(30173)
n=10000
idx=rng.integers(0,12,(n,12))
rows=[]
for k,t in z.groupby('n'):
    d=t.groupby('case')[['p2','i2']].mean().sort_index()
    assert len(d)==12
    pm,im=np.sqrt(d.values[idx].mean(axis=1)).T
    vals=dict(paired=pm,independent=im,reduction=im-pm)
    r={'n':k}
    for label,data in vals.items():
        r[label+'_low'],r[label+'_high']=np.quantile(data,[.025,.975])
    rows.append(r)
a=pd.DataFrame(rows)
a.to_csv(p/'precision_intervals.csv',index=False)
print(a.round(3).to_string(index=False))
print(z[z.n==2048].groupby('case')[['shared','ratio']].median().round(2))
print(pd.read_csv(p/'common_summary.csv').query("panel=='public' and calibration=='pooled' and rule=='early'"))

