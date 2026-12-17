"""Dựng mạng SUMO của khu rộng (17 nút đèn xe) từ OSM.

  python build.py     -> khu-rong.net.xml
Thật   : làn theo OSM + bạn xác nhận, vị trí đèn theo OSM 13/12/2026, lịch đèn nút 1 theo HUCE.
Giả định: lịch đèn của 16 nút còn lại, đoạn nối qua dải phân cách ở nút 18, 200 m đường vào thêm ở các cửa quá ngắn; số làn được rẽ ở vòng xuyến và Mai Dịch (LANES_USED).
"""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import subprocess,os
import xml.etree.ElementTree as ET
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]; sys.path.insert(0,str(ROOT))
from cau_giay_bench.inputs import EXIT,approaches
SUMO=ROOT/'.venv/Lib/site-packages/sumo'; os.environ['SUMO_HOME']=str(SUMO)
NET=HERE/os.environ.get('KR_NET','khu-rong.net.xml'); J1='cluster_1221049343'
# one controller per junction at the crossing itself; heads at exits and upstream stop lines are dropped
SINGLE={1:J1,3:'cluster_12853490751',4:'cluster_10225394963',5:'cluster_1219243636',9:'cluster_1221130550',10:'cluster_10260853677',
        11:'cluster_1696156980',12:'cluster_10260860245',13:'cluster_10259486702',14:'cluster_10206343446',15:'cluster_10202060520',16:'1692612369'}
# junctions with several crossings: node -> incoming edges per phase, everything else stays open
MULTI={2:{'10225809081':({},{'1567568552#0'}),'14236722067':({'601519291#1'},{}),'14276149296':({'1567568551#0'},{}),'14276404232':({},{'1567568548#2'})},
       6:{'cluster_12375164794':({'1563945054#0','704705861'},{'1337871555#0'}),'cluster_12375164797':({'1563950547#0','705175748'},{'1337871557'})},
       7:{'1696156946':({'1568212868','1568399452#1'},{'965882631#1'}),'4048412951':({'1539929375#1'},{'947077259#1'}),
          '1696156967':({'1325575737#1'},{'772663726#1'}),'1696156956':({'1568407765','947077273#1'},{'1359074565#1'})},
       17:{'10206313929':({'1571016894#0'},{}),'cluster_10206313938':({'-1012665672#1'},{}),'10206313935':({},{'1241605199#0'}),'6631825217':({},{'163053437#13'})},
       18:{'7206215118':({'704938980#5'},{'-771909992#0','n18_xuong'}),'1729980601':({'1256457624#0'},{'n18_len'}),'4206777034':({},{'1314534273#1'})}}
GREEN={2:(30,25),6:(40,40),7:(40,45),17:(40,40),18:(40,30)}

NO_WAIT={('1284835492#0','1558988754#1'),('709788184#0','709788194#1'),('709788195#1','709788190#1'),('941188192#0','116432665#2')}
LANES_USED=[('945783761#3','116432102#0',[(0,0),(1,1),(2,2)]),('184919487#4','1568122064#0',[(0,0),(1,1),(2,2)]),('184919487#4','945783769',[(2,0),(2,1),(2,2)]),
            ('1453258417#1','1453258415#0',[(0,0),(1,1),(2,2),(2,3)]),('1453258417#1','1453258418',[(2,1),(3,2),(3,3)]),('1453258416#1','1558776436',[(0,0),(1,1),(2,2),(2,3)]),('1453258416#1','1453258419',[(2,1),(3,2),(3,3)]),
            ('961661885','1563950532#0',[(0,0),(1,1),(1,2)]),('961661885','945783768#0',[(1,0),(2,1),(2,2)]),('1241605199#2','1012665670',[(1,0),(2,1),(2,2)]),('1241605199#2','1553150620#0',[(0,0),(1,1),(1,2)]),
            ('1012665670','1241605216',[(0,0),(1,1),(1,2)]),('1012665670','1012665685',[(1,0),(1,1),(2,2)]),
            ('947077273#1','1239581822#0',[(0,0),(1,1),(2,2)]),('947077273#1','947077259#0',[(2,3),(3,4),(3,5)]),('1568407765','1239581822#0',[(0,0),(1,1)]),
            ('772663726#1','947077273#0',[(4,1),(5,2),(5,3)]),('772663726#1','1568407764',[(2,1),(3,2),(4,3)]),('947077259#1','1240182989',[(0,0),(1,1),(2,2),(3,2)])]


