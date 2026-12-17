"""Đặt lịch đèn cố định cho 16 nút giả định theo lượng xe từng nhánh (Webster). Nút 1 giữ lịch HUCE.
  python signals.py <mạng> <xe 1> [xe 2 ...]
"""
import sys
sys.dont_write_bytecode=True
from collections import Counter,defaultdict
import math
import xml.etree.ElementTree as ET
J1='cluster_1221049343'; SAT=5000; YELLOW,RED=3,2; CROSSING_LEFTS='cluster_1219243636'   # junction 5: opposite left turns cross each other, never together
# SAT: vehicles/h per lane of green, motorcycle mix, ASSUMED


def heading(e,J):
    a,b=J[e.get('from')],J[e.get('to')]; x,y=float(b.get('x'))-float(a.get('x')),float(b.get('y'))-float(a.get('y'))
    s=e.find('lane').get('shape').split(); p,q=(tuple(map(float,v.split(',')[:2])) for v in (s[-2],s[-1]))
    far=tuple(map(float,s[0].split(',')[:2])); d=(q[0]-far[0],q[1]-far[1]) if math.dist(far,q)>3 else (q[0]-p[0],q[1]-p[1])
    return math.degrees(math.atan2(*d))%360


def loads(flows,lanes):
    """Fullest lane when drivers spread over the lanes their turn may use. flows: {turn: veh/h}, lanes: [set(turns)]"""
    best=0
    turns=[t for t in flows if flows[t]]
    for k in range(1,2**len(turns)):
        group={t for i,t in enumerate(turns) if k>>i&1}; n=sum(bool(l&group) for l in lanes)
        best=max(best,sum(flows[t] for t in group)/max(n,1))
    return best


def design(links,flow,E,J):
    """Try two-phase, protected-left and one-approach-at-a-time plans, keep the one with the smallest demand for green."""
    total=Counter()
    for a,b in {(c.get('from'),c.get('to')) for c in links.values()}: total[a]+=flow[a,b]
    arms=sorted({c.get('from') for c in links.values()}); tiny=[a for a in arms if len(arms)==4 and total[a]<.005*max(total.values())][:1]
    arms=[a for a in arms if a not in tiny]          # nearly empty streets share the last phase instead of owning one
    side=lambda c:'l' if c.get('dir') in 'lLt' else 's'
    F={a:Counter() for a in arms}; L={a:defaultdict(set) for a in arms}
    for c in links.values():
        if c.get('dir')=='t' or c.get('from') in tiny: continue
        F[c.get('from')][side(c)]=0
    seen=set()
    for c in links.values():
        a=c.get('from')
        if c.get('dir')=='t' or a in tiny: continue
        L[a][c.get('fromLane')].add(side(c))
        if (a,c.get('to')) not in seen: seen.add((a,c.get('to'))); F[a][side(c)]+=flow[a,c.get('to')]
    H={a:heading(E[a],J) for a in arms}; first=max(arms,key=lambda a:sum(F[a].values()))
    off=lambda a:abs((H[a]-H[first]+90)%180-90)
    axis=[[a for a in arms if off(a)<45],[a for a in arms if off(a)>=45]]
    lanes=lambda a:list(L[a].values())
    def opposed(a,g):
        other=sum(F[b]['s'] for b in g if b!=a and abs((H[b]-H[a]+180)%360-180)>90)
        f=dict(F[a]); f['l']=f.get('l',0)*(1 if other<200 else 1.5 if other<800 else 2.5); return loads(f,lanes(a))
    plans=[]
    for g in axis:
        if not g: continue
        o=[('both',g,max(opposed(a,g) for a in g))]
        options=[[o[0]]]
        if len(g)>1: options.append([('both',[a],loads(F[a],lanes(a))) for a in g])
        if len(g)==2:
            # heavy left turn starts early, then the opposite side joins
            for a,b in (g,g[::-1]):
                early=F[a].get('l',0)/max(1,sum('l' in l for l in lanes(a))); through=F[a]['s']/max(1,sum('s' in l for l in lanes(a)))
                late=max(opposed(b,g),loads(F[a],lanes(a))-early,through-early)
                if early>0: options.append([('both',[a],early),('both',g,late)])
        own=lambda a:any(l=={'l'} for l in L[a].values())
        if len(g)>1 and not links[0].get('tl').startswith(CROSSING_LEFTS) and all(own(a) or not F[a].get('l') for a in g):
            options.append([('s',g,max(F[a]['s']/max(1,sum('s' in l for l in lanes(a))) for a in g)),('l',g,max(F[a].get('l',0)/max(1,sum('l' in l for l in lanes(a))) for a in g))])
        # left turns across heavy oncoming traffic get their own time (usual warrant: left x oncoming > 100,000)
        oncoming=lambda a:sum(F[b]['s'] for b in g if b!=a)
        if len(g)>1 and max(F[a].get('l',0)*oncoming(a) for a in g)>1e5: options=[o for o in options if all(p[0]!='both' or len(p[1])==1 for p in o)]
        plans.append(options)
    best=None
    import itertools
    for mix in itertools.product(*plans):
        ph=[p for m in mix for p in m]; Y=sum(p[2] for p in ph)/SAT; lost=(YELLOW+RED)*len(ph)
        cost=Y+lost/110
        if best is None or cost<best[0]: best=(cost,ph,Y,lost)
    _,ph,Y,lost=best; cycle=min(120,max(60,(1.5*lost+5)/(1-min(Y,.9)))); free=cycle-lost
    green=[max(10,round(free*p[2]/max(1,sum(q[2] for q in ph)))) for p in ph]
    states=[]
    for k,(mode,g,_) in enumerate(ph):
        s=''
        for i in range(len(links)):
            c=links[i]; a=c.get('from'); t=side(c)
            if c.get('dir') in 'rR' or a in tiny and k==len(ph)-1: s+='g'     # right turns yield but need no green (HUCE, junction 1)
            elif a not in g or mode!='both' and t!=mode: s+='r'
            else: s+='g' if t=='l' and mode=='both' and len(g)>1 or c.get('dir') in 'Rt' else 'G'
        states.append(s)
    return states,green,Y


