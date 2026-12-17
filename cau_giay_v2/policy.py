"""Pressure by movement with finite discharge capacity, sharing each green lane once."""
from collections import Counter
from cau_giay_bench.controllers import movement_pressure
from cau_giay_bench.discharge import interpolate
from math import isclose

REL_TOL=1e-9


def choose(values,current,elapsed):
    """Resolve relative ties in Max-Pressure order. Green at the cap is ineligible."""
    n=len(values)
    eligible=[(current+k)%n for k in range(int(elapsed>=60),n)]
    peak=max(values[i] for i in eligible)
    return next(i for i in eligible if isclose(values[i],peak,rel_tol=REL_TOL,abs_tol=0.0))


def effective_lanes(node,phase):
    lanes={m:{l for l,_ in node.moves[m]} for m in phase}
    times=Counter(l for cells in lanes.values() for l in cells)
    return {m:sum(1/times[l] for l in sorted(ls)) for m,ls in lanes.items()}


def term(form,q,out,share,rate,delta,loss):
    if form=='weighted':
        base=rate*share*(q-out)
        return (base*(delta-loss)/delta if base>0 else base),0
    if form=='cap':
        cap=rate*share*(delta-loss)
        return min(q,cap)-out,int(q>cap)
    raise ValueError(form)


def pressure(s,m,share,seconds,fit,with_mix,form='cap',loss=0):
    rate=fit['pooled']
    if with_mix:
        lanes=sorted({l for l,b in s.node.moves[m]})
        mix=sum(s.moto[l] for l in lanes)/max(1,sum(s.all[l] for l in lanes))
        rate=interpolate(fit['curve'],mix)
    q=s.turn[m]
    return term(form,q,q-movement_pressure(s,m),share,rate,seconds,loss)


class Proposal:
    def __init__(self,method,fit,delta,form='weighted',exponent=1):
        if (method not in ('lane','p1','p2','p3') or delta not in (10,15,20,30)
            or form not in ('weighted','cap') or (method=='lane' and form!='weighted')):
            raise ValueError((method,delta,form))
        self.fit=fit
        self.delta=delta
        self.method=method
        self.form=form
        self.exponent=exponent

    def decide(self,s,c,t,final,reward,log):
        if final or not c.ready():
            return None,[]
        mix=self.method in ('p1','p3')
        loss=self.method in ('p2','p3')
        values,constant,no_loss=[],[],[]
        for j,phase in enumerate(s.node.active):
            penalty=5*int(loss and j!=c.index)
            score=base=fixed=0.
            for m,num in effective_lanes(s.node,phase).items():
                args=s,m,num**self.exponent,self.delta,self.fit
                value,hit=pressure(*args,mix,self.form,penalty)
                log['evaluations']+=1
                log['capped']+=hit
                score+=value
                base+=pressure(*args,mix,self.form)[0] if penalty else value
                fixed+=pressure(*args,False,self.form,penalty)[0] if mix else value
            values.append(score)
            no_loss.append(base)
            constant.append(fixed)
        act=choose(values,c.index,c.elapsed)
        log['decisions']+=1
        log['loss_changed']+=int(act!=choose(no_loss,c.index,c.elapsed))
        log['mix_changed']+=int(act!=choose(constant,c.index,c.elapsed))
        return act,values
