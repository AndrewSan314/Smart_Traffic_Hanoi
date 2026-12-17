"""Common simulation loop. Controllers never receive unreleased or uninserted demand."""
from bisect import bisect_right
from collections import Counter
import json
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import libsumo as sim
from cau_giay_bench.run import (Junction, plan_routes, raw_xml, store_raw, stamp, scenario,
                                PLAIN, simple, decision, observe, webster)
from cau_giay_bench.metrics import read_trips, summarize, export_rows
from .gate import (OUT, TLS, TRAIN, SELECT, TEST, paths, network, routes, layout,
                   command, read, sha, once)
from .calibrate import simulation, LOCK


def pending(times,t,entered):
    return bisect_right(times,t)-entered


def require_stage(seed,stage,authorized):
    if ((seed in TRAIN and stage=='train') or (seed in SELECT and stage=='select')
        or (seed in TEST and stage=='test' and authorized)):
        return
    raise ValueError((seed,stage))


class Light(Junction):
    def __init__(self,node,method,durations,seed,agent=None):
        super().__init__(node,method,durations,seed,None,agent)
        self.totals=Counter()

    def advance(self,t,cars,end,reward):
        c=self.clock
        final=t==end
        if t%5==0:
            s=observe(sim,self.node,cars)
            act,values=None,[]
            old=c.index
            elapsed=c.elapsed
            if self.agent is not None:
                act,values=self.agent.decide(s,c,t,final,reward,self.totals)
            elif c.ready() and not final:
                if self.method in PLAIN:
                    act=simple(self.method,sim,self.node,c,self.durations,self.rng)
                else:
                    act,values=decision(self.method,s,c)
            if not final and c.ready():
                c.request(act)
            heads=[None if l not in s.head else [self.node.labels.get(s.head[l][1]),s.head[l][2]]
                   for l in self.node.incoming]
            self.records.append(dict(t=t,phase=old,elapsed=elapsed,choice=act,scores=values,
                green=None if c.pending or final else c.index,head=heads,objective=reward,**s.compact()))
        if not final:
            state=c.tick()
            if state!=self.last:
                sim.trafficlight.setRedYellowGreenState(self.node.tls,state)
                self.last=state
                self.changes.append((t,state))


def node_traffic(cfg,seed,variant):
    level,mix=scenario(cfg['level'],variant)
    file=OUT/'input'/f'{variant}-{seed}.rou.xml'
    return once(file,routes(seed,level,cfg['lane'],cfg['extension'],cfg['seconds'],mix=mix))


def location(job):
    stage,variant,n,method,seed=job
    return OUT/'runs'/stage/variant/f'p{n}'/method/str(seed)


