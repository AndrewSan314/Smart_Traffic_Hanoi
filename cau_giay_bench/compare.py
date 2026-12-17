"""Paired inference. Lower wait is better. Use one equally weighted observation per seed."""
import json
from statistics import mean
from .inputs import OUT, SELECT, TURN
from .metrics import paired

RULES=('fixed','webster','actuated','mp','scmp','g2p','stopped')
MODELS=('mplight','g2p-mplight','e2-mplight','e3-mplight','e4-mplight')
VARIANTS=('load70','load130','mix70','mix80','mix90')
WARD=('ward-low','ward-mid','ward-high')


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def cases(method,n=3,variant='base',seeds=SELECT):
    stage='core'
    if (method in MODELS or method.startswith('e4-i')) and list(seeds)==list(SELECT) and variant=='base':
        ck=load(OUT/'models'/f'p{n}'/method/'selected.json')
        stage=f"validation/e{ck['episode']:03d}"
    return [load(OUT/'runs'/stage/variant/f'p{n}'/method/str(s)/'result.json') for s in seeds]


def values(rows,k='wait',group='all'):
    return [r['groups'][group][k] for r in rows]


def avg(rows,k='wait',group='all'):
    return mean(values(rows,k,group))


def pct(a,b):
    if b==0:
        return 0. if a==0 else None
    return 100*(a-b)/b


def contrast(rows,ref):
    left,right=(sorted(x,key=lambda r:r['seed']) for x in (rows,ref))
    if len({r['seed'] for r in left})!=len(left):
        raise ValueError("Repeated seed")
    for a,b in zip(left,right,strict=True):
        if any(a[k]!=b[k] for k in ('seed','net_sha','route_sha','phases')):
            raise ValueError('Unpaired experiment')
    ci=paired(values(left),values(right))
    changes={g:pct(avg(left,'wait',g),avg(right,'wait',g)) for g in ('motorcycle','car',*TURN)}
    changes['p95']=pct(avg(left,'p95'),avg(right,'p95'))
    issues=[g for g,x in changes.items() if x is None or x>5+1e-9]
    arrivals=sum(values(left,'arrived'))-sum(values(right,'arrived'))
    if arrivals<0:
        issues.append('arrived')
    if ci[2]>=0:
        issues.append('ci')
    return dict(ci=ci,pct=pct(avg(left),avg(right)),arrival_delta=arrivals,
                changes=changes,issues=issues,passes=not issues)


def best(methods,n=3,variant='base',seeds=SELECT):
    return min(methods,key=lambda m:avg(cases(m,n,variant,seeds)))


if __name__=='__main__':
    import sys
    for n in (3,2):
        ref=best(RULES,n)
        for m in sys.argv[1:]:
            rows=cases(m,n)
            v=contrast(rows,cases(ref,n))
            print(n,m,ref,round(avg(rows),2),[round(x,2) for x in v['ci']],v['issues'],v['arrival_delta'])
