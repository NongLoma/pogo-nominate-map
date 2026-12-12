# Builds the Lumpini nomination-map PWA: data.json, basemap.jpg (stitched Esri tiles), icons.
# Run: python build.py   (needs s2sphere, Pillow). Then publish index.html, data.json,
# basemap.jpg, manifest.json, sw.js, icon-192.png, icon-512.png.
import json, math, os, io, urllib.request
import s2sphere as s
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PTS = json.load(open(os.path.join(ROOT, 'infographic', 'nominate_pts_lumpini.json'), encoding='utf-8'))
PTS = [p for p in PTS if not p[0].endswith('(2)')]

def cid(la, lo, lvl):
    return s.CellId.from_lat_lng(s.LatLng.from_degrees(la, lo)).parent(lvl)

def poly(c):
    cell = s.Cell(c)
    return [[round(s.LatLng.from_point(cell.get_vertex(i)).lat().degrees, 7),
             round(s.LatLng.from_point(cell.get_vertex(i)).lng().degrees, 7)] for i in range(4)]

L14 = {  # token: (kind, label, note)
    '311d3585': ('a', 'ⓐ ถนนบ้านสวน', 'ขาดอีก 6 จุด → ยิมที่ 3'),
    '311d3583': ('b', 'ⓑ ลุมพินีฝั่งตะวันออก', 'ขาดอีก 8 จุด → ยิมที่ 3'),
    '311d359b': ('c', 'ⓒ ซอย 7', 'ขาดอีก 1 จุด → ยิมที่ 2'),
    '311d3581': ('full', 'ฝั่งคอนโด / รพ.', 'เต็มแล้ว (20+)'),
    '311d3587': ('ok', 'วัดเนิน ฝั่งตะวันตก', ''),
    '311d359d': ('ok', 'หนองกระทุ่ม', ''),
}
count = {}
for n, la, lo in PTS:
    t = cid(la, lo, 14).to_token(); count[t] = count.get(t, 0) + 1
count['311d3581'] = max(count.get('311d3581', 0), 20)
occ17 = {cid(la, lo, 17).id() for _, la, lo in PTS}

cells14 = []
for t, (k, lab, note) in L14.items():
    c = s.CellId.from_token(t)
    gyms = sum(1 for n, la, lo in PTS if n.startswith('Gym') and cid(la, lo, 14) == c)
    cells14.append({'t': t, 'k': k, 'lab': lab, 'note': note, 'n': count.get(t, 0), 'gyms': gyms, 'p': poly(c)})

grid17 = []
for t in ('311d3585', '311d3583', '311d359b'):
    c = s.CellId.from_token(t); x, e = c.child_begin(17), c.child_end(17)
    while x != e:
        grid17.append({'p': poly(x), 'o': x.id() in occ17}); x = x.next()

CAND = [
    (1, 'หมูย่างริมบึง บ้านสวน ซ.1', 13.3577008, 100.9890361, 'a', 'ร้านอาหารท้องถิ่น'),
    (2, 'บ้านแม่ติ๋ม Cookhouse', 13.3606361, 100.9903905, 'a', 'ร้านอาหารท้องถิ่น'),
    (3, 'พรทิภาฮ่อยจ๊อ บ้านสวน', 13.3595872, 100.9919815, 'a', 'ร้านอาหารท้องถิ่น'),
    (4, 'นิยมทรัพย์ สุกี้ / ร้านหมี่ บ้านสวน', 13.3599534, 100.9907665, 'a', 'สองร้านอยู่ช่อง L17 เดียวกัน เลือกได้ 1'),
    (5, 'ร้านเจ้โส่ย', 13.3595458, 100.9896805, 'a', 'ร้านอาหารท้องถิ่น'),
    (6, 'ร้านก๋วยเตี๋ยวหมูปิ้งปิ้ง', 13.35395, 100.98946, 'b', 'ตำแหน่งโดยประมาณ ต้องไปดูหน้างาน'),
    (7, 'ครัวเปิดกรุ Pure Deli Bites', 13.3517271, 100.9914516, 'b', 'ร้านอาหารท้องถิ่น'),
    (8, 'ศาลเจ้าเจียงกุงเบี้ย', 13.3581021, 100.992513, 'c', 'ศาลเจ้า มีโอกาสผ่านสูง'),
    (9, 'ศาลเจ้าอ้วงเม่งเก็ง', 13.3604122, 100.9931285, 'c', 'ศาลเจ้า มีโอกาสผ่านสูง · ห่างเสาเดิม 34 ม.'),
]
cand = []
for no, n, la, lo, g, note in CAND:
    assert cid(la, lo, 17).id() not in occ17, n
    cand.append({'no': no, 'n': n, 'la': la, 'lo': lo, 'g': g, 'note': note, 'c17': cid(la, lo, 17).to_token()})

zones = [poly(cid(13.355128, 100.988826, 17)), poly(cid(13.354417, 100.988826, 17))]
pts = [{'n': n.split(': ', 1)[-1], 'la': la, 'lo': lo, 'g': n.startswith('Gym')} for n, la, lo in PTS]

# ---- basemap: stitch Esri World Street Map tiles, tile-aligned (Web Mercator) ----
Z = 18
S, N, W, E = 13.3478, 13.3638, 100.9805, 100.9995
def tx(lo): return int((lo + 180) / 360 * 2 ** Z)
def ty(la):
    r = math.radians(la); return int((1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * 2 ** Z)
def tlon(x): return x / 2 ** Z * 360 - 180
def tlat(y): return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / 2 ** Z))))
x0, x1, y0, y1 = tx(W), tx(E), ty(N), ty(S)
img = Image.new('RGB', ((x1 - x0 + 1) * 256, (y1 - y0 + 1) * 256), '#eeeeee')
cache = os.path.join(HERE, '_tiles'); os.makedirs(cache, exist_ok=True)
for x in range(x0, x1 + 1):
    for y in range(y0, y1 + 1):
        f = os.path.join(cache, f'{Z}_{x}_{y}.jpg')
        if not os.path.exists(f):
            u = f'https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{Z}/{y}/{x}'
            req = urllib.request.Request(u, headers={'User-Agent': 'nominate-map-builder'})
            open(f, 'wb').write(urllib.request.urlopen(req, timeout=30).read())
        img.paste(Image.open(f).convert('RGB'), ((x - x0) * 256, (y - y0) * 256))
img.save(os.path.join(HERE, 'basemap.jpg'), quality=78, optimize=True, progressive=True)
bounds = [[tlat(y1 + 1), tlon(x0)], [tlat(y0), tlon(x1 + 1)]]
print('basemap', img.size, bounds)

json.dump({'bounds': bounds, 'cells14': cells14, 'grid17': grid17, 'cand': cand, 'zones': zones, 'pts': pts,
           'updated': '2026-12-12'}, open(os.path.join(HERE, 'data.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, separators=(',', ':'))

# ---- icons from the group logo ----
logo = Image.open(os.path.join(ROOT, 'infographic', 'logo.jpg')).convert('RGB')
for sz in (192, 512):
    bg = Image.new('RGB', (sz, sz), '#1a8cff')
    inner = int(sz * .84); m = (sz - inner) // 2
    lg = logo.resize((inner, inner), Image.LANCZOS)
    mask = Image.new('L', (inner, inner), 0); ImageDraw.Draw(mask).ellipse((0, 0, inner, inner), fill=255)
    bg.paste(lg, (m, m), mask)
    bg.save(os.path.join(HERE, f'icon-{sz}.png'))
print('done')