def run(job,agents=None,extra=None,area=None,protocol=None):
    stage,variant,n,method,seed=job
    kind='ward' if area is not None else 'node'
    if stage=='test':
        from .seal import admitted
        protocol=admitted(kind,job)
    require_stage(seed,stage,protocol is not None)
    cfg=simulation()
    net=network(cfg['extension'])
    seconds=cfg['seconds']
    end=seconds+cfg['drain']
    route=area.route if area else node_traffic(cfg,seed,variant)
    folder=location(job)
    data=dict(job=list(job),method=method,seed=seed,phases=n,seconds=seconds,drain=cfg['drain'],
              net_sha=sha(net),route_sha=sha(route),routes=route.relative_to(OUT).as_posix(),
              simulation=sha(LOCK),protocol=protocol,extra=extra or {})
    target=folder/'result.json'
    if target.exists():
        old=read(target)
        if any(old[k]!=v for k,v in data.items()):
            raise ValueError(target)
        return old
    began=time.monotonic()
    nodes=layout(cfg['extension'],n,bool(area))
    requests,cars=plan_routes(route,nodes)
    ordered=sorted(requests.values())
    controllers={}
    for key,node in nodes.items():
        local='webster' if key!=TLS and method.endswith('-only') else method.removesuffix('-only')
        phases=(area.plans[key] if key!=TLS else webster(node) if local=='webster'
                else [45,45,40] if n==3 else [60,50])
        controllers[key]=Light(node,local,phases,seed,(agents or {}).get(key))
    edges={e for v in ET.parse(route).iter('route') for e in v.get('edges').split()}
    # Include junction connectors on the vehicles' paths when integrating stopped vehicles.
    doc=ET.parse(net)
    edges.update(c.get('via') for c in doc.iter('connection') if c.get('via')
                 and c.get('from') in edges and c.get('to') in edges)
    edges=sorted({e.rsplit('_',1)[0] if e.startswith(':') else e for e in edges})
    args=command(net,route,seed)
    folder.mkdir(parents=True,exist_ok=True)
    start=stamp()
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        tripfile=Path(temp)/'tripinfo.xml'
        collision=Path(temp)/'collision.xml'
        sim.start(args+['--tripinfo-output',str(tripfile),'--tripinfo-output.write-unfinished','true',
                        '--collision-output',str(collision),'--end',str(end)])
        try:
            version=sim.getVersion()[1]
            if version!=cfg['version']:
                raise ValueError('SUMO version')
            departed=arrived=teleports=0
            crossings={}
            waits=[]
            reward=0.
            for t in range(end):
                for ctl in controllers.values():
                    ctl.advance(t,cars,end,reward)
                if t%5==0:
                    reward=0.
                    if area:
                        area.sample(sim,t,controllers)
                for half in (0.,.5):
                    sim.simulationStep()
                    departed+=sim.simulation.getDepartedNumber()
                    arrived+=sim.simulation.getArrivedNumber()
                    teleports+=sim.simulation.getStartingTeleportNumber()
                    outside=pending(ordered,t+half,departed)
                    inside=sum(sim.edge.getLastStepHaltingNumber(e) for e in edges)
                    waits.append([inside,outside])
                    reward-=(inside+outside)/10
                    for via,(lane,move) in nodes[TLS].via.items():
                        for v in sim.lane.getLastStepVehicleIDs(via):
                            crossings.setdefault(v,(t+half,lane,nodes[TLS].labels[move]))
            for ctl in controllers.values():
                ctl.advance(end,cars,end,reward)
            running=sim.vehicle.getIDCount()
        finally:
            sim.close()
        trips=read_trips(tripfile,requests,end)
        groups=summarize(trips,end)
        total=groups['all']
        if (teleports or total['n']!=departed+total['pending'] or total['arrived']!=arrived or
            total['running']!=running or departed!=running+arrived or
            (not area and len(crossings)<arrived) or any(min(z)<0 for z in waits)):
            raise RuntimeError(('Vehicle balance',job,teleports,departed,arrived,running,len(crossings),total))
        signals={k:dict(**ctl.summary(),counters=dict(ctl.totals)) for k,ctl in controllers.items()}
        for r in signals.values():
            if sum(r['green'])+r['lost']!=end or r['lost']!=r['switches']*5:
                raise ValueError('Clock')
        raw={'tripinfo.xml.gz':raw_xml(tripfile),'collisions.xml.gz':raw_xml(collision),
             'observations.json.gz':json.dumps({k:c.records for k,c in controllers.items()},
                 separators=(',',':'),allow_nan=False),
             'changes.json.gz':json.dumps({k:c.changes for k,c in controllers.items()}),
             'waits.json.gz':json.dumps(waits,separators=(',',':')),
             'crossings.csv.gz':'id,t,lane,move\n'+''.join(f'{v},{t},{lane},{m}\n'
                 for v,(t,lane,m) in crossings.items())}
        if area:
            raw.update(area.raw())
        hashes=store_raw(folder,raw)
        hashes['trips.csv.gz']=sha(once(folder/'trips.csv.gz',export_rows(trips)))
        crashes=len(ET.parse(collision).findall('collision'))
    data.update(start=start,version=version,groups=groups,teleports=teleports,signals=signals,
        command=args,collisions=crashes,raw=hashes,ward=area.summary() if area else None,
        wall=time.monotonic()-began,reward_wait=sum(i+o for i,o in waits)*.5/len(requests))
    once(target,data)
    return data
