"""P4 tìm kiếm: thử mọi kế hoạch đèn ngắn hạn trên một mô hình hàng xe theo làn, chọn kế hoạch chờ ít nhất (CACH-THU-P4.md, vòng 2)."""
import collections,re
from p4 import P4
DEBUG=None
CAR,MOTO,START,LOST,CAP=2.1,.5,2,5,60


def plans(now,elapsed,n,H):
    """Each plan: list of (phase, green start, green end) and the action to take now."""
    out=[]; room=CAP-elapsed
    for d in (0,5,10,15,20,30,40,50):
        if d>room: break
        first=[(now,0,d)] if d else []
        for p in range(n):
            if p==now: continue
            a=d+LOST
            for e in (10,15,20,30,45):
                rest=[r for r in range(n) if r!=p]
                for r in rest: out.append((now if d else p,first+[(p,a,a+e),(r,a+e+LOST,a+e+LOST+CAP)]))
                if a+e>=H: break
        if d>=H: break
    return out


def lane_cost(rows,windows,serves,H,yields,tail,gone=None,width=.3):
    """Total delay (weighted) in the next H seconds for one lane. rows: (arrival, motorcycle, movement, weight) from the stop line backwards."""
    free=[a+(START if a else 0) for _,a,_ in windows]; wall=[]; total=0.; rest={}
    for arrive,motor,m,w in rows:
        early=arrive; room=.7 if motor else 0.; used=0.
        for until,size in wall:                      # vehicles ahead that are still waiting, latest to leave first
            used+=size
            if used>room+1e-9: early=max(early,until); break
        left=H
        for k,(p,a,b) in enumerate(windows):
            if p not in serves[m]: continue
            t=max(free[k],early)
            if t<b and t<H: left=t; free[k]=t+(MOTO if motor else CAR)*yields.get((m,p),1); break
        if gone is not None and left<H: gone.append(m)
        if left>arrive+3: wall.append((left,width if motor else .7)); wall.sort(reverse=True); del wall[6:]
        if left>arrive: total+=w*(left-arrive)
        if tail and left==H:
            r=rest.setdefault(m,[0.,0.]); r[0]+=w; r[1]+=MOTO if motor else CAR
    return total+sum(tail*n*work*1.5 for n,work in rest.values())


class Plan(P4):
    def __init__(self,name,fit):
        super().__init__(name,fit); o={k:int(v) for k,v in re.findall(r'([knuzvrh])(\d+)',name)}
        self.H=o['k']; self.slow=o.get('n',100)/100; self.old=o.get('u',0)/100; self.width=o.get('v',30)/100; self.back=o.get('r',0); self.full=o.get('h',10**9); self.first={}; self.tail=o.get('z',0)/100

    def decide(self,s,c,t,final,reward,log):
        node=s.node; sim=__import__('libsumo')
        ready=c.ready() and not final
        if not ready and not self.back: return None,[]
        if ready and sum(s.halt.values())>self.full: log['p3']+=1; return super().decide(s,c,t,final,reward,log)
        serves={m:{j for j,p in enumerate(node.active) if m in p} for m in node.moves}; yields={}
        for j in range(len(node.states)):
            for m in node.active[j]:
                if self.slow!=1 and self.soft(node,m,j): yields[m,j]=self.slow
        lanes={l:[] for l in node.incoming}; right={m:{l for l,_ in x} for m,x in node.moves.items()}
        for lane,parts in node.incoming.items():
            for seg,offset,length,limit in parts:
                for v in sim.lane.getLastStepVehicleIDs(seg):
                    motor,speed,moves=self.cars[v]; m=moves.get((node.tls,lane.rsplit('_',1)[0]),moves.get(node.tls))
                    if not serves.get(m): continue
                    w=1+self.old*min(1,sim.vehicle.getAccumulatedWaitingTime(v)/120) if self.old else 1
                    # a vehicle still on a lane that cannot make its turn will move to the nearest lane that can
                    use=lane if lane in right[m] else min(right[m],key=lambda l:abs(int(l[-1])-int(lane[-1])))
                    far=(offset+length-sim.vehicle.getLanePosition(v))/min(limit,speed)
                    lanes[use].append((far,motor,m,w))
                    if self.back and (v,use[:-2]) not in self.first: self.first[v,use[:-2]]=(t,far,motor,m,use)
        if not ready: return None,[]
        if self.back and t>=60:
            back=min(self.back,t)             # the next seconds are assumed to repeat the arrivals of the last `back` seconds
            for seen,far,motor,m,use in self.first.values():
                if t-back<seen<=t and 0<seen+back-t+far<self.H: lanes[use].append((seen+back-t+far,motor,m,1))
        lanes=[sorted(r,key=lambda r:r[0]) for r in lanes.values() if r]
        best=min(((sum(lane_cost(r,w,serves,self.H,yields,self.tail,None,self.width) for r in lanes),k,a) for k,(a,w) in enumerate(plans(c.index,c.elapsed,len(node.states),self.H))),default=None)
        log['decisions']+=1
        if DEBUG is not None:
            w=plans(c.index,c.elapsed,len(node.states),self.H)[best[1]][1]; span=5 if best[2]==c.index else 15; gone=[]
            for r in lanes: lane_cost(r,w,serves,span,yields,0,gone,self.width)
            DEBUG.append([t,span,c.index,best[2],collections.Counter(node.labels[m] for m in gone)])
        return best[2],[round(best[0],1)]

    def soft(self,node,m,j):
        """A left turn that must give way: served together with the opposite straight movement (minor green in the signal state)."""
        return m in LEFT and len(node.active[j])>2


LEFT={('1131469494#0','1131469490#0'),('601921049#1','1131469489#0')}      # C→A, D→B at junction 1
