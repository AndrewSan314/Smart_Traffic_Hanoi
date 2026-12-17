"""Tạo dòng xe cho khu rộng: python traffic.py <seed> [tỷ lệ tải nút 1 = 0.72] [giây = 900]
Thật   : 12 hướng và tỷ lệ loại xe của nút 1 (HUCE), nhân với tỷ lệ tải.
Giả định: lượng xe vào từ các đường ở rìa khu (bảng INFLOW), 90% xe rẽ phải ở nút 1 đi nhánh tắt.
"""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import os,random,subprocess,math,json
from collections import Counter,defaultdict
import xml.etree.ElementTree as ET
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]; sys.path.insert(0,str(ROOT))
SUMO=ROOT/'.venv/Lib/site-packages/sumo'; os.environ['SUMO_HOME']=str(SUMO); sys.path.insert(0,str(SUMO/'tools'))
import sumolib
from cau_giay_bench.inputs import counts
NET=HERE/os.environ.get('KR_NET','khu-rong.net.xml')
INFLOW={'trunk':450,'primary':450,'secondary':400,'tertiary':250,'residential':30}   # vehicles/h per lane, ASSUMED
LANE={'trunk':1800,'primary':1800,'secondary':1800,'tertiary':900,'residential':250,'living_street':200,'track':100}   # usable vehicles/h per lane, ASSUMED
TURN=1200   # usable vehicles/h per lane for one turn at a signal, ASSUMED
UP={'A':'116432102#4','B':'157394825#9','C':'687669333','D':'601921049#0'}
DOWN={'A':'1131469490#2','B':'1131469493#0','C':'1131469492','D':'601921051#2'}
SLIP={'AC':('1241275766#0 601921047#0 601921047#1','601921053#0 601921053#1'),'BD':('709816348#0 601921051#0 601921051#1','601921040#0 601921040#1'),
      'CB':('1131469494#0 1131469489#0 1131469489#1','601921038#0 601921038#1'),'DA':('601921049#1 1131469490#0 1131469490#1','601921055#0 601921055#1')}
BYPASS=.9
LOCAL=.25   # share of branch-B trips that start or end on Trần Thái Tông itself, between junctions 1 and 9, ASSUMED
LOCAL_IN=['157394825#2', '157394825#6']; LOCAL_OUT=['1131469493#3','156898479#2','156898479#6']
# tight spots: total usable vehicles/h. Yielding roundabout entry, weaving piece before it, short pieces at Mai Dịch. ASSUMED
TIGHT={'1563949841#2':1200,'945783768#1':2600,'947077273#0':700,'1568407764':900}


