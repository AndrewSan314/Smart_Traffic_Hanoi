"""Demand, detector geometry and train-only admission probes. No adaptive control."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
from functools import lru_cache
import gzip
import json
import math
import random
import sys
import time
import xml.etree.ElementTree as ET

from cau_giay_bench.inputs import (ROOT, OUT as OLD, TLS, TURN, TYPES, EXIT, approaches,
                                   counts, vehicles, geh, once, sha)
from cau_giay_bench.compare import load as read
from cau_giay_bench.signal import Clock, focal, schedule
from cau_giay_bench.sensors import layouts, webster
from cau_giay_bench.probe import command

OUT=ROOT/'experiments/cau-giay-v2'
TRAIN=range(1101,1113)
SELECT=range(1201,1211)
TEST=range(1301,1321)
PREFIX='156898469#1 156898469#2 958138882#0 958138882#1'.split()
BASE=OLD/'input/rebuilt.net.xml'


def paths(extension):
    if extension not in ('osm','double'):
        raise ValueError(extension)
    a=approaches()
    if extension=='osm':
        a['C']=PREFIX+a['C']
    return a


@lru_cache(None)
def network(extension):
    p=OUT/'input'/f'{extension}.net.xml'
    if p.exists():
        return p
    paths(extension)
    if extension=='osm':
        return once(p,BASE.read_bytes())
    # A two-lane approach of the same longitudinal length as the OSM chain.
    tree=ET.parse(BASE)
    length=sum(float(tree.find(f"edge[@id='{e}']/lane").get('length')) for e in PREFIX)
    for lane in tree.findall("edge[@id='687669333']/lane"):
        lane.set('length',f"{length+float(lane.get('length')):.2f}")
    return once(p,ET.tostring(tree.getroot(),encoding='utf-8'))


@lru_cache(None)
def layout(extension,n,ward=False):
    net=network(extension)
    nodes=dict(layouts(net,n,ward))
    node=nodes[TLS]
    incoming={l:list(chain) for l,chain in node.incoming.items()}
    if extension=='osm':
        xml=ET.parse(net)
        length={l.get('id'):(float(l.get('length')),float(l.get('speed'))) for l in xml.iter('lane')}
        chain=incoming[paths(extension)['C'][-1]+'_0']
        for e in reversed(PREFIX):
            lane=e+'_0'
            link=next(c for c in xml.findall(f"connection[@from='{e}']")
                      if c.get('to')+'_'+c.get('toLane')==chain[-1][0])
            for k in (link.get('via'),lane):
                if k:
                    chain.append((k,chain[-1][1]+chain[-1][2],*length[k]))
    nodes[TLS]=replace(node,incoming=incoming)
    return nodes


def routes(seed,load,lane,extension,seconds,arm='',mix=0):
    if seed not in TRAIN and seed not in SELECT and seed not in TEST:
        raise ValueError(seed)
    if seed in TEST:
        lock=OUT/'node'/'open.json'
        if not lock.exists() or seed not in read(lock)['seeds'] or arm:
            raise ValueError('Test sealed')
    if lane not in ('best','sorted','free','separate') or not 0<load<=130 or not 0<=mix<1:
        raise ValueError(lane)
    a=paths(extension)
    clock,kind=random.Random(seed),random.Random(seed+5000)
    trips=[]
    for m,row in counts().items():
        flow=sum(row.values())
        target=flow*load*seconds/360000
        # Condition on the measured turn totals. Uniform epochs equal a conditional Poisson process.
        number=int(target)+(clock.random()<target%1)
        weights=list(row.values())
        if mix:
            weights=[mix]+[(1-mix)*v/(flow-weights[0]) for v in weights[1:]]
        for vehicle in kind.choices(TYPES,weights,k=number):
            trips.append((clock.randrange(100*seconds),m,vehicle))
    xml=ET.Element('routes')
    vehicles(xml)
    for i,(t,m,v) in enumerate(sorted(trips)):
        if arm and m[0]!=arm:
            continue
        major=m[0] in 'AB'
        pos=lane
        if lane in ('sorted','separate'):
            pos={'l':'2' if major else '1','r':'0','s':'1' if major else 'free'}[TURN[m]]
            if lane=='separate' and major and TURN[m]=='s':
                pos=str(i%2)
        if m[0]=='C' and extension=='osm':
            pos='0'
        car=ET.SubElement(xml,'vehicle',id=f'{m}_{v}_{i}',type=v,depart=f'{t/100:.2f}',
                          departLane=pos,departSpeed='max',departPosLat='free')
        ET.SubElement(car,'route',edges=' '.join(a[m[0]]+EXIT[m[1]]))
    return ET.tostring(xml,encoding='utf-8')


def stats(requests,departures,seconds,end,rate):
    entered=sum(departures.get(k,end)<seconds for k,_ in requests)
    outside=sum(max(0,departures.get(k,end)-t) for k,t in requests)/len(requests)
    return dict(requested=len(requests),entered=entered,outside=outside,
                rate=rate,geh=geh(entered*3600/seconds,rate))


def violations(rows):
    if set(rows)!=set(TURN):
        raise ValueError('Incomplete directions')
    return [m for m,r in rows.items() if not (0<=r['outside']<2 and 0<=r['geh']<5)]


def probe(job):
    import libsumo as sim
    seed,level,lane,extension,mode,seconds,drain,repeat=job
    if seed not in TRAIN or mode not in ('webster','A','B','C','D','survey'):
        raise ValueError(job)
    path=OUT/'probes'/'-'.join(map(str,job))
    if (path/'result.json').exists():
        return read(path/'result.json')
    start=time.monotonic()
    arm=mode if len(mode)==1 else ''
    net=network(extension)
    route=once(path/'demand.rou.xml',routes(seed,level,lane,extension,seconds,arm))
    req={v.get('id'):float(v.get('depart')) for v in ET.parse(route).iter('vehicle')}
    c=Clock(focal(3))
    durations=webster(layout(extension,3)[TLS]) if mode=='webster' else [45,45,40]
    # Only the probed arm has demand. All movements of that arm can discharge.
    state=focal(2)[int(arm in ('C','D'))]
    end=seconds+drain
    dep={}
    finished={}
    teleports=crashes=0
    snapshots=[]
    args=command(net,route,seed)
    sim.start(args)
    try:
        version=sim.getVersion()[1]
        for t in range(end):
            if not arm:
                if c.ready():
                    c.request(schedule(c,durations))
                state=c.tick()
            sim.trafficlight.setRedYellowGreenState(TLS,state)
            for h in (0,.5):
                sim.simulationStep()
                for v in sim.simulation.getDepartedIDList():
                    dep[v]=t+h
                for v in sim.simulation.getArrivedIDList():
                    finished[v]=t+h+.5
                teleports+=sim.simulation.getStartingTeleportNumber()
                crashes+=len(sim.simulation.getCollisions())
            if not arm and t%5==4:
                for a in 'AB':
                    for l in range(3):
                        strip=paths(extension)[a][-1]+f'_{l}'
                        ids=sim.lane.getLastStepVehicleIDs(strip)
                        if ids:
                            v=ids[-1]
                            snapshots.append((t,a,l,c.index,bool(c.pending),v[:2],round(sim.vehicle.getSpeed(v),3)))
            if len(finished)==len(req):
                break
    finally:
        sim.close()
    if teleports or not finished.keys()<=dep.keys()<=req.keys():
        raise RuntimeError('Invalid vehicle accounting')
    by={m:stats([(v,t) for v,t in req.items() if v[:2]==m],dep,seconds,end,
                sum(row.values())*level/100) for m,row in counts().items() if not arm or m[0]==arm}
    raw=json.dumps(dict(entered=dep,arrived=finished,heads=snapshots),sort_keys=True).encode()
    digest=sha(once(path/'events.json.gz',gzip.compress(raw,mtime=0)))
    r=dict(job=job,by=by,arrived=len(finished),n=len(req),running=len(dep)-len(finished),
           pending=len(req)-len(dep),completion=len(finished)/len(req),collisions=crashes,
           teleports=teleports,hash=digest,route=sha(route),net=sha(net),version=version,
           green=durations if not arm else None,wall=time.monotonic()-start)
    once(path/'result.json',r)
    return r


def batch(jobs,workers):
    if not 1<=workers<=14:
        raise ValueError(workers)
    with ProcessPoolExecutor(workers) as pool:
        for f in as_completed([pool.submit(probe,j) for j in jobs]):
            r=f.result()
            print(*r['job'],round(r['completion'],4),
                'worst',*(round(max(d[k] for d in r['by'].values()),2) for k in ('outside','geh')),
                'crashes',r['collisions'],round(r['wall'],2),flush=True)


if __name__=='__main__':
    batch(json.loads(sys.argv[2]) if sys.argv[2]!='-' else json.load(sys.stdin),int(sys.argv[1]))
