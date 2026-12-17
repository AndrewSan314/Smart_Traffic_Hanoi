"""Bảng cho lần chấm 2 (CACH-CHAM-2.md): python bang2.py -> in ra và ghi KET-QUA-2.md"""
import bang
from statistics import mean
W=lambda r:r['all']['wait']
NAME={'fixed':'Đèn cố định','g2p+120':'Luật G2P','mp+120':'Luật Max-Pressure','p3-15+120':'Luật P3','rl-mplight+120':'MPLight','rl-g2p-mplight':'G2P-MPLight gốc (không giới hạn 120 s)','rl-g2p-mplight+120':'G2P-MPLight','rl-p3-mplight+120':'P3-MPLight','rl-g2p-lien+120':'G2P-nối','rl-p3-lien+120':'P3-nối'}
PAIRS=[('rl-p3-lien+120',b) for b in ('fixed','g2p+120','mp+120','p3-15+120','rl-g2p-mplight','rl-g2p-lien+120','rl-mplight+120','rl-g2p-mplight+120','rl-p3-mplight+120')]+[('rl-p3-mplight+120',b) for b in ('rl-g2p-mplight+120','rl-mplight+120','rl-g2p-mplight','fixed')]+[('p3-15+120','g2p+120'),('p3-15+120','mp+120'),('rl-g2p-mplight+120','rl-mplight+120')]
def cut(seeds,t):
    bang.S,bang.T,bang.INITS=seeds,t,3; R=bang.load(); return R,{m:mean(W(R[m][s]) for s in seeds) for m in NAME if m in R}
def part(title,seeds,t):
    R,A=cut(seeds,t); n=len(seeds); o=['',f'## {title}','','| Cách | Chờ TB (s) | Tới nơi | 3 lần học |','|---|---:|---:|---|']
    for m in sorted(A,key=A.get): o.append(f"| {NAME[m]} | {A[m]:.1f} | {100*mean(R[m][s]['all']['arrived'] for s in seeds):.1f}% | {' / '.join(f'{x:.1f}' for x in R[m][seeds[0]].get('inits',[]))} |")
    o+=['','| So | Chênh (s), âm là vế trái chờ ít hơn | Khoảng 95% | Thắng | Kết luận |','|---|---:|---|---:|---|']
    for a,b in PAIRS:
        if a in A and b in A: d,l,h,k=bang.gap(R,a,b,W); o.append(f"| {NAME[a]} − {NAME[b]} | {d:+.1f} | {l:+.1f} đến {h:+.1f} | {k}/{n} | {'trái tốt hơn' if h<0 else 'trái kém hơn' if l>0 else 'chưa kết luận được'} |")
    return o
if __name__=='__main__':
    o=['# Kết quả chấm lần 2','','Cách chấm ghi trước: CACH-CHAM-2.md. Kịch bản giả định, chỉ nút 1 có số xe thật.']+part('20 bộ xe mới 31–50',range(31,51),2.093024)
    print('\n'.join(o)); (bang.H/'KET-QUA-2.md').write_text('\n'.join(o)+'\n',encoding='utf-8',newline='\n')
