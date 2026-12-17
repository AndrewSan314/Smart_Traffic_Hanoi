"""Require all training arms, a fixed-time delivery threshold and a bitwise repeat."""
from datetime import datetime
from functools import lru_cache
import sys
from .gate import OUT, TRAIN, TLS, TURN, batch, layout, network, paths, read, once, sha, violations

LOCK=OUT/'simulation.json'
MODES=('webster',*'ABCD')


def assess(rows,repeat):
    indexed={(r['job'][0],r['job'][4]):r for r in rows}
    keys={(s,a) for s in TRAIN for a in MODES}
    if set(indexed)!=keys or len(rows)!=len(keys):
        raise ValueError('Incomplete or duplicate training matrix')
    base=indexed[TRAIN[0],'webster']
    if repeat['job']!=[*base['job'][:-1],1]:
        raise ValueError('Incorrect repeat')
    if any(r['job'][1:4]+r['job'][5:7]!=base['job'][1:4]+base['job'][5:7] or
           r['net']!=base['net'] or r['version']!=base['version'] or r['teleports']
           for r in rows+[repeat]) or any(r['job'][-1] for r in rows):
        raise ValueError('Mixed setup')
    same=all(repeat[k]==base[k] for k in ('hash','route','arrived','n','by','collisions'))
    fixed=[indexed[s,'webster'] for s in TRAIN]
    ratio=sum(r['arrived'] for r in fixed)/sum(r['n'] for r in fixed)
    bad={}
    for s in TRAIN:
        merged={}
        for arm in 'ABCD':
            g=indexed[s,arm]['by']
            if set(g)!={m for m in TURN if m.startswith(arm)}:
                raise ValueError(arm)
            merged.update(g)
        failed=violations(merged)
        if failed:
            bad[str(s)]=failed
    data=[d for r in rows if r['job'][4]!='webster' for d in r['by'].values()]
    return dict(passed=same and ratio>=.95 and not bad,completion=ratio,
        repeat=same,failed=bad,outside=max(d['outside'] for d in data),geh=max(d['geh'] for d in data),
        collisions=sum(r['collisions'] for r in fixed),
        per_seed=[r['arrived']/r['n'] for r in fixed])


def result(job):
    return OUT/'probes'/'-'.join(map(str,job))/'result.json'


def collect(jobs,workers):
    todo=[j for j in jobs if not result(j).exists()]
    if todo:
        batch(todo,workers)
    rows=[]
    for j in jobs:
        p=result(j)
        r=read(p)
        if (list(j)!=r['job'] or r['hash']!=sha(p.parent/'events.json.gz')
            or r['route']!=sha(p.parent/'demand.rou.xml') or r['net']!=sha(network(j[3]))):
            raise ValueError(p)
        rows.append(r)
    return rows


def check(level,lane,extension,seconds,drain,workers):
    def job(seed,mode,repeat=0):
        return [seed,level,lane,extension,mode,seconds,drain,repeat]
    jobs=[job(s,'webster') for s in TRAIN]
    fixed=collect(jobs,workers)
    ratio=sum(r['arrived'] for r in fixed)/sum(r['n'] for r in fixed)
    print(level,lane,extension,'Webster',ratio,flush=True)
    if ratio<.95:
        return None
    jobs.extend(job(s,m) for s in TRAIN for m in 'ABCD')
    jobs.append(job(TRAIN[0],'webster',1))
    runs=collect(jobs,workers)
    gate=assess(runs[:-1],runs[-1])
    print('gate',gate,flush=True)
    cfg=dict(level=level,lane=lane,extension=extension,seconds=seconds,drain=drain,gate=gate,
             net=sha(network(extension)),version=fixed[0]['version'],seeds=list(TRAIN),
             evidence={str(result(j).relative_to(OUT).as_posix()):sha(result(j)) for j in jobs})
    once(OUT/'checks'/('-'.join(map(str,jobs[0][1:7]))+'.json'),cfg)
    if not gate['passed']:
        return None
    detectors=layout(extension,3)[TLS].incoming
    covered=[p[0] for chain in detectors.values() for p in chain]
    if len(covered)!=len(set(covered)) or any(e+'_0' not in covered for a in paths(extension).values() for e in a):
        raise ValueError('Detector gap or duplication')
    cfg['sensors']={l:sum(p[2] for p in chain) for l,chain in detectors.items()}
    if max(v for l,v in cfg['sensors'].items() if l.startswith(paths(extension)['C'][-1]+'_'))<150:
        raise ValueError('Short detector')
    return cfg


@lru_cache(None)
def simulation():
    cfg=read(LOCK)
    if cfg['seeds']!=list(TRAIN) or not cfg['gate']['passed'] or cfg['net']!=sha(network(cfg['extension'])):
        raise ValueError('Simulation not qualified')
    from .gate import ROOT
    if any(sha(ROOT/p)!=h for p,h in cfg['files'].items()):
        raise ValueError('Frozen simulation has changed')
    return cfg


if __name__=='__main__':
    _,levels,lane,ext,duration,drain,workers=sys.argv
    if LOCK.exists():
        raise RuntimeError('Already locked')
    for pct in map(int,levels.split(',')):
        cfg=check(pct,lane,ext,int(duration),int(drain),int(workers))
        if cfg:
            print('Qualified',pct,flush=True)
            break
