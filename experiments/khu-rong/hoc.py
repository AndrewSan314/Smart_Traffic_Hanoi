"""Huấn luyện một mạng dùng chung cho cả 17 nút đèn (chia sẻ tham số như MPLight, khung của G2P-MPLight trong arXiv 2503.20205).

  python hoc.py train <số tiến trình>     huấn luyện mọi biến thể, mọi khởi tạo (chạy lại thì học tiếp)
  python hoc.py val <số tiến trình>       chấm các mốc trên bộ xe chọn, ghi hoc/chon.json
  python hoc.py test <số tiến trình>      chấm mô hình đã chọn trên bộ xe 21-30
Mỗi nút là một tác tử, quan sát và thưởng riêng; mọi nút góp dữ liệu vào một bộ nhớ và cập nhật cùng một mạng FRAP.
Biến thể "lien": mỗi pha của một nút còn nhìn tình trạng các nút lân cận qua lớp chú ý (ý tưởng CoLight), trễ 5 s như khi truyền tin.
Biến thể "lien-on": thêm cách học ổn định mượn từ FGLight (AAMAS 2025, công thức 12-13): sai số âm được tính nhẹ hơn sai số dương. Không cài mô hình hai tầng của FGLight.
Thưởng: -|xe đứng ở làn vào - xe đứng ở làn ra| của nút, theo G2P-MPLight. Bài báo không nêu siêu tham số, nên các số dưới đây là của nhóm.
"""
import sys
sys.dont_write_bytecode=True
import so
from so import HERE,nodes
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor,as_completed
from copy import deepcopy
from functools import lru_cache
import xml.etree.ElementTree as ET
from statistics import mean
import json,os,random,time,traceback
import torch
from torch import nn
from torch.nn import functional as F
from cau_giay_bench.learning import Frap,features
from cau_giay_v2.policy import effective_lanes,pressure
torch.set_num_threads(1)
ARMS=('g2p-mplight+120','p3-mplight+120','g2p-lien+120','p3-lien+120')      # 2 x 2: pressure (G2P, P3) x neighbours (no, yes). 'g2p-mplight' (paper, no waiting limit) and 'p3-lien-on+120' are the second batch (KR_ARMS). 'mplight+120' (plain MPLight: queue pressure only, no G2P or P3 input) is the third
if os.environ.get('KR_ARMS'): ARMS=tuple(os.environ['KR_ARMS'].split(','))
INITS=tuple(map(int,os.environ.get('KR_INITS','1701,1702,1703').split(','))); TRAIN=tuple(range(101,113)); VAL=tuple(range(201,205)); TEST=tuple(range(*map(int,os.environ.get('KR_TEST','21,31').split(','))))
EPISODES,MARKS=36,(24,36); GAMMA,LR,BATCH,UPDATES,REPLAY,SYNC=.95,7e-4,64,512,40000,256
ROOT=HERE/'hoc'; NEAR,FLOW=4,30      # at most 4 neighbours, each exchanging at least 30 vehicles per traffic set


@lru_cache(None)
def links():
    """junction -> [(neighbour, per phase (share sent there, share coming from there, vehicles/1000))] from the design traffic 11-13."""
    lit=nodes(); owner={m:k for k,(n,_) in lit.items() for m in n.moves}; flow=Counter(); send=Counter(); come=Counter(); total=Counter()
    for s in so.DESIGN:
        for r in ET.parse(so.route(s,'chinh')).iter('route'):
            p=r.get('edges').split(); hop=[(owner[m],m) for m in zip(p,p[1:]) if m in owner]
            total.update(m for _,m in hop)
            for (a,m),(b,q) in zip(hop,hop[1:]):
                if a!=b: flow[a,b]+=1; send[m,b]+=1; come[q,a]+=1
    out={}; n=len(so.DESIGN)
    for k,(node,_) in lit.items():
        size={j:(flow[k,j]+flow[j,k])/n for j in lit if j!=k}; best=sorted((j for j in size if size[j]>=FLOW),key=lambda j:-size[j])[:NEAR]
        out[k]=[(j,[(sum(send[m,j] for m in p)/max(1,sum(total[m] for m in p)),sum(come[m,j] for m in p)/max(1,sum(total[m] for m in p)),size[j]/1000) for p in node.active]) for j in best]
    return out


