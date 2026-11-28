# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Draw a figure from what was measured, not from the pixels.

For every part of every character the reader keeps numbers: how long it is along its long axis and how wide across, which way
it points, which end is heavier, how much of its hull it fills, how ragged its edge is, how much it curves, and, for a thin
mark that goes round, how much of a circle is there. This module turns those numbers into a new shape:

    ragged, hollow patch        a lobed shape (as many lobes as the edge's roughness says)
    long narrow patch           a pointed leaf along its axis
    heavy at one end            a teardrop toward the heavy end
    patch that fills its box    a rounded rectangle
    any other patch             an ellipse with the measured axes, scaled to the measured area
    thin mark that goes round   an arc of a circle of the measured radius, covering the measured share of the circle
    other thin mark             a curve of the measured length and bend

The original outline is never used. Two patches with the same numbers give the same shape, and the shape is the interpretation:
the picture says "a long thin thing bending to the left, heavy at the top", and this draws one.
"""
from __future__ import annotations
import math
import numpy as np


def _rot(pts, ang, cx, cy):
    c, s = math.cos(ang), math.sin(ang)
    return np.column_stack([cx + pts[:, 0] * c - pts[:, 1] * s, cy + pts[:, 0] * s + pts[:, 1] * c])


def _fill_shape(part, rng):
    sh = part["shape"]; a = max(3.0, sh["major"]); b = max(2.0, sh["minor"]); area = float(part["area"])
    f = math.sqrt(area / (math.pi * a * b)); f = min(1.15, max(0.55, f))
    th = np.linspace(0, 2 * math.pi, 40, endpoint=False)
    r = np.ones_like(th)
    if sh["roughness"] > 6.0 and sh["solidity"] < 0.5:                             # ragged, hollow edge: lobes
        k = int(min(6, max(3, round(sh["roughness"] / 3.0)))); ph = rng.uniform(0, 2 * math.pi)
        r = 1.0 + 0.22 * np.cos(k * th + ph)
        kind = f"lobed({k})"
    elif sh["elong"] > 2.4:                                                         # long narrow: a leaf, pointed at both ends
        r = np.where(np.abs(np.cos(th)) > 0.5, 1.0 + 0.12 * np.abs(np.cos(th)), 1.0)
        kind = "leaf"
    else:
        kind = "ellipse"
    expo = 2.0 + 5.0 * min(1.0, max(0.0, (sh.get("rect", 0.785) - 0.72) / 0.2))      # a patch that fills its box is a rounded rectangle
    if kind == "ellipse" and expo > 2.4:
        c_, s_ = np.cos(th), np.sin(th); r = (np.abs(c_) ** expo + np.abs(s_) ** expo) ** (-1.0 / expo); kind = "rounded box"
    x = a * f * r * np.cos(th); y = b * f * r * np.sin(th)
    if kind == "leaf":
        x = x * 1.12; y = y * (0.6 + 0.4 * np.cos(th) ** 2) * 1.0
    if abs(sh["skew"]) > 0.35:                                                      # heavy at one end: a teardrop toward it
        lean = max(-1.0, min(1.0, sh["skew"])) * -0.35
        y = y * (1.0 + lean * x / (a * f + 1e-9))
        kind = "teardrop"
    pts = _rot(np.column_stack([x, y]), sh["angle"], part["centroid"][0], part["centroid"][1])
    return "fill", pts, kind


def _line_shape(part, rng):
    sh = part["shape"]; cx, cy = part["centroid"]
    if sh["ringness"] < 0.36 and sh["arc"] >= 0.5 and sh["elong"] < 2.2 and sh["radius"] > 12:    # a thing that goes round
        occ = sh["occupied"]; n = len(occ)
        gaps = [i for i in range(n) if not occ[i]]
        if gaps:                                                                    # start just after the biggest gap, run the occupied way round
            best = max(range(n), key=lambda s: sum(1 for j in range(n) if not occ[(s + j) % n]) if not occ[s] and occ[(s - 1) % n] else -1)
            start = best; length = 0
            while length < n and not occ[(start + length) % n]:
                length += 1
            run = n - length
            a0 = ((start + length) % n) / n * 2 * math.pi - math.pi; a1 = a0 + run / n * 2 * math.pi
        else:
            a0, a1 = -math.pi, math.pi
        th = np.linspace(a0, a1, 40); R = sh["radius"]
        pts = np.column_stack([cx + R * np.cos(th), cy + R * np.sin(th)])
        return "line", pts, "arc"
    L = max(6.0, sh["length"]); s = np.linspace(-1, 1, 24)
    u = s * L / 2; v = sh["bend"] * 3 * s * s - sh["bend"]
    pts = _rot(np.column_stack([u, v]), sh["angle"], cx, cy)
    return "line", pts, "curve"


def figure_part(part, seed=1):
    """One part into a new shape: ('fill' or 'line', points as an array in the page's pixels, name of the shape)."""
    rng = np.random.default_rng(seed * 7919 + part["id"])
    if part["kind"] == "fill":
        return _fill_shape(part, rng)
    return _line_shape(part, rng)