def program(t,states,greens):
    for p in list(t): t.remove(p)
    for k,(s,g) in enumerate(zip(states,greens)):
        n=states[(k+1)%len(states)]
        for d,x in ((g,s),(YELLOW,''.join('y' if a in 'Gg' and b=='r' else a for a,b in zip(s,n))),(RED,''.join(a if a in 'Gg' and b in 'Gg' else 'r' for a,b in zip(s,n)))):
            ET.SubElement(t,'phase',duration=str(d),state=x)


def main(net,routes):
    tree=ET.parse(net); r=tree.getroot(); E={e.get('id'):e for e in r.iter('edge') if e.get('function')!='internal'}; J={j.get('id'):j for j in r.iter('junction')}
    flow=Counter()
    for f in routes:
        root=ET.parse(f).getroot(); last=max(float(v.get('depart')) for v in root.iter('vehicle'))
        for x in root.iter('route'):
            p=x.get('edges').split()
            for m in zip(p,p[1:]): flow[m]+=3600/last/len(routes)
    links=defaultdict(dict)
    for c in r.findall('connection'):
        if c.get('tl'): links[c.get('tl')][int(c.get('linkIndex'))]=c
    for t in r.findall('tlLogic'):
        tid=t.get('id'); l=links[tid]
        if tid.startswith(J1): continue
        if tid.startswith('nut'):
            # keep the hand-made grouping, only re-split the green
            main_=[p for p in t.findall('phase') if 'y' not in p.get('state') and float(p.get('duration'))>5]; st=[p.get('state') for p in main_]; need=[]
            for k,s in enumerate(st):
                q=defaultdict(lambda:[0,set(),set()])
                for i,c in l.items():
                    if s[i] in 'Gg' and any(z[i]=='r' for z in st):
                        w=q[c.get('from')]; w[1].add(c.get('fromLane'))
                        if c.get('to') not in w[2]: w[2].add(c.get('to')); w[0]+=flow[c.get('from'),c.get('to')]
                need.append(max((v[0]/len(v[1]) for v in q.values()),default=1))
            lost=5*len(st); Y=sum(need)/SAT; cyc=min(120,max(60,(1.5*lost+5)/(1-min(Y,.9)))); g=[max(12,round((cyc-lost)*x/max(1,sum(need)))) for x in need]
            st=[''.join('g' if l[i].get('dir') in 'rR' and c=='r' else c for i,c in enumerate(z)) for z in st]
            program(t,st,g); print(tid,'xanh',g,'Y',round(Y,2)); continue
        s,g,Y=design(l,flow,E,J); program(t,s,g)
        print(tid[:26],'xanh',g,'Y',round(Y,2),[sorted({(E[l[i].get('from')].get('name') or '-').replace('Phố ','').replace('Đường ','')+':'+l[i].get('dir') for i,x in enumerate(q) if x in 'Gg' and l[i].get('dir')!='t'}) for q in s])
    tree.write(net,encoding='utf-8',xml_declaration=True)


if __name__=='__main__': main(sys.argv[1],sys.argv[2:])
