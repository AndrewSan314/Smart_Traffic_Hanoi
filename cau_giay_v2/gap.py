"""One-second passage control. The SUMO loop and the clearance clock stay frozen."""
from statistics import mean
from unittest.mock import patch

from cau_giay_bench.signal import Clock
from . import engine
from .gate import OUT, TRAIN, TLS, read, once, sha

CHOICE=OUT/'gap.json'
GAPS=(3,2,4)


class GapClock(Clock):
    def ready(self):
        return not self.pending and self.elapsed>=10


def passage(node, phase, ids, seen):
    active=node.active[phase]
    hit=False
    for via,(_,move) in node.via.items():
        for v in ids(via):
            if v not in seen:
                seen.add(v)
                hit |= move in active
    return hit


def change(elapsed, silence, threshold, left):
    # A terminal green is censored. Do not start a partial intergreen.
    return (elapsed>=10 and left>=5 and
            (silence>=threshold or elapsed>=60 or (left==5 and elapsed+left>60)))


class PassageLight(engine.Light):
    def __init__(self,node,method,durations,seed,agent):
        super().__init__(node,method,durations,seed,None)
        self.clock=GapClock(node.states)
        self.gap=agent
        self.seen=set()
        self.history=[]
        self.silence=0

    def advance(self,t,cars,end,reward):
        c=self.clock
        old,elapsed=c.index,c.elapsed
        crossed=passage(self.node,old,engine.sim.lane.getLastStepVehicleIDs,self.seen)
        self.silence=0 if crossed or not elapsed else self.silence+1
        choice=None
        if c.ready() and t<end:
            switch=change(elapsed,self.silence,self.gap,end-t)
            choice=(old+int(switch))%len(c.phases)
            c.request(choice)
        self.history.append([t,old,elapsed,int(crossed),self.silence,choice])
        if t%5==0:
            s=engine.observe(engine.sim,self.node,cars)
            self.records.append(dict(t=t,phase=old,elapsed=elapsed,choice=choice,scores=[],
                green=None if c.pending or t==end else c.index,objective=reward,**s.compact()))
        if t<end:
            state=c.tick()
            if state!=self.last:
                engine.sim.trafficlight.setRedYellowGreenState(self.node.tls,state)
                self.last=state
                self.changes.append((t,state))

    def summary(self):
        report=super().summary()
        report['gap']=self.gap
        report['seconds_log']=self.history
        report['complete_greens']=[length for _,p,length,_,_,q in self.history
                                   if q is not None and p!=q]
        return report


def run_gap(job):
    if job[0]=='train':
        gap=int(job[3].removeprefix('gap-'))
    else:
        gap=read(CHOICE)['gap']
    if gap not in GAPS:
        raise ValueError(gap)
    # libsumo runs one session per worker. Only this controller class is local to that call.
    with patch.object(engine,'Light',PassageLight):
        return engine.run(job,{TLS:gap},dict(gap=gap,interval=1))


def training():
    return [('train','base',n,f'gap-{g}',s) for s in TRAIN for n in (3,2) for g in GAPS]


def calibrate():
    from .verify import verify
    jobs=training()
    audit=verify(jobs)
    scores={}
    for g in GAPS:
        rows=[read(engine.location(j)/'result.json') for j in jobs if j[3]==f'gap-{g}']
        scores[g]=mean(r['groups']['all']['wait'] for r in rows)
    once(CHOICE,dict(gap=min(scores,key=scores.get),wait=scores,audit=audit,
         train=list(TRAIN),results=[sha(engine.location(j)/'result.json') for j in jobs]))
    print('Gap',scores,flush=True)
