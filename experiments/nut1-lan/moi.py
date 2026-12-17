"""Chấm lại nút 1 trên 20 bộ xe hoàn toàn mới (2001-2020), chưa dùng để chọn hay chỉnh luật nào. Tập test 1301-1320 vẫn đóng.
Ghi trước khi chạy, 16/12/2026. So chính: P3 (p3-15) với G2P, Max-Pressure và Webster; tải khảo sát 72%, lịch 3 pha, 90% xe rẽ phải đi nhánh tắt.
Chỉ số chính: chờ trung bình mọi xe. Phụ: P95, tới đích, từng nhánh; tải 70% và 130% của mức chính.
  python moi.py <số tiến trình> [giới hạn]
"""
import sys
sys.dont_write_bytecode=True
import run as R
from concurrent.futures import ProcessPoolExecutor,as_completed
SEEDS=tuple(range(2001,2021)); assert not set(SEEDS)&set(R.g.TEST)
R.HERE=R.HERE/'moi'; R.g.SELECT=R.e.SELECT=SEEDS
JOBS=[('select',v,3,m,s) for v in ('base~s90','load130~s90','load70~s90') for s in SEEDS for m in R.METHODS]
JOBS.sort(key=lambda j:(j[1]!='base~s90',j[3] not in ('p3-15','g2p','mp')))      # chỉ đổi thứ tự chạy, vẫn chạy đủ
if __name__=='__main__':
    R.build()
    todo=[j for j in JOBS if not (R.HERE/'runs'/j[0]/j[1]/'p3'/j[3]/str(j[4])/'result.json').exists()]
    if len(sys.argv)>2: todo=todo[:int(sys.argv[2])]
    print('còn',len(todo),flush=True); bad=0
    with ProcessPoolExecutor(int(sys.argv[1])) as pool:
        for f in as_completed([pool.submit(R.one,j) for j in todo]):
            try: print(*f.result(),flush=True)
            except Exception as x: bad+=1; print('LỖI',repr(x)[:400],flush=True)
    sys.exit(bad>0)
