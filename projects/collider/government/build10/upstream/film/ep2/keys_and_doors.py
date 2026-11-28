# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Keys and doors for Pawn-E, run on the walkers' own trajectories. Nothing here moves a walker or changes sim2.pkl.

Wes's rules (his words, from cards_as_buildings.py): every card is a building; a room opens only to a walker who holds the right key;
Ron Swansong is a way to get a key; other ways exist and are not named, so they are refused until he names them.

How the rules run on screen (my reading; the data below can change):
  - A DOOR CHECK happens every time a walker stands at a building's door. In sim2 the walkers fetch objects from one place and carry them
    to another, so they arrive at doors all the time: a visit is any stretch of at least 0.4 s standing or talking at a door.
    The door opens if the walker holds the key for the building's card, and stays shut if not. Buildings that share a card share the key.
    Duck Pond and Nuclear Reactor share one door (across the bridge); a visit there counts as Duck Pond.
  - NOBODY HAS A KEY AT THE START, so every door is shut until Ron has granted one.
  - RON GRANTS a key when he opens a picture from that walker's queue (ron_sessions.py). He chooses the key for the next building the
    walker is about to visit whose card the walker does not yet hold, so the key is useful straight away. If there is none, he grants nothing.
  - Only named granters grant (cards_as_buildings.GRANTERS). Nothing else gives a key.
  - Inside a building nothing is shown: what each building holds is Wes's to say.
Outputs keys_and_doors.pkl (per-frame counts, visits with their results, grants) and keys_and_doors.json (readable).
usage: python3 keys_and_doors.py"""
import sys, json, pickle, collections
sys.path[:0] = ["/home/claude/film/ep2", "/home/claude/film"]
import numpy as np
import town as T
import cards_as_buildings as CB

FPS = 12; MIN_VISIT = 0.4; NEAR = 3.0
SIM = pickle.load(open("/home/claude/film/ep2/sim2.pkl", "rb")); POS, ST, T_SIM = SIM["pos"], SIM["st"], SIM["T_SIM"]; NF = int(T_SIM * FPS)
RS = pickle.load(open("/home/claude/film/ep2/ron_sessions.pkl", "rb")); WALKERS = RS["walkers"]
SEED, ROWS = CB.map_cards(); ROW = {r["id"]: r for r in ROWS}                      # building (index into T.PLACES) -> its row and card

def find_visits():
    doors = collections.OrderedDict()
    for bid in ROW: doors.setdefault((round(T.PLACES[bid]["dx"], 1), round(T.PLACES[bid]["dy"], 1)), []).append(bid)
    keys = list(doors); D = np.array(keys); out = []
    for w in range(5):
        d = np.sqrt(((POS[w][:, None, :] - D[None, :, :]) ** 2).sum(2)); near = d.min(1) < NEAR; idx = d.argmin(1); f = 0
        while f < NF:
            if near[f] and ST[w, f] != 1:
                g = f
                while g < NF and near[g] and idx[g] == idx[f] and ST[w, g] != 1: g += 1
                if (g - f) / FPS >= MIN_VISIT:
                    bid = doors[keys[idx[f]]][0]
                    out.append({"walker": w, "t0": f / FPS, "t1": g / FPS, "building": bid, "name": ROW[bid]["name"], "card": ROW[bid]["card"],
                                "door": (float(T.PLACES[bid]["dx"]), float(T.PLACES[bid]["dy"]))})
                f = g
            else: f += 1
    return sorted(out, key=lambda v: v["t0"])

def run():
    visits = find_visits(); W = [CB.Walker(t) for t in WALKERS]
    keys_held = np.zeros((NF, 5), np.int16); opened = np.zeros(NF, np.int32); locked = np.zeros(NF, np.int32); grants = []
    sess = sorted(RS["sessions"], key=lambda s: s["t_unlock"]); si = 0
    def do_grants(upto):
        nonlocal si
        while si < len(sess) and sess[si]["t_unlock"] <= upto:
            s = sess[si]; si += 1; w = s["walker_index"]
            nxt = next((v for v in visits if v["walker"] == w and v["t0"] >= s["t_unlock"] and v["card"] not in W[w].keys), None)
            if nxt is None: continue
            CB.grant(W[w], nxt["card"], "Ron Swansong")                                # only a named granter
            f = int(s["t_unlock"] * FPS); keys_held[f:, w] += 1
            grants.append({"t": round(s["t_unlock"], 1), "walker": WALKERS[w], "card": nxt["card"], "for_building": nxt["name"], "by": "Ron Swansong",
                           "text": "Ron Swansong gives %s the key '%s' (for %s)" % (WALKERS[w], nxt["card"], nxt["name"])})
    for v in visits:
        do_grants(v["t0"])
        w = v["walker"]; v["opened"] = bool(CB.may_enter(W[w], ROW[v["building"]]))
        f = int(v["t0"] * FPS)
        (opened if v["opened"] else locked)[f:] += 1
    return {"visits": visits, "grants": grants, "keys_held": keys_held, "opened": opened, "locked": locked, "walkers": WALKERS, "FPS": FPS,
            "seed": SEED, "held_at_end": [sorted(w.keys) for w in W]}

if __name__ == "__main__":
    K = run(); pickle.dump(K, open("/home/claude/film/ep2/keys_and_doors.pkl", "wb"))
    json.dump({"note": "HIGH-LEVEL, OUT-OF-SYSTEM WORK. Door checks and key grants in episode one.", "visits": len(K["visits"]), "opened": int(K["opened"][-1]),
               "locked": int(K["locked"][-1]), "grants": K["grants"], "keys_held_at_end": dict(zip(K["walkers"], K["held_at_end"])),
               "first_visits": K["visits"][:6]}, open("/home/claude/film/ep2/keys_and_doors.json", "w"), indent=1)
    for g in K["grants"]: print("%7.1f s  %s" % (g["t"], g["text"]))
    # checks
    V = K["visits"]; first_grant = min(g["t"] for g in K["grants"])
    assert all(v["opened"] is False for v in V if v["t0"] < first_grant), "no key before Ron's first grant: every door shut until then"
    assert all(g["by"] == "Ron Swansong" for g in K["grants"]), "only Ron grants"
    assert first_grant >= RS["sessions"][0]["t_unlock"], "no grant before the first lock is opened"
    assert K["opened"][-1] + K["locked"][-1] == len(V), "every visit is either opened or shut"
    assert K["keys_held"][-1].sum() == len(K["grants"]), "keys held equal grants given"
    for v in V:                                                                          # an opened door always has an earlier grant for its card
        if v["opened"]: assert any(g["walker"] == K["walkers"][v["walker"]] and g["card"] == v["card"] and g["t"] <= v["t0"] for g in K["grants"]), v
    try: CB.grant(CB.Walker("#x"), "knot", "someone unnamed"); raise SystemExit("an unnamed route was accepted")
    except ValueError: pass
    print("checks passed: %d door checks, %d opened, %d shut, %d keys given by Ron, first key at %.1f s" % (len(V), K["opened"][-1], K["locked"][-1], len(K["grants"]), first_grant))
