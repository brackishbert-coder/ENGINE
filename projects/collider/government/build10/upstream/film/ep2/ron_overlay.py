# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Draws Ron Swansong's story on top of a film frame. Nothing here changes the five walkers or sim2.pkl.
Reads ron_plan.pkl (ron_move_in.py: arrival, deed, house), ron_sessions.pkl (ron_sessions.py: the lock sessions after he moves in),
ron_sprites.pkl (ron_sprites.py: his pictures) and, for each opened picture, picture_strokes.py (the Doodle Director drawing it).
Before Ron arrives (halfway through the episode) it draws nothing at all, so those frames are exactly as before.
draw(im, u, MAP, x0, y0, W, H, font) is called once per frame with u = episode time in seconds (None in the coda).
What appears:
  - Ron and his house on the main map when they are in view;
  - a small window that follows Ron (or his lot while the house goes up) when the main camera is elsewhere;
  - two readout lines: what Ron is doing, deed, house stage; then pictures opened per walker and guesses made;
  - during a session, a panel: the lock (its modulus, the current guess, the factor when found) and, once it opens, the picture
    drawn stroke by stroke by the Doodle Director."""
import math, pickle
from PIL import Image, ImageDraw

R = pickle.load(open("/home/claude/film/ep2/ron_plan.pkl", "rb"))
S = pickle.load(open("/home/claude/film/ep2/ron_sessions.pkl", "rb"))
SPR = pickle.load(open("/home/claude/film/ep2/ron_sprites.pkl", "rb"))
K = pickle.load(open("/home/claude/film/ep2/keys_and_doors.pkl", "rb"))      # keys_and_doors.py: door checks and Ron's key grants
import picture_queues as PQ, picture_strokes as PS
FPS = R["FPS"]; NF = len(R["vis"]); LX, LY = R["lot_xy"]; EV = R["events"] + K["grants"]; VIS = K["visits"]
OPEN_COL, SHUT_COL = (90, 255, 90), (255, 100, 100)
ORANGE = (255, 160, 60); PALE = (255, 225, 160); LOT_W, LOT_H = 96, 60
SC = .46; INSET_W, INSET_H = 280, 270; MINI_W, MINI_H = 280, 190
STAGE_NAMES = R["stages"]; SESS = S["sessions"]; NAMES = S["walkers"]
PATHS = {}
for _b in PQ.BATCHES:
    for _f in _b: PATHS[_f.split("/")[-1]] = _f
_cache = {}; _pic = {}
ease = lambda x: x * x * (3 - 2 * x)

def sprite(key, flip=False):
    k = (key, flip)
    if k not in _cache:
        im = SPR[key]; im = im.resize((int(im.width * SC), int(im.height * SC)), Image.LANCZOS)
        if flip: im = im.transpose(Image.FLIP_LEFT_RIGHT)
        _cache[k] = (im, im.convert("L").point(lambda v: 255 if v > 7 else 0))
    return _cache[k]

def picture_frames(name):
    if name not in _pic: _pic[name] = PS.frames(PATHS[name])
    return _pic[name]

def session_at(u):
    for s in SESS:
        if s["t_meet"] <= u < s["t_close"]: return s
    return None

def status(f, u):
    act, tg = S["act"][f], S["tgt"][f]
    if act == 1: return "walking to %s" % NAMES[tg]
    if act == 2: return "working the lock on %s's queue" % NAMES[tg]
    if act == 3: return "reading a picture from %s" % NAMES[tg]
    st, dd_, stage = R["state"][f], R["has_deed"][f], R["stage"][f]
    if S["vis"][f] == 0 and stage < 0: return "not yet in town"
    if S["vis"][f] == 0: return "inside his house"
    if dd_ == 0 and st == 1: return "walking to City Hall"
    if dd_ == 0: return "at the City Hall counter"
    if stage < 0: return "walking to his lot"
    if stage < len(STAGE_NAMES) - 1 or u < R["t_home"]: return "building"
    return "outside his house"

def paint(im, f, t, ox, oy, font):
    """Ron's lot, house and Ron himself, with the map origin at (ox, oy) in this picture"""
    d = ImageDraw.Draw(im); lx, ly = LX - ox, LY - oy
    if R["has_deed"][f] and R["stage"][f] < 0:                           # bought, nothing built yet: a SOLD marker
        d.rectangle([lx - LOT_W // 2, ly - LOT_H // 2, lx + LOT_W // 2, ly + LOT_H // 2], fill=(10, 30, 10), outline=ORANGE, width=2)
        d.text((lx, ly), "SOLD", fill=ORANGE, font=font, anchor="mm")
    st = int(R["stage"][f])
    if st >= 0:
        d.rectangle([lx - LOT_W // 2, ly - LOT_H // 2, lx + LOT_W // 2, ly + LOT_H // 2], fill=(10, 30, 10))     # covers the "empty lot" label
        img, mask = sprite(("house", st)); gy = int((SPR[("house", st)].height - 20) * SC)
        im.paste(img, (int(lx - img.width / 2), int(ly + 24 - gy)), mask)
        d = ImageDraw.Draw(im)
        if st == 4: d.text((lx, ly + 34), "House of Ron Swansong", fill=ORANGE, font=font, anchor="ma")
        else: d.text((lx, ly + 34), "building: %s %d/%d" % (STAGE_NAMES[st], st + 1, len(STAGE_NAMES)), fill=ORANGE, font=font, anchor="ma")
    if S["vis"][f]:
        sx, sy = S["pos"][f][0] - ox, S["pos"][f][1] - oy
        walking = S["state"][f] == 1; bounce = -int(abs(math.sin(t * 9)) * 5) if walking else 0
        blink = 1 if (f % 53) < 2 else 0
        img, mask = sprite(("ron", 0, blink, int(R["has_deed"][f])), S["face"][f] < 0)
        d.ellipse([sx - 20, sy - 5, sx + 20, sy + 5], fill=(0, 0, 0))
        im.paste(img, (int(sx - img.width / 2), int(sy - img.height * .83 + bounce)), mask)
        d = ImageDraw.Draw(im); d.text((sx, sy - img.height * .83 - 12), "Ron Swansong", fill=ORANGE, font=font, anchor="ma")

def window(im, MAP, f, t, fx, fy, w, h, at, title, font, walkers=None):
    ix = int(max(0, min(MAP.width - w, fx - w // 2))); iy = int(max(0, min(MAP.height - h, fy - h // 2)))
    ins = MAP.crop((ix, iy, ix + w, iy + h)).copy()
    if walkers: walkers(ins, ix, iy, f)                                   # the five walkers, so the window shows who Ron is with
    paint(ins, f, t, ix, iy, font)
    dd_ = ImageDraw.Draw(ins); dd_.rectangle([0, 0, w - 1, h - 1], outline=ORANGE, width=2)
    dd_.rectangle([2, 2, 8 + 7.3 * len(title), 17], fill=(0, 0, 0)); dd_.text((6, 4), title, fill=ORANGE, font=font)
    im.paste(ins, at)

def panel(im, u, s, font):
    """the lock and the picture, top right"""
    w, h = 300, 272; x, y = 720 - w - 8, 30
    d = ImageDraw.Draw(im); d.rectangle([x, y, x + w, y + h], fill=(0, 0, 0), outline=ORANGE, width=2)
    n, fac, oth, G_ = s["modulus"], s["factor"], s["other_factor"], s["guesses"]
    d.text((x + 8, y + 5), "Ron Swansong and %s" % s["walker"], fill=ORANGE, font=font)
    d.text((x + 8, y + 22), "lock: n = %d" % n, fill=PALE, font=font)
    if u < s["t_lock"]:
        l3, l4 = "Ron asks for the front picture", "queue: %d pictures" % (s["left_in_queue"] + 1)
    elif u < s["t_unlock"]:
        c = max(1, int(math.ceil(G_ * ease((u - s["t_lock"]) / S["LOCK_S"])))); g = 3 + 2 * (c - 1)
        l3 = ("guess %d: not a factor" % g) if c < G_ else ("guess %d: a factor!" % g)
        l4 = "guesses on this lock: %d" % c
    else:
        l3 = "%d x %d = n: the lock opens" % (fac, oth); l4 = "queue: %d pictures left" % s["left_in_queue"]
    d.text((x + 8, y + 39), l3, fill=PALE, font=font); d.text((x + 8, y + 56), l4, fill=PALE, font=font)
    py = y + 76
    d.rectangle([x + 8, py, x + 8 + 284, py + 160], outline=(90, 60, 25))
    if u < s["t_unlock"]:
        d.text((x + 150, py + 80), "locked", fill=(120, 80, 30), font=font, anchor="mm")
    else:
        fr = picture_frames(s["picture"]); p = min(1.0, max(0.0, (u - s["t_unlock"]) / S["OPEN_S"])); img = fr[int(p * (len(fr) - 1))]
        im.paste(img.resize((284, 160), Image.LANCZOS), (x + 8, py))
        d = ImageDraw.Draw(im); d.text((x + 8, py + 164), "drawn by the Doodle Director", fill=(120, 80, 30), font=font)
        g = next((g for g in K["grants"] if g["walker"] == s["walker"] and abs(g["t"] - s["t_unlock"]) < .2), None)
        if g: d.text((x + 8, py + 180), ("key: '%s' for %s" % (g["card"], g["for_building"]))[:40], fill=OPEN_COL, font=font)

def in_view(p, x0, y0, W, H): return x0 + 40 < p[0] < x0 + W - 40 and y0 + 80 < p[1] < y0 + H - 110

def lock_glyph(d, gx, gy, col, opened):
    d.rectangle([gx - 5, gy - 1, gx + 5, gy + 8], fill=col)
    if opened: d.arc([gx - 4, gy - 9, gx + 4, gy - 1], 180, 300, fill=col, width=2); d.line([(gx - 4, gy - 5), (gx - 4, gy - 1)], fill=col, width=2)
    else: d.arc([gx - 4, gy - 9, gx + 4, gy - 1], 180, 360, fill=col, width=2); d.line([(gx - 4, gy - 5), (gx - 4, gy - 1)], fill=col, width=2); d.line([(gx + 4, gy - 5), (gx + 4, gy - 1)], fill=col, width=2)

def door_marks(im, u, x0, y0, W, H, font):
    """every door check in view: a padlock under the walker at the door, green and open if the walker holds the key, red and shut if not"""
    d = ImageDraw.Draw(im)
    for v in VIS:
        if v["t0"] > u: break
        if u >= v["t1"] + 1.5: continue
        sx, sy = v["door"][0] - x0, v["door"][1] - y0
        if not (20 < sx < W - 20 and 70 < sy < H - 100): continue
        col = OPEN_COL if v["opened"] else SHUT_COL
        txt = ("opens '%s'" if v["opened"] else "shut: needs '%s'") % v["card"]
        tw = 7.3 * len(txt) + 16; gx = int(sx - tw / 2 + 5); gy = int(sy + 24)
        d.rectangle([gx - 8, gy - 11, gx - 8 + tw + 2, gy + 11], fill=(0, 0, 0)); lock_glyph(d, gx, gy - 2, col, v["opened"]); d.text((gx + 12, gy - 6), txt, fill=col, font=font)

def draw(im, u, MAP, x0, y0, W, H, font, walkers=None):
    if u is None: return
    f = int(min(NF - 1, max(0, u * FPS))); t = f / FPS
    d = ImageDraw.Draw(im); y = 26
    # keys and doors run all episode: nobody holds a key until Ron grants one
    kl = "keys: " + " ".join("%s %d" % (NAMES[i], K["keys_held"][f][i]) for i in range(5)); dl = "doors: %d opened, %d shut" % (K["opened"][f], K["locked"][f])
    for l in (kl, dl):
        d.rectangle([0, y, 8 + 7.3 * len(l), y + 16], fill=(0, 0, 0)); d.text((8, y + 2), l, fill=OPEN_COL, font=font); y += 18
    door_marks(im, u, x0, y0, W, H, font)
    if u < R["t_arrive"]: return
    paint(im, f, t, x0, y0, font)                                         # Ron and his house on the main map, if they are in the picture
    d = ImageDraw.Draw(im)
    stg = int(R["stage"][f]); house = "none" if stg < 0 else "%s %d/%d" % (STAGE_NAMES[stg], stg + 1, len(STAGE_NAMES))
    if u < R["t_home"] + 8: l1 = "Ron Swansong: %s | deed: %s | house: %s" % (status(f, u), "yes" if R["has_deed"][f] else "no", house)
    else: l1 = "Ron Swansong: %s" % status(f, u)
    d.rectangle([0, y, 8 + 7.3 * len(l1), y + 16], fill=(0, 0, 0)); d.text((8, y + 2), l1, fill=ORANGE, font=font); y += 18
    if u >= R["t_home"]:
        op = S["opened"][f]
        l2 = "opened: " + " ".join("%s %d" % (NAMES[i], op[i]) for i in range(5)); l3 = "of 60 pictures: %d opened | guesses made: %d" % (op.sum(), S["guesses"][f])
        for l in (l2, l3):
            d.rectangle([0, y, 8 + 7.3 * len(l), y + 16], fill=(0, 0, 0)); d.text((8, y + 2), l, fill=ORANGE, font=font); y += 18
    ev = [e for e in EV if e["t"] <= u < e["t"] + 6.0]
    if ev:
        txt = ev[-1]["text"]; d.rectangle([0, y, 8 + 7.3 * len(txt), y + 16], fill=(0, 0, 0)); d.text((8, y + 2), txt, fill=PALE, font=font); y += 18
    s = session_at(u)
    if s is not None:
        panel(im, u, s, font)
        if S["vis"][f] and not in_view(S["pos"][f], x0, y0, W, H):
            window(im, MAP, f, t, S["pos"][f][0], S["pos"][f][1] - 30, MINI_W, MINI_H, (8, y + 4), "Ron Swansong with %s" % s["walker"], font, walkers)
        return
    if u <= R["t_home"] + 8:                                              # the house going up: watch the lot, or follow Ron
        building = R["stage"][f] >= 0
        fx, fy = (LX, LY - 85) if building else ((S["pos"][f][0], S["pos"][f][1] - .2 * INSET_H) if S["vis"][f] else (LX, LY))
        if not in_view(S["pos"][f] if S["vis"][f] else (LX, LY), x0, y0, W, H):
            window(im, MAP, f, t, fx, fy, INSET_W, INSET_H, (W - INSET_W - 8, 30), "Ron Swansong's move", font, walkers)
    elif S["vis"][f] and not in_view(S["pos"][f], x0, y0, W, H):
        window(im, MAP, f, t, S["pos"][f][0], S["pos"][f][1] - 30, MINI_W, MINI_H, (8, y + 4), "Ron Swansong", font, walkers)
