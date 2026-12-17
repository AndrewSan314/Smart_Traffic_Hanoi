"""Predeclared paired measures. Statistical units are traffic seeds, not vehicles."""
from statistics import mean, stdev
from math import sqrt
from .gate import TURN, SELECT, TEST

CRITICAL={len(SELECT):2.262157163,len(TEST):2.093024054}


def interval(diffs):
    a=mean(diffs)
    half=CRITICAL[len(diffs)]*stdev(diffs)/sqrt(len(diffs))
    return a,a-half,a+half


def issues(metrics,arrivals,reference,upper):
    bad=[]
    for m,(x,y) in metrics.items():
        margin=2 if m in TURN and y<20 else y*.05
        if x-y>margin+1e-9:
            bad.append(m)
    if arrivals+1e-8<reference*.999:
        bad.append('arrived')
    if upper>=0:
        bad.append('ci')
    return bad


def condensed(r):
    a=r['groups']['all']
    d=dict(seed=r['seed'],network=r['net_sha'],route=r['route_sha'],phases=r['phases'],
           wait=a['wait'],outside=a['delay'],inside=a['wait']-a['delay'],p95=a['p95'],
           travel=a['travel'],arrived=a['arrived'],n=a['n'],collisions=r['collisions'],
           pending=a['pending'],running=a['running'],queue=a['queue'])
    for k in ('motorcycle','car',*TURN):
        d[k]=r['groups'][k]['wait']
    return d


def merge(rows):
    if not rows:
        raise ValueError('Empty cohort')
    out={}
    for k in rows[0]:
        if k in ('seed','network','route','phases'):
            if len({r[k] for r in rows})!=1:
                raise ValueError(k)
            out[k]=rows[0][k]
        else:
            out[k]=mean(r[k] for r in rows)
    return out


def compare(rows,ref,seeds):
    if not (list(seeds)==[r['seed'] for r in rows]==[r['seed'] for r in ref]):
        raise ValueError('Incomplete or duplicate seed pairs')
    for a,b in zip(rows,ref,strict=True):
        if any(a[k]!=b[k] for k in ('network','route','phases','n')):
            raise ValueError('Unpaired')
    ci=interval([a['wait']-b['wait'] for a,b in zip(rows,ref)])
    pairs={k:tuple(mean(r[k] for r in group) for group in (rows,ref))
           for k in ('motorcycle','car','p95',*TURN)}
    a,b=(sum(r['arrived'] for r in group) for group in (rows,ref))
    bad=issues(pairs,a,b,ci[2])
    return dict(delta=ci[0],lo=ci[1],hi=ci[2],pct=100*ci[0]/mean(r['wait'] for r in ref),
                arrivals=a-b,issues=bad,passed=not bad,
                changes={k:x-y for k,(x,y) in pairs.items()})
