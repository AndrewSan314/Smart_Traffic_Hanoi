"""Run eligible batches, with disjoint training, selection and held-out cohorts."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
import sys
from cau_giay_bench.run import stamp
from .gate import TLS, OUT, TRAIN, SELECT, read, sha, once
from .calibrate import simulation, LOCK
from .engine import run, location
from .capacity import MIXES, FIT, fit
from .policy import Proposal
from .compare import condensed, compare
from .gap import training, calibrate, run_gap, CHOICE
from .verify import verify
from statistics import mean

BASE=('fixed','webster','gap','mp','scmp','g2p','stopped','random')
FORMS=('weighted','cap')
HORIZONS=(10,15,20,30)
METHODS=('p1','p2','p3')
TUNING=OUT/'selection.json'


def key(m,d,form='weighted'):
    if form not in FORMS:
        raise ValueError(form)
    return (('cap-' if form=='cap' else '')+f'{m}-{d}') if m in METHODS else m


def parse(name):
    if name in BASE or name=='lane':
        return name,None
    m,d=name.removeprefix('cap-').split('-')
    if m not in METHODS or int(d) not in HORIZONS:
        raise ValueError(name)
    return m,int(d)


def baselines():
    return [('select','base',n,m,s) for n in (3,2) for s in SELECT for m in BASE]


def grid_jobs():
    grid=['lane']+[key(m,d,f) for f in FORMS for d in HORIZONS for m in METHODS]
    return [('select','base',3,m,s) for s in SELECT for m in grid]


def jobs_mu():
    return [('train',v,3,'fixed',s) for v in MIXES for s in TRAIN]


@lru_cache(None)
def capacity():
    d=read(FIT)
    if d['seeds']!=list(TRAIN) or d['simulation']!=sha(LOCK):
        raise ValueError(FIT)
    return d


def worker(job):
    stage,variant,n,method,seed=job
    area=None
    if variant.startswith('ward-'):
        from .area import Area
        area=Area(variant,seed,stage)
    name=method.removesuffix('-only')
    rerun=name.startswith('tie-')
    if rerun:
        if stage!='select' or name[4:] not in ('lane','p2-15','unit-lane','unit-p2-15'):
            raise ValueError(job)
        name=name[4:]
    agents={}
    extra={}
    if name=='gap' or name.startswith('gap-'):
        r=run_gap(job)
        return job,round(r['groups']['all']['wait'],3),r['collisions'],round(r['wall'],2)
    if name.startswith('rl-'):
        from .rl import deployed
        agents,extra=deployed(name,area)
    else:
        power=0.5 if name.startswith('sqrt-') else 0 if name.startswith('unit-') else 1
        m,d=parse(name.removeprefix('sqrt-').removeprefix('unit-'))
        if d or m=='lane':
            form='cap' if name.startswith('cap-') else 'weighted'
            keys=area.nodes if area and not method.endswith('-only') else (TLS,)
            agents={k:Proposal(m,capacity(),d or 10,form,power) for k in keys}
            extra=dict(fit=sha(FIT),horizon=d,form=form)
            if power!=1:
                extra['exponent']=power
            if rerun or stage=='test':
                from .policy import REL_TOL
                extra['tie_relative_tolerance']=REL_TOL
    r=area.run(job,agents,extra) if area else run(job,agents,extra)
    if area:
        from .area import measures
        r={**r,**measures(job)}
    return job,round(r['groups']['all']['wait'],3),r['collisions'],round(r['wall'],2)


def batch(jobs,workers):
    simulation()
    if not 1<=workers<=14 or len(set(jobs))!=len(jobs):
        raise ValueError(workers)
    pending=[]
    for job in jobs:
        p=location(job)/'result.json'
        if p.exists():
            r=read(p)
            if r['simulation']!=sha(LOCK) or r['job']!=list(job):
                raise ValueError(p)
        else:
            pending.append(job)
    print(stamp(),'remaining',len(pending),flush=True)
    if not pending:
        return
    with ProcessPoolExecutor(min(len(pending),workers)) as pool:
        for f in as_completed([pool.submit(worker,j) for j in pending]):
            print(stamp(),*f.result(),flush=True)


def selected(m,n=3,variant='base'):
    rows=[]
    for s in SELECT:
        job=('select',variant,n,m,s)
        row=read(location(job)/'result.json')
        if row['job']!=list(job) or row['teleports'] or row['simulation']!=sha(LOCK):
            raise ValueError(job)
        if variant.startswith('ward-'):
            from .area import measures
            row={**row,**measures(job)}
        rows.append(condensed(row))
    return rows


def score(m,n=3,variant='base'):
    return mean(r['wait'] for r in selected(m,n,variant))


def baseline(workers):
    batch(training(),workers)
    calibrate()
    batch(baselines(),workers)
    once(OUT/'baseline.json',dict(audit=verify(baselines()),gap=sha(CHOICE),
         refs={str(n):min(BASE[:-1],key=lambda x:score(x,n)) for n in (3,2)}))


def pick_form(grid):
    horizons={f:min(HORIZONS,key=lambda d:mean(grid[f][d].values())) for f in FORMS}
    form=min(FORMS,key=lambda f:grid[f][horizons[f]]['p3'])
    return form,horizons


def tune(workers):
    fit()
    refs=read(OUT/'baseline.json')['refs']
    jobs=grid_jobs()
    batch(jobs,workers)
    grid={f:{d:{m:score(key(m,d,f)) for m in METHODS} for d in HORIZONS} for f in FORMS}
    form,horizons=pick_form(grid)
    d=horizons[form]
    candidates=['lane']+[key(m,horizons[f],f) for f in FORMS for m in METHODS]
    second=[('select','base',2,m,s) for s in SELECT for m in candidates]
    batch(second,workers)
    comparisons={}
    for n in (3,2):
        for m in (*BASE,*candidates):
            comparisons[f'{n}/{m}']={r:compare(selected(m,n),selected(r,n),SELECT)
                                     for r in dict.fromkeys((refs[str(n)],'mp','scmp','random','lane'))}
    once(TUNING,dict(horizon=d,form=form,horizons=horizons,grid=grid,refs=refs,
        comparisons=comparisons,fit=sha(FIT),audit=verify(jobs+second),
        final=key('p3',d,form),criterion='min mean P1-P3 per form, then min P3, three phases'))
    print('form',form,'horizon',d,grid,refs,flush=True)


if __name__=='__main__':
    _,phase,w=sys.argv
    workers=int(w)
    if phase=='baseline':
        baseline(workers)
    elif phase=='mu':
        batch(jobs_mu(),workers)
        fit()
    elif phase=='tune':
        tune(workers)
    else:
        raise ValueError(phase)
