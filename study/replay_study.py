"""PairShop revision study. Input files and clock boundaries are documented in PROTOCOL.md."""
import os,sys,json,csv,resource,time,tempfile,subprocess,random,statistics,shutil
from pathlib import Path
import pairshop as ps
import numpy as np
here=Path(__file__).resolve().parent
base=here.parent
root=base.parent
out=here/'measurements'
def read(p):
    return json.loads(p.read_bytes())
def records(p):
    with p.open(encoding="utf-8-sig") as f:return list(csv.DictReader(f))
def write(p,rows):
    temp=p.with_suffix('.tmp')
    with temp.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    temp.replace(p)
def shop(name):
    return read(root/'04_Datasets/pairs'/f'{name}.json')['instance']
def fixed(name,rho=.5):
    data=shop(name)
    t=next(v for v in records(base/'summary/fixed_choice.csv') if v['case']==name and float(v['rho'])==rho)
    a=read(base/'results'/name/'plans_17.json')
    return data,[a[int(t[k+'_early'])] for k in ['nom','idx']],float(t['deadline_early'])
def identity(name):
    return next(v['canonical'] for v in records(root/'04_Datasets/provenance.csv') if v['case']==name)
def shared(plans):
    a,b=plans
    return sum(a.rows[i][0]==b.rows[i][0] for i in a.rows)/len(a.rows)
def precision(name,rho):
    data,rows,_=fixed(name,float(selected[name]))
    plans=[ps.validate(data,x) for x in rows]
    assert plans[0].rows!=plans[1].rows
    rs=[]
    for cv in (.1,.2,.3):
        cal=ps.samples([plans[0]],2048,identity(name),cv,rho,'calibration_v2',('early',))['early'][0]
        d=np.sort(cal)[1023]
        ref=ps.samples(plans,65536,8217,cv,rho,'reference5')
        for r in range(30):
            paired=ps.samples(plans,4096,3000+r,cv,rho,'paired5')
            independent=ps.samples([plans[1]],4096,3000+r,cv,rho,'separate5')
            for policy in ('early','floor'):
                u,v=ref[policy]<=d
                a,b=paired[policy]<=d
                c=independent[policy][0]<=d
                for n in [128,256,512,1024,2048,4096]:
                    rs.append(dict(case=name,ops=len(plans[0].rows),shared=shared(plans),source_rho=selected[name],rho=rho,cv=cv,policy=policy,deadline=d,rep=r,n=n,
                        a=int(a[:n].sum()),b=int(b[:n].sum()),ind=int(c[:n].sum()),ra=int(u.sum()),rb=int(v.sum()),ref_n=len(u)))
    return rs
