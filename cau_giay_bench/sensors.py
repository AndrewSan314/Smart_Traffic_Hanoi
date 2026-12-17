"""Join short OSM segments, including intervening junction lanes, into logical detectors."""
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
import xml.etree.ElementTree as ET

from .inputs import EXIT, TLS, approaches, counts
from .signal import focal


@dataclass
class Layout:
    tls: str
    states: list
    moves: dict       # movement (from edge,to edge) -> (entry lane,exit lane) pairs
    active: list      # controlled movements in each phase
    links: list       # lane pairs in each phase
    lanes: list       # unique entry lanes in each phase
    incoming: dict    # entry lane -> (segment, distance offset, length, limit)
    outgoing: dict
    outlets: dict     # entry lane -> potentially receiving lanes
    labels: dict
    via: dict


def edge(lane):
    return lane.rsplit('_',1)[0]


def pair(c):
    return (c.get('from')+'_'+c.get('fromLane'),c.get('to')+'_'+c.get('toLane'))


@lru_cache(maxsize=12)
def layouts(net,n=3,ward=False):
    doc=ET.parse(net)
    lengths={l.get('id'):(float(l.get('length')),float(l.get('speed'))) for l in doc.iter('lane')}
    through=defaultdict(list)
    reverse=defaultdict(list)
    for c in doc.iter('connection'):
        if c.get('tl') or c.get('dir')!='s' or c.get('from').startswith(':'):
            continue
        a,b=pair(c)
        through[a].append((b,c.get('via')))
        reverse[b].append((a,c.get('via')))
    origin={es[-1]:a for a,es in approaches().items()}
    dest={es[0]:a for a,es in EXIT.items()}

    def chains(initial,back,primary):
        links=reverse if back else through
        used=set(initial)
        result={}
        for root in sorted(initial):
            expected=None
            if primary:
                expected=(list(reversed(approaches()[origin[edge(root)]])) if back
                          else EXIT[dest[edge(root)]])
            paths=[root]
            depth=0
            distance=lengths[root][0]
            while distance<350:
                depth+=1
                if expected and depth>=len(expected):
                    break
                choices=[(z,v) for z,v in links[paths[-1]] if z not in used and
                         (not expected or edge(z)==expected[depth])]
                if not choices:
                    break
                z,v=min(choices,key=lambda x:(x[0].rsplit('_',1)[1]!=root.rsplit('_',1)[1],x[0]))
                used.add(z)
                if v:
                    paths.append(v)
                    distance+=lengths[v][0]
                paths.append(z)
                distance+=lengths[z][0]
            d=0.
            result[root]=[]
            for p in paths:
                result[root].append((p,d,*lengths[p]))
                d+=lengths[p][0]
        return result

    answer={}
    for tl in doc.findall('tlLogic'):
        name=tl.get('id')
        if name!=TLS and not ward:
            continue
        states=focal(n) if name==TLS else [p.get('state') for p in tl.findall('phase')
                    if 'y' not in p.get('state') and set(p.get('state')) & set('Gg')]
        signals=[c for c in doc.findall(f'connection[@tl="{name}"]') if c.get('dir')!='t']
        moves=defaultdict(set)
        outlets=defaultdict(set)
        via={}
        active=[set() for _ in states]
        links=[set() for _ in states]
        for c in signals:
            a,b=pair(c)
            move=edge(a),edge(b)
            via[c.get('via')]=(a,move)
            moves[move].add((a,b))
            outlets[a].add(b)
            i=int(c.get('linkIndex'))
            if all(st[i] in 'Gg' for st in states):
                continue
            for j,st in enumerate(states):
                if st[i] in 'Gg':
                    active[j].add(move)
                    links[j].add((a,b))
        labels={m:origin[m[0]]+dest[m[1]] if name==TLS else str(k)
                for k,m in enumerate(sorted(moves))}
        answer[name]=Layout(name,states,{m:sorted(ls) for m,ls in sorted(moves.items())},
            list(map(sorted,active)),list(map(sorted,links)),[{a for a,b in ls} for ls in links],
            chains(outlets,True,name==TLS),chains(set.union(*outlets.values()),False,name==TLS),
            {l:sorted(o) for l,o in outlets.items()},labels,via)
    return answer


def splits(weights,green):
    """Proportional split on a 5 s grid. Saturated phases redistribute unused time."""
    n=len(weights)
    if not (10*n<=green<=60*n) or green%5 or not n or min(weights)<0:
        raise ValueError((weights,green))
    w=[max(1e-9,v) for v in weights]
    alloc=[10]*n
    for _ in range((green-10*n)//5):
        i=max((i for i in range(n) if alloc[i]<60),key=lambda i:w[i]/(alloc[i]+2.5))
        alloc[i]+=5
    return alloc


def webster(node,volumes=None,green=None):
    """Webster critical-flow split with equal saturation per lane and a fixed cycle."""
    if volumes is None:
        volumes={m:sum(counts()[lab].values()) for m,lab in node.labels.items()}
    if green is None:
        green=130 if len(node.states)==3 else 110
    critical=[]
    for active in node.active:
        flows=defaultdict(float)
        lanes=defaultdict(set)
        for m in active:
            flows[m[0]]+=volumes.get(m,0.)
            lanes[m[0]].update(a for a,b in node.moves[m])
        critical.append(max(flows[e]/len(lanes[e]) for e in flows))
    return splits(critical,green)


def gap_out(index,elapsed,presence):
    return index if elapsed<60 and presence[index] else (index+1)%len(presence)


def actuate(sim,node,clock):
    """Presence loop for the current phase. Shared detectors need no vehicle intentions."""
    near=[False]*len(node.states)
    i=clock.index
    for a in sorted(node.lanes[i]):
        for lane,d,length,_ in node.incoming[a]:
            if d>35:
                break
            if d+length<=35:
                detected=sim.lane.getLastStepVehicleNumber(lane)>0
            else:
                detected=any(sim.vehicle.getLanePosition(v)>=d+length-35
                             for v in sim.lane.getLastStepVehicleIDs(lane))
            if detected:
                near[i]=True
                return gap_out(i,clock.elapsed,near)
    return gap_out(i,clock.elapsed,near)
