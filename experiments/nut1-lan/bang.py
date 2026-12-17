"""Bảng kết quả nút 1 trên 20 bộ xe mới (2001-2020), 3 mức xe.

  python bang.py          đọc ket-qua.jsonl, in bảng và ghi KET-QUA.md
  python bang.py gom      gom lại ket-qua.jsonl từ moi/runs sau khi tự chạy moi.py
"""
import json,math,sys
from pathlib import Path
from statistics import mean,stdev
H=Path(__file__).resolve().parent; F=H/'ket-qua.jsonl'; T=2.093
NAME={'p3-15':'P3','lane':'Áp lực theo làn','unit-p2-15':'P2 (làn bằng nhau)','scmp':'SCMP','mp':'Max-Pressure','g2p':'G2P','webster':'Đèn cố định (Webster)'}
LOAD={'base~s90':'Mức chính, 72% khảo sát','load70~s90':'Ít hơn 30% xe','load130~s90':'Nhiều hơn 30% xe'}


def gather():
    rows=[]
    for f in sorted((H/'moi/runs/select').glob('*/p3/*/*/result.json')):
        d=json.loads(f.read_text(encoding='utf-8')); _,load,_,rule,seed=d['job']; g=d['groups']; s=next(iter(d['signals'].values()))
        rows.append(dict(load=load,rule=rule,seed=seed,groups={k:{q:round(v[q],4) for q in ('n','wait','p95','completion')} for k,v in g.items() if '_' not in k},green=s['green'],switches=s['switches'],collisions=d['collisions'],net=d['net_sha'],route=d['route_sha']))
    F.write_text(''.join(json.dumps(r,separators=(',',':'))+'\n' for r in rows),encoding='utf-8',newline='\n'); return rows


def table(rows):
    out=['# Kết quả nút 1, 20 bộ xe mới 2001–2020','','Thời gian chờ trung bình mỗi xe (giây). Chênh lệch tính theo từng bộ xe, khoảng tin cậy 95%; số âm là P3 tốt hơn.']
    for load,title in LOAD.items():
        R={m:{r['seed']:r['groups']['all'] for r in rows if (r['load'],r['rule'])==(load,m)} for m in NAME}; seeds=sorted(R['p3-15'])
        assert all(sorted(v)==seeds for v in R.values()) and len(seeds)==20,load
        out+=['',f'## {title}','','| Cách điều khiển | Chờ TB | P95 | Tới đích | P3 trừ cách này | P3 thắng |','|---|---:|---:|---:|---|---:|']
        for m,n in NAME.items():
            v=[R[m][s] for s in seeds]; d=[R['p3-15'][s]['wait']-R[m][s]['wait'] for s in seeds]; h=T*stdev(d)/math.sqrt(20)
            out.append(f"| {n} | {mean(x['wait'] for x in v):.1f} | {mean(x['p95'] for x in v):.0f} | {100*mean(x['completion'] for x in v):.1f}% | "+('' if m=='p3-15' else f'{mean(d):+.1f} ({mean(d)-h:+.1f} đến {mean(d)+h:+.1f})')+' | '+('' if m=='p3-15' else f'{sum(x<0 for x in d)}/20')+' |')
    return '\n'.join(out)+'\n'


if __name__=='__main__':
    rows=gather() if sys.argv[1:]==['gom'] else [json.loads(x) for x in F.read_text(encoding='utf-8').splitlines()]
    t=table(rows); print(t); (H/'KET-QUA.md').write_text(t,encoding='utf-8',newline='\n')
