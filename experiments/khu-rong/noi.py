"""Đọc pha, hướng đi và cảm biến của 17 nút đèn trong khu-rong.net.xml cho các luật đèn của v2.

Cùng cách đo với nút 1: cảm biến nối các đoạn đường ngắn, dài tối đa khoảng 350 m mỗi làn.
"""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
from collections import defaultdict
from functools import lru_cache
import xml.etree.ElementTree as ET
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]; sys.path.insert(0,str(ROOT))
from cau_giay_bench.sensors import Layout,edge,pair
NET=HERE/'khu-rong.net.xml'; J1='cluster_1221049343'; REACH=350


@lru_cache(None)
def nodes():
    doc=ET.parse(NET).getroot()
    size={l.get('id'):(float(l.get('length')),float(l.get('speed'))) for l in doc.iter('lane')}
    ahead,behind=defaultdict(list),defaultdict(list)
    for c in doc.iter('connection'):
        if c.get('tl') or c.get('dir')!='s' or c.get('from').startswith(':'): continue
        a,b=pair(c); ahead[a].append((b,c.get('via'))); behind[b].append((a,c.get('via')))

    def chains(roots,links):
        used=set(roots); out={}
        for root in sorted(roots):
            parts=[(root,0.,*size[root])]; far=size[root][0]; here=root
            while far<REACH:
                free=[(z,v) for z,v in links[here] if z not in used]
                if not free: break
                here,v=min(free,key=lambda x:(x[0].rsplit('_',1)[1]!=root.rsplit('_',1)[1],x[0])); used.add(here)
                for k in (v,here):
                    if k: parts.append((k,far,*size[k])); far+=size[k][0]
            out[root]=parts
        return out

    result={}
    for tl in doc.findall('tlLogic'):
        name=tl.get('id'); greens=[p for p in tl.findall('phase') if float(p.get('duration'))>5]
        states=[p.get('state') for p in greens]; plan=[min(60,max(10,5*round(float(p.get('duration'))/5))) for p in greens]
        moves,outlets,via=defaultdict(set),defaultdict(set),{}
        active,links=[set() for _ in states],[set() for _ in states]
        for c in doc.findall(f"connection[@tl='{name}']"):
            if c.get('dir')=='t': continue
            a,b=pair(c); m=edge(a),edge(b); i=int(c.get('linkIndex'))
            via[c.get('via')]=(a,m); moves[m].add((a,b)); outlets[a].add(b)
            if all(s[i] in 'Gg' for s in states): continue
            for j,s in enumerate(states):
                if s[i] in 'Gg': active[j].add(m); links[j].add((a,b))
        node=Layout(name,states,{m:sorted(x) for m,x in sorted(moves.items())},list(map(sorted,active)),list(map(sorted,links)),
                    [{a for a,_ in x} for x in links],chains(outlets,behind),chains(set().union(*outlets.values()),ahead),
                    {l:sorted(o) for l,o in outlets.items()},{m:str(k) for k,m in enumerate(sorted(moves))},via)
        result[name]=(node,plan)
    return result


def check():
    """Every controlled movement must get green, every phase must serve someone, no double counting."""
    for name,(n,plan) in nodes().items():
        served=set().union(*map(set,n.active)); free={m for m in n.moves if m not in served}
        assert all(n.active),name; assert len(plan)==len(n.states)>1,(name,plan)
        cells=[p[0] for c in n.incoming.values() for p in c]; assert len(cells)==len(set(cells)),name
        reach=[round(c[-1][1]+c[-1][2]) for c in n.incoming.values()]
        print(f"{name[:22]:22} pha {len(plan)} lịch {plan} hướng {len(n.moves)} không cần đèn {len(free)} tầm cảm biến vào {min(reach)}–{max(reach)} m, ra {min(round(c[-1][1]+c[-1][2]) for c in n.outgoing.values())}–{max(round(c[-1][1]+c[-1][2]) for c in n.outgoing.values())} m")
        for l,c in n.incoming.items():
            if c[-1][1]+c[-1][2]<60: print('     ngắn:',l,round(c[-1][1]+c[-1][2]),'m')


if __name__=='__main__': check()
