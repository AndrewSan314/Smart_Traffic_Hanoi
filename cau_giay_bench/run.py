"""One reproducible libsumo rollout. Launch from the repository root."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
import gzip
import json
from pathlib import Path
import random
import tempfile
import time
import xml.etree.ElementTree as ET

import libsumo as sim

from .controllers import RULES, decision, observe, simple
from .inputs import OUT, ROOT, SELECT, TEST, TLS, TRAIN, authorize, demand, once, sha
from .metrics import export_rows, read_trips, summarize
from .probe import command
from .sensors import layouts, webster
from .signal import Clock

NET=OUT/'input/rebuilt.net.xml'
LOCK=OUT/'simulation.json'
PLAIN=('fixed','webster','actuated','random')
SPLITS={'train':TRAIN,'select':SELECT,'test':TEST}


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def stamp():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def scenario(scale,variant):
    if variant=='base':
        return scale,0.
    if variant in ('load70','load130'):
        return round(scale*int(variant[4:])/100,6),0.
    if variant in ('mix70','mix80','mix90'):
        return scale,int(variant[3:])/100
    raise ValueError(variant)


def directory(seed,n,variant,method,stage='core'):
    return OUT/'runs'/stage/variant/f'p{n}'/method/str(seed)


def plan_routes(path,nodes):
    doc=ET.parse(path)
    speeds={e.get('id'):float(e.get('maxSpeed')) for e in doc.findall('vType')}
    lookup={m:tls for tls,node in nodes.items() for m in node.moves}
    requests={}
    cars={}
    for v in doc.findall('vehicle'):
        key=v.get('id')
        kind=v.get('type')
        path=v.find('route').get('edges').split()
        turns={lookup[m]:m for m in zip(path,path[1:]) if m in lookup}
        # Some ward junctions have successive stop lines sharing one signal id.
        if len(nodes)>1:
            turns.update({(lookup[m],m[0]):m for m in zip(path,path[1:]) if m in lookup})
        if key in requests:
            raise ValueError('Duplicate request '+key)
        cars[key]=(kind=='motorcycle',speeds[kind],turns)
        requests[key]=float(v.get('depart'))
    return requests,cars


def raw_xml(path):
    data=path.read_bytes()
    # Strip the varying timestamp/path comment, retain SUMO output, attributes and order.
    return data[data.index(b'-->' )+3:] if b'-->' in data else data


def store_raw(folder,files):
    hashes={}
    for name,data in files.items():
        if isinstance(data,str):
            data=data.encode('utf8')
        p=once(folder/name,gzip.compress(data,compresslevel=3,mtime=0))
        hashes[name]=sha(p)
    return hashes


class Junction:
    def __init__(self,node,method,durations,seed,mu,agent):
        self.node=node
        self.clock=Clock(node.states)
        self.method=method
        self.durations=durations
        self.rng=random.Random(seed*73+7)
        self.mu=mu
        self.agent=agent
        self.last=None
        self.changes=[]
        self.records=[]

    def control(self,t,cars,end):
        c=self.clock
        final=t==end
        if t%5==0:
            s=observe(sim,self.node,cars)
            act=None
            values=[]
            if self.agent is not None:
                act,values=self.agent.step(s,c,t,final)
            elif c.ready() and not final:
                if self.method in PLAIN:
                    act=simple(self.method,sim,self.node,c,self.durations,self.rng)
                else:
                    act,values=decision(self.method,s,c,self.mu)
            self.records.append(dict(t=t,phase=c.index,elapsed=c.elapsed,choice=act,scores=values,
                                     **s.compact()))
            if not final and c.ready():
                c.request(act)
        if not final:
            state=c.tick()
            if state!=self.last:
                sim.trafficlight.setRedYellowGreenState(self.node.tls,state)
                self.last=state
                self.changes.append((t,state))

    def summary(self):
        c=self.clock
        return dict(green=c.green,switches=c.switches,lost=c.lost,
                    yellow=sum(min(3,max(0,len(self.records)*5-5-t)) for t,s in self.changes if 'y' in s),
                    states=self.node.states,durations=self.durations,lanes=list(self.node.incoming),
                    outlets=list(self.node.outgoing),moves=list(self.node.labels.values()),
                    mean_reward=sum(r['reward'] for r in self.records[1:])/(len(self.records)-1))


def junctions(nodes,n,method,seed,mu,agent,ward):
    controllers={}
    for key,node in nodes.items():
        if key!=TLS:
            controllers[key]=Junction(node,'webster',ward.plans[key],seed,None,None)
            continue
        duration=webster(node) if method=='webster' else ([45,45,40] if n==3 else [60,50])
        controllers[key]=Junction(node,method,duration,seed,mu,agent)
    return controllers


def simulate(folder,net,routes,seed,n,method,seconds,drain,*,mu=None,agent=None,ward=None,extra=None):
    authorize(seed)
    end=seconds+drain
    if end%5:
        raise ValueError('Horizon must be a multiple of 5')
    began=time.perf_counter()
    config=dict(method=method,seed=seed,phases=n,seconds=seconds,drain=drain,
                network=net.name,routes=routes.name,net_sha=sha(net),route_sha=sha(routes),extra=extra or {})
    result=folder/'result.json'
    if result.exists():
        old=read(result)
        if any(old[k]!=v for k,v in config.items()):
            raise FileExistsError(folder)
        return old
    nodes=layouts(net,n,ward is not None)
    requests,cars=plan_routes(routes,nodes)
    controllers=junctions(nodes,n,method,seed,mu,agent,ward)
    args=command(net,routes,seed)
    folder.mkdir(parents=True,exist_ok=True)
    logged=stamp()
    with tempfile.TemporaryDirectory(dir=folder) as scratch:
        tripfile=Path(scratch)/'tripinfo.xml'
        colfile=Path(scratch)/'collisions.xml'
        sim.start(args+['--tripinfo-output',str(tripfile),'--tripinfo-output.write-unfinished','true',
                        '--collision-output',str(colfile),'--end',str(end)])
        try:
            version=sim.getVersion()[1]
            launched=arrived=collision_vehicles=teleports=0
            crossings={}
            for t in range(end):
                for control in controllers.values():
                    control.control(t,cars,end)
                if ward is not None and t%5==0:
                    ward.sample(sim,t,controllers)
                for half in range(2):
                    sim.simulationStep()
                    launched+=sim.simulation.getDepartedNumber()
                    arrived+=sim.simulation.getArrivedNumber()
                    teleports+=sim.simulation.getStartingTeleportNumber()
                    collision_vehicles+=sim.simulation.getCollidingVehiclesNumber()
                    for via,(lane,move) in nodes[TLS].via.items():
                        for vid in sim.lane.getLastStepVehicleIDs(via):
                            if vid not in crossings:
                                crossings[vid]=(t+half*.5,lane,nodes[TLS].labels[move])
            for control in controllers.values():
                control.control(end,cars,end)
            running=sim.vehicle.getIDCount()
        finally:
            sim.close()
        trips=read_trips(tripfile,requests,end)
        groups=summarize(trips,end)
        total=groups['all']
        if (teleports or total['n']!=launched+total['pending'] or total['arrived']!=arrived or
            total['running']!=running or launched!=running+arrived or
            (ward is None and len(crossings)<arrived)):
            raise RuntimeError(('Vehicle balance',teleports,launched,arrived,running,len(crossings),total))
        signals={key:c.summary() for key,c in controllers.items()}
        for item in signals.values():
            if sum(item['green'])+item['lost']!=end or item['lost']!=5*item['switches']:
                raise RuntimeError('Signal time budget')
            item['red']=item['lost']-item['yellow']
        entries=Counter(r[0].split('_')[0] for r in trips if 0<=r[2]<seconds)
        passed=Counter(move for t,lane,move in crossings.values() if t<seconds)
        raw={'tripinfo.xml.gz':raw_xml(tripfile),'collisions.xml.gz':raw_xml(colfile),
             'observations.json.gz':json.dumps({k:c.records for k,c in controllers.items()},
                                              separators=(',',':'),allow_nan=False),
             'changes.json.gz':json.dumps({k:c.changes for k,c in controllers.items()}),
             'crossings.csv.gz':'id,t,lane,move\n'+''.join(f'{v},{t},{l},{m}\n' for v,(t,l,m) in crossings.items())}
        if ward is not None:
            raw.update(ward.raw())
        hashes=store_raw(folder,raw)
        hashes['trips.csv.gz']=sha(once(folder/'trips.csv.gz',export_rows(trips)))
        crashes=len(ET.parse(colfile).findall('collision'))
    data=dict(**config,version=version,start=logged,command=args,launched=launched,entries=entries,
              passed=len(crossings),passed_by_turn=passed,pass_h=sum(passed.values())*3600/seconds,
              signals=signals,teleports=teleports,collisions=crashes,collision_vehicles=collision_vehicles,
              groups=groups,raw=hashes,ward=ward.summary() if ward is not None else None,
              wall=round(time.perf_counter()-began,3))
    once(result,data)
    return data

def execute(seed,n,variant,method,stage='core',agent=None,metadata=None):
    authorize(seed)
    cfg=read(LOCK)
    if sha(NET)!=cfg['network'] or any(sha(ROOT/f)!=h for f,h in cfg['frozen'].items()):
        raise RuntimeError('Simulation lock mismatch')
    folder=directory(seed,n,variant,method,stage)
    info=dict(variant=variant,stage=stage,lock=sha(LOCK),**(metadata or {}))
    ward=mu=None
    if variant.startswith('ward-'):
        from .ward import Ward
        ward=Ward(variant,seed,cfg)
        route=ward.route
        info['ward_plan']=ward.fingerprint
    else:
        scale,mix=scenario(cfg['scale'],variant)
        route=demand(OUT/'input',seed,scale,cfg['seconds'],cfg['route'],cfg['insert'],mix)
        info.update(scale=scale,mix=mix)
    if method in ('e2','e4') or method.startswith('i') or method.startswith('e4-'):
        from .discharge import rate_curve
        mu=rate_curve()
        info['discharge']=sha(OUT/'mu.json')
    if agent is None and method.startswith('i'):
        from .improve import Improved
        agent=Improved(method,mu)
    if agent is None and 'mplight' in method:
        from .learning import evaluate
        agent=evaluate(n,method,mu)
    if agent is not None:
        info.update(agent.provenance())
    r=simulate(folder,NET,route,seed,n,method,cfg['seconds'],cfg['drain'],
               agent=agent,mu=mu,ward=ward,extra=info)
    return r


def work(task):
    r=execute(*task)
    group=r['groups']['all']
    return (*task,round(group['wait'],2),round(group['completion'],4),r['collisions'],r['wall'])


def batch(tasks,workers):
    if not 1<=workers<=14:
        raise ValueError('1 to 14 workers')
    with ProcessPoolExecutor(min(workers,len(tasks))) as pool:
        pending={pool.submit(work,job):job for job in tasks}
        for future in as_completed(pending):
            print(*future.result(),flush=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--seeds',default='select')
    p.add_argument('--phases',default='3,2')
    p.add_argument('--variants',default='base')
    p.add_argument('--methods',default=','.join(RULES))
    p.add_argument('--workers',type=int,default=10)
    opt=p.parse_args()
    seeds=SPLITS[opt.seeds] if opt.seeds in SPLITS else list(map(int,opt.seeds.split(',')))
    jobs=[(s,int(n),v,m) for v in opt.variants.split(',') for n in opt.phases.split(',')
          for s in seeds for m in opt.methods.split(',')]
    if len(set(jobs))!=len(jobs):
        raise ValueError('Duplicate jobs')
    for s in seeds:
        authorize(s)
    batch(jobs,opt.workers)


if __name__=='__main__':
    main()
