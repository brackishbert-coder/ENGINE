"""The simulation: mathematics first, then ink and sound.

State
-----
  phi[d]   phase of dimension d, a Kuramoto oscillator on a ring:
           dphi_d/dt = 2 pi f_d + K * sum over ring neighbours e of sin(phi_e - phi_d)
  u[d, k]  displacement of string point k (x_k in [0, 1]) in dimension d:
           u = A_d * sin(pi x) * sin(pi n_d x - phi_d)
  P, Q     an orthonormal pair of vectors in R^D: the 2-D view. The screen
           height of point k is wall_gain * P.u[:, k] / sqrt(sum A^2); without
           the gain it is never above 1 in size (Cauchy-Schwarz). Q.u is the depth, drawn as the
           dim second strand.

The view turns inside one coordinate plane (a, b) of R^D at a time, like a figure
turning in one plane of four-dimensional space.

Ratchet rules (the bench path is left out):
  - reach grows between hits: .84 + min(.77, (t - last) * (.24 + .21 * charge))
  - a wall strike is |height| * reach >= 1, at least (.44 - .17 * charge) s
    after the last one
  - a strike moves the ratchet one tooth, two when it is hard
  - after a strike the plane steps by 1 + (axis mod 2) and the view turns by
    sign * (.13 + .17 * charge)
  - a full ratchet latches the next bar line at least one beat away; the beat
    before it is a silence gate (The Rest)
  - at the release the plane jumps by 2 + axis, the view turns by
    sign * .70, and the spin gets a kick 4.8 + cap * .038 that decays by
    .987 per step
  - after a release, hits do not charge for release_beats beats
"""
import hashlib
import math
from itertools import combinations

import numpy as np


def rot_frame(F, a, b, ang):
    """Turn every row of F (the view vectors) inside coordinate plane (a, b)."""
    c, s = math.cos(ang), math.sin(ang)
    G = F.copy()
    G[:, a] = c * F[:, a] - s * F[:, b]
    G[:, b] = s * F[:, a] + c * F[:, b]
    return G


