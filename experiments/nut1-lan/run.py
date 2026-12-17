"""Nút 1 sau khi sửa làn. Dùng lại mô phỏng v2 nhưng không đổi file nào của v2.

Khác v2 ở hai điểm:
  1. Nhánh B (Trần Thái Tông từ bắc): làn trong cùng chỉ rẽ trái, theo OSM. Nhánh A giữ trái + thẳng.
  2. Đa số xe rẽ phải đi nhánh tắt, phần còn lại rẽ ở vạch đèn. Tỷ lệ là giả định.
Biến thể viết "<tải>~s<phần trăm đi nhánh tắt>", ví dụ base~s90.
  python run.py <số tiến trình> [giới hạn số ca]
"""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]; sys.path.insert(0,str(ROOT))
from concurrent.futures import ProcessPoolExecutor,as_completed
from dataclasses import replace
import random
import xml.etree.ElementTree as ET
import cau_giay_v2.gate as g, cau_giay_v2.engine as e
from cau_giay_bench.inputs import TLS,once
REAL=g.network('double'); plain=g.layout
B='709816348#0'
SLIP={'AC':('1241275766#0 601921047#0 601921047#1','601921053#0 601921053#1'),
      'BD':('709816348#0 601921051#0 601921051#1','601921040#0 601921040#1'),
      'CB':('1131469494#0 1131469489#0 1131469489#1','601921038#0 601921038#1'),
      'DA':('601921049#1 1131469490#0 1131469490#1','601921055#0 601921055#1')}
METHODS=('g2p','p3-15','unit-p2-15','lane','scmp','mp','webster')


def build():
    tree=ET.parse(REAL); root=tree.getroot()
    cut=[c for c in root.findall('connection') if c.get('tl')==TLS and c.get('from')==B and c.get('fromLane')=='2' and c.get('dir')=='s']
    assert len(cut)==1
    via=cut[0].get('via')
    for l in root.iter('lane'):
        if l.get('id')==via:
            l.attrib.pop('allow',None); l.set('disallow','all')
    once(HERE/'sim.net.xml',ET.tostring(root,encoding='utf-8'))
    root.remove(cut[0])
    once(HERE/'layout.net.xml',ET.tostring(root,encoding='utf-8'))


def layout(extension,n,ward=False):
    nodes=dict(plain(extension,n,ward)); node=nodes[TLS]
    via,labels=dict(node.via),dict(node.labels)
    for turn,(_,road) in SLIP.items():
        move=('nhanh-tat',turn); labels[move]=turn
        for x in road.split():
            via[x+'_0']=(x+'_0',move)
    nodes[TLS]=replace(node,via=via,labels=labels)
    return nodes


def traffic(cfg,seed,variant):
    demand,share=variant.split('~s'); share=int(share)/100
    level,mix=e.scenario(cfg['level'],demand)
    root=ET.fromstring(g.routes(seed,level,cfg['lane'],cfg['extension'],cfg['seconds'],mix=mix))
    draw=random.Random(seed+9000)          # same vehicles for every rule, nested across shares
    for v in root.iter('vehicle'):
        turn=v.get('id')[:2]
        if turn in SLIP and draw.random()<share:
            r=v.find('route'); old,new=SLIP[turn]
            assert old in r.get('edges'); r.set('edges',r.get('edges').replace(old,new))
    return once(HERE/'input'/f'{variant}-{seed}.rou.xml',ET.tostring(root,encoding='utf-8'))


def setup():
    g.network=lambda x:HERE/'layout.net.xml'; e.network=lambda x:HERE/'sim.net.xml'
    e.layout=layout; e.node_traffic=traffic; e.OUT=HERE
    plain.cache_clear()


def one(job):
    from cau_giay_v2.pipeline import capacity,parse
    from cau_giay_v2.policy import Proposal
    fit=capacity(); setup()
    stage,variant,n,method,seed=job; agents={}; extra={}
    power=0 if method.startswith('unit-') else 1
    m,d=parse(method.removeprefix('unit-'))
    if d or m=='lane':
        agents={TLS:Proposal(m,fit,d or 10,'weighted',power)}; extra=dict(horizon=d,exponent=power)
    r=e.run(job,agents,extra); a=r['groups']['all']
    return job[1:],round(a['wait'],1),round(a['completion'],3),r['collisions'],round(r['wall'])


def jobs():
    plan=[('base~s90',3),('base~s90',2),('base~s80',3),('base~s100',3),('base~s0',3),
          ('load70~s90',3),('load130~s90',3),('mix70~s90',3),('mix80~s90',3)]
    return [('select',v,n,m,s) for v,n in plan for s in g.SELECT for m in METHODS]


if __name__=='__main__':
    build()
    todo=[j for j in jobs() if not (HERE/'runs'/j[0]/j[1]/f'p{j[2]}'/j[3]/str(j[4])/'result.json').exists()]
    if len(sys.argv)>2: todo=todo[:int(sys.argv[2])]
    print('còn',len(todo),'ca',flush=True)
    with ProcessPoolExecutor(int(sys.argv[1])) as pool:
        for f in as_completed([pool.submit(one,j) for j in todo]):
            try: print(*f.result(),flush=True)
            except Exception as x: print('LỖI',repr(x)[:400],flush=True)
