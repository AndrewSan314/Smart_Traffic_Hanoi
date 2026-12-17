"""P4 = P3 với cách đếm xe mới cho từng hướng (CACH-THU-P4.md). Không đổi tệp nào của P3 hay mô phỏng.

  python p4.py <số tiến trình> <luật,...> <bộ xe, ví dụ 1201-1210> [tải,...]
Luật: p4-0 (tắt hết, trùng P3), p4-m50, p4-a10b0, ... hoặc luật cũ như p3-15, g2p, mp, webster.
"""
import sys
sys.dont_write_bytecode=True
import re
import run as R
from concurrent.futures import ProcessPoolExecutor,as_completed
from collections import Counter,defaultdict
HOME=R.HERE; OUT=HOME/'p4'; DELTA,LOSS,FULL=15,5,120


class P4:
    def __init__(self,name,fit):
        self.o={k:int(v) for k,v in re.findall(r'([mwaxb])(\d+)',name)}; self.fit=fit; self.left=Counter(); self.since={}; self.cars=None

    def look(self,node):
        """Vehicles of every stop-line lane from the head backwards: distance, speed limit, standing, motorcycle, movement."""
        sim=R.e.sim; out={}
        for lane,parts in node.incoming.items():
            rows=[]
            for seg,offset,length,limit in parts:
                for v in sim.lane.getLastStepVehicleIDs(seg):
                    motor,speed,moves=self.cars[v]
                    rows.append((offset+length-sim.vehicle.getLanePosition(v),min(limit,speed),sim.vehicle.getSpeed(v)<.1,motor,moves.get((node.tls,lane.rsplit('_',1)[0]),moves.get(node.tls))))
            out[lane]=sorted(rows,key=lambda r:r[0])
        return out

    def count(self,s,seen,phase,now,t):
        o=self.o; q=Counter(); reach=o.get('x',o.get('a',0) if now else 0); behind=o['b']/100 if 'b' in o else 1
        if not reach and behind==1: q.update({m:s.turn[m] for m in phase})
        else:
            for rows in seen.values():
                weight=1
                for d,limit,still,motor,m in rows:
                    if m in phase:
                        if still or d<=reach*limit: q[m]+=weight
                    elif still and not motor: weight=behind
        for m in phase:
            if 'm' in o: q[m]+=o['m']/100*min(self.left[m],q[m])
            if 'w' in o and m in self.since: q[m]*=1+o['w']/100*min(1,(t-self.since[m])/FULL)
        return q

    def decide(self,s,c,t,final,reward,log):
        from cau_giay_v2.policy import choose,effective_lanes
        from cau_giay_bench.discharge import interpolate
        node=s.node; lit=() if c.pending else node.active[c.index]
        for m in node.moves:
            if not s.turn[m]: self.left[m]=0
            if m in lit or not s.turn[m]: self.since.pop(m,None)
            else: self.since.setdefault(m,t)
        if final or not c.ready(): return None,[]
        seen=self.look(node) if set('axb')&set(self.o) else None; values=[]
        for j,phase in enumerate(node.active):
            q=self.count(s,seen,phase,j==c.index,t); total=0.
            for m,lanes in effective_lanes(node,phase).items():
                used=sorted({l for l,_ in node.moves[m]}); rate=interpolate(self.fit['curve'],sum(s.moto[l] for l in used)/max(1,sum(s.all[l] for l in used)))
                out=sum(s.out[b] for b in {b for _,b in node.moves[m]}); v=rate*lanes*(q[m]-out); total+=v*(DELTA-LOSS*(j!=c.index))/DELTA if v>0 else v
            values.append(total)
        act=choose(values,c.index,c.elapsed); log['decisions']+=1
        if act!=c.index:
            for m in lit: self.left[m]=s.turn[m]
        return act,values


class Light(R.e.Light):
    def advance(self,t,cars,end,reward):
        if self.agent is not None: self.agent.cars=cars
        super().advance(t,cars,end,reward)


def one(job):
    R.HERE=OUT; R.g.SELECT=R.e.SELECT=(job[4],); assert job[4] not in R.g.TEST
    for f in ('sim.net.xml','layout.net.xml'): R.once(OUT/f,(HOME/f).read_bytes())
    if not job[3].startswith('p4'): return R.one(job)
    from cau_giay_v2.pipeline import capacity
    fit=capacity(); R.setup(); R.e.Light=Light
    import kehoach; kind=kehoach.Plan if re.match(r'p4-k\d',job[3]) else P4
    r=R.e.run(job,{R.TLS:kind(job[3],fit)},dict(p4=job[3])); a=r['groups']['all']
    return job[1:],round(a['wait'],1),round(a['completion'],3),r['collisions'],round(r['wall'])


def path(v,m,s): return OUT/'runs/select'/v/'p3'/m/str(s)/'result.json'


if __name__=='__main__':
    R.build()
    a,_,b=sys.argv[3].partition('-'); loads=(sys.argv[4] if len(sys.argv)>4 else 'base~s90').split(',')
    todo=[('select',v,3,m,s) for v in loads for s in range(int(a),int(b or a)+1) for m in sys.argv[2].split(',') if not path(v,m,s).exists()]
    print('còn',len(todo),flush=True); bad=0
    with ProcessPoolExecutor(int(sys.argv[1])) as pool:
        for f in as_completed([pool.submit(one,j) for j in todo]):
            try: print(*f.result(),flush=True)
            except Exception as x: bad+=1; print('LỖI',repr(x)[:400],flush=True)
    sys.exit(bad>0)
