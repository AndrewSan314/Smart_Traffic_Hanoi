"""Ghép hai bản ghi thành một trang phát lại, mở được không cần mạng: python dung.py <ra.html> <tiêu đề> <tên A> <a.json> <tên B> <b.json> [ghi chú]"""
import sys,json,gzip,base64
from pathlib import Path
import xml.etree.ElementTree as ET
H=Path(__file__).resolve().parent; ROOT=H.parents[1]
out,title,na,fa,nb,fb=sys.argv[1:7]; note=sys.argv[7] if len(sys.argv)>7 else ''
A,B=(json.loads((H/f).read_text(encoding='utf-8')) for f in (fa,fb)); assert (A['scene'],A['seed'],A['n'])==(B['scene'],B['seed'],B['n'])
net=ROOT/('experiments/nut1-lan/moi/sim.net.xml' if A['scene']=='nut1' else 'experiments/khu-rong/khu-rong.net.xml')
doc=ET.parse(net).getroot(); roads=[]; stops={}
for e in doc.iter('edge'):
    inner=e.get('function')=='internal'
    if e.get('function') in ('walkingarea','crossing'): continue
    for l in e.findall('lane'):
        if inner and A['scene']!='nut1': continue
        roads.append([round(float(l.get('width',3.2)),1),[round(float(q)-o,1) for p in l.get('shape').split() for q,o in zip(p.split(',')[:2],(A['ox'],A['oy']))]])
lane={l.get('id'):l for l in doc.iter('lane')}
for c in doc.iter('connection'):
    if c.get('tl') and c.get('dir')!='t':
        l=lane[f"{c.get('from')}_{c.get('fromLane')}"]; pts=[tuple(map(float,p.split(',')[:2])) for p in l.get('shape').split()]; (x1,y1),(x2,y2)=pts[-2:]
        n=((x2-x1)**2+(y2-y1)**2)**.5 or 1; w=float(l.get('width',3.2))/2; ux,uy=(x2-x1)/n,(y2-y1)/n
        s=stops.setdefault(c.get('tl'),{}).setdefault(l.get('id'),[[round(x2-A['ox']-uy*w,1),round(y2-A['oy']+ux*w,1),round(x2-A['ox']+uy*w,1),round(y2-A['oy']-ux*w,1)],[],[]]); s[2 if c.get('dir') in 'rR' else 1].append(int(c.get('linkIndex')))
stops={k:[[v[0],v[1] or v[2]] for v in d.values()] for k,d in stops.items()}
j=lambda o:json.dumps(o,separators=(',',':'),ensure_ascii=False)
page=(H/'khung.html').read_text(encoding='utf-8')
for k,v in {'/*ROADS*/':j(roads),'/*STOPS*/':j(stops),'/*A*/':j(A),'/*B*/':j(B),'/*NAMES*/':j([na,nb]),'__TITLE__':title,'__NOTE__':note}.items(): page=page.replace(k,v)
(H/out).write_text(page,encoding='utf-8'); print(out,round((H/out).stat().st_size/1e6,1),'MB')