class Link(nn.Module):
    """Attention of each phase over its own junction and the neighbours. The last layer starts at zero, so training starts from the unlinked network."""
    def __init__(self,d=16):
        super().__init__(); self.ask=nn.Linear(d,d); self.key=nn.Linear(d+4,d); self.value=nn.Linear(d+4,d); self.out=nn.Linear(d,d)
        nn.init.zeros_(self.out.weight); nn.init.zeros_(self.out.bias)

    def forward(self,phase,near,edge):
        B,P,d=phase.shape; x=torch.cat((near[:,None].expand(B,P,-1,d),edge[None].expand(B,-1,-1,-1)),-1)      # batch, phase, junction, features
        w=torch.softmax((self.ask(phase)[:,:,None]*self.key(x)).sum(-1)/d**.5,-1)
        return phase+self.out(F.relu((w[...,None]*self.value(x)).sum(2))),w


class Head:
    """One junction: its own geometry, the shared weights."""
    def __init__(self,brain,key,node):
        self.brain,self.key,self.node=brain,key,node
        self.frap=Frap(node); self.near=links()[key] if brain.linked else []
        if self.near:
            self.edge=torch.tensor([[(0.,0.,0.,1.)]+[(*e[p],0.) for _,e in self.near] for p in range(len(node.active))])
            self.width=max(len(nodes()[j][0].moves) for j,_ in self.near)
            self.mask=torch.zeros(len(self.near),self.width)
            for i,(j,_) in enumerate(self.near): self.mask[i,:len(nodes()[j][0].moves)]=1
        self.lanes=[{l for l,_ in x} for x in node.links]
        self.weight={m:(j,effective_lanes(node,p)[m]) for j,p in reversed(list(enumerate(node.active))) for m in p}
        self.reset()

    def q(self,w,x,near):
        f=self.frap; e=w['encode'](x); phase=f.serve@e
        if self.near:
            other=(w['encode'](near)*self.mask[None,...,None]).sum(2)/self.mask.sum(1)[None,:,None]
            phase,self.seen=w['link'](phase,torch.cat((e.mean(1,keepdim=True),other),1),self.edge)
        b,n,d=phase.shape; left=phase.unsqueeze(2).expand(b,n,n,d)
        pairs=w['compare'](torch.cat([left,left.transpose(1,2),f.relation[None,:,:,None].expand(b,n,n,1)],-1)).squeeze(-1)
        return (pairs*f.offdiag).sum(-1)

    def hear(self,t):
        """What the neighbours reported at the previous 5 s tick."""
        z=torch.zeros(len(self.near),self.width if self.near else 0,5)
        for i,(j,_) in enumerate(self.near):
            x=self.brain.heads[j].told.get(t-5)
            if x is not None: z[i,:len(x)]=x
        return z

    def reset(self): self.told={}; self.last=None; self.since={}; self.total=0.; self.discount=1.

    def see(self,s,c):
        x=features('mplight' if self.brain.kind=='mplight' else 'g2p-mplight',s,c,None)
        if self.brain.kind.startswith('p3'):
            here=effective_lanes(self.node,self.node.active[c.index])
            for i,m in enumerate(self.node.moves):
                if m in here: x[i,0]=pressure(s,m,here[m],15,self.brain.fit,True,'weighted',0)[0]/40
                elif m in self.weight: x[i,0]=pressure(s,m,self.weight[m][1],15,self.brain.fit,True,'weighted',5)[0]/40
        return x

    def decide(self,s,c,t,final,_,log):
        b=self.brain
        if t:
            reward=s.reward()/100; b.rewards.append(reward)
            if self.last is not None: self.total+=self.discount*reward; self.discount*=GAMMA
        if b.limit:
            lit=set() if c.pending else self.lanes[c.index]
            for l in set().union(*self.lanes):
                if l in lit or not s.halt[l]: self.since.pop(l,None)
                else: self.since.setdefault(l,t)
        if b.linked: x=self.see(s,c); self.told={t:x,**{k:v for k,v in self.told.items() if k==t-5}}
        if not final and not c.ready(): return None,[]
        x=(x if b.linked else self.see(s,c),self.hear(t)); valid=[i!=c.index or c.elapsed<60 for i in range(len(c.phases))]
        if b.limit:
            late=[max((t-self.since[l] for l in ls if l in self.since),default=0) if j!=c.index else 0 for j,ls in enumerate(self.lanes)]
            if max(late)>=b.limit: k=late.index(max(late)); valid=[j==k for j in range(len(late))]; log['forced']+=1
        if b.training and self.last is not None:
            b.memory.append((self.key,*self.last,self.total,x,valid,0. if final else self.discount))
        if final: self.last=None; return None,[]
        with torch.inference_mode(): q=self.q(b.live,x[0][None],x[1][None])[0].tolist()
        free=[i for i,ok in enumerate(valid) if ok]
        a=b.rng.choice(free) if b.training and b.rng.random()<b.eps else max(free,key=q.__getitem__)
        self.last=(x,a); self.total=0.; self.discount=1.; log['asked']+=1; b.actions[self.key,a]+=1
        return a,q


