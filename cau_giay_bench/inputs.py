"""Immutable inputs for the Cau Giay experiments. Only the surveyed approaches are widened."""
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import random
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'experiments/cau-giay'
WARD = ROOT / 'experiments/ward-preview/ward-osmtls-joined.net.xml'
SURVEY = ROOT / 'data/review/huce_table2.csv'
TLS = 'cluster_1221049343_1221053113_5719259322_5719259323_#4more'
TRAIN, SELECT, TEST = range(101,113), range(201,206), range(301,311)
TYPES = ('motorcycle','car','truck','coach','bicycle')
IN = {
    'A': '116432102#3 116432102#4 1241275766#0',
    'B': '157394825#6 157394825#7 157394825#8 157394825#9 709816348#0',
    'C': '687669333 1131469494#0',
    'D': '-1563954643#2 -1563954643#1 -1563954643#0 -1563954644#1 -1563954644#0 -295514386 601921049#0 601921049#1'
}
EXIT = {k:s.split() for k,s in {
    'A':'1131469490#0 1131469490#1 1131469490#2',
    'B':'1131469489#0 1131469489#1 1131469493#0',
    'C':'601921047#0 601921047#1 1131469492',
    'D':'601921051#0 601921051#1 601921051#2 295514386'}.items()}
RIGHT = {'AC','BD','CB','DA'}
LEFT = {'AD','BC','CA','DB'}
TURN = {a+b:('r' if a+b in RIGHT else 'l' if a+b in LEFT else 's')
        for a in 'ABCD' for b in 'ABCD' if a != b}


def sha(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()


def once(path, data):
    """A crash cannot publish a partial result. Refuse to overwrite mismatched data."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(data, bytes):
        data = (json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode()
    if not path.exists():
        tmp = path.with_suffix(path.suffix+f'.{os.getpid()}.part')
        tmp.write_bytes(data)
        try:
            os.link(tmp, path)
        except FileExistsError:
            pass
        finally:
            tmp.unlink(missing_ok=True)
    if path.read_bytes() != data:
        raise FileExistsError(f'Conflicting immutable file: {path}')
    return path


def counts():
    with SURVEY.open(encoding='utf-8-sig') as f:
        data = {r['in_approach']+r['out_approach']:{k:int(r[k]) for k in TYPES}
                for r in csv.DictReader(f)}
    if set(data) != set(TURN) or sum(sum(v.values()) for v in data.values()) != 23440:
        raise ValueError('Unexpected HUCE counts')
    return data


def approaches(route='direct'):
    d = {a:s.split() for a,s in IN.items()}
    if route == 'legacy':
        d['B'] = ['1131469493#0','1131469493#1']+d['B'][2:]
    elif route == 'extend':
        d['C'] = ['958138882#1']+d['C']
    elif route != 'direct':
        raise ValueError(route)
    return d


def network(folder, width=3.5):
    p = Path(folder)/f'ward-w{width:g}.net.xml'
    if p.exists():
        return p
    net = ET.parse(WARD)
    for edges in approaches().values():
        for edge in edges:
            for lane in net.findall(f'./edge[@id="{edge}"]/lane'):
                lane.set('width', str(width))
    return once(p,ET.tostring(net.getroot(), encoding='utf-8'))


def geh(x,y):
    return math.sqrt(2*(x-y)**2/(x+y)) if x+y else 0.


def vehicles(xml):
    from district_traffic.demand import TYPES as dimensions
    overrides = json.loads((ROOT/'configs/j6.json').read_text(encoding='utf8'))['vehicle_overrides']
    for name in TYPES:
        cls, length, width, gap, speed, accel = dimensions[name]
        param = dict(vClass=cls,length=length,width=width,minGap=gap,maxSpeed=speed,accel=accel,
                     decel=4.5,sigma=0.5)
        param.update(overrides.get(name,{}))
        ET.SubElement(xml,'vType',id=name,**{k:str(v) for k,v in param.items()})


def authorize(seed):
    if seed in TRAIN or seed in SELECT:
        return
    if seed in TEST and (OUT/'test-open.json').exists():
        lock = json.loads((OUT/'test-open.json').read_text(encoding='utf8'))
        if lock.get('seeds')==list(TEST) and all(sha(ROOT/p)==h for p,h in lock['sha256'].items()):
            return
    raise ValueError(f'Unauthorized seed {seed}')


def demand(folder, seed, scale, seconds, route='direct', insert='best', mix=0):
    authorize(seed)
    if scale <= 0 or seconds < 1 or not 0 <= mix < 1 or insert not in ('best','sorted','free','spread','guided','stable'):
        raise ValueError((scale,seconds,mix,insert))
    file = Path(folder)/f'{route}-{insert}-{seed}-{scale:g}-{seconds}-{mix:g}.rou.xml'
    if file.exists():
        return file
    paths = approaches(route)
    rng = random.Random(seed)
    assign = random.Random(seed+5000)
    trips = []
    # Independent Poisson processes for each turn. Change composition without changing arrival epochs.
    for turn, row in counts().items():
        rate = sum(row.values())
        t = 0.
        while True:
            t += rng.expovariate(scale*rate/3600)
            if t >= seconds:
                break
            u = assign.random()
            p = mix or row['motorcycle']/rate
            if u < p:
                kind = 'motorcycle'
            else:
                rem = (u-p)/(1-p)*(rate-row['motorcycle'])
                kind = next(k for k in TYPES[1:] if (rem:=rem-row[k]) < 0)
            trips.append((t,turn,kind))
    trips.sort()
    xml = ET.Element('routes')
    vehicles(xml)
    if insert in ('guided','stable'):
        for kind_def in xml.findall('vType'):
            kind_def.set('lcSpeedGain','0')
            if insert=='stable':
                kind_def.set('lcKeepRight','0')
        insert='sorted'
    for i,(t,turn,kind) in enumerate(trips):
        start, end = turn
        lane = 'best'
        if insert in ('sorted','spread') and not (start=='C' and route=='extend'):
            lane = {'l':str(2 if start in 'AB' else 1),'r':'0',
                    's':('1' if start in 'AB' and insert=='sorted' else 'free')}[TURN[turn]]
        if insert=='free':
            lane = 'free'
        veh = ET.SubElement(xml,'vehicle',id=f'{turn}_{kind}_{i}',type=kind,
                           depart=f'{math.floor(t*100)/100:.2f}',departLane=lane,departSpeed='max')
        ET.SubElement(veh,'route',edges=' '.join(paths[start]+EXIT[end]))
    return once(file,ET.tostring(xml, encoding='utf8'))
