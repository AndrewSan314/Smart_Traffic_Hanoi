"""Bảng kết quả trên mạng rộng: python bang.py  -> in ra và ghi KET-QUA.md, ket-qua.csv. Chênh lệch theo từng bộ xe, khoảng tin cậy 95%."""
import csv,json,math
from pathlib import Path
from statistics import mean,stdev
H=Path(__file__).resolve().parent; D=H/'so-sanh/chinh'; S=range(21,31); T=2.262157; INITS=3
NAME={'fixed':'Lịch cố định','webster':'Lịch cố định, nút 1 chia theo Webster','g2p':'G2P','mp':'Max-Pressure','scmp':'SCMP','lane':'Áp lực theo làn','p3-15':'P3','unit-p2-15':'P2 (làn bằng nhau)'}
def name(m):
    if m.startswith('rl-'): return m
    base,_,lim=m.removesuffix('-only').partition('+'); return NAME[base]+(' + giới hạn 120 s' if lim else '')+(', chỉ nút 1' if m.endswith('-only') else '')
def load():
    R={}
    for d in D.iterdir():
        r={s:json.loads((d/f'{s}.json').read_text(encoding='utf-8')) for s in S if (d/f'{s}.json').exists()}
        if len(r)==len(S): R[d.name]=r
    # trained models: first average the three initialisations inside each traffic set
    for a in {m.split('~')[0] for m in R if '~' in m}:
        g=[R.pop(m) for m in [m for m in R if m.startswith(a+'~')]]
        if len(g)==INITS: R[a]={s:dict(all={k:mean(x[s]['all'][k] for x in g) for k in g[0][s]['all']},groups={'khao-sat':{k:mean(x[s]['groups']['khao-sat'][k] for x in g) for k in g[0][s]['groups']['khao-sat']}},
            teleports=mean(x[s]['teleports'] for x in g),starve={'x':[mean(max(max(v) for v in x[s]['starve'].values()) for x in g)]},inits=[mean(x[q]['all']['wait'] for q in S) for x in g]) for s in S}
    return R
def gap(R,a,b,f):
    d=[f(R[a][s])-f(R[b][s]) for s in S]; h=T*stdev(d)/math.sqrt(len(d)); return mean(d),mean(d)-h,mean(d)+h,sum(x<0 for x in d)
if __name__=='__main__':
    R=load(); w=lambda r:r['all']['wait']; order=sorted(R,key=lambda m:mean(w(R[m][s]) for s in S)); out=[]; say=lambda x='':(print(x),out.append(x))
    say('| Luật | Chờ TB (s) | P95 (s) | Tới nơi | Chờ của xe qua nút 1 (s) | Xe bị nhấc | Nhánh bị bỏ quên lâu nhất (s) |'); say('|---|---|---|---|---|---|---|'); rows=[]
    for m in order:
        r=[R[m][s] for s in S]; v=(mean(map(w,r)),mean(x['all']['p95'] for x in r),100*mean(x['all']['arrived'] for x in r),mean(x['groups']['khao-sat']['wait'] for x in r),mean(x['teleports'] for x in r),max(max(max(q) for q in x['starve'].values()) for x in r))
        rows.append((m,*v)); say(f'| {name(m)} | {v[0]:.1f} | {v[1]:.0f} | {v[2]:.1f}% | {v[3]:.1f} | {v[4]:.0f} | {v[5]:.0f} |')
    say(); say('| So | Chênh chờ TB (s), âm là vế trái tốt hơn | Khoảng 95% | Thắng | Kết luận |'); say('|---|---|---|---|---|')
    pairs=[('p3-15+120',b) for b in ('g2p+120','mp+120','fixed','scmp+120','lane+120','unit-p2-15+120','p3-15','p3-15+120-only')]+[('g2p+120','fixed'),('mp+120','fixed'),('g2p+120','g2p'),('mp+120','mp')]
    L=[m for m in R if m.startswith('rl-')]; pairs+=[(a,b) for a in L for b in ('fixed','g2p+120','p3-15+120')]+[(a,a.replace('lien','mplight')) for a in L if 'lien+' in a and a.replace('lien','mplight') in R]+[('rl-p3-'+k+'+120','rl-g2p-'+k+'+120') for k in ('mplight','lien')]
    for a,b in pairs:
        if a in R and b in R:
            d,l,h,n=gap(R,a,b,w); say(f"| {name(a)} − {name(b)} | {d:+.1f} | {l:+.1f} đến {h:+.1f} | {n}/10 | {'trái tốt hơn' if h<0 else 'trái kém hơn' if l>0 else 'chưa kết luận được'} |")
    (H/'KET-QUA.md').write_text('# Kết quả trên mạng rộng, 10 bộ xe 21–30\n\nCách chấm: CACH-CHAM.md. Kịch bản giả định, chỉ nút 1 có số xe thật.\n\n'+'\n'.join(out)+'\n',encoding='utf-8')
    with open(H/'ket-qua.csv','w',newline='',encoding='utf-8-sig') as f: csv.writer(f).writerows([('luat','cho_tb','p95','toi_noi_pct','cho_nut1','xe_bi_nhac','bo_quen_lau_nhat'),*rows])