def simulate(cfg):
    D, K = cfg.dims, cfg.points
    hz = cfg.sim_hz
    dt = 1.0 / hz
    steps = int(round(cfg.seconds * hz))
    per_frame = hz * cfg.frame_ms // 1000
    beat, bar = cfg.beat, cfg.bar

    x = np.linspace(0.0, 1.0, K)
    env = np.sin(np.pi * x)
    A = np.array(cfg.amps, float)[:, None]
    n = np.array(cfg.modes, float)[:, None]
    w = 2 * np.pi * np.array(cfg.freqs_hz, float)
    norm = float(np.sqrt((A ** 2).sum()))
    planes = list(combinations(range(D), 2))
    NP = len(planes)

    rs = np.random.RandomState(cfg.projection_seed)
    F, _ = np.linalg.qr(rs.normal(size=(D, 2)))
    F = F.T.copy()                      # rows: P, Q
    phi = np.zeros(D)

    plane, speed, q, latch, drop, last = 0, 0.0, 0, None, -99.0, -99.0
    cycle, ax, sign = 0, 0, 1
    prev_h = None
    enabled_until = cfg.seconds - 2 * beat

    frames, strikes, drops, gates = [], [], [], []
    ctrl_t, ctrl_P, ctrl_Q, ctrl_phi, ctrl_cycle = [], [], [], [], []

    for i in range(steps):
        t = i * dt
        act = int(t // cfg.act_seconds)
        cap = int(cfg.capacities[act % len(cfg.capacities)])

        # ---- release ---------------------------------------------------
        if latch is not None and t >= latch - 1e-9:
            drop = latch
            new = (plane + 2 + ax) % NP
            if new == plane:
                new = (plane + 3) % NP
            drops.append({"t": round(drop, 6), "bar": int(round(drop / bar)), "act": act, "cap": cap,
                          "plane_from": list(planes[plane]), "plane_to": list(planes[new]),
                          "cycle": cycle + 1})
            plane = new
            F = rot_frame(F, *planes[plane], sign * 0.70)
            speed = 4.8 + cap * 0.038
            q, latch = 0, None
            cycle += 1

        charge = 1.0 if latch is not None else min(1.0, q / cap)
        speed *= 0.987
        drive = cfg.base_spin + 1.9 * charge ** 2 + speed

        # ---- oscillators and view ---------------------------------------
        coup = np.sin(np.roll(phi, 1) - phi) + np.sin(np.roll(phi, -1) - phi)
        phi = phi + dt * (w + cfg.coupling * coup)
        F = rot_frame(F, *planes[plane], drive * dt)

        u = A * env[None, :] * np.sin(np.pi * n * x[None, :] - phi[:, None])
        h = cfg.wall_gain * (F[0] @ u) / norm   # screen height, |h| <= wall_gain
        g = F[1] @ u / norm                 # depth strand

        reach = 0.84 + min(0.77, max(0.0, t - last) * (0.24 + 0.21 * charge))
        test = h * reach
        k = int(np.argmax(np.abs(test)))
        peak = abs(test[k])
        if peak >= 1 and t - last > (cfg.refractory_s - 0.17 * charge):
            last = t
            contrib = np.abs(F[0] * u[:, k])
            ax = int(np.argmax(contrib))
            sign = 1 if h[k] > 0 else -1
            severity = 0.0 if prev_h is None else abs(h[k] - prev_h[k]) * hz * reach
            teeth = 2 if severity > cfg.two_teeth_severity else 1
            charging = t < enabled_until and latch is None and (t - drop) > cfg.release_beats * beat
            if charging:
                q = min(cap, q + teeth)
            strikes.append({"t": round(t, 6), "x": round(float(x[k]), 6), "k": k, "sign": sign, "dim": ax,
                            "severity": round(severity, 4), "teeth": teeth, "charging": bool(charging),
                            "q": q, "cap": cap})
            if charging and q >= cap:
                latch = math.ceil((t + beat) / bar - 1e-9) * bar
                if latch < cfg.seconds:
                    gates.append({"start": round(latch - beat, 6), "end": round(latch, 6)})
                else:
                    latch = None          # would land after the end: never released
            plane = (plane + 1 + ax % 2) % NP
            F = rot_frame(F, *planes[plane], sign * (0.13 + 0.17 * charge))
            # keep the frame orthonormal against rounding drift
            Qm, _ = np.linalg.qr(F.T)
            F = (Qm.T * np.sign(np.diag(Qm.T @ F.T))[:, None])

        prev_h = h
        ctrl_t.append(t); ctrl_P.append(F[0].copy()); ctrl_Q.append(F[1].copy())
        ctrl_phi.append(phi.copy()); ctrl_cycle.append(cycle)

        if i % per_frame == 0:
            reach_now = 0.84 + min(0.77, max(0.0, t - last) * (0.24 + 0.21 * charge))
            shown = h * reach_now
            shown = shown / max(1.0, float(np.abs(shown).max()))
            gshown = g / max(1.0, float(np.abs(g).max()))
            in_gate = any(gt["start"] <= t < gt["end"] for gt in gates)
            frames.append({"t": t, "h": shown, "g": gshown, "plane": planes[plane], "q": q, "cap": cap,
                           "latched": latch is not None, "gate": in_gate, "cycle": cycle,
                           "phi": phi.copy(), "P": F[0].copy()})

    ctrl = {"t": np.array(ctrl_t), "P": np.array(ctrl_P), "Q": np.array(ctrl_Q),
            "phi": np.array(ctrl_phi), "cycle": np.array(ctrl_cycle)}
    return {"frames": frames, "strikes": strikes, "drops": drops, "gates": gates, "ctrl": ctrl,
            "x": x, "planes": planes}


def fingerprint(sim):
    """A hash of every event and every frame height: equal runs give equal hashes."""
    hsh = hashlib.sha256()
    hsh.update(repr((sim["strikes"], sim["drops"], sim["gates"])).encode())
    for f in sim["frames"]:
        hsh.update(np.round(f["h"], 9).tobytes())
    return hsh.hexdigest()
