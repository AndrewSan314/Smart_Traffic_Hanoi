"""Request-cohort measures. The denominator includes trips still outside the network."""
from collections import defaultdict
import csv
import gzip
from io import StringIO
import math
import statistics
import xml.etree.ElementTree as ET

FIELDS = ('vehicle','scheduled','depart','arrival','waiting','delay','wait','travel','state')


def read_trips(path,requests,end):
    seen = {}
    for x in ET.parse(path).iter('tripinfo'):
        key=x.get('id')
        if key not in requests or key in seen:
            raise ValueError(f'Unexpected trip {key}')
        depart=float(x.get('depart'))
        if depart<0:
            continue
        arrival=float(x.get('arrival'))
        waiting=float(x.get('waitingTime'))
        delay=float(x.get('departDelay'))
        scheduled=requests[key]
        duration=(arrival if arrival>=0 else end)-scheduled
        if not (0<=depart<=end and -0.51<=delay and 0<=waiting<=duration+1):
            raise ValueError(f'Invalid trip {key} {x.attrib}')
        delay=max(0.,delay)
        seen[key]=(key,scheduled,depart,arrival,waiting,delay,waiting+delay,duration,
                   'arrived' if arrival>=0 else 'running')
    results=[]
    for k,t in requests.items():
        if not 0<=t<end:
            raise ValueError(k)
        results.append(seen.get(k,(k,t,-1,-1,0.,end-t,end-t,end-t,'pending')))
    return results


def summarize(rows,end):
    groups = defaultdict(list)
    for row in rows:
        move,kind,_=row[0].split('_',2)
        for name in ('all',move,kind,move+'_'+kind):
            groups[name].append(row)
    result={}
    for key,group in groups.items():
        n=len(group)
        w=sorted(r[6] for r in group)
        counts={s:sum(r[-1]==s for r in group) for s in ('arrived','pending','running')}
        if sum(counts.values())!=n:
            raise ValueError('Unaccounted trip')
        result[key]=dict(n=n,**counts,wait=math.fsum(w)/n,p95=w[math.ceil(n*.95)-1],
                         travel=math.fsum(r[7] for r in group)/n,
                         delay=math.fsum(r[5] for r in group)/n,
                         queue=math.fsum(r[4] for r in group)/end,
                         backlog=math.fsum(r[5] for r in group)/end,
                         completion=counts['arrived']/n)
    return result


def export_rows(rows):
    buf=StringIO()
    writer=csv.writer(buf,lineterminator='\n')
    writer.writerow(FIELDS)
    writer.writerows(rows)
    return gzip.compress(buf.getvalue().encode(),mtime=0)


def load_rows(path):
    with gzip.open(path,'rt',encoding='utf8') as stream:
        reader=csv.reader(stream)
        if tuple(next(reader))!=FIELDS:
            raise ValueError(path)
        return [(r[0],*map(float,r[1:-1]),r[-1]) for r in reader]


def paired(left,right):
    """Two-sided Student interval for the mean within-seed difference, not per vehicle."""
    critical = {2:12.7062,3:4.30265,4:3.18245,5:2.776445,10:2.262157}
    d=[x-y for x,y in zip(left,right,strict=True)]
    if len(d) not in critical:
        raise ValueError(len(d))
    avg=statistics.mean(d)
    hw=critical[len(d)]*statistics.stdev(d)/math.sqrt(len(d))
    return avg,avg-hw,avg+hw
