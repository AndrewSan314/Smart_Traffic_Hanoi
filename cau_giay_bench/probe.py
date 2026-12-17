"""Train-only discharge and insertion diagnosis, no policy comparisons."""
import argparse
import csv
import gzip
import io
import json
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import xml.etree.ElementTree as ET

import libsumo as sim

from .inputs import EXIT, IN, TLS, OUT, TRAIN, TURN, approaches, counts, demand, geh, network, once, sha
from .signal import Clock, focal, schedule
from .sensors import layouts, actuate


def command(net, route, seed):
    return ['sumo','-n',str(net),'-r',str(route),'--seed',str(seed),'--step-length','0.5',
            '--lateral-resolution','0.8','--time-to-teleport','-1','--collision.action','warn',
            '--ignore-junction-blocker','10','--no-warnings','true','--no-step-log','true',
            '--max-depart-delay','-1','--duration-log.disable','true']


def measure(job):
    seed,scale,width,route,insert,seconds,drain,n,detail,*spec = job
    assert seed in TRAIN
    path = OUT/'probes'/'-'.join(map(str,job))
    if (path/'result.json').exists():
        return json.loads((path/'result.json').read_text(encoding='utf8'))
    start = time.perf_counter()
    net = OUT/'input'/f'{spec[0]}.net.xml' if spec else network(OUT/'input',width)
    routes = demand(OUT/'input',seed,scale,seconds,route,insert)
    requests = {v.get('id'):float(v.get('depart')) for v in ET.parse(routes).iter('vehicle')}
    args = command(net,routes,seed)
    if spec:
        args[args.index('--lateral-resolution')+1] = str(spec[1])
    sim.start(args)
    version = sim.getVersion()[1]
    clock = Clock(focal(n))
    detector = layouts(net,n)[TLS] if spec[2:]==['actuated'] else None
    fixed = [45,45,40] if n==3 else [60,50]
    ends = {links[-1]:a for a,links in approaches(route).items()}
    stop = [(f'{edge}_{k}',arm+str(k)) for edge,arm in ends.items() for k in range(sim.edge.getLaneNumber(edge))]
    internal = {link[0][2]:link[0][0] for link in sim.trafficlight.getControlledLinks(TLS)}
    name = dict(stop)
    passed, launched, finished = {}, {}, {}
    entries = Counter()
    speed = defaultdict(list)
    collisions = teleports = 0
    buf = io.StringIO()
    log = csv.writer(buf,lineterminator='\n')
    log.writerow(['t','phase','green_s','lane','vehicles','halt','motos','left_halt','head_turn','speed','gap','out_halt','cross','through','moto_cross'])
    last_state = None
    for t in range(seconds+drain):
        if clock.ready():
            clock.request(actuate(sim,detector,clock) if detector else schedule(clock,fixed))
        state = clock.tick()
        if state!=last_state:
            sim.trafficlight.setRedYellowGreenState(TLS,state)
            last_state=state
        rows = defaultdict(list)
        for half in range(2):
            sim.simulationStep()
            now = t+.5*half
            teleports += sim.simulation.getStartingTeleportNumber()
            collisions += sim.simulation.getCollidingVehiclesNumber()
            for vid in sim.simulation.getDepartedIDList():
                launched[vid] = now
                if now<seconds:
                    entries[vid[:2]] += 1
                    if detail:
                        speed[vid[0]].append(sim.vehicle.getSpeed(vid))
            for vid in sim.simulation.getArrivedIDList():
                finished[vid] = now+.5
            for via,lane in internal.items():
                for vid in sim.lane.getLastStepVehicleIDs(via):
                    if vid not in passed:
                        passed[vid]=now
                        rows[name[lane]].append(vid)
        if detail:
            out = {o:sum(sim.edge.getLastStepHaltingNumber(e) for e in es) for o,es in EXIT.items()}
            for lane,idx in stop:
                ids = sim.lane.getLastStepVehicleIDs(lane)
                head = max(ids,key=sim.vehicle.getLanePosition) if ids else None
                gaps = [v[1] for vid in ids if (v:=sim.vehicle.getLeader(vid,15)) and v[0]]
                log.writerow([t,clock.index,clock.elapsed,idx,len(ids),sim.lane.getLastStepHaltingNumber(lane),
                    sum('_motorcycle_' in vid for vid in ids),
                    sum(TURN[vid[:2]]=='l' and sim.vehicle.getSpeed(vid)<.1 for vid in ids),
                    TURN[head[:2]] if head else '-', round(sim.vehicle.getSpeed(head),2) if head else '',
                    round(sum(gaps)/len(gaps),2) if gaps else '',out[head[1]] if head else '',len(rows[idx]),
                    sum(TURN[vid[:2]]=='s' for vid in rows[idx]),sum('_motorcycle_' in vid for vid in rows[idx])])
    sim.close()
    if detail:
        once(path/'lanes.csv.gz',gzip.compress(buf.getvalue().encode(),mtime=0))
    once(path/'trips.csv.gz',gzip.compress(('id,request,entry,stopline,arrival\n'+''.join(
        f"{v},{d},{launched.get(v,'')},{passed.get(v,'')},{finished.get(v,'')}\n"
        for v,d in requests.items())).encode(),mtime=0))
    expected = {m:sum(v.values())*scale for m,v in counts().items()}
    gehs = {m:geh(entries[m]*3600/seconds,x) for m,x in expected.items()}
    completed = len(finished)/len(requests)
    rate = sum(v<seconds for v in passed.values())*3600/seconds
    r = dict(job=job,command=args,version=version,net_sha=sha(net),route_sha=sha(routes),n=len(requests),
             launched=len(launched),entered=sum(entries.values()),entries=entries,geh=gehs,geh_max=max(gehs.values()),
             arrived=len(finished),ratio=completed,passed=len(passed),pass_h=rate,
             passed_by_turn=dict(Counter(v[:2] for v,t in passed.items() if t<seconds)),
             departure_speed={k:sum(v)/len(v) for k,v in speed.items()},
             switches=clock.switches,lost=clock.lost,teleports=teleports,collision_vehicles=collisions,
             wall=round(time.perf_counter()-start,2))
    once(path/'result.json',r)
    return r


def main():
    p=argparse.ArgumentParser()
    for a,d in [('seeds','101'),('scales','1'),('widths','3.5'),('routes','direct'),('insert','best'),('phases','3')]:
        p.add_argument('--'+a,default=d)
    for a,d in [('seconds',900),('drain',300),('workers',6),('detail',1)]:
        p.add_argument('--'+a,type=int,default=d)
    p.add_argument('--network')
    p.add_argument('--actuated',action='store_true')
    p.add_argument('--resolution', default='0.8')
    a=p.parse_args()
    jobs = [(int(s),float(q),float(w),r,i,a.seconds,a.drain,int(n),a.detail) for s in a.seeds.split(',')
            for q in a.scales.split(',') for w in a.widths.split(',') for r in a.routes.split(',')
            for i in a.insert.split(',') for n in a.phases.split(',')]
    if a.network:
        jobs=[(*j,a.network,float(res)) for j in jobs for res in a.resolution.split(',')]
    if a.actuated:
        if not a.network:
            p.error('Specify --network for actuated calibration')
        jobs=[(*j,'actuated') for j in jobs]
    with ProcessPoolExecutor(min(a.workers,14,len(jobs))) as pool:
        for v in pool.map(measure,jobs):
            print(v['job'],v['entered'],v['pass_h'],round(v['ratio'],4),round(v['geh_max'],2),
                  v['collision_vehicles'],v['wall'],flush=True)


if __name__=='__main__':
    main()
