"""So các luật đèn trên mạng rộng: cùng xe, cùng seed, cùng ràng buộc xanh 10–60 s, vàng 3 s, đỏ 2 s.

  python so.py <số tiến trình> <luật,...> <seed,...> [ca=chinh]
Luật: fixed webster random mp scmp g2p lane p3-15 unit-p2-15. Thêm "-only" = chỉ nút 1 dùng luật đó, 16 nút kia chạy lịch cố định.
Thêm "+120" = nhánh có xe đứng chờ quá 120 s phải được xanh ở lượt quyết định kế tiếp (áp dụng như nhau cho mọi luật thích nghi).
Kết quả: so-sanh/<ca>/<luật>/<seed>.json
"""
import sys
sys.dont_write_bytecode=True
from noi import HERE,ROOT,NET,J1,nodes
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor,as_completed
from dataclasses import replace
from statistics import mean
import json,math,os,re,tempfile,time
from pathlib import Path
import xml.etree.ElementTree as ET
os.environ['SUMO_HOME']=str(ROOT/'.venv/Lib/site-packages/sumo')
from cau_giay_bench.run import plan_routes
from cau_giay_bench.metrics import read_trips
from cau_giay_bench.sensors import webster
from cau_giay_bench.inputs import sha
DESIGN=(11,12,13); SECONDS,END=900,1800      # DESIGN: traffic sets that set the fixed plans


def route(seed,case): return HERE/('xe-%s.rou.xml'%seed if case=='chinh' else 'xe-%s-%s.rou.xml'%(seed,case))


def volumes():
    flow=Counter()
    for s in DESIGN:
        for r in ET.parse(route(s,'chinh')).iter('route'):
            p=r.get('edges').split(); flow.update(zip(p,p[1:]))
    return {m:v*3600/SECONDS/len(DESIGN) for m,v in flow.items()}


def stats(rows):
    w=sorted(r[6] for r in rows); n=len(w)
    return dict(n=n,wait=sum(w)/n,p95=w[math.ceil(.95*n)-1],travel=sum(r[7] for r in rows)/n,arrived=sum(r[-1]=='arrived' for r in rows)/n,pending=sum(r[-1]=='pending' for r in rows))


class Guard:
    """Any rule plus one shared limit: a standing queue left without green for `limit` s is served at the next decision."""
    def __init__(self,node,rule,agent,limit):
        self.rule,self.agent,self.limit=rule,agent,limit; self.lanes=[{l for l,_ in x} for x in node.links]; self.since={}

    def decide(self,s,c,t,final,reward,log):
        from cau_giay_bench.controllers import decision
        lit=set() if c.pending else self.lanes[c.index]
        for l in set().union(*self.lanes):
            if l in lit or not s.halt[l]: self.since.pop(l,None)
            else: self.since.setdefault(l,t)
        if final or not c.ready(): return None,[]
        act,values=self.agent.decide(s,c,t,final,reward,log) if self.agent else decision(self.rule,s,c)
        late=[max((t-self.since[l] for l in ls if l in self.since),default=0) if j!=c.index else 0 for j,ls in enumerate(self.lanes)]
        if max(late)>=self.limit and late[act]<self.limit: act=late.index(max(late)); log['forced']+=1
        log['asked']+=1
        return act,values


def starve(control):
    """Longest time, per junction and phase, that a queue stood at a head without any green."""
    out={}
    for k,c in control.items():
        ls=[{l for l,_ in x} for x in c.node.links]; order=list(c.node.incoming); worst=[0]*len(ls)
        for j,mine in enumerate(ls):
            since=None
            for r in c.records:
                halt=dict(zip(order,(x[1] for x in r['lanes']))); g=r['green']
                # a phase is served when every lane that still has standing vehicles gets green
                wait=[l for l in mine if halt[l] and (g is None or l not in ls[g])]
                if g==j or not wait: since=None
                else:
                    since=r['t'] if since is None else since; worst[j]=max(worst[j],r['t']-since)
        out[k]=worst
    return out