class Brain:
    def __init__(self,arm,init):
        self.arm=arm; self.kind,_,lim=arm.partition('+'); self.limit=int(lim or 0); self.init=init; self.linked='lien' in self.kind; self.soft=self.kind.endswith('-on')
        if self.kind.startswith('p3'):
            from cau_giay_v2.pipeline import capacity
            self.fit=capacity()
        torch.manual_seed(init); self.rng=random.Random(init); lit=nodes(); f=Frap(next(iter(lit.values()))[0])
        self.live=nn.ModuleDict(dict(encode=f.encode,compare=f.compare,**(dict(link=Link()) if self.linked else {}))); self.slow=deepcopy(self.live)
        self.heads={k:Head(self,k,n) for k,(n,_) in lit.items()}
        self.opt=torch.optim.Adam(self.live.parameters(),lr=LR); self.memory=[]; self.updates=0; self.begin(0,False)

    def begin(self,episode,training):
        self.episode,self.training=episode,training; self.eps=max(.05,1-.95*(episode-1)/(.5*EPISODES)) if training else 0.
        self.rewards=[]; self.actions=Counter()
        for h in self.heads.values(): h.reset()

    def make(self,key,node): return self.heads[key]

    def learn(self):
        groups=defaultdict(list)
        for r in self.rng.choices(self.memory,k=BATCH): groups[r[0]].append(r[1:])
        q_all,y_all=[],[]
        for k,rows in groups.items():
            h=self.heads[k]; x,a,r,z,ok,g=zip(*rows); x,nx,z,nz=(torch.stack(v) for v in (*zip(*x),*zip(*z)))
            q=h.q(self.live,x,nx).gather(1,torch.tensor(a)[:,None]).flatten()
            with torch.no_grad():
                best=h.q(self.live,z,nz).masked_fill(~torch.tensor(ok),-torch.inf).argmax(1,keepdim=True)
                y=torch.tensor(r)+torch.tensor(g)*h.q(self.slow,z,nz).gather(1,best).flatten()
            q_all.append(q); y_all.append(y)
        q,y=torch.cat(q_all),torch.cat(y_all); weight=1.
        if self.soft: gap=(y-q).detach(); weight=torch.sigmoid(gap/gap.std().clamp_min(1e-6))+.5      # the paper uses the raw gap; scaled here because our rewards are small
        loss=(weight*F.smooth_l1_loss(q,y,reduction='none')).mean()
        self.opt.zero_grad(set_to_none=True); loss.backward(); nn.utils.clip_grad_norm_(self.live.parameters(),10.,error_if_nonfinite=True); self.opt.step()
        self.updates+=1
        if self.updates%SYNC==0: self.slow.load_state_dict(self.live.state_dict())
        return loss.item()

    def state(self): return dict(arm=self.arm,init=self.init,episode=self.episode,live=self.live.state_dict(),slow=self.slow.state_dict(),opt=self.opt.state_dict(),rng=self.rng.getstate(),memory=self.memory,updates=self.updates)

    def restore(self,d):
        assert (d['arm'],d['init'])==(self.arm,self.init)
        self.live.load_state_dict(d['live'])
        if 'opt' in d: self.slow.load_state_dict(d['slow']); self.opt.load_state_dict(d['opt']); self.rng.setstate(d['rng']); self.memory=d['memory']; self.updates=d['updates']


