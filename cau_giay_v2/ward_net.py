"""Five-light network. The single-junction file double.net.xml stays locked and untouched.

OSM marks a signal on every leg of junction 2, so netconvert also put lights on its exit roads.
A vehicle that had just turned met a second red light. Lights stay on the entry lines only.

netconvert also guessed a single turning lane where both roads of the roundabout have three lanes.
LANES spreads those turns over the lanes. The road widths are from OSM, the lane pairs are ASSUMED.
"""
from collections import defaultdict
from functools import lru_cache
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from cau_giay_bench.sensors import layouts
from .gate import OUT, ROOT, network as single, once

NODE='nguyen_huu_an_ton_that_thuyet'
EXITS={('-1567568552#1','-1567568552#0'),('1563950535#1','1563950535#2'),
       ('1563949838#0','1563949838#1'),('1567568549#0','1567568549#1')}

LANES={('945783761#3','116432102#0'):[(0,0),(1,1),(2,2)],
       ('961661885','1563950532#0'):[(0,0),(1,1),(1,2)],
       ('961661885','945783768#0'):[(1,0),(2,1),(2,2)],
       ('184919487#4','1568122064#0'):[(0,0),(1,1),(2,2)],
       ('184919487#4','945783769'):[(2,0),(2,1),(2,2)]}


def widen(root):
    """Let netconvert rebuild lane links, conflicts and junction lanes for LANES."""
    sumo=ROOT/'.venv/Lib/site-packages/sumo'
    links={(c.get('from'),c.get('to')):0 for c in root.findall('connection')}
    if not set(LANES)<=set(links):
        raise ValueError('Roundabout links changed')
    patch=ET.Element('connections')
    for (a,b),pairs in LANES.items():
        ET.SubElement(patch,'delete',{'from':a,'to':b})
    for (a,b),pairs in LANES.items():
        for i,j in pairs:
            ET.SubElement(patch,'connection',{'from':a,'to':b,'fromLane':str(i),'toLane':str(j)})
    with TemporaryDirectory() as tmp:
        src,con,out=(Path(tmp)/n for n in ('in.net.xml','lanes.con.xml','out.net.xml'))
        src.write_bytes(ET.tostring(root,encoding='utf-8'))
        con.write_bytes(ET.tostring(patch,encoding='utf-8'))
        subprocess.run([str(sumo/'bin/netconvert.exe'),'-s',str(src),'-x',str(con),'-o',str(out)],
                       check=True,capture_output=True,env={**os.environ,'SUMO_HOME':str(sumo)})
        new=ET.parse(out).getroot()
    # netconvert drops the hand-set length of branch C at junction 1 (gate.network).
    size={l.get('id'):l.get('length') for l in root.iter('lane')}
    for e in new.findall('edge'):
        if e.get('function')!='internal':
            for l in e.findall('lane'):
                l.set('length',size[l.get('id')])
    return new


def free_exits(root):
    links=[c for c in root.findall('connection') if c.get('tl')==NODE]
    pair=lambda c:(c.get('from'),c.get('to'))
    if not EXITS<={pair(c) for c in links}:
        raise ValueError('Junction 2 links changed')
    keep=sorted({int(c.get('linkIndex')) for c in links if pair(c) not in EXITS})
    order={old:new for new,old in enumerate(keep)}
    for c in links:
        if pair(c) in EXITS:
            for k in ('tl','linkIndex'):
                del c.attrib[k]
            c.set('state','M')
        else:
            c.set('linkIndex',str(order[int(c.get('linkIndex'))]))
    for p in root.findall(f"tlLogic[@id='{NODE}']/phase"):
        p.set('state',''.join(p.get('state')[i] for i in keep))
    # A node without any controlled link left is an ordinary road joint.
    ends={e.get('id'):e.get('to') for e in root.iter('edge')}
    lit=defaultdict(bool)
    for c in root.findall('connection'):
        if c.get('from') in ends:
            lit[ends[c.get('from')]]|=bool(c.get('tl'))
    touched={ends[a] for a,_ in EXITS}
    for j in root.findall('junction'):
        if j.get('id') in touched and not lit[j.get('id')]:
            j.set('type','priority')
    return root


@lru_cache(None)
def network(_='double'):
    p=OUT/'input/ward.net.xml'
    if p.exists():
        return p
    return once(p,ET.tostring(widen(free_exits(ET.parse(single('double')).getroot())),encoding='utf-8'))


@lru_cache(None)
def layout(n=3):
    return dict(layouts(network(),n,True))
