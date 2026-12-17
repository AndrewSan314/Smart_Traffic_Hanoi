"""Bảng cho lần chấm 3 (CACH-CHAM-3.md): python bang3.py -> in ra và ghi KET-QUA-3.md"""
import bang
from statistics import mean
W=lambda r:r['all']['wait']; S=range(51,71); T=2.093024
G='rl-gop-'; NAME={G+'p3-lien+120':'P3-nối gộp','rl-p3-lien+120':'P3-nối, trung bình 3 bản lẻ',G+'p3-mplight+120':'P3-MPLight gộp',G+'g2p-mplight+120':'G2P-MPLight gộp',G+'g2p-lien+120':'G2P-nối gộp',G+'mplight+120':'MPLight gộp',G+'g2p-mplight':'G2P-MPLight gốc gộp (không giới hạn 120 s)','p3-15+120':'Luật P3','g2p+120':'Luật G2P','mp+120':'Luật Max-Pressure','fixed':'Đèn cố định'}
A=G+'p3-lien+120'
MAIN=[(A,'rl-p3-lien+120'),(A,G+'g2p-mplight+120')]; SIDE=[(A,b) for b in NAME if b not in (A,'rl-p3-lien+120',G+'g2p-mplight+120')]
def load():
    bang.S,bang.T,bang.INITS=S,T,3; R=bang.load(); assert all(m in R for m in NAME),[m for m in NAME if m not in R]; return R
def table():
    R=load(); M={m:mean(W(R[m][s]) for s in S) for m in NAME}; o=['| Cách | Chờ TB (s) | Tới nơi | Nhánh đợi xanh lâu nhất (s) |','|---|---:|---:|---:|']
    for m in sorted(M,key=M.get): o.append(f"| {NAME[m]} | {M[m]:.1f} | {100*mean(R[m][s]['all']['arrived'] for s in S):.1f}% | {max(max(max(q) for q in R[m][s]['starve'].values()) for s in S):.0f} |")
    for t,P in (('So chính',MAIN),('So phụ',SIDE)):
        o+=['',f'| {t} | Chênh (s), âm là vế trái chờ ít hơn | Khoảng 95% | Thắng | Kết luận |','|---|---:|---|---:|---|']
        for a,b in P: d,l,h,k=bang.gap(R,a,b,W); o.append(f"| {NAME[a]} − {NAME[b]} | {d:+.1f} ({100*d/M[b]:+.0f}%) | {l:+.1f} đến {h:+.1f} | {k}/20 | {'trái tốt hơn' if h<0 else 'trái kém hơn' if l>0 else 'chưa kết luận được'} |")
    return o
if __name__=='__main__':
    o=['# Kết quả chấm lần 3: gộp 3 bản đã học, 20 bộ xe mới 51–70','','Cách chấm ghi trước: CACH-CHAM-3.md. Kịch bản giả định, chỉ nút 1 có số xe thật.','']+table()
    print('\n'.join(o)); (bang.H/'KET-QUA-3.md').write_text('\n'.join(o)+'\n',encoding='utf-8',newline='\n')
