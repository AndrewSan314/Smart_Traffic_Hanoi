"""Local MPLight implementation with FRAP pair competition and constrained Double DQN.

Decisions span 5 seconds when extending green or 15 seconds on a change.
Mandatory yellow/red and minimum green still contribute to discounted reward.
"""
import copy
from collections import Counter
import gzip
from io import BytesIO
import json
import math
import random
from statistics import mean
import time

import torch
from torch import nn
from torch.nn import functional as F

from .controllers import Snapshot, counts_for
from .inputs import OUT, TRAIN, SELECT, TLS, once, sha
from .run import NET, LOCK, directory, execute, read
from .sensors import layouts
from .signal import Clock

torch.set_num_threads(1)
MODELS=('mplight','g2p-mplight','e2-mplight','e3-mplight','e4-mplight')
EPISODES=36
OPTIONS=(12,24,36)
GAMMA=.95
MINIBATCH=64
UPDATES=128
LR=.0007
REPLAY=10000
INIT=101


def restore_snapshot(node,record):
    s=Snapshot(node)
    for key,values in zip(node.incoming,record['lanes'],strict=True):
        for field,value in zip((s.all,s.halt,s.near,s.still,s.moto,s.short),values,strict=True):
            field[key]=value
    s.out.update(dict(zip(node.outgoing,record['exit'],strict=True)))
    s.turn.update(dict(zip(node.moves,record['turn'],strict=True)))
    return s


def features(method,s,c,mu):
    """12 movements with current permissions. Keep parameter count identical for each representation."""
    node=s.node
    basic=method=='mplight'
    rule=method.split('-')[0]
    if not basic:
        limits=[counts_for(rule,s,sw,mu) for sw in (False,True)]
    rows=[]
    for move,links in node.moves.items():
        incoming=sorted({a for a,b in links})
        outgoing=sorted({b for a,b in links})
        allowed=move in node.active[c.index] or not any(move in g for g in node.active)
        out=sum(s.out[b] for b in outgoing)
        if basic:
            pressure=sum(s.halt[l] for l in incoming)/len(incoming)-out/len(outgoing)
            running=efficient=0.
        else:
            effective=limits[int(not allowed)]
            pressure=sum(effective.get(l,0) for l in incoming)-out
            running=sum(s.near[l]-s.still[l] for l in incoming)/len(incoming)
            efficient=sum(s.halt[l] for l in incoming)/len(incoming)-out/len(outgoing)
        rows.append((pressure/40,running/20,efficient/40,float(allowed),c.elapsed/60))
    return torch.tensor(rows,dtype=torch.float32)


class Frap(nn.Module):
    """Shared movement demand, phase sums and directed pairwise competitions."""
    def __init__(self,node):
        super().__init__()
        matrix=[[float(m in phase) for m in node.moves] for phase in node.active]
        self.register_buffer('serve',torch.tensor(matrix))
        self.register_buffer('relation',torch.tensor([[float(bool(a&b)) for b in node.lanes]
                                                       for a in node.lanes]))
        self.register_buffer('offdiag',1-torch.eye(len(node.active)))
        self.encode=nn.Sequential(nn.Linear(5,16),nn.ReLU(),nn.Linear(16,16),nn.ReLU())
        self.compare=nn.Sequential(nn.Linear(33,32),nn.ReLU(),nn.Linear(32,16),nn.ReLU(),nn.Linear(16,1))

    def forward(self,x):
        phase=self.serve @ self.encode(x)
        b,n,d=phase.shape
        left=phase.unsqueeze(2).expand(b,n,n,d)
        right=left.transpose(1,2)
        relation=self.relation[None,:,:,None].expand(b,n,n,1)
        pairs=self.compare(torch.cat([left,right,relation],dim=-1)).squeeze(-1)
        return (pairs*self.offdiag).sum(-1)


