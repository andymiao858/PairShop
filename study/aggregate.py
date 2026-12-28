"""Numerical verification and descriptive summaries. Run after replay_study on a copy."""
import pandas as pd,numpy as np,json
from pathlib import Path
p=Path(__file__).resolve().parent
s=p.parent/'summary'
def save(x,name):
    x.to_csv(p/(name+'.csv'),index=False)
def switches():
    z=pd.read_csv(s/'fixed_choice.csv')
    assert len(z)==120 and z.case.nunique()==60
    rows=[]
    for _,a in z.iterrows():
        plans=json.loads((s.parent/'results'/a['case']/'plans_17.json').read_bytes())
        i,j=a['nom_early'],a['idx_early']
        assert (i,j)==(a.nom_floor,a.idx_floor)
        u,v=plans[i],plans[j]
        m=lambda x:{row["operation"]:row["machine"] for row in x}
        left,right=m(u),m(v)
        moved=sum(left[k]!=right[k] for k in left)
        for rule in ['early','floor']:
            w,l,b,h,n=[int(a[k+'_'+rule]) for k in ['rescued','new_misses','both','neither','n']]
            assert w+l+b+h==n==2048
            net=(w-l)/n
            change=(w+l)/n
            assert abs(net*100-a['delta_pp_'+rule])<1e-8
            se=np.sqrt((change-net**2)/(n-1))
            rows.append(dict(case=a['case'],panel=a.group_early,rho=a.rho,rule=rule,distinct=u!=v,moved=moved,ops=len(u),both=b,rescued=w,new_misses=l,neither=h,n=n,net=100*net,switch=100*change,cancel=200*min(w,l)/n,se_pp=100*se))
    x=pd.DataFrame(rows)
    save(x,'all_pairs')
    result=[]
    for rule in ['early','floor']:
        f=x[x.rule==rule]
        assert f.distinct.sum()==23 and (f[~f.distinct]['switch']==0).all()
        for group,g in [('full',f),('changed',f[f.distinct]),('queue_only',f[f.distinct&(f.moved==0)]),('reroute',f[f.moved>0])]:
            small=g.net.abs()<1
            result.append(dict(rule=rule,group=group,settings=len(g),cases=g.case.nunique(),net=g.net.mean(),switch=g.switch.mean(),cancel=g.cancel.mean(),bilateral=((g.rescued>0)&(g.new_misses>0)).sum(),near=small.sum(),over5=(small&(g.switch>5)).sum(),over10=(small&(g.switch>10)).sum()))
    y=pd.DataFrame(result);save(y,'switch_summary')
    print(y.round(3).to_string(index=False))
    print(x[(x.net.abs()<1)&(x.switch>5)][['case','rho','rule','net','switch']].to_string(index=False))
def load(group,count):
    files=sorted((p/'measurements').glob(group+'-*.csv'))
    assert len(files)==count,(group,len(files))
    return pd.concat([pd.read_csv(f) for f in files],ignore_index=True)
def common():
    c=load('common',31)
    assert len(c)==1488 and not c.duplicated(['case','seed','arm','rule','calibration']).any()
    assert (c[['rescued','new_misses','neither','both']].sum(axis=1)==2048).all()
    old=pd.read_csv(p.parent/'comparison/ledger.csv').query("track=='runs'")
    orig=c[c.calibration=='original'].merge(old,left_on=['case','seed','arm'],right_on=['case','seed','engine'],validate='many_to_one')
    assert len(orig)==744 and np.allclose(orig.A_pct,np.where(orig.rule=='early',orig.early,orig.floor))
    c['switch']=100*(c.rescued+c.new_misses)/2048
    c['panel']=np.where(c.case.str.startswith('dev'),'generated','public')
    save(c,'common_full')
    m=c.groupby(['case','panel','arm','rule','calibration'],as_index=False)[['A_pct','B_pct','delta_pp','switch']].mean()
    y=pd.concat([m,m.assign(panel='all')]).groupby(['panel','arm','rule','calibration'],as_index=False).agg(cases=('case','size'),pct=('A_pct','mean'),delta=('delta_pp','mean'),switch=('switch','mean'))
    save(y,'common_summary')
    print(y.query("rule=='early' and panel!='generated'").round(3).to_string(index=False))
def precision():
    a=load('precision',24)
    assert len(a)==25920 and not a.duplicated(['case','cv','rho','policy','rep','n']).any()
    a['paired']=100*(a.b-a.a)/a.n
    a['independent']=100*(a.ind-a.a)/a.n
    a['reference']=100*(a.rb-a.ra)/a.ref_n
    for col in ('paired','independent'):
        a[col+'_sq']=(a[col]-a.reference)**2
    z=a.groupby(['case','cv','rho','policy','shared','n'],as_index=False).agg(pvar=('paired','var'),ivar=('independent','var'),p2=('paired_sq','mean'),i2=('independent_sq','mean'),ref=('reference','first'),reps=('rep','size'))
    assert (z.reps==30).all()
    z['ratio']=np.where((z.pvar>0)&(z.ivar>0),z.ivar/z.pvar,np.nan)
    z['same_machines']=z.shared==1
    save(z,'precision_cells')
    def table(q):
        return q.groupby('n',as_index=False).agg(cells=('ratio','size'),valid=('ratio','count'),vrr=('ratio','median'),gt1=('ratio',lambda t:(t>1).sum()),rmse_p=('p2',lambda t:np.sqrt(t.mean())),rmse_i=('i2',lambda t:np.sqrt(t.mean())))
    t=table(z);save(t,'precision_summary');print(t.round(3).to_string(index=False))
    by=pd.concat([table(d).assign(route=str(k)) for k,d in z.groupby('same_machines')])
    save(by,'sharing');print(by.query('n==2048').round(3).to_string(index=False))
def scale():
    a=load('scale',252)
    assert len(a)==252 and not a.duplicated(['case','n','rep']).any()
    assert a.max_error.count()==36 and a.max_error.max()<1e-7
    a['speed']=a.scalar_s/a.vector_s
    save(a,'scale_raw')
    x=a.groupby(['ops','n'],as_index=False)[['validation_s','draw_s','replay_s','report_s','peak_mib','bytes','scalar_s','vector_s','speed']].median()
    save(x,'scale_summary');print(x.query('n in [2048,16384]').round(4).to_string(index=False))
    print('speed median',a.speed.median(),'max err',a.max_error.max())
if __name__=='__main__':
    switches()
    if (p/'measurements').exists():common();precision();scale()
