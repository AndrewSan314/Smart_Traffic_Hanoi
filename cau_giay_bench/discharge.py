"""Train-only lane discharge with a predeclared standing-queue inclusion condition."""
from bisect import bisect_right
from collections import defaultdict
import csv
import gzip
import io
import json
from statistics import mean

from .inputs import OUT, TRAIN, TLS, once, sha
from .run import directory, read, LOCK, NET
from .sensors import layouts

BINS=(.65,.75,.85,.95)
MIX=('base','mix70','mix80','mix90')


def samples(node,steps,events):
    # Even if no one crossed, keep a window that started with a standing queue.
    crossing=defaultdict(list)
    for t,l,m in events:
        crossing[l].append((t,m))
    positions={l:i for i,l in enumerate(node.incoming)}
    allowed=[{node.labels[m] for m in phase} for phase in node.active]
    for entry,after in zip(steps,steps[2:]):
        phase=entry['phase']
        if (entry['elapsed']%10 or phase!=after['phase'] or after['elapsed']!=entry['elapsed']+10):
            continue
        start=entry['t']
        for l in sorted(node.lanes[phase]):
            n,halt,_,_,moto,_=entry['lanes'][positions[l]]
            if halt<10:
                continue
            served=sum(start<=t<start+10 and move in allowed[phase] for t,move in crossing[l])
            yield start,phase,l,n,halt,moto,served


def fit(rows):
    bins=defaultdict(list)
    train=set()
    for seed,variant,start,phase,lane,n,halt,moto,cross in rows:
        if seed not in TRAIN or variant not in MIX or not 10<=halt<=n or not 0<=moto<=n:
            raise ValueError('Ineligible observation')
        train.add(seed)
        bins[bisect_right(BINS,moto/n)].append((moto/n,cross/10))
    if train!=set(TRAIN) or len(bins)<2:
        raise ValueError('Need all training seeds and at least two distinct mixtures')
    return [dict(bin=k,share=mean(x for x,y in group),mu=mean(y for x,y in group),windows=len(group))
            for k,group in sorted(bins.items())]


def interpolate(curve,share):
    if not 0<=share<=1:
        raise ValueError(share)
    if share<=curve[0]['share']:
        return curve[0]['mu']
    for a,b in zip(curve,curve[1:]):
        if share<=b['share']:
            t=(share-a['share'])/(b['share']-a['share'])
            return a['mu']+t*(b['mu']-a['mu'])
    return curve[-1]['mu']


def rate_curve():
    data=read(OUT/'mu.json')
    if data['seeds']!=list(TRAIN) or data['simulation']!=sha(LOCK):
        raise ValueError('Incompatible discharge data')
    return lambda share:interpolate(data['curve'],share)


def calibrate():
    rows=[]
    node=layouts(NET)[TLS]
    refs={}
    for seed in TRAIN:
        for variant in MIX:
            folder=directory(seed,3,variant,'fixed')
            result=read(folder/'result.json')
            if result['seed']!=seed or result['extra']['lock']!=sha(LOCK):
                raise ValueError(folder)
            refs[(folder/'result.json').relative_to(OUT).as_posix()]=sha(folder/'result.json')
            with gzip.open(folder/'observations.json.gz','rt') as f:
                steps=json.load(f)[TLS]
            with gzip.open(folder/'crossings.csv.gz','rt') as f:
                events=[(float(row['t']),row['lane'],row['move']) for row in csv.DictReader(f)]
            rows.extend((seed,variant,*r) for r in samples(node,steps,events))
    buf=io.StringIO()
    writer=csv.writer(buf,lineterminator='\n')
    writer.writerow(['seed','variant','start','phase','lane','n','stopped','motorcycle','cross'])
    writer.writerows(rows)
    raw=once(OUT/'mu-windows.csv.gz',gzip.compress(buf.getvalue().encode(),mtime=0))
    curve=fit(rows)
    once(OUT/'mu.json',dict(seeds=list(TRAIN),simulation=sha(LOCK),window_sec=10,required_stopped=10,
                            cutoffs=BINS,curve=curve,sources=refs,windows=sha(raw)))
    print(curve)


if __name__=='__main__':
    calibrate()
