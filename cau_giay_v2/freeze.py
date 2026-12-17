"""Publish one immutable, independently verifiable gate decision."""
from datetime import datetime
from pathlib import Path
import sys
from .gate import OUT, ROOT, TRAIN, TLS, read, sha, once, layout, network, paths
from .calibrate import LOCK, assess, collect, check, result, simulation

FILES=('gate','calibrate','freeze','engine')
UPSTREAM=('inputs','probe','run','signal','sensors','metrics','controllers','pressure')


def freeze(levels,lane,extension,seconds,drain,workers):
    if LOCK.exists():
        return simulation()
    if not levels or levels!=list(range(levels[0],levels[-1]-1,-1)):
        raise ValueError('Expected a descending contiguous grid')
    evidence={}
    for level in levels:
        cases=[[s,level,lane,extension,'webster',seconds,drain,0] for s in TRAIN]
        rows=collect(cases,workers)
        evidence[str(level)]={result(j).relative_to(OUT).as_posix():sha(result(j)) for j in cases}
        cfg=check(level,lane,extension,seconds,drain,workers)
        if not cfg:
            continue
        files=[Path(__file__).with_name(f'{x}.py') for x in FILES]
        files.extend(ROOT/f'cau_giay_bench/{x}.py' for x in UPSTREAM)
        files.extend([ROOT/'district_traffic/demand.py',ROOT/'configs/j6.json',ROOT/'data/review/huce_table2.csv'])
        cfg.update(files={p.relative_to(ROOT).as_posix():sha(p) for p in files},
                   grid=evidence,timestamp=datetime.now().astimezone().isoformat(timespec='seconds'),
                   green=[10,60],yellow=3,red=2,decision=5,lateral='free',step=.5,
                   rule='Pooled Webster completion on all 12 train seeds; each turn and seed below 2s and GEH 5')
        once(LOCK,cfg)
        return simulation()
    raise RuntimeError('No admissible setup')


def verify_gate():
    cfg=simulation()
    if not cfg['grid'] or min(map(int,cfg['grid']))!=cfg['level']:
        raise ValueError('Grid')
    for k,records in cfg['grid'].items():
        for p,h in records.items():
            if sha(OUT/p)!=h:
                raise ValueError(p)
        rows=[read(OUT/p) for p in records]
        if sorted(r['job'][0] for r in rows)!=list(TRAIN):
            raise ValueError(k)
        if int(k)>cfg['level'] and sum(r['arrived'] for r in rows)>=.95*sum(r['n'] for r in rows):
            g=OUT/'checks'/('-'.join(map(str,rows[0]['job'][1:7]))+'.json')
            if read(g)['gate']['passed']:
                raise ValueError('Skipped qualifying load')
    allrows=[]
    for p,h in cfg['evidence'].items():
        if sha(OUT/p)!=h:
            raise ValueError(p)
        allrows.append(read(OUT/p))
    repeat,=[r for r in allrows if r['job'][-1]]
    if assess([r for r in allrows if not r['job'][-1]],repeat)!=cfg['gate']:
        raise ValueError('Gate changed')
    return cfg


if __name__=='__main__':
    _,grid,lane,extension,seconds,drain,workers=sys.argv
    freeze(list(map(int,grid.split(','))),lane,extension,int(seconds),int(drain),int(workers))
    print(verify_gate()['gate'],sha(LOCK))
