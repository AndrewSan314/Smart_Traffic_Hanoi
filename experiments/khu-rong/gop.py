"""Gộp các bản đã học của cùng một mô hình: trung bình điểm Q của từng pha rồi chọn (CACH-CHAM-3.md). Không học lại.

  python gop.py thu                  gộp 3 bản giống nhau, phải trùng kết quả cũ trên bộ xe 31
  python gop.py cham <số tiến trình> chấm bản gộp và 3 bản P3-nối riêng lẻ trên bộ xe 51-70
"""
import sys
sys.dont_write_bytecode=True
import json,torch
import hoc,so
from hoc import HERE,ROOT,Brain,Head
INITS,SEEDS=(1701,1702,1703),range(51,71)
ARMS=('p3-lien+120','p3-mplight+120','g2p-mplight+120','g2p-lien+120','mplight+120','g2p-mplight')


class Team(Brain):
    def __init__(self,arm,members):
        super().__init__(arm,members[0][0]); self.nets=[]
        for i,e in members:
            d=torch.load(ROOT/arm/str(i)/f'e{e}.pt',weights_only=True); assert (d['arm'],d['init'],d['episode'])==(arm,i,e)
            b=Brain(arm,i); b.live.load_state_dict(d['live']); self.nets.append(b.live)
        for h in self.heads.values(): h.q=lambda _,x,near,h=h: torch.stack([Head.q(h,w,x,near) for w in self.nets]).mean(0)


def team(arm,members,seed):
    b=Team(arm,members); b.begin(0,False); return so.one(('chinh',arm,seed),b.make,False)


def play(job):
    arm,kind,seed=job; pick=json.loads((ROOT/'chon.json').read_text(encoding='utf-8'))[arm]
    if kind!='gop': return hoc.play((arm,int(kind),pick[kind],seed,'chinh'))
    m=[(i,pick[str(i)]) for i in INITS]; r=team(arm,m,seed); name=f'rl-gop-{arm}'; r['job']=['chinh',name,seed]; r['model']=dict(arm=arm,team=m)
    f=HERE/'so-sanh/chinh'/name/f'{seed}.json'; f.parent.mkdir(parents=True,exist_ok=True); t=f.with_suffix('.tam'); t.write_text(json.dumps(r),encoding='utf-8'); t.replace(f)
    return job,round(r['all']['wait'],1),round(100*r['all']['arrived'],1),round(r['wall'])


def same(arm):
    pick=json.loads((ROOT/'chon.json').read_text(encoding='utf-8'))[arm]; r=team(arm,[(1702,pick['1702'])]*3,31)
    old=json.loads((HERE/'so-sanh/chinh'/f'rl-{arm}~1702'/'31.json').read_text(encoding='utf-8')); new=json.loads(json.dumps(r))
    return arm,{k:new[k]==old[k] for k in ('net','route','all','groups','queue','lights','starve')},round(new['all']['wait'],2),round(old['all']['wait'],2)


if __name__=='__main__':
    if sys.argv[1]=='thu': sys.exit(hoc.spread(same,ARMS,6)>0)
    jobs=[(a,'gop',s) for s in SEEDS for a in ARMS]+[('p3-lien+120',str(i),s) for s in SEEDS for i in INITS]
    done=lambda a,k,s: (HERE/'so-sanh/chinh'/(f'rl-gop-{a}' if k=='gop' else f'rl-{a}~{k}')/f'{s}.json').exists()
    sys.exit(hoc.spread(play,[j for j in jobs if not done(*j)],int(sys.argv[2]))>0)
