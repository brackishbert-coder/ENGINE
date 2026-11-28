# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The newcomer who opens locks (the package's move-in and lock game, carried over; project decisions D31, D45 to D50, C27 to C29).
He arrives halfway through the run, buys an empty lot at City Hall, his house goes up in five stages, and then he holds sessions: he walks to
the most uncertain worker and works the lock on the piece at the top of its queue by trying odd numbers from 3 up until one divides the lock's
number. The right factor opens the piece's interpretation. He is not one of the five workers. His name is project data, passed in."""
import math, random


def primes_between(lo, hi):
    out = []
    for n in range(max(2, lo), hi):
        if all(n % p for p in range(2, int(n ** 0.5) + 1)):
            out.append(n)
    return out


class Newcomer:
    def __init__(self, world, name, arrive_t, build_s=60.0, session_s=20.0):
        self.Wd = world; self.name = name; self.arrive_t = arrive_t; self.build_s = build_s; self.session_s = session_s
        r = world.r; self.lot = r.choice([i for i, p in enumerate(world.places) if p["kind"] == "empty"])
        self.state = "away"; self.x = self.y = None; self.node = None; self.route = []; self.goal = None; self.until = 0.0; self.target = None
        self.house_stage = 0; self.opened = 0; self.guesses = 0
        P = primes_between(101, 4000); self.lock = {}; self._primes = P
        for k in sorted(world.items):                                     # one toy lock per story piece: a product of two seed-chosen primes
            if world.items[k]["kind"] == "object":
                p, q = r.choice(P), r.choice(P); self.lock[k] = (p * q, min(p, q))

    def lock_of(self, k):
        """A piece's toy lock. Pieces made during the run (by combining) get theirs the first time they are met:
        two primes chosen by the seed and the piece's own name, by the same rule as the pieces present at the start."""
        if k not in self.lock:
            import zlib
            rr = random.Random(self.Wd.seed * 1000003 + zlib.crc32(str(k).encode("utf-8")))
            p, q = rr.choice(self._primes), rr.choice(self._primes); self.lock[k] = (p * q, min(p, q))
        return self.lock[k]

    def _go(self, pi):
        P = self.Wd.places[pi]; self.route = self.Wd.T.path(self.node, P["door"]) if self.node != P["door"] else [(P["dx"], P["dy"])]; self.goal = pi

    def _walk(self, dt, speed=55.0):
        d = speed * dt
        while d > 0 and self.route:
            tx, ty = self.route[0]; L = math.hypot(tx - self.x, ty - self.y)
            if L <= d:
                self.x, self.y = tx, ty; d -= L; self.route.pop(0)
            else:
                self.x += (tx - self.x) / L * d; self.y += (ty - self.y) / L * d; d = 0
        if not self.route and self.goal is not None:
            self.node = self.Wd.places[self.goal]["door"]; return True
        return False

    def step(self, t, dt):
        W = self.Wd
        if self.state == "away":
            if t < self.arrive_t:
                return
            port = W.names.index("Port") if "Port" in W.names else W.real[0]; P = W.places[port]
            self.x, self.y, self.node = P["dx"], P["dy"], P["door"]; self.state = "to_hall"; self._go(W.city_hall); W.log("newcomer arrives", who=self.name, place=W.names[port]); return
        if self.state == "to_hall" and self._walk(dt):
            W.log("deed bought", who=self.name, lot=self.lot, at=W.names[W.city_hall]); self.state = "to_lot"; self._go(self.lot); return
        if self.state == "to_lot" and self._walk(dt):
            self.state = "building"; self.until = t + self.build_s; return
        if self.state == "building":
            st = min(5, 1 + int(5 * (1 - (self.until - t) / self.build_s)))
            if st != self.house_stage:
                self.house_stage = st; W.log("house stage", who=self.name, stage=st)
            if t >= self.until:
                self.state = "seeking"; W.log("moved in", who=self.name)
            return
        if self.state == "seeking":
            if self.target is None:
                cand = [w for w in W.W if any(W.items[i]["kind"] == "object" and i not in W.opened for i in w.queue)]
                if not cand:
                    return
                self.target = max(cand, key=lambda w: (W.uncertainty(w)["total"], -w.i))     # the most uncertain worker
            b = self.target.bodies[0]
            if math.hypot(b.x - self.x, b.y - self.y) < 75:
                self.state = "session"; self.until = t + self.session_s; return
            if not self.route or self.goal != (b.goal if b.goal is not None else self.goal):
                tgt = b.goal if b.goal is not None else min(range(len(W.places)), key=lambda i: math.hypot(W.places[i]["dx"] - b.x, W.places[i]["dy"] - b.y))
                self._go(tgt)
            self._walk(dt); return
        if self.state == "session":
            b = self.target.bodies[0]; self.x += (b.x - self.x) * 0.2; self.y += (b.y - self.y) * 0.2
            if t >= self.until:
                w = self.target; piece = next((i for i in w.queue if W.items[i]["kind"] == "object" and i not in W.opened), None)
                if piece is not None:
                    n, f = self.lock_of(piece); g = (f - 3) // 2 + 1; self.guesses += g; self.opened += 1
                    W.open_interpretation(w, piece, by=self.name, lock=n, factor=f, guesses=g)
                self.target = None; self.state = "seeking"