class Agent:
    def __init__(self,node,method,mu):
        if method not in MODELS:
            raise ValueError(method)
        self.node=node
        self.method=method
        self.mu=mu
        torch.manual_seed(INIT)
        self.net=Frap(node)
        self.target=copy.deepcopy(self.net).eval()
        self.optimizer=torch.optim.Adam(self.net.parameters(),lr=LR)
        self.memory=[]
        self.updates=0
        self.rng=random.Random(INIT)
        self.checkpoint=None
        self.begin(0,False)

    def begin(self,episode,train):
        self.episode=episode
        self.training=train
        self.eps=max(.05,1-.95*(episode-1)/29) if train else 0.
        self.last=None
        self.actions=Counter()
        self.rewards=[]
        self.net.train(train)

    def provenance(self):
        return dict(episode=self.episode,training=self.training,init=INIT,epsilon=self.eps,
                    model=self.method,checkpoint=self.checkpoint,
                    hyper=dict(gamma=GAMMA,lr=LR,batch=MINIBATCH,updates=UPDATES,
                               replay=REPLAY,target_every=UPDATES))

    def encode(self,s,c,t,final):
        return features(self.method,s,c,self.mu)

    def step(self,s,c,t,final):
        if t:
            self.rewards.append(s.reward())
            if self.last is not None:
                self.reward_sum+=self.discount*self.rewards[-1]/100.
                self.discount*=GAMMA
        if not final and not c.ready():
            return None,[]
        obs=self.encode(s,c,t,final)
        valid=[i!=c.index or c.elapsed<60 for i in range(len(c.phases))]
        if self.training and self.last is not None:
            self.memory.append((*self.last,self.reward_sum,obs,valid,0. if final else self.discount))
        if final:
            self.last=None
            return None,[]
        with torch.inference_mode():
            q=self.net(obs[None])[0].tolist()
        if not all(map(math.isfinite,q)):
            raise ArithmeticError(q)
        allowed=[i for i,ok in enumerate(valid) if ok]
        if self.training and self.rng.random()<self.eps:
            action=self.rng.choice(allowed)
        else:
            action=max(allowed,key=q.__getitem__)
        self.actions[action]+=1
        self.last=(obs,action)
        self.reward_sum=0.
        self.discount=1.
        return action,q

    def learn(self):
        records=self.rng.choices(self.memory,k=MINIBATCH)
        x,k,r,z,mask,g=zip(*records)
        x=torch.stack(x)
        z=torch.stack(z)
        q=self.net(x).gather(1,torch.tensor(k)[:,None]).flatten()
        with torch.no_grad():
            best=self.net(z).masked_fill(~torch.tensor(mask),-torch.inf).argmax(1,keepdim=True)
            target=torch.tensor(r)+torch.tensor(g)*self.target(z).gather(1,best).flatten()
        loss=F.smooth_l1_loss(q,target)
        self.optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(self.net.parameters(),10.,error_if_nonfinite=True)
        self.optimizer.step()
        self.updates+=1
        if self.updates%UPDATES==0:
            self.target.load_state_dict(self.net.state_dict())
        return loss.item()

    def finish(self):
        if not self.actions or not self.rewards:
            raise RuntimeError('No decisions')
        self.memory=self.memory[-REPLAY:]
        losses=[self.learn() for _ in range(UPDATES)] if self.training else []
        return dict(actions=sum(self.actions.values()),frequencies=dict(self.actions),
                    reward=mean(self.rewards),loss=mean(losses) if losses else None,
                    epsilon=self.eps,updates=self.updates)

    def save(self,path):
        buf=BytesIO()
        torch.save(dict(weights=self.net.state_dict(),target=self.target.state_dict(),
                        optimizer=self.optimizer.state_dict(),rng=self.rng.getstate(),
                        memory=self.memory,updates=self.updates,method=self.method,
                        episode=self.episode),buf)
        once(path,buf.getvalue())
        self.checkpoint=sha(path)

    def load(self,path,training=True):
        obj=torch.load(path,map_location='cpu',weights_only=True)
        if obj['method']!=self.method:
            raise ValueError(path)
        self.net.load_state_dict(obj['weights'])
        if training:
            self.target.load_state_dict(obj['target'])
            self.optimizer.load_state_dict(obj['optimizer'])
            self.rng.setstate(obj['rng'])
            self.memory=obj['memory']
            self.updates=obj['updates']
        self.checkpoint=sha(path)
        self.begin(obj['episode'],training)

def model_dir(n,method):
    return OUT/'models'/f'p{n}'/method


def new_agent(n,method,mu=None):
    if method.startswith(('e2-','e4-')) and mu is None:
        from .discharge import rate_curve
        mu=rate_curve()
    if method.startswith('e4-i'):
        from .residual import Residual
        return Residual(layouts(NET,n)[TLS],method,mu)
    return Agent(layouts(NET,n)[TLS],method,mu)