def candidates(net,rng,n=26000):
    """Fringe-to-fringe shortest paths under random road costs, so parallel streets are used too."""
    import heapq
    ok=lambda e:all(e.allows(k) for k in ('motorcycle','passenger','truck','bus')) and 'motorway' not in e.getType()
    edges={e.getID():e for e in net.getEdges() if ok(e)}
    nxt={i:[b.getID() for b,cs in e.getOutgoing().items() if b.getID() in edges and any(c.getDirection()!='t' for c in cs) and b.getToNode()!=e.getFromNode()] for i,e in edges.items()}
    prev=defaultdict(list)
    for a,bs in nxt.items():
        for b in bs: prev[b].append(a)
    kind=lambda i:edges[i].getType().split('.')[-1].replace('_link','')
    edgey=lambda e,node:len({x.getID().lstrip('-') for x in node.getIncoming()+node.getOutgoing()})<=2
    first=[i for i,e in edges.items() if not prev[i] and kind(i) in INFLOW and e.getLength()>20]
    last=[i for i,e in edges.items() if not nxt[i] and kind(i) in INFLOW and e.getLength()>20]
    lane=lambda i:INFLOW[kind(i)]*edges[i].getLaneNumber()
    pool=defaultdict(list); turns=defaultdict(dict)
    def tree(src,cost,nxt=nxt):
        dist={src:0}; par={}; h=[(0,src)]
        while h:
            d,a=heapq.heappop(h)
            if d>dist[a]: continue
            for b in nxt[a]:
                q=d+cost[b]
                if q<dist.get(b,1e18): dist[b]=q; par[b]=a; heapq.heappush(h,(q,b))
        return par
    speed={'trunk':13,'primary':11,'secondary':10,'tertiary':7,'residential':3}
    for _ in range(6):
        cost={i:(e.getLength()/speed.get(kind(i),3)+4)*rng.uniform(.6,1.6) for i,e in edges.items()}
        # surveyed movements: entry -> junction 1 arm -> exit arm -> way out, long detours drawn rarely
        back={a:tree(u,cost,prev) for a,u in UP.items()}; fore={b:tree(d,cost) for b,d in DOWN.items()}; here={a:tree(u,cost) for a,u in UP.items()}
        def walk(par,t,s):
            p=[t]
            while p[-1]!=s: p.append(par[p[-1]])
            return p
        for a,u in UP.items():
            for b,d in DOWN.items():
                if a==b: continue
                mid=walk(here[a],d,u)[::-1]
                for s in first+(LOCAL_IN if a=='B' else []):
                    if s not in back[a] and s!=u: continue
                    for t in last+(LOCAL_OUT if b=='B' else []):
                        if t not in fore[b] and t!=d: continue
                        p=walk(back[a],s,u)+mid[1:]+walk(fore[b],t,d)[::-1][1:]
                        nodes=[edges[x].getToNode().getID() for x in p]
                        if len(set(nodes))!=len(nodes): continue
                        far=sum(edges[x].getLength() for x in p)/max(150,math.dist(edges[s].getFromNode().getCoord(),edges[t].getToNode().getCoord()))
                        if far<3.5: turns[a+b][tuple(p)]=lane(s)*lane(t)*math.exp(-2*max(0,far-1.3))
        for s in first:
            par=tree(s,cost)
            for t in last:
                if t not in par: continue
                p=[t]
                while p[-1]!=s: p.append(par[p[-1]])
                p.reverse(); nodes=[edges[x].getToNode().getID() for x in p]
                a,b=edges[s].getFromNode().getCoord(),edges[t].getToNode().getCoord()
                if len(set(nodes))==len(nodes) and math.dist(a,b)>250: pool[tuple(p)].append(lane(t))
    return {p:w[0] for p,w in pool.items()},{s:lane(s) for s in first},edges,turns


