"""Kết quả P4 ở nút 1.

  python ket_qua_p4.py        đọc ket-qua-p4.jsonl, in bảng xác nhận (bộ xe 3001-3020) và ghi KET-QUA-P4.md
  python ket_qua_p4.py thu    in mọi bản đã thử trên bộ xe phát triển 1201-1210
  python ket_qua_p4.py gom    gom lại ket-qua-p4.jsonl từ p4/runs và runs sau khi tự chạy p4.py
"""
import json,math,sys
from pathlib import Path
from statistics import mean,stdev
H=Path(__file__).resolve().parent; F=H/'ket-qua-p4.jsonl'; P4='p4-k25n200v50u200h300'; S=range(3001,3021); DEV=range(1201,1211); T={10:2.262,20:2.093024}


def gather():
    rows=[]
    for top in (H/'p4/runs/select',H/'runs/select'):
        for f in sorted(top.glob('*/p3/*/*/result.json')):
            d=json.loads(f.read_text(encoding='utf-8')); _,load,_,rule,seed=d['job']; s=next(iter(d['signals'].values()))
            if load not in ('base~s90','load130~s90') or seed not in (*S,*DEV): continue
            rows.append(dict(load=load,rule=rule,seed=seed,groups={k:{q:round(v[q],4) for q in ('n','wait','p95','completion')} for k,v in d['groups'].items() if k=='all' or len(k)==2},green=s['green'],switches=s['switches'],collisions=d['collisions'],route=d['route_sha']))
    F.write_text(''.join(json.dumps(r,separators=(',',':'))+'\n' for r in rows),encoding='utf-8',newline='\n')


def table(v,S,ref):
    R={}
    for x in map(json.loads,F.read_text(encoding='utf-8').splitlines()):
        if x['load']==v and x['seed'] in S: R.setdefault(x['rule'],{})[x['seed']]=x['groups']
    rows=[]
    for m,r in R.items():
        if len(r)<len(S): continue
        r=[r[s] for s in S]; w=[x['all']['wait'] for x in r]; d=[a-R[ref][s]['all']['wait'] for a,s in zip(w,S)]; h=T[len(S)]*stdev(d)/math.sqrt(len(S))
        rows.append((mean(w),m,mean(x['all']['p95'] for x in r),100*mean(x['all']['completion'] for x in r),mean(x['AD']['wait'] for x in r),mean(x['CA']['wait'] for x in r),mean(x['AB']['wait'] for x in r),mean(d),mean(d)-h,mean(d)+h,sum(x<0 for x in d)))
    return sorted(rows)


NAME={P4:'**P4**','p3-15':'P3','g2p':'G2P','mp':'Max-Pressure','webster':'Đèn cố định (Webster)'}


def report():
    o=['# Kết quả P4 ở nút 1','','Cách thử và quy tắc chọn ghi trước: CACH-THU-P4.md. P4 được chỉnh trên bộ xe 1201–1210 (28 bản thử đủ 10 bộ), rồi khóa và chấm một lần trên 20 bộ xe mới 3001–3020.']
    for v,t in (('base~s90','Mức xe chính (72% khảo sát)'),('load130~s90','Nhiều hơn 30% xe')):
        R={r[1]:r for r in table(v,S,'p3-15') if r[1] in NAME}; assert len(R)==5
        o+=['',f'## {t}','','| Cách | Chờ TB (s) | P95 (s) | Tới đích | A→D | C→A | A→B | P4 trừ nó (s) | Khoảng 95% | P4 thắng |','|---|---:|---:|---:|---:|---:|---:|---:|---|---:|']
        for m,r in sorted(R.items(),key=lambda x:x[1][0]):
            d={x[1]:x for x in table(v,S,m)}[P4]
            o.append(f'| {NAME[m]} | {r[0]:.1f} | {r[2]:.0f} | {r[3]:.1f}% | {r[4]:.0f} | {r[5]:.0f} | {r[6]:.0f} | '+(' |  |  |' if m==P4 else f'{d[7]:+.1f} ({100*d[7]/r[0]:+.0f}%) | {d[8]:+.1f} đến {d[9]:+.1f} | {d[10]}/20 |'))
    o+=['','## Đọc kết quả','',
        '- **Phép so chính:** ở mức xe chính, P4 chờ ít hơn P3 và cả khoảng 95% nằm dưới 0, nên kết luận được là tốt hơn.',
        '- Khi nhiều hơn 30% xe, P4 chưa phân biệt được với P3 hay G2P; vẫn tốt hơn Max-Pressure và đèn cố định.',
        '- P4 đổi pha ít hơn P3 (trung bình 43,5 so với 65,3 lần mỗi lượt) nên mất ít thời gian chuyển đèn hơn.',
        '- P4 **không chữa được** chỗ hai hướng A→D và C→A phải chờ lâu: A→D vẫn khoảng 234 s (P3: 220 s). Xe B→C chờ lâu hơn (79 so với 44 s).',
        '- P95 thấp hơn P3 khoảng 12 s nhưng chưa kết luận được (từ −26,8 đến +2,9).',
        '- P4 cần biết vị trí và hướng rẽ của từng xe trong khoảng 250 m. P3 chỉ cần đếm xe đứng chờ theo hướng và tỷ lệ xe máy theo làn.',
        '- Ý ban đầu "nhớ xe còn sót từ lượt xanh trước" đã thử (mã m) và không hơn P3 rõ rệt.']
    print('\n'.join(o)); (H/'KET-QUA-P4.md').write_text('\n'.join(o)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    mode=sys.argv[1] if len(sys.argv)>1 else ''
    if mode=='gom': gather()
    if mode=='thu':
        for v in ('base~s90','load130~s90'):
            print('\n'+v+': luật | chờ TB | P95 | đích % | chênh với P3 [95%] | thắng')
            for r in table(v,DEV,'p3-15'): print(f'  {r[1]:26} {r[0]:6.1f} {r[2]:5.0f} {r[3]:6.1f}  {r[7]:+6.1f} [{r[8]:+.1f}, {r[9]:+.1f}] {r[10]}/10')
    else: report()