def evaluate(n,method,mu=None,episode=None):
    folder=model_dir(n,method)
    if episode is None:
        episode=read(folder/'selected.json')['episode']
    agent=new_agent(n,method,mu)
    agent.load(folder/f'e{episode:03d}.pt',False)
    return agent


def recover(agent,path):
    # A completed rollout can exist even if power was lost before the optimizer checkpoint.
    with gzip.open(path/'observations.json.gz','rt') as f:
        data=json.load(f)[TLS]
    c=Clock(agent.node.states)
    for row in data:
        c.index,c.elapsed=row['phase'],row['elapsed']
        s=restore_snapshot(agent.node,row)
        k,_=agent.step(s,c,row['t'],row is data[-1])
        if k!=row['choice']:
            raise RuntimeError(f'Cannot replay {path} at {row["t"]}')


def train(n,method,limit=EPISODES):
    folder=model_dir(n,method)
    agent=new_agent(n,method)
    first=1
    while first<=limit and (folder/f'e{first:03d}.json').exists():
        first+=1
    if first>1:
        agent.load(folder/f'e{first-1:03d}.pt')
    for episode in range(first,limit+1):
        start=time.perf_counter()
        name=f'e{episode:03d}'
        stage='learn/'+name
        seed=TRAIN[(episode-1)%len(TRAIN)]
        agent.begin(episode,True)
        path=directory(seed,n,'base',method,stage)
        exists=(path/'result.json').exists()
        r=execute(seed,n,'base',method,stage,agent)
        if exists:
            recover(agent,path)
        metrics=agent.finish()
        ck=folder/(name+'.pt')
        if not ck.exists():
            agent.save(ck)
        else:
            agent.load(ck)
        result=dict(seed=seed,episode=episode,method=method,n=n,**metrics,
                    checkpoint=sha(ck),sim=sha(LOCK),result=sha(path/'result.json'),
                    wait=r['groups']['all']['wait'],wall=round(time.perf_counter()-start,2))
        once(folder/(name+'.json'),result)
        print(n,method,episode,seed,round(result['wait'],1),round(metrics['reward'],1),
              round(metrics['loss'],5),result['wall'],flush=True)
    return n,method


def validate(n,method):
    folder=model_dir(n,method)
    if not (folder/f'e{EPISODES:03d}.json').exists():
        raise ValueError('Train all episodes before selecting a checkpoint')
    candidates=[]
    for episode in OPTIONS:
        stage=f'validation/e{episode:03d}'
        agent=evaluate(n,method,episode=episode)
        times=[]
        for seed in SELECT:
            agent.begin(episode,False)
            r=execute(seed,n,'base',method,stage,agent)
            times.append(r['groups']['all']['wait'])
        candidates.append(dict(episode=episode,wait=mean(times),seeds=times))
    best=min(candidates,key=lambda r:r['wait'])
    once(folder/'selected.json',dict(method=method,n=n,**best,candidates=candidates))
    print(n,method,'selected',best['episode'],round(best['wait'],1),flush=True)
    return n,method


def pipeline(n,method,task,limit):
    if task in ('train','both'):
        train(n,method,limit)
    if task in ('select','both'):
        validate(n,method)
    return n,method


def main():
    from concurrent.futures import ProcessPoolExecutor, as_completed
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--phases',default='3,2')
    p.add_argument('--methods',default=','.join(MODELS))
    p.add_argument('--workers',type=int,default=6)
    p.add_argument('--task',choices=('train','select','both'),default='both')
    p.add_argument('--limit',type=int,choices=range(1,EPISODES+1),default=EPISODES)
    a=p.parse_args()
    jobs=[(int(n),method) for n in a.phases.split(',') for method in a.methods.split(',')]
    if (len(set(jobs))!=len(jobs) or not 1<=a.workers<=14
            or any(n not in (2,3) or m not in MODELS for n,m in jobs)):
        raise ValueError(jobs)
    with ProcessPoolExecutor(min(len(jobs),a.workers)) as workers:
        pending=[workers.submit(pipeline,*job,a.task,a.limit) for job in jobs]
        for f in as_completed(pending):
            print('done',f.result(),flush=True)


if __name__=='__main__':
    main()