def fit(job):
    arm,init,upto=job; d=ROOT/arm/str(init); d.mkdir(parents=True,exist_ok=True); b=Brain(arm,init); start=0; full=d/'tiep.pt'
    if full.exists(): s=torch.load(full,weights_only=False); b.restore(s); start=s['episode']
    for e in range(start+1,upto+1):
        began=time.time(); b.begin(e,True); r=so.one(('chinh',arm,TRAIN[(e-1)%len(TRAIN)]),b.make,False)
        b.memory=b.memory[-REPLAY:]; b.training=False; sim=time.time()-began; loss=mean(b.learn() for _ in range(UPDATES))
        seen={k:sum((k,a) in b.actions for a in range(len(h.node.states)))==len(h.node.states) for k,h in b.heads.items()}
        row=dict(episode=e,seed=r['job'][2],eps=b.eps,wait=r['all']['wait'],survey=r['groups']['khao-sat']['wait'],arrived=r['all']['arrived'],reward=mean(b.rewards),loss=loss,
                 decisions=sum(b.actions.values()),junctions=len({k for k,_ in b.actions}),all_phases=all(seen.values()),memory=len(b.memory),teleports=r['teleports'],sim=sim,wall=time.time()-began)
        if e in MARKS or e==upto: torch.save({k:v for k,v in b.state().items() if k in('arm','init','episode','live')},d/f'e{e}.pt')
        tmp=d/'tam.pt'; torch.save(b.state(),tmp); tmp.replace(full)
        with open(d/'nhat-ky.jsonl','a',encoding='utf-8') as f: f.write(json.dumps(row)+'\n')
        print(arm,init,e,'chờ',round(row['wait'],1),'tới',round(100*row['arrived'],1),'thưởng',round(row['reward'],4),'nút',row['junctions'],round(row['wall']),'s',flush=True)
    return arm,init


def play(job):
    arm,init,e,seed,case=job; b=Brain(arm,init); b.restore(torch.load(ROOT/arm/str(init)/f'e{e}.pt',weights_only=True)); b.begin(e,False)
    name=f'rl-{arm}~{init}' if case=='chinh' else f'{arm}~{init}~e{e}'
    r=so.one(('chinh',arm,seed),b.make,False); r['job']=[case,name,seed]; r['model']=dict(arm=arm,init=init,episode=e)
    f=HERE/'so-sanh'/case/name/f'{seed}.json'; f.parent.mkdir(parents=True,exist_ok=True); f.write_text(json.dumps(r),encoding='utf-8')
    return job,round(r['all']['wait'],1),round(100*r['all']['arrived'],1),round(r['wall'])


def spread(work,jobs,workers,per=1):
    print('còn',len(jobs),flush=True); bad=0
    with ProcessPoolExecutor(workers,max_tasks_per_child=per) as pool:
        for f in as_completed([pool.submit(work,j) for j in jobs]):
            try: print(*f.result(),flush=True)
            except Exception: bad+=1; print('LỖI',traceback.format_exc()[-900:],flush=True)
    return bad


def scores(case,name,seeds): return [json.loads((HERE/'so-sanh'/case/name/f'{s}.json').read_text(encoding='utf-8'))['all']['wait'] for s in seeds]


if __name__=='__main__':
    todo=sys.argv[1]; workers=int(sys.argv[2])
    if todo=='train': sys.exit(spread(fit,[(a,i,EPISODES) for i in INITS for a in ARMS],workers)>0)
    if todo=='val':
        jobs=[(a,i,e,s,'hoc-chon') for a in ARMS for i in INITS for e in MARKS for s in VAL]
        if spread(play,[j for j in jobs if not (HERE/'so-sanh/hoc-chon'/f'{j[0]}~{j[1]}~e{j[2]}'/f'{j[3]}.json').exists()],workers): sys.exit(1)
        pick={a:{str(i):min(MARKS,key=lambda e:mean(scores('hoc-chon',f'{a}~{i}~e{e}',VAL))) for i in INITS} for a in ARMS}
        old=json.loads((ROOT/'chon.json').read_text(encoding='utf-8')) if (ROOT/'chon.json').exists() else {}
        (ROOT/'chon.json').write_text(json.dumps({**old,**pick},indent=1),encoding='utf-8'); print(pick)
    if todo=='test':
        pick=json.loads((ROOT/'chon.json').read_text(encoding='utf-8'))
        jobs=[(a,i,pick[a][str(i)],s,'chinh') for s in TEST for a in ARMS for i in INITS]
        sys.exit(spread(play,[j for j in jobs if not (HERE/'so-sanh/chinh'/f'rl-{j[0]}~{j[1]}'/f'{j[3]}.json').exists()],workers)>0)