def one(job,make=None,keep=True):
    """make(junction,node,rule) gives a trained or training agent for each junction that uses the rule."""
    import libsumo as sim
    from cau_giay_v2.engine import Light
    from cau_giay_v2.pipeline import capacity,parse
    from cau_giay_v2.policy import Proposal
    case,method,seed=job; out=HERE/'so-sanh'/(case+os.environ.get('KR_TAG',''))/method/f'{seed}.json'; began=time.time(); path=route(seed,case)
    rule,_,limit=method.removesuffix('-only').partition('+'); lit=nodes(); layout={k:n for k,(n,_) in lit.items()}
    focus=next(k for k in layout if k.startswith(J1))
    requests,cars=plan_routes(path,layout); control={}
    for k,(node,plan) in lit.items():
        mine=rule if k==focus or not method.endswith('-only') else 'fixed'; agent=None
        if make and mine==rule: agent=make(k,node)
        elif mine=='webster': plan=webster(node,volumes(),130) if k==focus else plan       # the other plans already are Webster splits
        elif mine not in ('fixed','random','mp','scmp','g2p'):
            m,d=parse(mine.removeprefix('unit-')); agent=Proposal(m,capacity(),d or 10,'weighted',0 if mine.startswith('unit-') else 1)
        if limit and not make and mine not in ('fixed','webster','random'): agent=Guard(node,mine,agent,int(limit))
        control[k]=Light(node,mine,plan,seed+sum(map(ord,k)),agent)
    lines={k:[p[0] for c in n.incoming.values() for p in c] for k,n in layout.items()}
    queue=Counter(); crossed=Counter(); seen=set(); gone=0; run=[]
    with tempfile.TemporaryDirectory() as tmp:
        trips=Path(tmp)/'trip.xml'; crash=Path(tmp)/'crash.xml'
        sim.start(['sumo','-n',str(NET),'-r',str(path),'--seed',str(seed),'--step-length','0.5','--lateral-resolution','0.8','--ignore-junction-blocker','10',
                   '--time-to-teleport',os.environ.get('KR_TELEPORT','300'),'--time-to-impatience','60','--collision.action','warn','--no-step-log','true','--error-log',str(Path(tmp)/'log.txt'),'--max-depart-delay','-1',
                   '--tripinfo-output',str(trips),'--tripinfo-output.write-unfinished','true','--collision-output',str(crash),'--end',str(END)])
        try:
            for t in range(END):
                for c in control.values(): c.advance(t,cars,END,0.)
                if t%5==0:
                    for k,ls in lines.items(): queue[k]+=sum(sim.lane.getLastStepHaltingNumber(l) for l in ls)*5/END
                if t%60==0: run.append(sim.vehicle.getIDCount())
                for _ in range(2):
                    sim.simulationStep(); gone+=sim.simulation.getStartingTeleportNumber()
                    for k,n in layout.items():
                        for via in n.via:
                            for v in sim.lane.getLastStepVehicleIDs(via):
                                if (k,v) not in seen: seen.add((k,v)); crossed[k]+=1
        finally: sim.close()
        rows=read_trips(trips,requests,END); crashes=len(ET.parse(crash).findall('collision'))
        stuck=re.findall(r"Teleporting vehicle '(.*?)'; waited too long \((.*?)\), lane='(.*?)', time=(\d+\.\d+)",(Path(tmp)/'log.txt').read_text(encoding='utf-8',errors='replace'))
    parts=defaultdict(list)
    for r in rows: parts[r[0].split('_')[0]].append(r); parts['khac' if r[0].startswith('nen') else 'khao-sat'].append(r)
    green={k:dict(forced=c.totals['forced'],asked=c.totals['asked'],green=c.clock.green,switches=c.clock.switches) for k,c in control.items()}
    assert all(sum(g['green'])+5*g['switches']==END for g in green.values())
    data=dict(job=job,net=sha(NET),route=sha(path),all=stats(rows),groups={k:stats(v) for k,v in parts.items()},queue=queue,crossed=crossed,lights=green,teleports=gone,starve=starve(control),teleport_after=os.environ.get('KR_TELEPORT','300'),stuck=stuck,collisions=crashes,running=run,
              plans={k:c.durations for k,c in control.items()},wall=time.time()-began)
    if not keep: return data
    out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(data),encoding='utf-8')
    return job,round(data['all']['wait'],1),'nút 1',round(data['groups']['khao-sat']['wait'],1),'tới',round(100*data['all']['arrived'],1),'nhấc',gone,round(data['wall'])


if __name__=='__main__':
    case=sys.argv[4] if len(sys.argv)>4 else 'chinh'
    todo=[(case,m,int(s)) for s in sys.argv[3].split(',') for m in sys.argv[2].split(',') if not (HERE/'so-sanh'/(case+os.environ.get('KR_TAG',''))/m/f'{s}.json').exists()]
    print('còn',len(todo),'lượt',flush=True)
    with ProcessPoolExecutor(int(sys.argv[1]),max_tasks_per_child=1) as pool:
        for f in as_completed([pool.submit(one,j) for j in todo]):
            try: print(*f.result(),flush=True)
            except Exception as x: print('LỖI',repr(x)[:500],flush=True)
