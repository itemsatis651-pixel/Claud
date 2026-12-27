"""Overture yol verisini (segment/land_use/water .pkl) docs/map.json'a cevirir.
Kullanim: python3 tools/build_map.py <pkl_klasoru>"""
import pickle, sys, json, math, collections, os
from shapely import wkb
from shapely.geometry import box, Point
from shapely.ops import substring
D = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'map.json')
BB = box(29.205, 40.915, 29.335, 41.015)
X0, Y0, Q = 29.205, 40.915, 1e5
KX = 111320 * math.cos(math.radians(40.969)); KY = 110950
load = lambda n: pickle.load(open(f'{D}/{n}.pkl', 'rb'))
q = lambda p: (round((p[0] - X0) * Q), round((p[1] - Y0) * Q))
def delta(pts):
    out = []; px = py = 0
    for x, y in pts:
        out += [x - px, y - py]; px, py = x, y
    return out
CL = ['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'residential', 'living_street', 'unclassified',
      'unknown', 'service', 'pedestrian', 'footway', 'path', 'steps', 'track', 'cycleway']
def foot(s):
    """0: yurunmez, 1: serbest, 2: ozel/kisitli"""
    if s['class'] in ('motorway', 'trunk'): return 0
    r = 1
    for a in s['access_restrictions'] or []:
        w = a.get('when') or {}
        if w.get('heading') or w.get('vehicle') or w.get('during'): continue
        mode = w.get('mode'); denied = a['access_type'] == 'denied'
        if mode and 'foot' in mode: return 0 if denied else 1
        if not mode and denied: r = 2
    return r
names, ni, nodes, edges = [''], {'': 0}, {}, []
for s in load('segment'):
    if s['subtype'] != 'road': continue
    g = wkb.loads(s['geometry'])
    if g.geom_type != 'LineString' or not BB.contains(g): continue
    nm = (s['names'] or {}).get('primary') or ''
    if nm not in ni: ni[nm] = len(names); names.append(nm)
    cs = sorted((c['at'], c['connector_id']) for c in s['connectors'])
    for (a, ia), (b, ib) in zip(cs, cs[1:]):
        if b - a < 1e-9: continue
        l = substring(g, a, b, normalized=True)
        if l.geom_type != 'LineString': continue
        pts = [q(p) for p in l.simplify(1e-5).coords]
        edges.append([CL.index(s['class']), ni[nm], foot(s), nodes.setdefault(ia, len(nodes)), nodes.setdefault(ib, len(nodes)), pts])
par = list(range(len(nodes)))
def find(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
for e in edges:
    if e[2]: par[find(e[3])] = find(e[4])
main = collections.Counter(find(e[3]) for e in edges if e[2]).most_common(1)[0]
off = 0
for e in edges:
    if e[2] and find(e[3]) != main[0]: e[2] = 0; off += 1
def polys(kind, ok, minarea):
    out = []
    for r in load(kind):
        if not ok(r): continue
        g = wkb.loads(r['geometry']).intersection(BB)
        for p in getattr(g, 'geoms', [g]):
            if p.geom_type == 'Polygon' and p.area * KX * KY > minarea:
                out.append(delta([q(c) for c in p.simplify(4e-5).exterior.coords]))
    return out
C = Point(29.2555, 40.9694)
best = None
for b in load('building'):
    g = wkb.loads(b['geometry'])
    if g.distance(C) < 6e-4:
        ar = g.area * KX * KY
        if best is None or ar > best[0]: best = (ar, g)
print('AVM binasi m2', best[0], best[1].centroid, best[1].bounds, 'nokta icinde', best[1].contains(C))
mall = best[1] if best[1].geom_type == 'Polygon' else max(best[1].geoms, key=lambda p: p.area)
# Hedef: bina cephesine en yakin Fatih Bulvari noktasi
cand = []
for e in edges:
    if e[2] == 1 and 'fatih bul' in names[e[1]].lower():
        for x, y in e[5]:
            p = Point(X0 + x / Q, Y0 + y / Q); cand.append((mall.distance(p) * 1e5, p.x, p.y, names[e[1]]))
print(sorted(cand)[:3])
t = min(cand)
greens = {'park', 'forest', 'grass', 'cemetery', 'recreation_ground', 'garden', 'pitch', 'wood', 'nature_reserve', 'meadow'}
data = dict(o=[X0, Y0, Q], c=CL, n=names, e=[e[:5] + [delta(e[5])] for e in edges], N=len(nodes),
            g=polys('land_use', lambda r: r['class'] in greens, 1500), w=polys('water', lambda r: True, 800),
            mall=delta([q(c) for c in mall.exterior.coords]), t=[round(t[1], 6), round(t[2], 6)])
json.dump(data, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
print('dugum', len(nodes), 'kenar', len(edges), 'kopuk', off, 'ad', len(names), 'hedef', data['t'], 'bayt', os.path.getsize(OUT))
