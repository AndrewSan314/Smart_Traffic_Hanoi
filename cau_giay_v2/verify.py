"""Rebuild measurements from the stored traces, independent of the score table."""
import gzip
import json
import math
from collections import Counter
from xml.etree import ElementTree as ET

from cau_giay_bench.metrics import load_rows, summarize
from .gate import OUT, sha, read
from .calibrate import LOCK, simulation
from .engine import location
from . import ward_net


def check_trace(rows, signals, n, end):
    if n<=0 or end%5 or len(rows)!=2*end or len(signals)!=end//5+1:
        raise ValueError('Trace length')
    if any(len(pair)!=2 or min(pair)<0 or sum(pair)>n for pair in rows):
        raise ValueError('Impossible queue')
    total=0
    for i,r in enumerate(signals):
        count=sum(a+b for a,b in rows[max(0,i-1)*10:i*10])
        if r['t']!=i*5 or not math.isclose(-10*r['objective'],count,abs_tol=1e-6):
            raise ValueError(('Reward',i))
        total+=count
    return total*.5/n


def check_design(expected, actual):
    a,b=map(lambda xs:Counter(map(tuple,xs)),(expected,actual))
    if not a or a!=b or max(a.values())>1:
        raise ValueError(('Design',a-b,b-a))


def audit(job):
    path=location(job)
    r=read(path/'result.json')
    cfg=simulation()
    net=sha(ward_net.network()) if r.get('ward') else cfg['net']
    if (list(job)!=r['job'] or r['simulation']!=sha(LOCK) or net!=r['net_sha']
        or cfg['version']!=r['version'] or r['route_sha']!=sha(OUT/r['routes']) or r['teleports']):
        raise ValueError(('Inputs',job))
    for name,digest in r['raw'].items():
        if sha(path/name)!=digest:
            raise ValueError((job,name))
    def load(name):
        with gzip.open(path/(name+'.json.gz'),'rt',encoding='utf8') as f:
            return json.load(f)
    end=r['seconds']+r['drain']
    rows=load_rows(path/'trips.csv.gz')
    if len(set(t[0] for t in rows))!=len(rows) or summarize(rows,end)!=r['groups']:
        raise ValueError(('Trips',job))
    with gzip.open(path/'collisions.xml.gz') as f:
        if len(ET.parse(f).findall('collision'))!=r['collisions']:
            raise ValueError(('Collisions',job))
    waits=load('waits')
    observations=load('observations')
    if set(observations)!=set(r['signals']) or not observations:
        raise ValueError(('Signals',job))
    for node,signals in observations.items():
        cost=check_trace(waits,signals,len(rows),end)
        s=r['signals'][node]
        if (not math.isclose(cost,r['reward_wait'],abs_tol=1e-7) or
            sum(s['green'])+s['lost']!=end or s['lost']!=5*s['switches'] or
            s['yellow']!=3*s['switches']):
            raise ValueError(('Clock or reward',job,node))
    return r


def verify(jobs):
    actual=[]
    pairs={}
    errors=[]
    for job in jobs:
        r=audit(job)
        actual.append(r['job'])
        stage,v,n,method,seed=job
        ids=(r['net_sha'],r['route_sha'],r['groups']['all']['n'])
        if pairs.setdefault((stage,v,seed),ids)!=ids:
            raise ValueError(('Unpaired input',job))
        errors.append(abs(r['reward_wait']-r['groups']['all']['wait']))
    check_design(jobs,actual)
    return dict(jobs=len(actual),pairs=len(pairs),max_error=max(errors))
