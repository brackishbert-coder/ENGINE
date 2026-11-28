# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The engine's compressing H.264 encoder (Baseline profile, CAVLC). Owner D66: the engine's own encoder must genuinely compress.

What it does, all in the engine (numpy and the standard library; no outside codec):
  * keyframes (IDR) are I_PCM, as before: every sample sent as it is, so a keyframe is exact;
  * every other picture is predicted from the one before (one reference picture, motion zero). For each 16x16 block the
    difference from the previous reconstruction goes through the standard's 4x4 integer transform, is quantized at a fixed
    quantizer (QP), and is written with CAVLC, the standard's context-adaptive variable length codes (cavlc_tables.py);
  * a block whose coded difference is nothing is skipped (P_Skip); unchanged regions cost almost nothing;
  * the encoder rebuilds each picture exactly as a decoder will (the same integer inverse transform and scaling), and predicts
    the next picture from that rebuild, so nothing drifts however long the film;
  * frame_num counts from the last keyframe (the old encoders counted from the start of the film, which made decoders see two
    reference pictures where the stream declared one).

The transform, quantization, scan and code construction follow ITU-T Recommendation H.264 clauses 8.5 and 9.2 (flat scaling, 4:2:0).
"""
from __future__ import annotations
import struct
import numpy as np

from .h264_encoder import H264Encoder, nal
from .h264_motion import rgb_to_yuv420_np
from . import cavlc_tables as T

# -------------------------------------------------------------------------------------------------- the transform and the quantizer
CF = np.array([[1, 1, 1, 1], [2, 1, -1, -2], [1, -1, -1, 1], [1, -2, 2, -1]], np.int64)
POS_CLASS = np.array([[0, 2, 0, 2], [2, 1, 2, 1], [0, 2, 0, 2], [2, 1, 2, 1]])          # (even, even) -> 0, (odd, odd) -> 1, else 2
MF = np.array([[13107, 5243, 8066], [11916, 4660, 7490], [10082, 4194, 6554], [9362, 3647, 5825], [8192, 3355, 5243], [7282, 2893, 4559]], np.int64)
V = np.array([[10, 16, 13], [11, 18, 14], [13, 20, 16], [14, 23, 18], [16, 25, 20], [18, 29, 23]], np.int64)
QPC = list(range(30)) + [29, 30, 31, 32, 32, 33, 34, 34, 35, 35, 36, 36, 37, 37, 37, 38, 38, 38, 39, 39, 39, 39]
ZIGZAG = [0, 1, 4, 8, 5, 2, 3, 6, 9, 12, 13, 10, 7, 11, 14, 15]                        # scan position -> raster index (row * 4 + column)
CBP_TO_CODE = {cbp: code for code, cbp in enumerate(T.GOLOMB_TO_INTER_CBP)}
RUN_SCORE = np.array([3, 2, 2, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], np.int64)   # worth of a lone +-1 by the zeros run before it


def decimate_score(z, start=0):
    """per block: how much its coefficients are worth sending (x264's decimation rule). z: (..., 4, 4). A block with any
    value beyond +-1 is always worth it (score 99); otherwise each +-1 scores by the run of zeros before it in scan order."""
    flat = z.reshape(z.shape[:-2] + (16,))[..., ZIGZAG][..., start:]
    a = np.abs(flat); nz = a > 0
    big = (a > 1).any(-1)
    idx = np.arange(flat.shape[-1])
    last = np.where(nz, idx, -1)
    prev = np.maximum.accumulate(np.concatenate([np.full(last.shape[:-1] + (1,), -1), last[..., :-1]], -1), axis=-1)
    run = np.clip(idx - prev - 1, 0, 16)
    score = (RUN_SCORE[run] * nz).sum(-1)
    return np.where(big, 99, score)


def blocks4(plane):
    """(H, W) -> (H/4, W/4, 4, 4)"""
    H, W = plane.shape
    return plane.reshape(H // 4, 4, W // 4, 4).swapaxes(1, 2)


def unblocks4(b):
    h, w = b.shape[:2]
    return b.swapaxes(1, 2).reshape(h * 4, w * 4)


def forward(x):
    """core 4x4 forward transform of every block: W = CF X CF^T"""
    return CF @ x @ CF.T


def quantize(w, qp, intra=False):
    mf = MF[qp % 6][POS_CLASS]; qbits = 15 + qp // 6; f = (1 << qbits) // (3 if intra else 6)
    return np.sign(w) * ((np.abs(w) * mf + f) >> qbits)


def dequantize(z, qp):
    return (z * V[qp % 6][POS_CLASS]) << (qp // 6)


def inverse(d):
    """the decoder's inverse 4x4 transform (clause 8.5.12.2), on every block; returns the residual (+32 >> 6 done)"""
    d = d.astype(np.int64)

    def one_d(a, axis):
        a0, a1, a2, a3 = (np.take(a, i, axis=axis) for i in range(4))
        e0 = a0 + a2; e1 = a0 - a2; e2 = (a1 >> 1) - a3; e3 = a1 + (a3 >> 1)
        return np.stack([e0 + e3, e1 + e2, e1 - e2, e0 - e3], axis=axis)
    h = one_d(d, -1)          # each row (horizontal)
    g = one_d(h, -2)          # then each column (vertical)
    return (g + 32) >> 6


# -------------------------------------------------------------------------------------------------- bits
class Bits:
    """bits gathered as text '0'/'1' pieces; joined once per picture"""
    __slots__ = ("p",)

    def __init__(self):
        self.p = []

    def u(self, v, n):
        if n:
            self.p.append(format(v, "0%db" % n))

    def ue(self, n):
        b = format(n + 1, "b"); self.p.append("0" * (len(b) - 1) + b)

    def se(self, n):
        self.ue(-2 * n if n <= 0 else 2 * n - 1)

    def code(self, length, bits):
        self.p.append(format(bits, "0%db" % length))

    def rbsp(self):
        s = "".join(self.p) + "1"
        s += "0" * (-len(s) % 8)
        return int(s, 2).to_bytes(len(s) // 8, "big")


def write_block(B, coeffs, nC, max_coeff):
    """CAVLC for one block (clause 9.2). coeffs: integers in scan order (length max_coeff). Returns TotalCoeff."""
    nz = [i for i, c in enumerate(coeffs) if c]
    total = len(nz)
    t1 = 0
    for i in reversed(nz):
        if abs(coeffs[i]) == 1 and t1 < 3:
            t1 += 1
        else:
            break
    if nC == -1:
        B.code(T.CHROMA_DC_COEFF_TOKEN_LEN[total * 4 + t1], T.CHROMA_DC_COEFF_TOKEN_BITS[total * 4 + t1])
    else:
        k = 0 if nC < 2 else 1 if nC < 4 else 2 if nC < 8 else 3
        B.code(T.COEFF_TOKEN_LEN[k][total * 4 + t1], T.COEFF_TOKEN_BITS[k][total * 4 + t1])
    if total == 0:
        return 0
    levels = [coeffs[i] for i in reversed(nz)]                         # highest frequency first
    for j in range(t1):
        B.u(1 if levels[j] < 0 else 0, 1)
    sl = 1 if total > 10 and t1 < 3 else 0
    for j in range(t1, total):
        lv = levels[j]
        code = 2 * lv - 2 if lv > 0 else -2 * lv - 1
        if j == t1 and t1 < 3:
            code -= 2
        if sl == 0:
            if code < 14:
                B.p.append("0" * code + "1")
            elif code < 30:
                B.p.append("0" * 14 + "1"); B.u(code - 14, 4)
            else:
                if code - 30 >= 4096:
                    raise ValueError("level too large for Baseline CAVLC")
                B.p.append("0" * 15 + "1"); B.u(code - 30, 12)
        else:
            if code < (15 << sl):
                B.p.append("0" * (code >> sl) + "1"); B.u(code & ((1 << sl) - 1), sl)
            else:
                if code - (15 << sl) >= 4096:
                    raise ValueError("level too large for Baseline CAVLC")
                B.p.append("0" * 15 + "1"); B.u(code - (15 << sl), 12)
        if sl == 0:
            sl = 1
        if abs(lv) > (3 << (sl - 1)) and sl < 6:
            sl += 1
    if total < max_coeff:
        tz = nz[-1] + 1 - total                                         # zeros before the last coefficient
        if nC == -1:
            B.code(T.CHROMA_DC_TOTAL_ZEROS_LEN[total - 1][tz], T.CHROMA_DC_TOTAL_ZEROS_BITS[total - 1][tz])
        else:
            B.code(T.TOTAL_ZEROS_LEN[total - 1][tz], T.TOTAL_ZEROS_BITS[total - 1][tz])
    else:
        tz = 0
    left = tz
    pos = list(reversed(nz))
    for j in range(total - 1):
        if left <= 0:
            break
        run = pos[j] - pos[j + 1] - 1
        r = min(left, 7) - 1
        B.code(T.RUN_LEN[r][run], T.RUN_BITS[r][run])
        left -= run
    return total


def mv_pred(mvg, my, mx, mbw):
    """(motion vector prediction, P_Skip motion) for a 16x16 macroblock from its decided neighbours (clause 8.4.1.3 and 8.4.1.1).
    Every macroblock here is inter-predicted from reference 0, so a neighbour is either that or not available."""
    A = mvg[my][mx - 1] if mx > 0 else None
    Bn = mvg[my - 1][mx] if my > 0 else None
    C = mvg[my - 1][mx + 1] if my > 0 and mx + 1 < mbw else None
    if C is None:
        C = mvg[my - 1][mx - 1] if my > 0 and mx > 0 else None
    if Bn is None and C is None and A is not None:
        Bn = C = A
    have = [v for v in (A, Bn, C) if v is not None]
    if len(have) == 1:
        pred = have[0]
    else:
        a, b, c = (v if v is not None else [0, 0] for v in (A, Bn, C))
        pred = [sorted((a[0], b[0], c[0]))[1], sorted((a[1], b[1], c[1]))[1]]
    Araw = mvg[my][mx - 1] if mx > 0 else None; Braw = mvg[my - 1][mx] if my > 0 else None
    if Araw is None or Braw is None or Araw == [0, 0] or Braw == [0, 0]:
        skip = [0, 0]
    else:
        skip = list(pred)
    return list(pred), skip


# -------------------------------------------------------------------------------------------------- the encoder
class TransformEncoder(H264Encoder):
    """Compressing one-reference encoder: I_PCM keyframes, transform-coded P pictures (see the module notes)."""

    def __init__(self, width, height, fps=30, keyframe_interval=300, qp=28, decimate=True, regions=None, search=48, subpel=False,
                 target_bytes=None, total_frames=None, qp_range=(24, 46)):
        super().__init__(width, height, fps)
        if not 0 <= qp <= 51:
            raise ValueError("qp must be 0..51")
        self.keyframe_interval = int(keyframe_interval); self.qp = int(qp); self.qpc = QPC[self.qp]; self.decimate = decimate
        self.regions = list(regions) if regions else [(0, self.padw)]      # column ranges (pixels, multiples of 16) that move as one: e.g. a film's panels
        self.subpel = bool(subpel)
        # rate control: with a target size and the film's length, the quantizer follows the bytes spent against the budget
        self.target_bytes = target_bytes; self.total_frames = total_frames; self.qp_range = qp_range; self.qp_log = []
        self.search = int(search); self.region_bits = [0] * len(self.regions)     # readout: bits spent in each region
        self.reference = None; self.next_index = 0; self.since_idr = 0; self.idr_id = 0
        self.stats = {"skipped": 0, "coded": 0, "bytes": 0, "moved": 0}

    # -------------------------------------------------------------- motion: each region's shift, and the decoder's prediction for it
    PAD = 64

    def _luma_q(self, ph, qx, qy, H, W):
        """the decoder's luma prediction for a motion of (qx, qy) quarter samples (six-tap and averaging filters, clause 8.4.2.2.1)"""
        P = self.PAD
        return ph[qy & 3][qx & 3][P + (qy >> 2):P + (qy >> 2) + H, P + (qx >> 2):P + (qx >> 2) + W]

    def _chroma_q(self, cpad, qx, qy, h, w):
        """the decoder's chroma prediction for a luma motion of (qx, qy) quarter samples = eighth chroma samples (clause 8.4.2.2.2)"""
        P = self.PAD // 2; ix, fx = qx >> 3, qx & 7; iy, fy = qy >> 3, qy & 7
        A = cpad[P + iy:P + iy + h, P + ix:P + ix + w]; Bq = cpad[P + iy:P + iy + h, P + ix + 1:P + ix + 1 + w]
        Cq = cpad[P + iy + 1:P + iy + 1 + h, P + ix:P + ix + w]; Dq = cpad[P + iy + 1:P + iy + 1 + h, P + ix + 1:P + ix + 1 + w]
        return ((8 - fx) * (8 - fy) * A + fx * (8 - fy) * Bq + (8 - fx) * fy * Cq + fx * fy * Dq + 32) >> 6

    def _global_shift(self, cur, ref):
        """whole-sample shifts (mvx, mvy) with cur(x, y) near ref(x + mvx, y + mvy), from phase correlation (a few peaks, both senses)"""
        a = cur.astype(np.float64) - cur.mean(); b = ref.astype(np.float64) - ref.mean()
        F = np.fft.rfft2(a) * np.conj(np.fft.rfft2(b)); F /= np.abs(F) + 1e-9
        r = np.fft.irfft2(F, s=a.shape); h, w = a.shape; S = self.search
        out = []
        for k in np.argsort(r.ravel())[::-1][:3]:
            py, px = divmod(int(k), w); py = py - h if py > h // 2 else py; px = px - w if px > w // 2 else px
            if abs(px) <= S and abs(py) <= S:
                out += [(-px, -py), (px, py)]
        return out

    def _predict(self, y, ry, rcb, rcr):
        """per macroblock: still, or moved with its region (to a quarter sample); returns the decoder's prediction planes and the
        motion of each macroblock in quarter samples"""
        from .h264_motion import luma_phases
        H, W = y.shape; mbh, mbw = H // 16, W // 16; P = self.PAD
        ph = luma_phases(np.pad(ry, P, mode="edge"))
        cpads = [np.pad(c.astype(np.int64), P // 2, mode="edge") for c in (rcb, rcr)]
        yi = y.astype(np.int64); ryi = ry.astype(np.int64)
        best_sad = np.abs(yi - ryi).reshape(mbh, 16, mbw, 16).sum(axis=(1, 3))
        mv = np.zeros((mbh, mbw, 2), np.int64)
        for x0, x1 in self.regions:
            c0, c1 = x0 // 16, x1 // 16; cur = yi[:, x0:x1]

            def panel_sad(q):
                return int(np.abs(cur - self._luma_q(ph, q[0], q[1], H, W)[:, x0:x1]).sum())
            cands = [(4 * dx, 4 * dy) for dx, dy in self._global_shift(y[:, x0:x1], ry[:, x0:x1])]
            if not cands:
                continue
            q = min(cands, key=panel_sad); e = panel_sad(q)
            for step in ((2, 1) if self.subpel else ()):                          # refine: half a sample, then a quarter (optional)
                around = [(q[0] + sx * step, q[1] + sy * step) for sx in (-1, 0, 1) for sy in (-1, 0, 1) if sx or sy]
                around = [c for c in around if abs(c[0]) <= 4 * self.search and abs(c[1]) <= 4 * self.search]
                if around:
                    c = min(around, key=panel_sad); ec = panel_sad(c)
                    if ec < e:
                        q, e = c, ec
            if q == (0, 0):
                continue
            sad = np.abs(cur - self._luma_q(ph, q[0], q[1], H, W)[:, x0:x1]).reshape(mbh, 16, c1 - c0, 16).sum(axis=(1, 3)) + 64   # a small price for moving
            better = sad < best_sad[:, c0:c1]
            best_sad[:, c0:c1] = np.where(better, sad, best_sad[:, c0:c1])
            mv[:, c0:c1][better] = q
        py = ryi.copy(); pc = [rcb.astype(np.int64).copy(), rcr.astype(np.int64).copy()]
        for qx, qy in {tuple(v) for v in mv.reshape(-1, 2).tolist()} - {(0, 0)}:
            m = (mv[..., 0] == qx) & (mv[..., 1] == qy)
            ml = np.repeat(np.repeat(m, 16, 0), 16, 1); mc = np.repeat(np.repeat(m, 8, 0), 8, 1)
            py = np.where(ml, self._luma_q(ph, qx, qy, H, W), py)
            for k in range(2):
                pc[k] = np.where(mc, self._chroma_q(cpads[k], qx, qy, H // 2, W // 2), pc[k])
        self.stats["moved"] += int((np.abs(mv).sum(-1) > 0).sum())
        return py, pc[0], pc[1], mv

    # -------------------------------------------------------------- headers
    def _idr(self, y, cb, cr):
        """I_PCM keyframe, frame_num 0 (the rule the old encoders broke)"""
        b = Bits(); b.ue(0); b.ue(7); b.ue(0); b.u(0, 4); b.ue(self.idr_id % 65536); b.u(0, 1); b.u(0, 1); b.se(0); b.ue(1)
        head = b.p; pcm = []
        H, W = y.shape
        # every macroblock: mb_type I_PCM (ue 25), zero bits to the byte boundary, then 384 raw bytes; built as one bit string
        prefix = "".join(head)
        out = [prefix]; nbits = len(prefix)
        mbt = format(26, "b"); mbt = "0" * (len(mbt) - 1) + mbt              # ue(25)
        for my in range(0, H, 16):
            for mx in range(0, W, 16):
                out.append(mbt); nbits += len(mbt)
                pad = -nbits % 8; out.append("0" * pad); nbits += pad
                raw = y[my:my + 16, mx:mx + 16].tobytes() + cb[my // 2:my // 2 + 8, mx // 2:mx // 2 + 8].tobytes() + cr[my // 2:my // 2 + 8, mx // 2:mx // 2 + 8].tobytes()
                out.append(format(int.from_bytes(raw, "big"), "0%db" % (len(raw) * 8))); nbits += len(raw) * 8
        s = "".join(out) + "1"; s += "0" * (-len(s) % 8)
        self.idr_id += 1
        payload = nal(0x65, int(s, 2).to_bytes(len(s) // 8, "big"))
        return struct.pack(">I", len(payload)) + payload

    def _p(self, y, cb, cr):
        ry, rcb, rcr = self.reference; qp, qpc = self.qp, self.qpc
        H, W = y.shape; mbh, mbw = H // 16, W // 16
        ry, rcb, rcr, mvs = self._predict(y, ry, rcb, rcr)                       # the prediction (moved where that is better); motion per macroblock
        mvq = mvs.tolist()                                                        # in quarter samples, as the stream carries them
        # ---- luma: the difference from the previous rebuild, transformed and quantized everywhere at once
        dl = forward(blocks4(y.astype(np.int64) - ry.astype(np.int64)))
        zl = quantize(dl, qp)                                                     # (H/4, W/4, 4, 4)
        # ---- chroma: the same, then the four DC terms of each 8x8 through the 2x2 Hadamard
        zc, dcz = [], []
        for c, rc in ((cb, rcb), (cr, rcr)):
            w = forward(blocks4(c.astype(np.int64) - rc.astype(np.int64)))          # (H/8, W/8, 4, 4) in 4x4 blocks: (H/2/4, W/2/4)
            z = quantize(w, qpc); z[..., 0, 0] = 0
            dc = w[..., 0, 0].reshape(H // 16, 2, W // 16, 2).swapaxes(1, 2)        # per macroblock 2x2 of DC terms
            f = np.stack([dc[..., 0, 0] + dc[..., 0, 1] + dc[..., 1, 0] + dc[..., 1, 1], dc[..., 0, 0] - dc[..., 0, 1] + dc[..., 1, 0] - dc[..., 1, 1],
                          dc[..., 0, 0] + dc[..., 0, 1] - dc[..., 1, 0] - dc[..., 1, 1], dc[..., 0, 0] - dc[..., 0, 1] - dc[..., 1, 0] + dc[..., 1, 1]], -1)
            mf0 = MF[qpc % 6][0]; qb = 15 + qpc // 6; fq = (1 << qb) // 6
            dcq = np.sign(f) * ((np.abs(f) * mf0 + 2 * fq) >> (qb + 1))              # (mbh, mbw, 4): c00, c01, c10, c11
            zc.append(z); dcz.append(dcq)
        # ---- per macroblock decisions (vectorized): which 8x8 luma quarters carry anything, chroma DC/AC
        zl_mb = zl.reshape(mbh, 4, mbw, 4, 4, 4).swapaxes(1, 2)                   # (mbh, mbw, 4 rows of 4x4, 4 cols of 4x4, 4, 4)
        q8 = np.abs(zl_mb).reshape(mbh, mbw, 2, 2, 2, 2, 16)                     # (.., 8x8 row, 4x4 row in it, 8x8 col, 4x4 col in it, 16)
        q8 = q8.transpose(0, 1, 2, 4, 3, 5, 6).reshape(mbh, mbw, 4, 64)          # quarter index = 2 * row + col
        if self.decimate:                                                         # x264's rule: scattered lone ones are not worth their bits
            sc = decimate_score(zl_mb)                                            # (mbh, mbw, 4, 4) per 4x4 block
            s8 = sc.reshape(mbh, mbw, 2, 2, 2, 2).transpose(0, 1, 2, 4, 3, 5).reshape(mbh, mbw, 4, 4).sum(-1)   # per 8x8 quarter
            weak = (s8 < 4) | (s8.sum(-1, keepdims=True) < 6)                    # a quarter, or the whole macroblock's luma
            if weak.any():
                m = weak.reshape(mbh, mbw, 2, 2)[:, :, :, None, :, None].repeat(2, 3).repeat(2, 5).reshape(mbh, mbw, 4, 4)
                zl_mb = zl_mb * (~m)[..., None, None]
                zl = zl_mb.swapaxes(1, 2).reshape(zl.shape)
                q8 = q8 * (~weak)[..., None]
        cbp_l = ((q8.max(-1) > 0) * np.array([1, 2, 4, 8])).sum(-1)               # bit per 8x8 quarter
        if self.decimate:                                                         # chroma detail of a macroblock scoring under 7: not worth it
            for z in zc:
                scc = decimate_score(z, start=1).reshape(mbh, 2, mbw, 2).sum(axis=(1, 3))
                z *= np.repeat(np.repeat(scc >= 7, 2, 0), 2, 1)[..., None, None]
        ac_any = np.zeros((mbh, mbw), bool); dc_any = np.zeros((mbh, mbw), bool)
        for z, dq in zip(zc, dcz):
            ac_any |= np.abs(z).reshape(mbh, 2, mbw, 2, 16).max(axis=(1, 3, 4)) > 0
            dc_any |= np.abs(dq).max(-1) > 0
        cbp_c = np.where(ac_any, 2, np.where(dc_any, 1, 0))
        for z in zc:                                                              # chroma AC sent only when cbp_c == 2
            z *= np.repeat(np.repeat((cbp_c == 2), 2, 0), 2, 1)[..., None, None]
        dcz = [dq * (cbp_c > 0)[..., None] for dq in dcz]
        cbp = cbp_l + 16 * cbp_c
        # ---- the rebuild, exactly as a decoder makes it
        ny = np.clip(ry.astype(np.int64) + unblocks4(inverse(dequantize(zl, qp))), 0, 255).astype(np.uint8)
        nc = []
        for c, rc, z, dq in ((cb, rcb, zc[0], dcz[0]), (cr, rcr, zc[1], dcz[1])):
            g = np.stack([dq[..., 0] + dq[..., 1] + dq[..., 2] + dq[..., 3], dq[..., 0] - dq[..., 1] + dq[..., 2] - dq[..., 3],
                          dq[..., 0] + dq[..., 1] - dq[..., 2] - dq[..., 3], dq[..., 0] - dq[..., 1] - dq[..., 2] + dq[..., 3]], -1)
            dcv = ((g * V[qpc % 6][0]) << (qpc // 6)) >> 1                         # (mbh, mbw, 4) DC per 4x4 block in raster order
            d = dequantize(z, qpc)
            d[..., 0, 0] = dcv.reshape(mbh, mbw, 2, 2).swapaxes(1, 2).reshape(mbh * 2, mbw * 2)
            nc.append(np.clip(rc.astype(np.int64) + unblocks4(inverse(d)), 0, 255).astype(np.uint8))
        # ---- the bits: the C writer if it is built, otherwise the engine's own Python (the same bits either way)
        from . import cavlc_fast
        if cavlc_fast.available():
            rbsp, region_bits, coded, skipped = cavlc_fast.encode_p_slice(
                mbh, mbw, qp, self.since_idr,
                np.ascontiguousarray(zl.reshape(H // 4, W // 4, 16)[..., ZIGZAG], np.int32),
                np.ascontiguousarray(zc[0].reshape(H // 8, W // 8, 16)[..., ZIGZAG], np.int32),
                np.ascontiguousarray(zc[1].reshape(H // 8, W // 8, 16)[..., ZIGZAG], np.int32),
                np.ascontiguousarray(dcz[0], np.int32), np.ascontiguousarray(dcz[1], np.int32),
                np.ascontiguousarray(cbp, np.int32), np.ascontiguousarray(mvs, np.int32),
                self.regions)
            for i, bits in enumerate(region_bits):
                self.region_bits[i] += bits
            self.stats["coded"] += coded; self.stats["skipped"] += skipped
            payload = nal(0x41, rbsp)
            return struct.pack(">I", len(payload)) + payload, (ny, nc[0], nc[1])
        B = Bits()
        B.ue(0); B.ue(5); B.ue(0); B.u(self.since_idr % 16, 4)                  # first_mb, slice_type P (all slices P), pps, frame_num since keyframe
        B.u(0, 1); B.u(0, 1); B.u(0, 1); B.se(qp - 26); B.ue(1)                  # no ref override, no list change, no adaptive marking, QP, no deblocking
        tcl = np.zeros((H // 4, W // 4), np.int16)                                # total coefficients per 4x4 luma block (for nC)
        tcc = [np.zeros((H // 8, W // 8), np.int16), np.zeros((H // 8, W // 8), np.int16)]
        zl_flat = zl.reshape(H // 4, W // 4, 16)[..., ZIGZAG].tolist()
        zc_flat = [z.reshape(H // 8, W // 8, 16)[..., ZIGZAG].tolist() for z in zc]
        dcl = [dq.tolist() for dq in dcz]
        cbp_list = cbp.tolist(); run = 0; coded = 0
        mvg = [[None] * mbw for _ in range(mbh)]                                  # each macroblock's motion once decided (raster order)

        def nC_of(grid, by, bx):
            a = grid[by, bx - 1] if bx > 0 else None; b_ = grid[by - 1, bx] if by > 0 else None
            if a is not None and b_ is not None:
                return (int(a) + int(b_) + 1) >> 1
            return int(a) if a is not None else int(b_) if b_ is not None else 0
        for my in range(mbh):
            row = cbp_list[my]
            for mx in range(mbw):
                cp = row[mx]
                m = mvq[my][mx]; pred, skipmv = mv_pred(mvg, my, mx, mbw); n_before = len(B.p)
                mvg[my][mx] = m
                if cp == 0 and m == skipmv:
                    run += 1; continue                                            # P_Skip: the prediction as it is (it follows the motion around it)
                B.ue(run); run = 0; coded += 1
                B.ue(0); B.se(m[0] - pred[0]); B.se(m[1] - pred[1])              # P_L0_16x16 and its motion vector difference
                B.ue(CBP_TO_CODE[cp])                                             # coded_block_pattern
                if cp:
                    B.se(0)                                                       # mb_qp_delta
                for b8 in range(4):
                    if not (cp >> b8) & 1:
                        continue
                    for b4 in range(4):
                        by = my * 4 + (b8 // 2) * 2 + b4 // 2; bx = mx * 4 + (b8 % 2) * 2 + b4 % 2
                        tcl[by, bx] = write_block(B, zl_flat[by][bx], nC_of(tcl, by, bx), 16)
                ccp = cp >> 4
                if ccp:
                    for k in range(2):
                        write_block(B, dcl[k][my][mx], -1, 4)
                if ccp == 2:
                    for k in range(2):
                        for b4 in range(4):
                            by = my * 2 + b4 // 2; bx = mx * 2 + b4 % 2
                            tcc[k][by, bx] = write_block(B, zc_flat[k][by][bx][1:], nC_of(tcc[k], by, bx), 15)
                rb = self.region_bits; ri = next(i for i, (x0, x1) in enumerate(self.regions) if x0 <= mx * 16 < x1)
                rb[ri] += sum(len(x) for x in B.p[n_before:])
        if run:
            B.ue(run)
        self.stats["coded"] += coded; self.stats["skipped"] += mbh * mbw - coded
        payload = nal(0x41, B.rbsp())
        return struct.pack(">I", len(payload)) + payload, (ny, nc[0], nc[1])

    # -------------------------------------------------------------- one picture
    def _rate(self):
        """every 10 pictures: one step finer or coarser, by the bytes spent so far against an even share of the target"""
        if not self.target_bytes or not self.total_frames or self.next_index == 0 or self.next_index % 10:
            return
        share = self.target_bytes * self.next_index / self.total_frames; r = self.stats["bytes"] / share
        if r > 1.02 and self.qp < self.qp_range[1]:
            self.qp += 1
        elif r < 0.97 and self.qp > self.qp_range[0]:
            self.qp -= 1
        self.qpc = QPC[self.qp]

    def encode_frame(self, rgb):
        self._rate(); self.qp_log.append(self.qp)
        y, cb, cr, _, _ = rgb_to_yuv420_np(rgb, self.width, self.height)
        key = self.next_index % self.keyframe_interval == 0
        if key:
            data = self._idr(y, cb, cr); self.reference = (y, cb, cr); self.since_idr = 0
        else:
            self.since_idr += 1
            data, self.reference = self._p(y, cb, cr)
        self.next_index += 1; self.stats["bytes"] += len(data)
        return data, key
