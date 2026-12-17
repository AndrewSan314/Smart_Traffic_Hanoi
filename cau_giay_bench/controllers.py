"""Pressure rules for a common, constrained signal clock. Counts use only current traffic."""
from collections import Counter
import math

from .pressure import lane_scores, choose
from .sensors import actuate
from .signal import schedule

RULES=('fixed','webster','actuated','mp','g2p','stopped','scmp')
ABLATION=('g2p','e2','e3','e4')


class Snapshot:
    def __init__(self,node):
        self.node=node
        self.all=Counter()
        self.moto=Counter()
        self.halt=Counter()
        self.near=Counter()
        self.short=Counter()
        self.still=Counter()
        self.turn=Counter()
        self.out=Counter()
        self.head={}

    def add(self,lane,distance,limit,stopped,motor,move):
        self.all[lane]+=1
        self.moto[lane]+=motor
        self.halt[lane]+=stopped
        if stopped and move is not None:
            self.turn[move]+=1
        if distance<=15*limit:
            self.near[lane]+=1
            self.still[lane]+=stopped
            if distance<=10*limit:
                self.short[lane]+=1
        if lane not in self.head or distance<self.head[lane][0]:
            self.head[lane]=(distance,move,stopped)

    def ratio(self,lane):
        return self.moto[lane]/max(1,self.all[lane])

    def reward(self):
        return -abs(sum(self.halt.values())-sum(self.out.values()))

    def compact(self):
        by_lane=[[self.all[l],self.halt[l],self.near[l],self.still[l],self.moto[l],self.short[l]]
                 for l in self.node.incoming]
        return dict(lanes=by_lane,turn=[self.turn[m] for m in self.node.moves],
                    exit=[self.out[l] for l in self.node.outgoing],reward=self.reward())


def observe(sim,node,vehicles):
    s=Snapshot(node)
    for lane,parts in node.incoming.items():
        for segment,offset,length,limit in parts:
            for v in sim.lane.getLastStepVehicleIDs(segment):
                motor,speed,moves=vehicles[v]
                move=moves.get((node.tls,lane.rsplit('_',1)[0]),moves.get(node.tls))
                s.add(lane,offset+length-sim.vehicle.getLanePosition(v),min(limit,speed),
                      sim.vehicle.getSpeed(v)<.1,motor,move)
    for lane,parts in node.outgoing.items():
        s.out[lane]=sum(sim.lane.getLastStepHaltingNumber(p[0]) for p in parts)
    return s


def movement_pressure(s,m):
    # Turning movement queues by present vehicles' next signal exit. Each receiver counted once.
    receivers={b for _,b in s.node.moves[m]}
    return s.turn[m]-sum(s.out[b] for b in receivers)


def counts_for(rule,s,changing,mu):
    if rule=='g2p':
        return s.near
    if rule=='stopped':
        return s.still
    if rule=='e3':
        return s.short if changing else s.near
    if rule in ('e2','e4'):
        horizon=15-5*int(rule=='e4' and changing)
        return {l:min(s.all[l],horizon*mu(s.ratio(l))) for l in s.node.incoming}
    raise ValueError(rule)


def scores(rule,s,clock,mu=None):
    node=s.node
    if rule in ('mp','scmp'):
        return [sum(movement_pressure(s,m) for m in phase) for phase in node.active]
    base=lane_scores(node.links,counts_for(rule,s,False,mu),node.outlets,s.out)
    if rule in ('e3','e4'):
        changed=lane_scores(node.links,counts_for(rule,s,True,mu),node.outlets,s.out)
        changed[clock.index]=base[clock.index]
        return changed
    return base


def decision(rule,s,clock,mu=None):
    values=scores(rule,s,clock,mu)
    here=clock.index
    nxt=choose(values,here,clock.elapsed)
    if rule=='scmp' and clock.elapsed<60:
        # Wang et al. (9)-(12): single junction, w(x)=x, normalized service, F=sqrt.
        threshold=math.sqrt(sum(s.turn.values())+sum(s.out.values()))
        if values[nxt]-values[here]<threshold:
            nxt=here
    return nxt,values


def simple(rule,sim,node,clock,durations,rng):
    if rule in ('fixed','webster'):
        return schedule(clock,durations)
    if rule=='actuated':
        return actuate(sim,node,clock)
    if rule=='random':
        return rng.choice([i for i in range(len(node.states)) if i!=clock.index or clock.elapsed<60])
    raise ValueError(rule)
