"""Chạy khu rộng bằng SUMO: python chay.py [seed=11] [gui] [tên kết quả]"""
import sys,os,subprocess
from pathlib import Path
import xml.etree.ElementTree as ET
HERE=Path(__file__).resolve().parent; SUMO=HERE.parents[1]/'.venv/Lib/site-packages/sumo'
a=sys.argv[1:]; seed=a[0] if a else '11'; gui='gui' in a; out=Path(a[2]) if len(a)>2 else HERE/'ket-qua'
args=['-n',HERE/os.environ.get('KR_NET','khu-rong.net.xml'),'-r',HERE/f'xe-{seed}.rou.xml','--seed',seed,'--step-length','0.5','--lateral-resolution','0.8','--ignore-junction-blocker','10',
      '--time-to-teleport','300','--time-to-impatience','60','--collision.action','warn','--no-step-log','true']
if gui: subprocess.Popen([str(SUMO/'bin/sumo-gui.exe'),'-c',str(HERE/'khu-rong.sumocfg'),'-r',str(HERE/f'xe-{seed}.rou.xml'),'--start','true'],env={**os.environ,'SUMO_HOME':str(SUMO)}); sys.exit()
out.mkdir(parents=True,exist_ok=True)
(out/f'do-{seed}.add.xml').write_text(f'<additional><edgeData id="e" file="edge-{seed}.xml" period="100" excludeEmpty="true"/></additional>')
with open(out/f'log-{seed}.txt','w',encoding='utf-8') as f:
    subprocess.run([str(SUMO/'bin/sumo.exe'),*map(str,args),'--end','1800','-a',str(out/f'do-{seed}.add.xml'),'--tripinfo-output',str(out/f'trip-{seed}.xml'),'--tripinfo-output.write-unfinished','true','--summary-output',str(out/f'sum-{seed}.xml')],stdout=f,stderr=f,env={**os.environ,'SUMO_HOME':str(SUMO)},check=True)
for s in ET.parse(out/f'sum-{seed}.xml').getroot().findall('step'):
    if float(s.get('time'))%300==0: print(*(f"{n} {s.get(k)}" for n,k in (('giây','time'),('đã vào','inserted'),('chờ vào','waiting'),('đang chạy','running'),('đứng','halting'),('xong','ended'),('bị nhấc','teleports'))),sep=' | ')
