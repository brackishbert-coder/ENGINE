# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Episode DBT, second simulation. Same town, same five walkers, now with two objectives each.
Main objective: move stuff. A walker fetches the object that lies at one place and carries it to another.
Secret objective: learn the full story. Wes's grammar (grammar_001.bnf, read as written) has 15 rules and derives the whole source text.
Each walker starts out knowing 3 of the 15 rules and nothing else. When two walkers meet, each tells the other rules it knows,
said as the grammar says them: a rule's own text if it is a piece of the story, or its shape with 'blank' wherever the teller
does not know the rule below it. A listener learns a rule it hears with some chance, and answers 'if return 1' (learned)
or 'if return 0' (did not). A walker that knows all 15 can say the whole story.
usage: sim2.py SPEED SEEK RENDEZVOUS LEARN [--save]"""
import sys, math, random, pickle, re
sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parent)]
import numpy as np
import gen_script as G
import tts, grammar as GR
import town as T
import os as _pawne_os
from stage9.recursive import RecursiveHost
from functools import partial
_PawnEHost = partial(RecursiveHost, (3, 5, 17), obstruct=_pawne_os.environ.get("PAWNE_OBSTRUCT") == "1")
_pawne_host = _PawnEHost(choices=__import__("json").load(open(_pawne_os.environ["PAWNE_CHOICE_TAPE"])) if _pawne_os.environ.get("PAWNE_CHOICE_TAPE") else {}) if _pawne_os.environ.get("PAWNE_ENABLE_LIVE") == "1" else None

FPS = 12; T_SIM = 1488.0; NF = int(T_SIM * FPS)
a_ = [x for x in sys.argv[1:] if not x.startswith("--")]
SPEEDK, SEEK, RV, LEARN = (float(a_[i]) if len(a_) > i else d for i, d in enumerate((.55, .15, 22, .55)))
TL, TH = int(a_[4]) if len(a_) > 4 else 3, int(a_[5]) if len(a_) > 5 else 5
CD = float(a_[6]) if len(a_) > 6 else 50
RNG = random.Random(G.SEED ^ 0x5eed)
CAST = G.CAST; BASE_SPEED = [105, 100, 135, 95, 80]
OBJS = ["marble", "check", "cloud seed", "bone", "pants", "car", "roller skates", "pump", "spout", "pumpkin"]
PLACE_OBJ = {p["name"]: RNG.choice(OBJS) for p in T.PLACES if p["kind"] != "empty"}
REAL = [i for i, p in enumerate(T.PLACES) if p["kind"] != "empty"]
RULES = GR.RULES; RN = list(RULES); NR = len(RN)

# ---- how rules are said
EMO = {"🫦": " lips ", "❤️": " red heart ", "🧡": " orange heart ", "🦒": " giraffe ", "👋": " waving hand ", "💭": " thought bubble ", "😴": " sleeping face ", "🛌": " bed "}
LET = {"a": "ay", "b": "bee", "e": "ee", "o": "oh", "r": "are", "z": "zee", "O": "oh", "R": "are"}
def spk_lit(s):
    for k, v in EMO.items(): s = s.replace(k, v)
    s = s.replace("️", "").replace("WES.a.SEW", " Wes dot a dot Sew ").replace("eRe", " e R e ")
    s = re.sub(r"[\[\](){}]", " ", s).replace('"', " quote ").replace("'", " quote ").replace("+", " plus ").replace("/", " slash ")
    s = s.replace("-", " dash ").replace(".", " dot ").replace("1", " one ").replace("0", " zero ").replace("\n", " newline ")
    return " ".join(LET.get(w, w) if len(w) == 1 and w in LET else w for w in s.split())
def disp_name(n): return n
def spk_name(n): return n.replace("-", " ").replace("1", "one").replace("2", "two").replace("3", "three").replace("4", "four")
def is_terminal(name): return all(k == "t" for k, _ in RULES[name])

def utter(rule, K):
    """(display, speech) for a creature that knows the set K of rules, telling `rule`"""
    seq = RULES[rule]
    if is_terminal(rule):
        txt = "".join(v for _, v in seq)
        if txt == "\n": return "(newline)", "newline"
        return txt.replace("\n", " "), spk_lit(txt)
    d, s = [rule + ": "], [spk_name(rule) + ". "]
    for k, v in seq:
        if k == "n":
            nm = v if v in K else "blank"; d.append(nm); s.append(spk_name(nm) + " ")
        else: d.append(v.replace("\n", " ")); s.append(spk_lit(v) + " ")
    return "".join(d), "".join(s)

def synth(si, text, speedmul=1.0):
    tag, kind, var, sp, pi = CAST[si]; tts._lib.espeak_SetVoiceByName(var)
    x, _ = tts.say(text, int(sp * speedmul), pi); return x

# ---- small talk (card sentences with the place's name), as before
def small(r, P):
    G.R = r; n = P["name"].replace("Sanitation Department ", "").replace("House of ", "the house of ")
    q = r.random()
    if P["kind"] == "empty": return "Available for purchase."
    if q < .3: return r.choice(G.FIXED["cloud"] + G.FIXED["code"])
    if q < .55: return [f"Should the marble go in {n}?", f"Not valid on {n}.", f"Describe the movement of {n}.", f"Hang out at {n} for a week."][r.randrange(4)]
    return G.frame_line()

# ---- the walkers
K = [set() for _ in range(5)]
order = RN[:]; RNG.shuffle(order)
for i, rn in enumerate(order): K[i % 5].add(rn)                   # 15 rules, 3 each, none shared at the start
START_K = [set(k) for k in K]
RECENT = [[] for _ in range(5)]
learn_events = []                                                  # (time, listener, teller, rule)

class Agent:
    def __init__(s, i):
        s.i = i; s.speed = BASE_SPEED[i] * SPEEDK; s.obj = None; s.deliv = 0; s.phase = "idle"; s.task = None
        p = T.PLACES[RNG.choice(REAL)]; s.x, s.y = p["dx"], p["dy"]; s.node = p["door"]; s.state = "idle"; s.until = RNG.uniform(.5, 3)
        s.route = []; s.goal = None; s.face = 1
    def go(s, pi):
        P = T.PLACES[pi]
        if s.node == P["door"]: s.route = [(P["dx"], P["dy"])]; s.goal = pi; s.state = "walk"; return
        s.route = [(x, y) for x, y in T.path(s.node, P["door"])]; s.goal = pi; s.state = "walk"
    def step(s, dt, t):
        if s.state != "walk": return
        d = s.speed * dt
        while d > 0 and s.route:
            tx, ty = s.route[0]; L = math.hypot(tx - s.x, ty - s.y)
            if L <= d: s.x, s.y = tx, ty; d -= L; s.route.pop(0)
            else:
                s.face = 1 if tx > s.x else -1 if tx < s.x else s.face
                s.x += (tx - s.x) / L * d; s.y += (ty - s.y) / L * d; d = 0
        if not s.route:
            s.state = "idle"; s.until = t + RNG.uniform(.5, 1.5); s.node = T.PLACES[s.goal]["door"]; s.x, s.y = T.PLACES[s.goal]["dx"], T.PLACES[s.goal]["dy"]
            s.arrive(t)
    def arrive(s, t):
        if s.phase == "fetch":                                       # pick up what lies here, carry it to the drop place
            s.obj = PLACE_OBJ.get(T.PLACES[s.goal]["name"]); s.phase = "deliver"; s.until = t + .8
        elif s.phase == "deliver":
            s.obj = None; s.deliv += 1; s.phase = "idle"
    def next_goal(s):
        if s.phase == "deliver" and s.task: return s.task[1]
        if s.phase == "fetch" and s.task: return s.task[0]
        if RNG.random() < (SEEK if len(K[s.i]) < NR else 0):          # the secret objective: go and find somebody
            o = RNG.choice([a for a in A if a is not s])
            if _pawne_host is not None: o = _pawne_host.seek(s, A, K, globals().get("t", 0.0))
            g = o.goal if (o.state == "walk" and o.goal is not None) else nearest_place(o.x, o.y)
            if T.PLACES[g]["kind"] != "empty": s.phase = "idle"; return g
        src = RNG.choice(REAL)
        for _ in range(12):
            dst = RNG.choice(REAL)
            if dst != src and math.dist((T.PLACES[src]["x"], T.PLACES[src]["y"]), (T.PLACES[dst]["x"], T.PLACES[dst]["y"])) > 500: break
        s.task = (src, dst); s.phase = "fetch"; return src

def nearest_place(x, y): return min(range(len(T.PLACES)), key=lambda i: (T.PLACES[i]["dx"] - x) ** 2 + (T.PLACES[i]["dy"] - y) ** 2)
def nearest_node(x, y): return min(range(len(T.NODES)), key=lambda n: (T.NODES[n][0] - x) ** 2 + (T.NODES[n][1] - y) ** 2)
A = [Agent(i) for i in range(5)]

def make_convo(t, i, j, P, rr):
    """the lines of one meeting, with what each listener learns and when"""
    lines = []; tt = .5
    def add(spk, disp, speech, op, learned=None):
        nonlocal tt
        x = synth(spk, speech); lines.append({"t": t + tt, "dur": len(x) / 22050, "spk": spk, "text": disp, "op": op, "audio": x, "learned": learned})
        tt += len(x) / 22050 + rr.choice([.25, .4, .55, .7])
    for _ in range(rr.randint(0, 1)):
        s = (i, j)[len(lines) % 2]; txt = small(rr, P); add(s, txt, G.spoken(txt), "say")
    first = rr.randrange(2); tells = rr.randint(TL, TH)
    for n in range(tells):
        a, b = ((i, j) if (first + n) % 2 == 0 else (j, i))
        lack = sorted(K[a] - K[b])
        rule = rr.choice(lack) if (lack and rr.random() < .7) else rr.choice(sorted(K[a])); disp, speech = utter(rule, K[a])
        add(a, disp, speech, "tell")
        ok = rule not in K[b] and rr.random() < LEARN
        if _pawne_host is not None:
            delivered = _pawne_host.transmit(a, b, rule, K, set().union(*K), t + tt)
            ok = ok and delivered
            _pawne_host.outcome(ok)
        if ok:
            K[b].add(rule); RECENT[b].append(rule); RECENT[b] = RECENT[b][-3:]
        add(b, "if return 1" if ok else "if return 0", "if return " + ("one" if ok else "zero"), "learn" if ok else "nolearn", rule if ok else None)
        if ok: learn_events.append((t + tt, b, a, rule))
    if rr.random() < .3:
        s = (i, j)[len(lines) % 2]; txt = small(rr, P); add(s, txt, G.spoken(txt), "say")
    return lines, tt

pos = np.zeros((5, NF, 2), np.float32); face = np.zeros((5, NF), np.int8); st = np.zeros((5, NF), np.int8); ob = -np.ones((5, NF), np.int8); kn = np.zeros((5, NF), np.int8)
convos = []; lock = None; cool = {}; last_end = 0.0
for a in A: a.go(a.next_goal())
done_at = {}
for f in range(NF):
    t = f / FPS
    if lock and t >= lock["end"]:
        i, j = lock["pair"]; cool[(i, j)] = t + CD
        for q in (i, j):
            A[q].state = "idle"; A[q].until = 0; A[q].node = nearest_node(A[q].x, A[q].y); A[q].go(A[q].next_goal() if A[q].goal is None else A[q].goal)
        lock = None; last_end = t
    for a in A:
        if a.state == "talk": continue
        if a.state == "idle" and t >= a.until: a.go(a.next_goal())
        a.step(1 / FPS, t)
    if lock is None:
        pairs = sorted(((math.hypot(A[i].x - A[j].x, A[i].y - A[j].y), i, j) for i in range(5) for j in range(i + 1, 5)))
        for d, i, j in pairs:
            if d < 75 and cool.get((i, j), 0) <= t and t > 4:
                P = T.PLACES[nearest_place((A[i].x + A[j].x) / 2, (A[i].y + A[j].y) / 2)]
                rr = random.Random(RNG.random()); lines, tt = make_convo(t, i, j, P, rr)
                lock = {"pair": (i, j), "start": t, "end": t + tt, "place": T.PLACES.index(P), "lines": lines, "mid": ((A[i].x + A[j].x) / 2, (A[i].y + A[j].y) / 2)}
                convos.append(lock)
                if _pawne_host is not None:
                    if not hasattr(_pawne_host, "kernels"):
                        from stage2.machines import Kernels
                        _pawne_host.kernels = Kernels()
                        _pawne_host.space.callbacks.update(_pawne_host.kernels.callbacks())
                    _pawne_host.encounter(conversation_index=len(convos)-1, time=t, pair=(i,j), location=P["name"], midpoint=lock["mid"])
                mx, my = lock["mid"]; lo, hi = (i, j) if A[i].x <= A[j].x else (j, i)
                A[lo].x, A[lo].y, A[hi].x, A[hi].y = mx - 62, my, mx + 62, my
                for q, o in ((i, j), (j, i)): A[q].state = "talk"; A[q].face = 1 if A[o].x >= A[q].x else -1
                break
        else:
            if t - last_end > RV and t > 8:
                ok = [(d, i, j) for d, i, j in pairs if cool.get((i, j), 0) <= t]
                if ok:
                    d, i, j = ok[0]; g = nearest_place((A[i].x + A[j].x) / 2, (A[i].y + A[j].y) / 2)
                    if T.PLACES[g]["kind"] == "empty": g = RNG.choice(REAL)
                    for q in (i, j):
                        if not (A[q].goal == g and A[q].state == "walk"): A[q].phase = "idle"; A[q].go(g)
                    last_end = t - 4
    for k, a in enumerate(A):
        pos[k, f] = (a.x, a.y); face[k, f] = a.face; st[k, f] = {"idle": 0, "walk": 1, "talk": 2}[a.state]; ob[k, f] = OBJS.index(a.obj) if a.obj else -1
# knowledge per frame, from the learning events
for k in range(5):
    c = len(START_K[k]); evs = sorted(e for e in learn_events if e[1] == k); ei = 0
    for f in range(NF):
        while ei < len(evs) and evs[ei][0] <= f / FPS: c += 1; ei += 1
        kn[k, f] = c
        if c == NR and k not in done_at: done_at[k] = f / FPS

# ---- the camera plan (as before)
cam = np.zeros((NF, 2), np.float32); cv = -np.ones(NF, np.int16); walkfoc = np.zeros(NF, bool)
ev = [(int(c["start"] * FPS), int(c["end"] * FPS), c) for c in convos]; cur = np.array(pos[0, 0], float)
def target(f):
    for ci, (a, b, c) in enumerate(ev):
        if a <= f < b: i, j = c["pair"]; return (pos[i, f] + pos[j, f]) / 2, ci, -1
    nxt = next(((ci, e) for ci, e in enumerate(ev) if e[0] > f), None)
    if nxt is None: return pos[0, f], -1, 0
    ci, (a, b, c) = nxt; i, j = c["pair"]; prev = [e for e in ev if e[1] <= f]; pp = set(prev[-1][2]["pair"]) if prev else set()
    q = max([q for q in (i, j) if q in pp] or [i, j], key=lambda q: math.dist(pos[q, f], c["mid"])); return pos[q, f], -1, q
for f in range(NF):
    tg, ci, q = target(f); tg = np.array(tg, float)
    if math.dist(cur, tg) > 1200: cur = tg.copy()
    else: cur += (tg - cur) * .14
    cur[0] = min(max(cur[0], 360), T.WW - 360); cur[1] = min(max(cur[1], 240), T.WH - 240); cam[f] = cur; cv[f] = ci
    if q >= 0 and st[q, f] == 1: walkfoc[f] = True
talk = sum(c["end"] - c["start"] for c in convos)
nl = sum(1 for c in convos for l in c["lines"] if l["op"] == "learn"); nt = sum(1 for c in convos for l in c["lines"] if l["op"] == "tell")
print("speed %.2f seek %.2f rv %d learn %.2f | convos %d talk %.2f walk %.2f | tells %d learned %d | deliveries %s | complete at %s | final %s" % (
    SPEEDK, SEEK, RV, LEARN, len(convos), talk / T_SIM, walkfoc.sum() / NF, nt, nl, [a.deliv for a in A], {k: round(v) for k, v in done_at.items()}, [int(kn[k, -1]) for k in range(5)]))
if "--save" in sys.argv:
    # the coda: the walker who learned everything first (or knew most) says the whole story, phrase by phrase
    reciter = min(done_at, key=done_at.get) if done_at else int(np.argmax(kn[:, -1]))
    phr, conn = [], ""
    def flat(name):
        global conn
        for k, v in RULES[name]:
            if k == "n":
                if is_terminal(v): phr.append((conn + "".join(x for _, x in RULES[v])).replace("\n", " ") if v != "newline" else "(newline)"); conn = ""
                else: flat(v)
            else: conn += v
    flat("document")
    if conn: phr[-1] = phr[-1] + conn.replace("\n", " ")
    pickle.dump({"pos": pos, "face": face, "st": st, "ob": ob, "kn": kn, "cam": cam, "cv": cv, "convos": convos, "OBJS": OBJS, "PLACE_OBJ": PLACE_OBJ, "T_SIM": T_SIM,
                 "NR": NR, "START_K": [sorted(k) for k in START_K], "learn_events": learn_events, "done_at": done_at, "reciter": reciter, "coda_phrases": phr,
                 "stats": {"talk": talk / T_SIM, "walk": float(walkfoc.sum() / NF)}}, open("sim2.pkl", "wb"))

if _pawne_host is not None:
    _pawne_host.save(_pawne_os.environ.get("PAWNE_EVENT_OUTPUT", "pawne-live-events.json"))

if _pawne_host is not None and hasattr(_pawne_host, "kernels"):
    for _event in _pawne_host.kernels.events:
        for _shape in _event["geometry"]:
            _pawne_host.onion.translate(_shape["pts"], {"kind":"machine", "offer_id":_event["offer_id"], "identity":_event["identity"], "shape":_shape["name"]})
    _pawne_host.save(_pawne_os.environ["PAWNE_EVENT_OUTPUT"])
    __import__("pathlib").Path(_pawne_os.environ["PAWNE_KERNEL_OUTPUT"]).write_text(__import__("json").dumps(_pawne_host.kernels.events,indent=2))
