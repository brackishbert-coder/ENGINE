# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The glyph: one mark, three readers, and the rule that adds new engines.

Symbols
  K_n      the mark: here, one deterministic run of the wave engine
  R_i      readers, i = 1..3: anger, love, fear
  L_i(n)   reader i's reading at step n (one step = one bar of the run)
  Omega_n  candidate space: the engines
  S_n      fit set: { s in Omega_n : R_i(s) = L_i(n) for all i }
  If S_n is empty, record the mismatch as new ink a_n:  K_(n+1) = K_n with a_n added.
  Then choose the update:
    A  expand candidates:   Omega_(n+1) = Omega_n with a_n added (the new mark becomes an engine)
    B  update the readings: L_i(n+1) = R_i(K_(n+1)) (readers read the mark with its new ink)
    C  continue for as long as the run goes

The rule, in words
  If an engine's key fits all three readings, that engine plays.
  If no engine fits and love is present, the mismatch becomes a new engine.
  If no engine fits and love is absent, the bar is a gap: anger and fear are left behind.

What each reader reads, all from the same run:
  anger  force and boundary: charging crests, two-tooth hits and silence gates in the bar, counted.
         Anger reads when the count is at or above the run's median plus one half (and at least 1).
  love   hold and return: the dimensions' phases agreeing (order r = |mean of e^(i phi_d)|), at or above
         the threshold. Each new engine lowers the love threshold a little, so love includes more.
  fear   tension and hiding: the share of the wave's energy in the depth strand, at or above the
         threshold, or a full ratchet waiting at the edge.
"""
from dataclasses import dataclass, field
import numpy as np

NAMES = {(1, 0, 0): "anger engine", (0, 1, 0): "love engine", (0, 0, 1): "fear engine"}
TRANSMUTED = {(1, 1, 0): "anger and love, transmuted", (0, 1, 1): "love and fear, transmuted",
              (1, 1, 1): "all three, transmuted"}
GAPS = {(1, 0, 1): "anger and fear, left behind", (0, 0, 0): "empty"}


@dataclass
class Rules:
    expand: bool = True          # A
    update_readings: bool = True  # B
    continue_: bool = True       # C
    love_relax: float = 0.97     # B: each new mark lowers love's threshold by this factor (love includes more)


@dataclass
class Engine:
    triple: tuple
    name: str
    born_bar: int
    transmuted: bool
    uses: int = 0


def raw_levels(sim, cfg, bar_s):
    """per bar: anger count, love order, fear depth share and latch flag, from one run"""
    nb = int(cfg.seconds // bar_s)
    c = sim["ctrl"]
    t = c["t"]
    r = np.abs(np.exp(1j * c["phi"]).mean(1))
    ft = np.array([f["t"] for f in sim["frames"]])
    hh = np.array([np.mean(f["h"] ** 2) for f in sim["frames"]])
    gg = np.array([np.mean(f["g"] ** 2) for f in sim["frames"]])
    lat = np.array([bool(f["latched"]) for f in sim["frames"]])
    out = []
    for b in range(nb):
        a, z = b * bar_s, (b + 1) * bar_s
        strikes = [s for s in sim["strikes"] if a <= s["t"] < z]
        anger = sum(1 for s in strikes if s["charging"]) + sum(1 for s in strikes if s["teeth"] == 2) \
            + sum(1 for g in sim["gates"] if a <= g["start"] < z)
        m = (t >= a) & (t < z)
        love = float(r[m].mean())
        fm = (ft >= a) & (ft < z)
        fear = float(gg[fm].mean() / (hh[fm].mean() + gg[fm].mean() + 1e-12))
        out.append({"bar": b, "t": a, "anger": anger, "love": love, "fear": fear, "latched": bool(lat[fm].any())})
    return out


def run_glyph(levels, rules=Rules()):
    anger_th = max(1.0, float(np.median([L["anger"] for L in levels])) + 0.5)   # above the run's typical force
    love_th = float(np.median([L["love"] for L in levels]))
    fear_th = float(np.median([L["fear"] for L in levels]))
    omega = [Engine(k, v, -1, False) for k, v in NAMES.items()]
    ledger = []
    for L in levels:
        obs = (int(L["anger"] >= anger_th), int(L["love"] >= love_th), int(L["fear"] >= fear_th or L["latched"]))
        fit = [e for e in omega if e.triple == obs]
        ev = {"bar": L["bar"], "t": L["t"], "obs": obs, "anger_threshold": anger_th, "love_threshold": love_th, "fear_threshold": fear_th,
              "levels": {"anger": L["anger"], "love": L["love"], "fear": L["fear"]}}
        if fit:
            fit[0].uses += 1
            ev.update(kind="fit", engine=fit[0].name, transmuted=fit[0].transmuted)
        elif obs[1] == 1:                       # love is present: the mismatch becomes new ink
            name = TRANSMUTED.get(obs, f"new engine {obs}")
            ev.update(kind="new mark", engine=name, transmuted=True)
            if rules.expand:
                e = Engine(obs, name, L["bar"], True, uses=1)
                omega.append(e)
            if rules.update_readings:
                love_th *= rules.love_relax
        else:                                   # no love: a gap, anger and fear left behind
            ev.update(kind="gap", engine=GAPS.get(obs, "a gap"), transmuted=False)
        ledger.append(ev)
        if not rules.continue_ and ev["kind"] == "new mark":
            break
    return omega, ledger