def run(*a):
    r=subprocess.run([str(SUMO/'bin/netconvert.exe'),*map(str,a),'--no-warnings','true','--no-turnarounds','true'],capture_output=True,text=True)
    if r.returncode: raise RuntimeError(r.stderr[-2000:])


def plain(work):
    run('-s',HERE/'wide.net.xml','-p',work/'w')
    nod,edg,con=(ET.parse(work/f'w.{k}.xml') for k in ('nod','edg','con'))
    ids=[n.get('id') for n in nod.iter('node')]
    full=lambda p:next(i for i in ids if i==p or i.startswith(p+'_'))
    tl={full(p):None for p in SINGLE.values()}
    tl.update({full(p):f'nut{k:02d}' for k,v in MULTI.items() for p in v})
    for n in nod.iter('node'):
        for k in ('tl','tlType','tlLayout'): n.attrib.pop(k,None)
        if n.get('id') in tl:
            n.set('type','traffic_light')
            if tl[n.get('id')]: n.set('tl',tl[n.get('id')])
        elif n.get('type')=='traffic_light': n.set('type','priority')
    wide={e for arm in [*approaches().values(),*EXIT.values()] for e in arm}
    for e in edg.iter('edge'):
        if e.get('id') in wide:
            e.set('width','3.5')
            for l in e.findall('lane'): l.attrib.pop('width',None)
    base=next(e for e in edg.iter('edge') if e.get('id')=='704938980#6')
    for i,a,b in (('n18_xuong','4206777034','7206215118'),('n18_len','1696156965','1729980601')):
        ET.SubElement(edg.getroot(),'edge',{**base.attrib,'id':i,'from':a,'to':b,'name':'Nối nút 18 (suy ra)','numLanes':'2'}).attrib.pop('shape',None)
    # main roads cut close to a junction get 200 m of straight road so that vehicles can enter
    at={n.get('id'):(float(n.get('x')),float(n.get('y'))) for n in nod.iter('node')}; es=[e for e in edg.iter('edge')]; into={}
    for e in es: into.setdefault(e.get('to'),[]).append(e)
    for e in es:
        kind=e.get('type','')
        if int(e.get('numLanes'))<2 or 'residential' in kind or 'motorway' in kind or any(q.get('from')!=e.get('to') for q in into.get(e.get('from'),[])): continue
        pts=[tuple(map(float,q.split(',')[:2])) for q in (e.get('shape') or '').split()] or [at[e.get('from')],at[e.get('to')]]
        (x,y),(u,v)=pts[0],pts[1]; h=((x-u)**2+(y-v)**2)**.5
        if sum(((c-a)**2+(d-b)**2)**.5 for (a,b),(c,d) in zip(pts,pts[1:]))>120 or h<.5: continue
        i='vao_'+e.get('id'); ET.SubElement(nod.getroot(),'node',id=i,x=str(x+(x-u)/h*200),y=str(y+(y-v)/h*200),type='priority')
        ET.SubElement(edg.getroot(),'edge',{k:w for k,w in e.attrib.items() if k not in('shape','length')}|{'id':i,'from':i,'to':e.get('from')})
    R=con.getroot()
    for c in list(R):
        if c.tag!='connection': R.remove(c); continue
        for k in ('tl','linkIndex','linkIndex2'): c.attrib.pop(k,None)
    add=lambda a,i,b,j:ET.SubElement(R,'connection',{'from':a,'to':b,'fromLane':str(i),'toLane':str(j)})
    add('709816348#0',0,'601921051#0',0)        # the few who miss the bypass turn at the stop line
    for i in (0,1):
        add('1314534273#1',i,'n18_xuong',i); add('n18_xuong',i,'771909992#0',i); add('704938980#6',i,'n18_len',i) if i else None
        add('n18_len',i,'954183009#0',min(i,LANES(edg,'954183009#0')-1))
    add('n18_xuong',1,'704938980#6',1); add('n18_len',1,'1256457624#1',1); add('1256457624#1',1,'n18_xuong',1)
    # SUMO guessed one usable lane at these turns although both roads have three or four
    for a,b,pairs in LANES_USED:
        for c in list(R):
            if c.get('from')==a and c.get('to')==b: R.remove(c)
        for i,j in pairs: add(a,i,b,j)
    # junction 5 gives every approach its own green, so its left turns need no waiting point in the middle (SUMO left vehicles stuck there)
    for c in R:
        if (c.get('from'),c.get('to')) in NO_WAIT: c.set('pass','true')
    for t,k in ((nod,'nod'),(edg,'edg'),(con,'con')): t.write(work/f'x.{k}.xml',encoding='utf-8',xml_declaration=True)