def common(name):
    data=shop(name)
    arms=['pair','pj','js_avail','js']
    ids=[(s,k) for s in (17,73,149) for k in arms]
    plans=[ps.validate(data,read(base/'comparison/runs'/f'{name}-{k}-{s}.json')['plan']) for s,k in ids]
    _,rows,original=fixed(name)
    allp=plans+[ps.validate(data,rows[0])]
    cal=ps.samples(allp,2048,identity(name),.2,.5,'calibration_v2',('early',))['early']
    low=lambda x:float(np.sort(x)[len(x)//2-1])
    pool=np.concatenate([np.repeat(v,2 if i%4<2 else 1) for i,v in enumerate(cal[:-1])])
    ds=[low(cal[-1]),low(pool)]
    assert abs(ds[0]-original)<1e-7
    res=[]
    for s in (17,73,149):
        block=[p for p,(seed,k) in zip(plans,ids) if s==seed]
        y=ps.samples(block,2048,s,.2,.5,'holdout')
        for rule in y:
            for i,k in enumerate(arms):
                for tag,d in zip(('original','pooled'),ds):
                    res.append(dict(case=name,seed=s,arm=k,rule=rule,calibration=tag,deadline=d,**ps.counts(y[rule][i],y[rule][0],d)))
    return res
def scalar(data,p,t,n):
    edges={i:[] for i in p.rows}
    for r in data['precedences']:edges[r['after']].append(r['before'])
    order=sorted(p.rows,key=lambda i:p.rows[i][1])
    ans=[]
    for k in range(n):
        done,avail={},{}
        for i in order:
            m,a,b=p.rows[i]
            ready=avail.get(m,0.)
            for j in edges[i]:ready=max(ready,done[j])
            done[i]=avail[m]=ready+float(t[i,m][k])
        ans.append(max(done.values()))
    return ans
def scale(name,n,rep):
    data,rows,d=fixed(name)
    tick=time.perf_counter
    t=tick()
    pp=[ps.validate(data,v) for v in rows]
    validate=tick()-t
    with tempfile.TemporaryDirectory(dir=here) as tmp:
        t=tick()
        z=ps.report(data,d,Path(tmp)/'report',a=rows[0],b=rows[1],n=n,seed=17+rep)
        duration=tick()-t
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
        size=sum(f.stat().st_size for f in (Path(tmp)/'report').iterdir())
    gen=replay=0.
    traces=[]
    it=ps.durations(pp,n=n,seed=[pp[0].identity,17+rep],cv=.2,rho=.5,stream='holdout')
    for _ in range(n//512+(n%512>0)):
        t=tick();table=next(it);gen+=tick()-t
        t=tick();v=np.array([[ps.replay(p,table,r) for p in pp] for r in ('early','floor')]);replay+=tick()-t
        traces.append(v)
    a=np.concatenate(traces,axis=2)
    for j,r in enumerate(('early','floor')):
        q=ps.counts(*a[j],d)
        assert all(z['results'][r][k]==v for k,v in q.items())
    scalar_s=vector_s=err=None
    if n==2048:
        # Same 2048 values supplied to both engines, one plan and one rule.
        tab=next(ps.durations(pp[:1],n=n,seed=521+rep,batch=n))
        for task in (['S','V'] if rep%2==0 else ['V','S']):
            t=tick()
            if task=='S':sv=scalar(data,pp[0],tab,n);scalar_s=tick()-t
            else:vv=ps.replay(pp[0],tab,'early');vector_s=tick()-t
        err=float(np.max(np.abs(vv-sv)))
        assert err<1e-7
    return [dict(case=name,ops=len(pp[0].rows),n=n,rep=rep,validation_s=validate,draw_s=gen,replay_s=replay,report_s=duration,peak_mib=rss,bytes=size,scalar_s=scalar_s,vector_s=vector_s,max_error=err)]
sel=records(base/'summary/rule_audit.csv')
selected={r['case']:r['rho'] for r in sel if r['panel']=='generated' or r['case']=='mk03'}
def jobs():
    assert len(selected)==12
    ids=sorted({r['case'] for r in records(base/'comparison/cases.csv') if r['group']=='shared'})
    assert len(ids)==31
    tasks=[('common',name) for name in ids]+[('precision',name,x) for name in sorted(selected) for x in (0.,.5)]
    pool=records(base/'timetables/index.csv')
    for ops in [50,200,300,800]:
        cases=sorted([r['case'] for r in pool if r['group']=='generated' and int(r['ops'])==ops],key=identity)[:3]
        assert len(cases)==3
        tasks.extend(('scale',name,n,rep) for name in cases for n in (256,512,1024,2048,4096,8192,16384) for rep in range(3))
    random.Random(912).shuffle(tasks)
    return tasks
def run(job):
    f=out/('-'.join(map(str,job))+'.csv')
    if f.exists():return
    data={'scale':scale,'precision':precision,'common':common}[job[0]](*job[1:])
    write(f,data)
def cpu():
    a=list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
    return sum(a),a[3]+a[4]
def batch(workers,reserve):
    out.mkdir(exist_ok=True)
    queue=jobs()
    cpus=sorted(os.sched_getaffinity(0))[:workers]
    live={}
    old=cpu()
    errors=[]
    while live or queue:
        time.sleep(.25)
        for i,pr in list(live.items()):
            if pr.poll() is not None:
                if pr.returncode:errors.append(pr.args[-1])
                del live[i]
        new=cpu()
        load=1-(new[1]-old[1])/max(1,new[0]-old[0]);old=new
        free=shutil.disk_usage(here).free/2**30
        cap=min(len(cpus),max(0,len(live)+int((.55-load)*os.cpu_count())))
        if free<reserve:raise RuntimeError('disk reserve')
        for i in cpus:
            if len(live)>=cap or not queue:break
            if i not in live:
                live[i]=subprocess.Popen(['taskset','-c',str(i),sys.executable,str(Path(__file__).resolve()),'one',json.dumps(queue.pop())])
        print(round(load*100,2),round(free,2),len(live),len(queue),len(errors),flush=True)
    if errors:raise RuntimeError(errors)
if __name__=='__main__':
    if sys.argv[1]=='one':
        out.mkdir(exist_ok=True)
        run(json.loads(sys.argv[2]))
    elif sys.argv[1]=='all':
        batch(int(sys.argv[2]),float(sys.argv[3]))
    else:raise ValueError('expected one or all')

