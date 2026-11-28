# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""H.264 encoder with motion: P macroblocks that copy a moved piece of the previous picture.

Each 16x16 block of a P picture is coded one of three ways:
  skip     the block is the previous picture moved by the predicted motion (almost free)
  moved    the block is the previous picture moved by a whole number of pixels (a few bits)
  raw      the block is stored as it is (I_PCM), exactly as the older encoder did
No transform or residual is coded. A block is allowed to be moved or skipped only when the copy is close to
the real block: mean absolute error within `tolerance` and no single sample off by more than `max_error`.
With tolerance 0 only exact copies are used, so the result is lossless against the YUV 4:2:0 source.
The encoder keeps its own reconstruction as the next reference, so errors never pile up.
Needs numpy. Pictures are 8-bit YUV 4:2:0, Baseline profile, CAVLC, one reference picture.
"""
from __future__ import annotations

import struct

import numpy as np

from .h264_encoder import BitWriter, H264Encoder, nal

PAD_Y = 32
PAD_C = 16


def rgb_to_yuv420_np(rgb: bytes, width: int, height: int):
    """Same numbers as h264_encoder.rgb_to_yuv420, computed with numpy. Returns uint8 planes and padded size."""
    if len(rgb) != width * height * 3:
        raise ValueError("RGB byte count must equal width*height*3")
    w, h = (width + 15) & ~15, (height + 15) & ~15
    a = np.frombuffer(rgb, np.uint8).reshape(height, width, 3).astype(np.int32)
    a = np.pad(a, ((0, h - height), (0, w - width), (0, 0)), mode="edge")
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    y = np.clip(((66 * r + 129 * g + 25 * b + 128) >> 8) + 16, 0, 255).astype(np.uint8)
    s = a[0::2, 0::2] + a[0::2, 1::2] + a[1::2, 0::2] + a[1::2, 1::2]
    s = (s + 2) // 4
    r, g, b = s[..., 0], s[..., 1], s[..., 2]
    cb = np.clip(((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128, 0, 255).astype(np.uint8)
    cr = np.clip(((112 * r - 94 * g - 18 * b + 128) >> 8) + 128, 0, 255).astype(np.uint8)
    return y, cb, cr, w, h


class _Phases:
    """ph[fy][fx] of a padded luma plane, with the quarter-sample ones made only when one is asked for.

    An encoder searching whole samples only (subpel off) reads ph[0][0] and nothing else, and ph[0][0] is
    the plane itself. Building the other fifteen means several six-tap passes over the whole picture, which
    at a film's size is a large part of a frame's work, so they wait until something wants them."""

    __slots__ = ("_padded", "_whole", "_all")

    def __init__(self, padded):
        self._padded = padded
        self._whole = padded.astype(np.int32)
        self._all = None

    def every(self):
        if self._all is None:
            self._all = _luma_phases_all(self._padded)
        return self._all

    def __getitem__(self, fy):
        return _PhaseRow(self, fy)

    def __len__(self):
        return 4


class _PhaseRow:
    __slots__ = ("_owner", "_fy")

    def __init__(self, owner, fy):
        self._owner, self._fy = owner, fy

    def __getitem__(self, fx):
        if self._fy == 0 and fx == 0:
            return self._owner._whole
        return self._owner.every()[self._fy][fx]

    def __len__(self):
        return 4


def luma_phases(P):
    """The 16 quarter-pel versions of a padded luma plane, as H.264 defines them (clause 8.4.2.2.1).
    ph[fy][fx][y, x] is the sample at (x + fx/4, y + fy/4). The quarter-sample planes are worked out when
    first read, so an encoder that only moves by whole samples does not pay for them."""
    return _Phases(P)


def _luma_phases_all(P):
    P = P.astype(np.int32)
    Hp, Wp = P.shape
    Q = np.pad(P, 3, mode="edge")

    def f6(a, b, c, d, e, f):
        return a - 5 * b + 20 * c + 20 * d - 5 * e + f

    cols = [Q[:, 1 + k:1 + k + Wp] for k in range(6)]                 # horizontal taps x-2 .. x+3 on every row
    b1 = f6(*cols)                                            # shape (Hp+6, Wp)
    rows = [Q[1 + k:1 + k + Hp, :] for k in range(6)]                 # vertical taps y-2 .. y+3 on every column
    h1 = f6(*rows)                                            # shape (Hp, Wp+6)
    rb = [b1[1 + k:1 + k + Hp, :] for k in range(6)]
    j1 = f6(*rb)
    clip = lambda a: np.clip(a, 0, 255)
    G = P
    Hh = Q[3:3 + Hp, 4:4 + Wp]
    M = Q[4:4 + Hp, 3:3 + Wp]
    b = clip((b1[3:3 + Hp] + 16) >> 5)
    h = clip((h1[:, 3:3 + Wp] + 16) >> 5)
    m = clip((h1[:, 4:4 + Wp] + 16) >> 5)
    sx = clip((b1[4:4 + Hp] + 16) >> 5)
    j = clip((j1 + 512) >> 10)
    av = lambda u, v: (u + v + 1) >> 1
    ph = [[None] * 4 for _ in range(4)]
    ph[0][0] = G
    ph[0][1] = av(G, b); ph[0][2] = b; ph[0][3] = av(Hh, b)
    ph[1][0] = av(G, h); ph[1][1] = av(b, h); ph[1][2] = av(b, j); ph[1][3] = av(b, m)
    ph[2][0] = h; ph[2][1] = av(h, j); ph[2][2] = j; ph[2][3] = av(j, m)
    ph[3][0] = av(M, h); ph[3][1] = av(h, sx); ph[3][2] = av(j, sx); ph[3][3] = av(m, sx)
    return ph


def _median3(a, b, c):
    return max(min(a, b), min(max(a, b), c))


class MotionEncoder(H264Encoder):
    """Stateful encoder: an IDR every `keyframe_interval` pictures, motion-copy P pictures between."""

    def __init__(self, width: int, height: int, fps: int = 30, keyframe_interval: int = 120,
                 tolerance: float = 0.0, max_error: int | None = None, search: int = 24):
        super().__init__(width, height, fps)
        if not isinstance(keyframe_interval, int) or not 1 <= keyframe_interval <= 100000:
            raise ValueError("keyframe_interval out of range")
        if tolerance < 0:
            raise ValueError("tolerance cannot be negative")
        if not 0 <= search <= PAD_Y - 8:
            raise ValueError("search must be between 0 and 24")
        self.keyframe_interval = keyframe_interval
        self.tolerance = float(tolerance)
        self.max_error = int(max_error) if max_error is not None else (0 if tolerance == 0 else 40)
        self.search = search
        self.reference = None          # (y, cb, cr) reconstruction as uint8 arrays
        self.prev_mv = None
        self.next_index = 0
        self.stats = {"skip": 0, "moved": 0, "raw": 0}

    # -------------------------------------------------------------- one picture
    def encode_frame(self, rgb: bytes):
        y, cb, cr, _, _ = rgb_to_yuv420_np(rgb, self.width, self.height)
        index = self.next_index
        key = index % self.keyframe_interval == 0
        if key:
            data = self.encode_yuv420(y.tobytes(), cb.tobytes(), cr.tobytes(), index)
            self.reference = (y, cb, cr); self.last_key = index
            self.prev_mv = None
        else:
            data, self.reference = self._encode_p(y, cb, cr, index - self.last_key)   # frame_num counts from the last keyframe
        self.next_index += 1
        return data, key

    # -------------------------------------------------------------- motion helpers
    def _global_candidates(self, y):
        """Best whole-picture shifts, found on a quarter-size copy. Returns up to two (dx, dy) in pixels."""
        r = self.search
        if r == 0:
            return []
        ref = self.reference[0]
        small = y[::4, ::4].astype(np.int16)
        sref = ref[::4, ::4].astype(np.int16)
        R = r // 4
        pad = np.pad(sref, R, mode="edge")
        h, w = small.shape
        scores = []
        for dy in range(-R, R + 1):
            for dx in range(-R, R + 1):
                blk = pad[R + dy:R + dy + h, R + dx:R + dx + w]
                scores.append((int(np.abs(small - blk).sum()), dx, dy))
        scores.sort()
        out = []
        full = y.astype(np.int16)
        H, W = y.shape
        for _, dx, dy in scores[:2]:
            best = None
            for fy in range(dy * 4 - 3, dy * 4 + 4):          # whole pixels first
                for fx in range(dx * 4 - 3, dx * 4 + 4):
                    if abs(fx) > r or abs(fy) > r:
                        continue
                    sc = int(np.abs(full - self._luma_at(0, 0, H, W, fx * 4, fy * 4)).sum())
                    if best is None or sc < best[0]:
                        best = (sc, fx * 4, fy * 4)
            if not best:
                continue
            cx, cy = best[1], best[2]
            for qy in range(cy - 3, cy + 4):                  # then quarter pixels
                for qx in range(cx - 3, cx + 4):
                    if abs(qx) > 4 * r or abs(qy) > 4 * r:
                        continue
                    sc = int(np.abs(full - self._luma_at(0, 0, H, W, qx, qy)).sum())
                    if sc < best[0]:
                        best = (sc, qx, qy)
            out.append((best[1], best[2]))
        return out

    def _luma_at(self, x0, y0, h, w, qx, qy):
        """h x w luma block at (x0, y0) moved by (qx, qy) quarter pixels, as int16."""
        plane = self._ph[qy & 3][qx & 3]
        ys, xs = PAD_Y + y0 + (qy >> 2), PAD_Y + x0 + (qx >> 2)
        return plane[ys:ys + h, xs:xs + w].astype(np.int16)

    @staticmethod
    def _chroma_pred(cpad, cx, cy, mvx, mvy):
        """Chroma 8x8 block from the padded plane; mv in luma quarter-pel units = chroma eighth-pel."""
        xi, xf = mvx >> 3, mvx & 7
        yi, yf = mvy >> 3, mvy & 7
        x0, y0 = PAD_C + cx + xi, PAD_C + cy + yi
        A = cpad[y0:y0 + 8, x0:x0 + 8].astype(np.int32)
        if xf == 0 and yf == 0:
            return A
        B = cpad[y0:y0 + 8, x0 + 1:x0 + 9].astype(np.int32)
        C = cpad[y0 + 1:y0 + 9, x0:x0 + 8].astype(np.int32)
        D = cpad[y0 + 1:y0 + 9, x0 + 1:x0 + 9].astype(np.int32)
        return ((8 - xf) * (8 - yf) * A + xf * (8 - yf) * B + (8 - xf) * yf * C + xf * yf * D + 32) >> 6

    # -------------------------------------------------------------- a P picture
    def _encode_p(self, y, cb, cr, frame_number):
        ry, rcb, rcr = self.reference
        self._ypad = np.pad(ry, PAD_Y, mode="edge")
        self._ph = luma_phases(self._ypad)
        cbpad = np.pad(rcb, PAD_C, mode="edge")
        crpad = np.pad(rcr, PAD_C, mode="edge")
        H, W = y.shape
        mbw, mbh = W // 16, H // 16
        tol, maxerr = self.tolerance, self.max_error
        r = self.search
        new_y, new_cb, new_cr = ry.copy(), rcb.copy(), rcr.copy()
        glob = self._global_candidates(y)
        mvinfo = [[None] * mbw for _ in range(mbh)]     # (ref, mvx, mvy) in quarter pel, ref -1 for raw blocks
        prev = self.prev_mv
        cur_mv = [[(0, 0)] * mbw for _ in range(mbh)]

        b = BitWriter()
        b.ue(0); b.ue(0); b.ue(0)
        b.bits(frame_number % 16, 4)
        b.bit(0); b.bit(0); b.bit(0)
        b.se(0)
        b.ue(1)
        run = 0

        def info(mx, my):
            if mx < 0 or my < 0 or mx >= mbw or my >= mbh:
                return None
            return mvinfo[my][mx]

        for my in range(mbh):
            for mx in range(mbw):
                A, B = info(mx - 1, my), info(mx, my - 1)
                C = info(mx + 1, my - 1)
                if C is None:
                    C = info(mx - 1, my - 1)
                # motion vector predictor
                ia, ib, ic = A, B, C
                if ib is None and ic is None and ia is not None:
                    ib = ic = ia
                cand = [(i[0], i[1], i[2]) if i is not None else (-1, 0, 0) for i in (ia, ib, ic)]
                same = [c for c in cand if c[0] == 0]
                if len(same) == 1:
                    pmv = (same[0][1], same[0][2])
                else:
                    pmv = (_median3(cand[0][1], cand[1][1], cand[2][1]), _median3(cand[0][2], cand[1][2], cand[2][2]))
                # skip vector
                if A is None or B is None or (A[0] == 0 and A[1] == 0 and A[2] == 0) or \
                        (B[0] == 0 and B[1] == 0 and B[2] == 0):
                    skipmv = (0, 0)
                else:
                    skipmv = pmv
                x0, y0 = mx * 16, my * 16
                src = y[y0:y0 + 16, x0:x0 + 16].astype(np.int16)
                scb = cb[y0 // 2:y0 // 2 + 8, x0 // 2:x0 // 2 + 8].astype(np.int16)
                scr = cr[y0 // 2:y0 // 2 + 8, x0 // 2:x0 // 2 + 8].astype(np.int16)
                # candidates in quarter-pel (quarter-pel units)
                cands = [skipmv, pmv, (0, 0)]
                for g in glob:
                    cands.append((g[0], g[1]))
                for nb in (A, B, C):
                    if nb is not None and nb[0] == 0:
                        cands.append((nb[1], nb[2]))
                if prev is not None:
                    cands.append(prev[my][mx])
                seen = set()
                best = None
                lowest = None           # the candidate with the smallest luma error, even if it failed

                def attempt(cmv):
                    nonlocal best, lowest
                    if cmv in seen:
                        return
                    seen.add(cmv)
                    px, py = cmv
                    if abs(px) > 4 * r or abs(py) > 4 * r:
                        return
                    blk = self._luma_at(x0, y0, 16, 16, px, py)
                    d = np.abs(src - blk)
                    mean = float(d.mean())
                    if lowest is None or mean < lowest[0]:
                        lowest = (mean, cmv)
                    if mean > tol or int(d.max()) > maxerr:
                        return
                    pc = self._chroma_pred(cbpad, x0 // 2, y0 // 2, px, py)
                    pr = self._chroma_pred(crpad, x0 // 2, y0 // 2, px, py)
                    dc = np.abs(scb - pc)
                    dr = np.abs(scr - pr)
                    if dc.mean() > tol or dr.mean() > tol or int(dc.max()) > maxerr or int(dr.max()) > maxerr:
                        return
                    is_skip = cmv == skipmv
                    bits = 0 if is_skip else 6 + 2 * (abs(px - pmv[0]).bit_length() + abs(py - pmv[1]).bit_length())
                    score = (mean + float(dc.mean()) + float(dr.mean())) * 8.0 + bits * 0.4
                    if best is None or score < best[0]:
                        best = (score, cmv, is_skip, blk, pc, pr)

                for cmv in cands:
                    attempt(cmv)
                if best is None and lowest is not None and r:
                    cx, cy = lowest[1]
                    for ddy in (-2, -1, 0, 1, 2):
                        for ddx in (-2, -1, 0, 1, 2):
                            attempt((cx + ddx, cy + ddy))
                if best is None:
                    # raw block
                    b.ue(run)
                    run = 0
                    b.ue(30)
                    b.align_zero()
                    for dy in range(16):
                        b.raw(y[y0 + dy, x0:x0 + 16].tobytes())
                    for plane in (cb, cr):
                        for dy in range(8):
                            b.raw(plane[y0 // 2 + dy, x0 // 2:x0 // 2 + 8].tobytes())
                    new_y[y0:y0 + 16, x0:x0 + 16] = y[y0:y0 + 16, x0:x0 + 16]
                    new_cb[y0 // 2:y0 // 2 + 8, x0 // 2:x0 // 2 + 8] = cb[y0 // 2:y0 // 2 + 8, x0 // 2:x0 // 2 + 8]
                    new_cr[y0 // 2:y0 // 2 + 8, x0 // 2:x0 // 2 + 8] = cr[y0 // 2:y0 // 2 + 8, x0 // 2:x0 // 2 + 8]
                    mvinfo[my][mx] = (-1, 0, 0)
                    cur_mv[my][mx] = (0, 0)
                    self.stats["raw"] += 1
                    continue
                _, cmv, is_skip, blk, pc, pr = best
                new_y[y0:y0 + 16, x0:x0 + 16] = blk.astype(np.uint8)
                new_cb[y0 // 2:y0 // 2 + 8, x0 // 2:x0 // 2 + 8] = pc.astype(np.uint8)
                new_cr[y0 // 2:y0 // 2 + 8, x0 // 2:x0 // 2 + 8] = pr.astype(np.uint8)
                mvinfo[my][mx] = (0, cmv[0], cmv[1])
                cur_mv[my][mx] = cmv
                if is_skip:
                    run += 1
                    self.stats["skip"] += 1
                else:
                    b.ue(run)
                    run = 0
                    b.ue(0)                      # P_L0_16x16
                    b.se(cmv[0] - pmv[0])
                    b.se(cmv[1] - pmv[1])
                    b.ue(0)                      # coded_block_pattern 0 (inter)
                    self.stats["moved"] += 1
        if run:
            b.ue(run)
        b.trailing()
        payload = nal(0x41, b.bytes())
        self.prev_mv = cur_mv
        return struct.pack(">I", len(payload)) + payload, (new_y, new_cb, new_cr)