def LANES(edg,i): return int(next(e for e in edg.iter('edge') if e.get('id')==i).get('numLanes'))


def lamps():
    """Write the phases that netconvert cannot know."""
    tree=ET.parse(NET); r=tree.getroot(); links={}
    for c in r.findall('connection'):
        if c.get('tl'): links.setdefault(c.get('tl'),{})[int(c.get('linkIndex'))]=c
    edges={e.get('id'):e.get('to') for e in r.iter('edge')}
    def write(tid,phases):
        t=next(t for t in r.findall('tlLogic') if t.get('id')==tid)
        for p in list(t): t.remove(p)
        for d,s in phases:
            assert len(s)==len(links[tid]),(tid,len(s),len(links[tid])); ET.SubElement(t,'phase',duration=str(d),state=s)
        t.set('type','static'); t.set('offset','0')
    def chain(states,greens,red):
        out=[]
        for k,(s,g) in enumerate(zip(states,greens)):
            n=states[(k+1)%len(states)]
            out+=[(g,s),(3,''.join('y' if a in 'Gg' and b=='r' else a for a,b in zip(s,n))),(red,''.join(a if a in 'Gg' and b in 'Gg' else 'r' for a,b in zip(s,n)))]
        return out
    one=next(t for t in links if t.startswith(J1))
    main={'1241275766#0','709816348#0'}; side={'1131469494#0','601921049#1'}
    assert {c.get('from') for c in links[one].values()}==main|side
    def lamp(c,p):
        d,a=c.get('dir'),c.get('from') in main
        if d=='r': return 'g'
        if a: return 'G' if p==(2 if d=='s' else 0) else 'r'
        return ('G' if d=='s' else 'g') if p==1 else 'r'
    f=[''.join(lamp(links[one][i],p) for i in range(len(links[one]))) for p in (0,1,2)]
    write(one,chain(f,(45,45,40),1))            # HUCE 2025: 142 s cycle, rights uncontrolled
    for k,spec in MULTI.items():
        tid=f'nut{k:02d}'; phase={}
        for n,pair in spec.items():
            for p,es in enumerate(pair):
                for e in es: phase[e]=p
        states=[]
        for p in (0,1):
            s=''
            for i in range(len(links[tid])):
                c=links[tid][i]; q=phase.get(c.get('from'))
                if q is None: s+='g'
                elif q!=p: s+='r'
                else:
                    rival=[e for e,z in phase.items() if z==p and e!=c.get('from') and edges[e]==edges[c.get('from')]]
                    s+='g' if c.get('from') in ('1568212868','1568407765') or c.get('dir')=='R' or c.get('dir') in 'lLt' and rival else 'G'
            states.append(s)
        write(tid,chain(states,GREEN[k],2))
    tree.write(NET,encoding='utf-8',xml_declaration=True)


if __name__=='__main__':
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as t:
        t=Path(t); plain(t)
        run('-n',t/'x.nod.xml','-e',t/'x.edg.xml','-x',t/'x.con.xml','-o',NET,'--output.street-names','true','--offset.disable-normalization','true',
            '--offset.x',-581291.29+580711.37,'--offset.y',-2324807.83+2323529.50,
            '--tls.yellow.time',3,'--tls.allred.time',2,'--tls.cycle.time',90,'--tls.left-green.time',12)
    lamps(); print('xong',NET)
