# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Pawn-E, Indiana as a map: the places from the author's index (slots 1 to 30, Main Street's nine shops from main_street.json), a road
graph, and a static top-down picture of it. The island follows the author's crayon drawing loosely: a farm strip in the north-west, a small
islet in the north-east, hills in the middle, the town in the southern lobe and a yellow beach in the south-west. The picture is
my drawing of it, not his."""
import json, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont

WW, WH = 2400, 3000
MAIN = json.load(open(__import__("pathlib").Path(__file__).resolve().parents[2] / "pawnee/main_street.json"))["main_street"]
# (name, slot, x, y, kind)
PL = [("Community Garden", 1, 420, 520, "cloud"), ("Pumpkin Patch", 2, 800, 760, "cloud"), ("Duck Pond", 3, 1980, 820, "cloud"),
      ("Nuclear Reactor", 4, 2150, 720, "code"), ("River", 5, 1700, 1510, "cloud"), ("Port", 6, 450, 2760, "marble"),
      ("Sanitation Department Waterworks", 7, 1560, 1450, "cloud"), ("Fire Department", 8, 1800, 1700, "code"),
      ("Police Department", 9, 1800, 1860, "code"), ("Hospital", 10, 560, 1860, "code"), ("The Pound", 11, 560, 2040, "marble"),
      ("Library", 12, 900, 1860, "code"), ("General Store", 13, 1560, 1860, "marble"), ("Community Center", 15, 1560, 1690, "code"),
      ("City Square", 16, 1230, 1850, "square"),
      ("House of Grandfather Particle Puppy", 17, 620, 2330, "marble"), ("House of Less-LEE NOPE", 18, 830, 2330, "marble"),
      ("House of R-ON SWAN SUN", 19, 1040, 2330, "marble"), ("House of SWAN RONSUN", 20, 1250, 2330, "marble"),
      ("Tiny Car Wash", 21, 1400, 2540, "marble"), ("Kettle and Fiddle Repair", 22, 1000, 2540, "marble"),
      ("Night Owl Laundromat", 23, 1200, 2540, "marble")]
for i, x in enumerate((700, 840, 980, 1120, 1260, 1400)):
    PL.append(("Empty lot, for purchase", 24 + i, x, 2760, "empty"))
PL.append(("City Hall", 30, 1230, 1690, "code"))
for i, nm in enumerate(MAIN):                                  # Main Street: shops alternate sides
    PL.append((nm, 14, 720 + i * 110, 2150 + (-60 if i % 2 == 0 else 60), "marble" if i % 3 else "cloud"))
SHORT = {"Sanitation Department Waterworks": "Waterworks", "House of Grandfather Particle Puppy": "House of Grandfather Particle Puppy"}

# ---- roads
XS = [560, 900, 1230, 1560, 1800]; YS = [1760, 1940, 2150, 2420, 2650]
NODES = []; ADJ = {}
def node(x, y):
    NODES.append((x, y)); ADJ[len(NODES) - 1] = {}; return len(NODES) - 1
def link(a, b):
    d = math.dist(NODES[a], NODES[b]); ADJ[a][b] = d; ADJ[b][a] = d
GRID = {(i, j): node(x, y) for i, x in enumerate(XS) for j, y in enumerate(YS)}
for i in range(5):
    for j in range(5):
        if i < 4: link(GRID[i, j], GRID[i + 1, j])
        if j < 4: link(GRID[i, j], GRID[i, j + 1])
def chain(start, pts):
    prev = start
    for x, y in pts:
        n = node(x, y); link(prev, n); prev = n
    return prev
chain(GRID[0, 0], [(560, 1500), (650, 1150), (800, 900), (600, 650)])
e1 = chain(GRID[4, 0], [(1800, 1500), (1800, 1250), (1780, 1000), (1960, 900)])
link(GRID[3, 0], node(1560, 1700))
BRIDGE = ((1780, 1000), (1960, 900))
chain(GRID[0, 4], [(450, 2700)])
ROADS = [(a, b) for a in ADJ for b in ADJ[a] if a < b]

def attach(x, y):
    """connect (x, y) to the nearest road: split the nearest edge at the projection and return the new door node"""
    best = None
    for a in ADJ:
        for b in list(ADJ[a]):
            if a > b: continue
            (ax, ay), (bx, by) = NODES[a], NODES[b]
            dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
            u = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / L2)); px, py = ax + u * dx, ay + u * dy
            d = math.hypot(x - px, y - py)
            if best is None or d < best[0]: best = (d, a, b, px, py, u)
    d, a, b, px, py, u = best
    if u < .03: return a
    if u > .97: return b
    n = node(px, py); del ADJ[a][b]; del ADJ[b][a]; link(a, n); link(n, b); return n

PLACES = []
for nm, slot, x, y, kind in PL:
    door = attach(x, y)
    PLACES.append({"name": nm, "slot": slot, "x": x, "y": y, "kind": kind, "door": door, "dx": NODES[door][0], "dy": NODES[door][1]})

def path(a, b):
    import heapq
    dist = {a: 0}; prev = {}; q = [(0, a)]
    while q:
        d, u = heapq.heappop(q)
        if u == b: break
        if d > dist[u]: continue
        for v, w in ADJ[u].items():
            if d + w < dist.get(v, 1e18): dist[v] = d + w; prev[v] = u; heapq.heappush(q, (d + w, v))
    out = [b]
    while out[-1] != a: out.append(prev[out[-1]])
    return [NODES[n] for n in reversed(out)]

# ---- the static picture
LAND = [[(300, 1650), (700, 1580), (1300, 1600), (1900, 1650), (2000, 2000), (1950, 2500), (1750, 2800), (1200, 2900), (650, 2850), (380, 2700), (300, 2300)],
        [(300, 1650), (700, 1580), (700, 1300), (1000, 1000), (1100, 850), (1000, 620), (650, 450), (300, 380), (250, 560), (450, 800), (520, 1100), (420, 1400)],
        [(1100, 1000), (1750, 950), (1850, 1300), (1900, 1650), (700, 1600), (700, 1300), (1000, 1000)],
        [(1950, 780), (2100, 620), (2300, 650), (2280, 820), (2100, 950), (1950, 920)]]
HILLS = [(1000, 1050), (1500, 1000), (1700, 1250), (1500, 1550), (1000, 1450)]
RIVER = [(1480, 1280), (1560, 1380), (1640, 1470), (1760, 1560), (1900, 1700), (1990, 1760)]
BEACH = [(330, 2560), (360, 2700), (450, 2800), (560, 2860), (640, 2850)]
FB = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 14)
FS = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 12)

def static_map():
    rg = np.random.default_rng(3)
    im = Image.new("RGB", (WW, WH), (4, 8, 26)); d = ImageDraw.Draw(im)
    for _ in range(1400):                                            # the sea: faint blue hatch
        x, y = rg.integers(0, WW), rg.integers(0, WH); d.line([(x, y), (x + 26, y - 5)], fill=(18, 34, 90), width=2)
    for poly in LAND: d.polygon(poly, fill=(14, 44, 16))
    for poly in LAND: d.line(poly + [poly[0]], fill=(60, 110, 255), width=4)
    d.polygon(HILLS, fill=(52, 30, 16)); d.line(HILLS + [HILLS[0]], fill=(140, 90, 50), width=3)
    hl = Image.new("RGB", (WW, WH), (52, 30, 16)); hd = ImageDraw.Draw(hl)
    for k in range(-1500, 1500, 22): hd.line([(1000 + k, 1450), (1000 + k + 600, 1000)], fill=(86, 52, 28), width=2)
    hm = Image.new("L", (WW, WH), 0); ImageDraw.Draw(hm).polygon(HILLS, fill=255); im.paste(hl, (0, 0), hm)
    for _ in range(900):                                             # grass flecks
        x, y = rg.integers(250, 2300), rg.integers(380, 2880)
        if im.getpixel((int(x), int(y))) == (14, 44, 16): d.line([(x, y), (x + 3, y - 6)], fill=(30, 90, 34), width=2)
    d.line(RIVER, fill=(40, 110, 255), width=24); d.line(RIVER, fill=(120, 190, 255), width=4)
    d.line(BEACH, fill=(230, 210, 60), width=30)
    for a, b in ROADS:                                               # roads, then their dashed centre lines
        d.line([NODES[a], NODES[b]], fill=(44, 44, 40), width=26)
    d.line(BRIDGE, fill=(110, 80, 40), width=22)
    for a, b in ROADS:
        (x0, y0), (x1, y1) = NODES[a], NODES[b]; L = math.hypot(x1 - x0, y1 - y0)
        for k in range(0, int(L), 40):
            u0, u1 = k / L, min(L, k + 18) / L
            d.line([(x0 + (x1 - x0) * u0, y0 + (y1 - y0) * u0), (x0 + (x1 - x0) * u1, y0 + (y1 - y0) * u1)], fill=(95, 95, 50), width=2)
    for p in PLACES:                                                 # a spur from the door to the building, then the building
        d.line([(p["dx"], p["dy"]), (p["x"], p["y"])], fill=(44, 44, 40), width=12)
        w, h = (150, 76) if p["kind"] != "empty" else (96, 60)
        if p["name"] in ("Duck Pond",): d.ellipse([p["x"] - 90, p["y"] - 55, p["x"] + 90, p["y"] + 55], fill=(20, 60, 140), outline=(120, 190, 255), width=3)
        elif p["name"] in ("Community Garden", "Pumpkin Patch"):
            d.rectangle([p["x"] - 100, p["y"] - 60, p["x"] + 100, p["y"] + 60], fill=(24, 60, 20), outline=(80, 200, 60), width=3)
            for k in range(-90, 100, 20): d.line([(p["x"] + k, p["y"] - 55), (p["x"] + k, p["y"] + 55)], fill=(40, 100, 30), width=2)
        elif p["name"] == "City Square":
            d.rectangle([p["x"] - 90, p["y"] - 60, p["x"] + 90, p["y"] + 60], fill=(40, 40, 30), outline=(57, 255, 20), width=3)
        elif p["kind"] == "empty":
            d.rectangle([p["x"] - w // 2, p["y"] - h // 2, p["x"] + w // 2, p["y"] + h // 2], outline=(60, 130, 50), width=2)
            for k in range(-w // 2, w // 2, 12): d.line([(p["x"] + k, p["y"] - h // 2), (p["x"] + k + 12, p["y"] + h // 2)], fill=(30, 70, 30), width=1)
        else:
            d.rectangle([p["x"] - w // 2, p["y"] - h // 2, p["x"] + w // 2, p["y"] + h // 2], fill=(18, 22, 18), outline=(57, 255, 20), width=3)
            if p["name"] == "Nuclear Reactor": d.ellipse([p["x"] - 20, p["y"] - 16, p["x"] + 20, p["y"] + 16], outline=(255, 90, 60), width=3)
        nm = SHORT.get(p["name"], p["name"]); nm = "empty lot %d" % p["slot"] if p["kind"] == "empty" else nm
        words = nm.split(); rows, cur = [], ""
        for w_ in words:
            if len(cur) + len(w_) + 1 > 17: rows.append(cur); cur = w_
            else: cur = (cur + " " + w_).strip()
        rows.append(cur)
        y0 = p["y"] - 7 * len(rows)
        for j, r in enumerate(rows):
            d.text((p["x"], y0 + j * 15), r, fill=(57, 255, 20) if p["kind"] != "empty" else (60, 150, 50), font=FS, anchor="ma")
    d.text((1230, 1600), "PAWN-E, INDIANA", fill=(57, 255, 20), font=FB, anchor="ma")
    d.text((1230, 2018), "Main Street", fill=(120, 190, 60), font=FB, anchor="ma")
    return im

if __name__ == "__main__":
    im = static_map(); im.save("map_full.png"); im.resize((600, 750)).save("map_small.png"); print(len(PLACES), "places", len(NODES), "nodes")