def main(seed,load,seconds):
    net=sumolib.net.readNet(str(NET),withInternal=False); rng=random.Random(seed)
    routes,inflow,edges,turns=candidates(net,rng)
    c=counts(); want={m:sum(v.values())*load*seconds/3600 for m,v in c.items()}
    small=lambda p:.05 if sum(edges[e].getLength() for e in p[1:-1] if 'residential' in edges[e].getType())>60 else 1     # few drivers cut through alleys
    for q in (*turns.values(),routes):
        for p in q: q[p]*=small(p)
    for m,q in turns.items():
        home={p for p in q if p[0] in LOCAL_IN or p[-1] in LOCAL_OUT}
        if home:
            a=sum(q[p] for p in home); b=sum(w for p,w in q.items() if p not in home)
            for p in q: q[p]*=LOCAL/a if p in home else (1-LOCAL)/b
    by={m:list(q.items()) for m,q in turns.items()}; plain=defaultdict(list)
    for p,w in routes.items():
        if not set(p)&{*UP.values(),*DOWN.values()}: plain[p[0]].append((p,w))
    assert set(by)==set(want),(sorted(set(want)-set(by)))
    out=[]
    def rounded(x): return int(x)+(rng.random()<x-int(x))
    entered=Counter(); flow=Counter(); fixed={*UP.values(),*DOWN.values(),*(e for q in SLIP.values() for x in q for e in x.split())}
    size={i:LANE[e.getType().split('.')[-1].replace('_link','')]*e.getLaneNumber()*seconds/3600 for i,e in edges.items() if i not in fixed}
    size.update({e:q*seconds/3600 for e,q in TIGHT.items()})
    inner={*UP.values(),*(e for q in SLIP.values() for x in q for e in x.split())}
    turn={(a.getID(),b.getID()):max(1,len({c.getFromLane().getIndex() for c in cs}))*TURN*seconds/3600 for a in edges.values() if a.getToNode().getType()=='traffic_light' and a.getID() not in inner
          for b,cs in a.getOutgoing().items()}
    def draw(ps,ws,must=True):
        # drivers avoid streets that are already full; surveyed vehicles are never dropped
        best=None
        for p in rng.choices(ps,ws,k=80):
            over=max(max((flow[e]+1)/size[e] for e in p if e in size),max((flow[m]+1)/turn[m] for m in zip(p,p[1:]) if m in turn) if any(m in turn for m in zip(p,p[1:])) else 0)
            if best is None or over<best[0]: best=(over,p)
            if over<=1: break
        if best[0]>1 and not must: return None
        flow.update(best[1]); flow.update(zip(best[1],best[1][1:])); return best[1]
    for m,q in want.items():
        # shares inside one movement follow the assumed weight of both ends
        ps=by[m]; ws=[w for _,w in ps]; kinds=c[m]
        for _ in range(rounded(q)):
            p=draw([p for p,_ in ps],ws); out.append((m,p,rng.choices(list(kinds),list(kinds.values()))[0])); entered[p[0]]+=1
    mix=Counter()
    for v in c.values(): mix.update(v)
    for s,ps in plain.items():
        left=rounded(max(0,inflow[s]*seconds/3600-entered[s]))
        for _ in range(left):
            p=draw([p for p,_ in ps],[w for _,w in ps],False)
            if p: out.append(('nen',p,rng.choices(list(mix),list(mix.values()))[0]))
    src=ET.parse(ROOT/'experiments/cau-giay-v2/input/base-1201.rou.xml').getroot(); root=ET.Element('routes')
    for t in src.findall('vType'):
        t.set('color',{'motorcycle':'255,200,60','car':'90,170,255','truck':'230,90,80','coach':'90,210,130','bicycle':'240,240,240'}[t.get('id')]); root.append(t)
    rows=sorted((rng.uniform(0,seconds),i) for i in range(len(out)))
    used=Counter()
    for k,(t,i) in enumerate(rows):
        m,p,kind=out[i]; s=' '.join(p)
        if kind=='bicycle' and not all(edges[e].allows('bicycle') for e in p): kind='motorcycle'     # no bicycles on trunk roads
        if m in SLIP:
            full,short=SLIP[m]; s=s.replace(short,full)
            if rng.random()<BYPASS: s=s.replace(full,short); used[m]+=1
            assert full in s or short in s,(m,s)
        v=ET.SubElement(root,'vehicle',id=f'{m}_{kind}_{k}',type=kind,depart=f'{t:.2f}',departLane='best',departSpeed='max',departPosLat='random')
        ET.SubElement(v,'route',edges=s)
    f=HERE/f'xe-{seed}.rou.xml'; ET.indent(root); ET.ElementTree(root).write(f,encoding='utf-8')
    got=Counter(m for m,_,_ in out)
    print(len(routes),'đường đi;',len(inflow),'cửa vào;',len(out),'xe; nút 1:',{m:(got[m],round(want[m])) for m in want},'nền',got['nen'])
    print('đường đông nhất (xe/giờ, so với sức chứa):',[(edges[e].getName() or e,round(flow[e]*3600/seconds),round(flow[e]/size[e],2)) for e in sorted(size,key=lambda e:-flow[e]/size[e])[:12]])
    hit=Counter(); tl={e.getID():e.getToNode().getID() for e in edges.values() if e.getToNode().getType()=='traffic_light'}
    for _,p,_ in out: hit.update({tl[e] for e in p if e in tl})
    print('xe/giờ qua từng nút:',{k[:22]:round(v*3600/seconds) for k,v in hit.most_common()})


if __name__=='__main__':
    a=sys.argv[1:]; main(int(a[0]),float(a[1]) if len(a)>1 else .72,int(a[2]) if len(a)>2 else 900)
