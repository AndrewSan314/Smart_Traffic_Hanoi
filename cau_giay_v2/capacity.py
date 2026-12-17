"""Estimate discharge on non-overlapping, queued, unblocked ten-second green windows."""
from bisect import bisect_right
from collections import Counter, defaultdict
import csv
import gzip
import io
import json
from statistics import mean
from cau_giay_bench.discharge import BINS
from cau_giay_bench.inputs import RIGHT
from .gate import OUT, TRAIN, TLS, layout, sha, once, read
from .calibrate import simulation, LOCK
from .engine import location

MIXES=('base','mix70','mix80','mix90')
FIT=OUT/'capacity.json'


def classify(heads,allowed,count):
    if any(h and h[0] and h[1] and h[0] not in allowed for h in heads):
        return 'blocked'
    return 'moving' if count else 'idle'


def windows(job):
    folder=location(job)
    result=read(folder/'result.json')
    if result['job']!=list(job) or result['simulation']!=sha(LOCK):
        raise ValueError(job)
    for f in ('observations.json.gz','crossings.csv.gz'):
        if sha(folder/f)!=result['raw'][f]:
            raise ValueError(f)
    with gzip.open(folder/'observations.json.gz','rt') as f:
        rows=json.load(f)[TLS]
    node=layout(simulation()['extension'],3)[TLS]
    events=defaultdict(list)
    with gzip.open(folder/'crossings.csv.gz','rt') as f:
        for r in csv.DictReader(f):
            events[r['lane']].append((float(r['t']),r['move']))
    positions={l:i for i,l in enumerate(node.incoming)}
    previous=None
    green=0
    for a,b in zip(rows,rows[1:]):
        j=a['green']
        green=green+5 if j is not None and j==previous else 0
        previous=j
        if j is None or j!=b['green'] or green%10:
            continue
        allowed={node.labels[m] for m in node.active[j]} | RIGHT
        for lane in sorted(node.lanes[j]):
            i=positions[lane]
            n,q,_,_,moto,_=a['lanes'][i]
            if q<10:
                continue
            start=a['t']
            count=sum(start<=t<start+10 and m in allowed for t,m in events[lane])
            status=classify([a['head'][i],b['head'][i]],allowed,count)
            yield job[-1],job[1],start,j,lane,n,q,moto,count,status


def fit():
    stream=io.StringIO()
    writer=csv.writer(stream,lineterminator='\n')
    writer.writerow('seed mix t phase lane n standing motorcycles crossed status'.split())
    data=defaultdict(list)
    seen=Counter()
    source={}
    for seed in TRAIN:
        for mix in MIXES:
            job=('train',mix,3,'fixed',seed)
            p=location(job)/'result.json'
            source[p.relative_to(OUT).as_posix()]=sha(p)
            for r in windows(job):
                writer.writerow(r)
                _,_,_,_,lane,n,_,moto,count,status=r
                seen[status]+=1
                if status=='moving':
                    data[bisect_right(BINS,moto/n)].append((moto/n,count/10))
    if len(data)<2:
        raise ValueError('Insufficient composition coverage')
    curve=[dict(bin=k,share=mean(x for x,y in v),mu=mean(y for x,y in v),n=len(v))
           for k,v in sorted(data.items())]
    file=once(OUT/'capacity.csv.gz',gzip.compress(stream.getvalue().encode(),mtime=0))
    return once(FIT,dict(curve=curve,pooled=mean(y for v in data.values() for x,y in v),
             counts=dict(seen),windows=sha(file),files=source,seeds=list(TRAIN),simulation=sha(LOCK)))
