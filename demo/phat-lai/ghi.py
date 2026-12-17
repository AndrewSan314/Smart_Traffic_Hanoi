"""Ghi lại chuyển động xe của một lượt mô phỏng để phát lại trong trình duyệt.
  python ghi.py nut1 <luật> <seed>      nút 1, số xe khảo sát
  python ghi.py rong <luật> <seed>      mạng 17 nút (luật "rl-<biến thể>~<khởi tạo>" dùng mô hình đã chọn)
Ghi <cảnh>-<luật>-<seed>.json. Phép ghi chỉ thêm đầu ra vị trí xe, không đổi mô phỏng; kết quả được đối chiếu với lượt đã chấm.
"""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]
import base64,json,struct,tempfile,gzip,os
import xml.etree.ElementTree as ET
import libsumo
scene,rule,seed=sys.argv[1],sys.argv[2],int(sys.argv[3]); STEP=1 if scene=='nut1' else 3
tmp=Path(tempfile.mkdtemp(dir=HERE)); fcd=tmp/'fcd.xml'; start=libsumo.start
libsumo.start=lambda a,*k,**q:start([*a,'--fcd-output',str(fcd),'--device.fcd.period',str(STEP),'--fcd-output.attributes','x,y,angle,type,speed'],*k,**q)
lights={}; put=libsumo.trafficlight.setRedYellowGreenState
def spy(k,s): lights.setdefault(k,[]).append((int(libsumo.simulation.getTime()),s)); return put(k,s)
libsumo.trafficlight.setRedYellowGreenState=spy
if scene=='nut1':
    sys.path.insert(0,str(ROOT/'experiments/nut1-lan')); import moi; R=moi.R
    from cau_giay_v2.pipeline import capacity,parse
    from cau_giay_v2.policy import Proposal
    fit=capacity(); R.setup(); R.e.OUT=tmp; R.HERE,old=tmp,R.HERE
    for f in ('layout.net.xml','sim.net.xml'): (tmp/f).write_bytes((old/f).read_bytes())
    m,d=parse(rule); ag={R.TLS:Proposal(m,fit,d or 10,'weighted',1)} if d or m=='lane' else {}
    r=R.e.run(('select','base~s90',3,rule,seed),ag,{}); net=old/'sim.net.xml'; end=r['seconds']+r['drain']
    done=old/'runs/select/base~s90/p3'/rule/str(seed)/'result.json'; ref=json.loads(done.read_text(encoding='utf-8'))['groups']['all'] if done.exists() else None; got=r['groups']['all']
else:
    sys.path.insert(0,str(ROOT/'experiments/khu-rong')); import so; net=so.NET; end=so.END
    if rule.startswith('rl-'):
        import hoc,torch
        arm,init=rule[3:].split('~'); e=json.loads((hoc.ROOT/'chon.json').read_text())[arm][init]; b=hoc.Brain(arm,int(init)); b.restore(torch.load(hoc.ROOT/arm/init/f'e{e}.pt',weights_only=True)); b.begin(e,False)
        r=so.one(('chinh',arm,seed),b.make,False)
    else: r=so.one(('chinh',rule,seed),None,False)
    done=so.HERE/'so-sanh/chinh'/rule/f'{seed}.json'; ref=json.loads(done.read_text(encoding='utf-8'))['all'] if done.exists() else None; got=r['all']
match=None if ref is None else abs(ref['wait']-got['wait'])<1e-9; print('khớp lượt đã chấm:',match,round(got['wait'],2))
assert match is not False
cars={}; kinds={'motorcycle':0,'car':1,'truck':2,'coach':3,'bicycle':4}; box=[1e9,1e9,-1e9,-1e9]; halted=[0]*(end//STEP+2)
for _,el in ET.iterparse(fcd,events=('end',)):
    if el.tag!='timestep': continue
    t=float(el.get('time')); k=round(t/STEP)
    if abs(t-k*STEP)<.01 and k<len(halted):
        for v in el:
            x,y=float(v.get('x')),float(v.get('y')); c=cars.setdefault(v.get('id'),[kinds[v.get('type')],{}]); c[1][k]=(x,y,float(v.get('angle')),float(v.get('speed'))<.1); halted[k]+=c[1][k][3]
    el.clear()
# tracks: kind u8, first frame u16, length u16, then per frame x,y (decimetres, u16 from the corner) and angle/2 with the top value kept for standing vehicles
doc=ET.parse(net).getroot(); b=[float(q) for q in doc.find('location').get('convBoundary').split(',')]; ox,oy=b[0]-300,b[1]-300; scale=10 if max(b[2]-b[0],b[3]-b[1])<5900 else 5
out=bytearray()
for kind,fr in cars.values():
    ks=sorted(fr); run=[]
    for q in ks+[None]:
        if run and (q is None or q!=run[-1]+1):      # a teleported vehicle starts a new track
            out+=struct.pack('<BHH',kind,run[0],len(run))
            for z in run:
                x,y,a,h=fr[z]; out+=struct.pack('<HHBB',round((x-ox)*scale),round((y-oy)*scale),int(a/2)%180,h)
            run=[]
        if q is not None: run.append(q)
data=dict(scene=scene,rule=rule,seed=seed,step=STEP,end=end,wait=got['wait'],arrived=got.get('arrived') if scene!='nut1' else got['completion'],n=got['n'],ox=ox,oy=oy,scale=scale,halted=halted[:end//STEP],lights=lights,tracks=base64.b64encode(gzip.compress(bytes(out),9)).decode())
f=HERE/f'{scene}-{rule}-{seed}.json'; f.write_text(json.dumps(data,separators=(',',':')),encoding='utf-8'); print(f.name,round(f.stat().st_size/1e6,2),'MB',len(cars),'xe')
import shutil; shutil.rmtree(tmp,ignore_errors=True); sys.stdout.flush(); os._exit(0)
