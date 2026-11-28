# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""An MP3 (MPEG audio layer III) reader written in plain Python.

It is a port of the decoding steps in minimp3 (CC0 public domain, https://github.com/lieff/minimp3):
side information, scale factors, Huffman decoding, stereo processing, reordering, alias reduction,
inverse transforms and the polyphase synthesis filter. Layers I and II are not supported.
Nothing outside this package is used.

    samples, rate = read_mp3(data)       # samples: float32 array shaped (frames, channels), -1..1
"""
import math
import struct

import numpy as np

from . import mp3_tables as T

_SHORT = 2
_STOP = 3
_BITRATES = {  # kilobits per second, indexed [mpeg1?][bitrate index]
    1: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320],
    0: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
}
_HZ = [44100, 48000, 32000]


class Mp3Error(ValueError):
    pass


# ---------------------------------------------------------------- headers --------------------------------------
class _Header:
    def __init__(self, b):
        self.b = bytes(b[:4])
        h1, h2, h3 = b[1], b[2], b[3]
        self.mpeg1 = bool(h1 & 8)
        self.not_mpeg25 = bool(h1 & 0x10)
        self.layer = 4 - ((h1 >> 1) & 3)
        self.crc = not (h1 & 1)
        self.bitrate = _BITRATES[1 if self.mpeg1 else 0][(h2 >> 4)] if (h2 >> 4) not in (0, 15) else 0
        sri = (h2 >> 2) & 3
        self.hz = _HZ[sri] >> (0 if self.mpeg1 else 1) >> (0 if self.not_mpeg25 else 1) if sri < 3 else 0
        self.my_rate = sri + (int(self.mpeg1) + int(self.not_mpeg25)) * 3
        self.padding = 1 if (h2 & 2) else 0
        self.mode = (h3 >> 6) & 3
        self.mono = self.mode == 3
        self.channels = 1 if self.mono else 2
        self.ms = (h3 & 0xE0) == 0x60
        self.ist = bool(h3 & 0x10)
        self.free = (h2 & 0xF0) == 0
        self.samples = 1152 if self.mpeg1 else 576
        self.frame_bytes = (self.samples * self.bitrate * 125 // self.hz) if self.hz and self.bitrate else 0


def _valid(b):
    if len(b) < 4 or b[0] != 0xFF or (b[1] & 0xF0) != 0xF0 and (b[1] & 0xE0) != 0xE0:
        return False
    return (((b[1] >> 1) & 3) != 0 and ((b[2] >> 4) != 15) and ((b[2] >> 2) & 3) != 3 and ((b[1] >> 1) & 3) == 1)


def _skip_id3(data):
    if data[:3] == b"ID3" and len(data) >= 10:
        n = (data[6] << 21) | (data[7] << 14) | (data[8] << 7) | data[9]
        return 10 + n
    return 0


# ---------------------------------------------------------------- bit reader -----------------------------------
class _Bits:
    def __init__(self, data, pos=0, limit=None):
        self.buf = bytes(data) + b"\0" * 16
        self.pos = pos
        self.limit = len(data) * 8 if limit is None else limit

    def get(self, n):
        if n == 0:
            return 0
        p = self.pos
        v = int.from_bytes(self.buf[p >> 3:(p >> 3) + 5], "big")
        self.pos = p + n
        return (v >> (40 - (p & 7) - n)) & ((1 << n) - 1)

    def peek(self, n, at=None):
        p = self.pos if at is None else at
        v = int.from_bytes(self.buf[p >> 3:(p >> 3) + 5], "big")
        return (v >> (40 - (p & 7) - n)) & ((1 << n) - 1)


class _Gr:
    __slots__ = ("part23", "big_values", "global_gain", "scalefac_compress", "table_select", "region_count",
                 "subblock_gain", "block_type", "mixed", "preflag", "scalefac_scale", "count1_table", "scfsi",
                 "sfbtab", "n_long", "n_short")

    def __init__(self):
        self.table_select = [0, 0, 0]
        self.region_count = [0, 0, 0]
        self.subblock_gain = [0, 0, 0]


# ---------------------------------------------------------------- side information ------------------------------
def _read_side_info(bs, h):
    gr_count = 1 if h.mono else 2
    sr_idx = h.my_rate
    sr_idx -= 1 if sr_idx != 0 else 0
    scfsi = 0
    if h.mpeg1:
        gr_count *= 2
        main_data_begin = bs.get(9)
        scfsi = bs.get(7 + gr_count)
    else:
        main_data_begin = bs.get(8 + gr_count) >> gr_count
    grs = []
    part_sum = 0
    for _ in range(gr_count):
        g = _Gr()
        if h.mono:
            scfsi <<= 4
        g.part23 = bs.get(12)
        part_sum += g.part23
        g.big_values = bs.get(9)
        if g.big_values > 288:
            raise Mp3Error("bad big_values")
        g.global_gain = bs.get(8)
        g.scalefac_compress = bs.get(4 if h.mpeg1 else 9)
        g.sfbtab = T.SCF_LONG[sr_idx]
        g.n_long, g.n_short = 22, 0
        if bs.get(1):
            g.block_type = bs.get(2)
            if not g.block_type:
                raise Mp3Error("bad block type")
            g.mixed = bs.get(1)
            g.region_count[0], g.region_count[1] = 7, 255
            if g.block_type == _SHORT:
                scfsi &= 0x0F0F
                if not g.mixed:
                    g.region_count[0] = 8
                    g.sfbtab = T.SCF_SHORT[sr_idx]
                    g.n_long, g.n_short = 0, 39
                else:
                    g.sfbtab = T.SCF_MIXED[sr_idx]
                    g.n_long = 8 if h.mpeg1 else 6
                    g.n_short = 30
            tables = bs.get(10) << 5
            g.subblock_gain = [bs.get(3), bs.get(3), bs.get(3)]
        else:
            g.block_type = 0
            g.mixed = 0
            tables = bs.get(15)
            g.region_count[0] = bs.get(4)
            g.region_count[1] = bs.get(3)
            g.region_count[2] = 255
        g.table_select = [tables >> 10, (tables >> 5) & 31, tables & 31]
        g.preflag = bs.get(1) if h.mpeg1 else int(g.scalefac_compress >= 500)
        g.scalefac_scale = bs.get(1)
        g.count1_table = bs.get(1)
        g.scfsi = (scfsi >> 12) & 15
        scfsi <<= 4
        grs.append(g)
    if part_sum + bs.pos > bs.limit + main_data_begin * 8:
        raise Mp3Error("side information overruns the frame")
    return main_data_begin, grs


# ---------------------------------------------------------------- scale factors --------------------------------
def _ldexp_q2(y, e):
    return y * 2.0 ** (-e / 4.0)


def _read_scalefactors(iscf, ist_pos, scf_size, scf_count, bs, scfsi):
    o = 0
    for i in range(4):
        cnt = scf_count[i]
        if not cnt:
            break
        if scfsi & 8:
            iscf[o:o + cnt] = ist_pos[o:o + cnt]
        else:
            bits = scf_size[i]
            if not bits:
                for k in range(cnt):
                    iscf[o + k] = 0
                    ist_pos[o + k] = 0
            else:
                max_scf = ((1 << bits) - 1) if scfsi < 0 else -1
                for k in range(cnt):
                    s = bs.get(bits)
                    ist_pos[o + k] = 255 if s == max_scf else s
                    iscf[o + k] = s
        o += cnt
        scfsi *= 2
    iscf[o] = iscf[o + 1] = iscf[o + 2] = 0


def _decode_scalefactors(h, ist_pos, bs, g, ch):
    parts = T.SCF_PARTITIONS
    # scf_partitions is stored as 3 rows of 28
    part = [parts[r * 28:(r + 1) * 28] if isinstance(parts[0], int) else parts[r] for r in range(3)]
    sel = int(bool(g.n_short)) + int(not g.n_long)
    scf_partition = list(part[sel])
    scf_size = [0, 0, 0, 0]
    iscf = [0] * 43
    scf_shift = g.scalefac_scale + 1
    scfsi = g.scfsi
    if h.mpeg1:
        p = T.SCFC_DECODE[g.scalefac_compress]
        scf_size[0] = scf_size[1] = p >> 2
        scf_size[2] = scf_size[3] = p & 3
        count = scf_partition
    else:
        mod = T.MOD if isinstance(T.MOD[0], int) else [x for r in T.MOD for x in r]
        ist = int(h.ist and ch)
        sfc = g.scalefac_compress >> ist
        k = ist * 3 * 4
        modprod = 1
        while sfc >= 0:
            modprod = 1
            for i in range(3, -1, -1):
                scf_size[i] = (sfc // modprod) % mod[k + i]
                modprod *= mod[k + i]
            sfc -= modprod
            k += 4
        count = scf_partition[k:]
        scfsi = -16
    _read_scalefactors(iscf, ist_pos, scf_size, count, bs, scfsi)
    if g.n_short:
        sh = 3 - scf_shift
        for i in range(0, g.n_short, 3):
            iscf[g.n_long + i + 0] += g.subblock_gain[0] << sh
            iscf[g.n_long + i + 1] += g.subblock_gain[1] << sh
            iscf[g.n_long + i + 2] += g.subblock_gain[2] << sh
    elif g.preflag:
        for i in range(10):
            iscf[11 + i] += T.PREAMP[i]
    gain_exp = g.global_gain - 4 - 210 - (2 if h.ms else 0)
    gain = _ldexp_q2(2048.0, 44 - gain_exp)
    n = g.n_long + g.n_short
    return [_ldexp_q2(gain, iscf[i] << scf_shift) for i in range(n)] + [0.0, 0.0, 0.0]


# ---------------------------------------------------------------- Huffman ---------------------------------------
_POW43 = [x ** (4.0 / 3.0) for x in range(8207)]


def _huffman(dst, bs, g, scf, limit):
    tabs, tabindex, linbits_t = T.TABS, T.TABINDEX, T.LINBITS
    sfb = g.sfbtab
    si = 0
    ci = 0
    pos = bs.pos
    peek = bs.peek
    big = g.big_values
    ireg = 0
    d = 0
    one = 0.0
    while big > 0:
        tab_num = g.table_select[ireg]
        sfb_cnt = g.region_count[ireg]
        ireg += 1
        base = tabindex[tab_num]
        linbits = linbits_t[tab_num]
        while True:
            np_ = sfb[si] // 2
            si += 1
            pairs = min(big, np_)
            one = scf[ci]
            ci += 1
            for _ in range(pairs):
                w = 5
                leaf = tabs[base + peek(w, pos)]
                while leaf < 0:
                    pos += w
                    w = leaf & 7
                    leaf = tabs[base + peek(w, pos) - (leaf >> 3)]
                pos += leaf >> 8
                for _j in range(2):
                    lsb = leaf & 15
                    if linbits and lsb == 15:
                        lsb += peek(linbits, pos)
                        pos += linbits
                        v = one * _POW43[lsb]
                        if peek(1, pos):
                            v = -v
                        pos += 1
                    elif lsb:
                        v = one * _POW43[lsb]
                        if peek(1, pos):
                            v = -v
                        pos += 1
                    else:
                        v = 0.0
                    dst[d] = v
                    d += 1
                    leaf >>= 4
            big -= np_
            sfb_cnt -= 1
            if not (big > 0 and sfb_cnt >= 0):
                break
    codebook = T.TAB33 if g.count1_table else T.TAB32
    np_ = 1 - big
    while True:
        leaf = codebook[peek(4, pos)]
        if not (leaf & 8):
            leaf = codebook[(leaf >> 3) + peek(leaf & 3, pos + 4)]
        pos += leaf & 7
        if pos > limit:
            break
        np_ -= 1
        if not np_:
            np_ = sfb[si] // 2
            si += 1
            if not np_:
                break
            one = scf[ci]
            ci += 1
        for s in (0, 1):
            if leaf & (128 >> s):
                dst[d + s] = -one if peek(1, pos) else one
                pos += 1
        np_ -= 1
        if not np_:
            np_ = sfb[si] // 2
            si += 1
            if not np_:
                break
            one = scf[ci]
            ci += 1
        for s in (2, 3):
            if leaf & (128 >> s):
                dst[d + s] = -one if peek(1, pos) else one
                pos += 1
        d += 4
        if d + 4 > len(dst):
            break
    bs.pos = limit


# ---------------------------------------------------------------- stereo ----------------------------------------
def _midside(buf, left, n):
    for i in range(left, left + n):
        a = buf[0][i]
        b = buf[1][i]
        buf[0][i] = a + b
        buf[1][i] = a - b


def _is_band(buf, left, n, kl, kr):
    for i in range(left, left + n):
        v = buf[0][i]
        buf[1][i] = v * kr
        buf[0][i] = v * kl


def _stereo_top_band(right, sfb, nbands):
    mb = [-1, -1, -1]
    off = 0
    for i in range(nbands):
        for k in range(0, sfb[i], 2):
            if right[off + k] != 0 or right[off + k + 1] != 0:
                mb[i % 3] = i
                break
        off += sfb[i]
    return mb


def _stereo_process(buf, ist_pos, sfb, h, mb, mpeg2_sh):
    pan = T.PAN
    mpeg1 = h.mpeg1
    max_pos = 7 if mpeg1 else 64
    left = 0
    i = 0
    while sfb[i]:
        ipos = ist_pos[i]
        if i > mb[i % 3] and ipos < max_pos:
            s = 1.41421356 if h.ms else 1.0
            if mpeg1:
                kl, kr = pan[2 * ipos], pan[2 * ipos + 1]
            else:
                kl = 1.0
                kr = _ldexp_q2(1.0, ((ipos + 1) >> 1) << mpeg2_sh)
                if ipos & 1:
                    kl, kr = kr, 1.0
            _is_band(buf, left, sfb[i], kl * s, kr * s)
        elif h.ms:
            _midside(buf, left, sfb[i])
        left += sfb[i]
        i += 1


def _intensity(buf, ist_pos, gr, h):
    n_sfb = gr[0].n_long + gr[0].n_short
    mb = _stereo_top_band(buf[1], gr[0].sfbtab, n_sfb)
    if gr[0].n_long:
        m = max(mb)
        mb = [m, m, m]
    max_blocks = 3 if gr[0].n_short else 1
    for i in range(max_blocks):
        default_pos = 3 if h.mpeg1 else 0
        itop = n_sfb - max_blocks + i
        prev = itop - max_blocks
        ist_pos[itop] = default_pos if mb[i] >= prev else ist_pos[prev]
    _stereo_process(buf, ist_pos, gr[0].sfbtab, h, mb, gr[1].scalefac_compress & 1)


# ---------------------------------------------------------------- reorder / alias / transforms ------------------
def _reorder(x, base, sfb, off):
    out = []
    src = base
    while True:
        ln = sfb[off]
        if not ln:
            break
        for i in range(ln):
            out.append(x[src + i])
            out.append(x[src + i + ln])
            out.append(x[src + i + 2 * ln])
        src += 3 * ln
        off += 3
    x[base:base + len(out)] = out


def _antialias(x, nbands):
    aa0, aa1 = T.AA[0:8], T.AA[8:16]
    for b in range(nbands):
        o = b * 18
        for i in range(8):
            u = x[o + 18 + i]
            d = x[o + 17 - i]
            x[o + 18 + i] = u * aa0[i] - d * aa1[i]
            x[o + 17 - i] = u * aa1[i] + d * aa0[i]


def _dct3_9(y):
    s0, s2, s4, s6, s8 = y[0], y[2], y[4], y[6], y[8]
    t0 = s0 + s6 * 0.5
    s0 -= s6
    t4 = (s4 + s2) * 0.93969262
    t2 = (s8 + s2) * 0.76604444
    s6 = (s4 - s8) * 0.17364818
    s4 += s8 - s2
    s2 = s0 - s4 * 0.5
    y[4] = s4 + s0
    s8 = t0 - t2 + s6
    s0 = t0 - t4 + t2
    s4 = t0 + t4 - s6
    s1, s3, s5, s7 = y[1], y[3], y[5], y[7]
    s3 *= 0.86602540
    t0 = (s5 + s1) * 0.98480775
    t4 = (s5 - s7) * 0.34202014
    t2 = (s1 + s7) * 0.64278761
    s1 = (s1 - s5 - s7) * 0.86602540
    s5 = t0 - s3 - t2
    s7 = t4 - s3 - t0
    s3 = t4 + s3 - t2
    y[0] = s4 - s7
    y[1] = s2 + s1
    y[2] = s0 - s3
    y[3] = s8 + s5
    y[5] = s8 - s5
    y[6] = s0 + s3
    y[7] = s2 - s1
    y[8] = s4 + s7


def _imdct36(x, base, overlap, ov_base, window, nbands):
    tw = T.TWID9
    for j in range(nbands):
        g = base + j * 18
        ob = ov_base + j * 9
        co = [0.0] * 9
        si = [0.0] * 9
        co[0] = -x[g]
        si[0] = x[g + 17]
        for i in range(4):
            si[8 - 2 * i] = x[g + 4 * i + 1] - x[g + 4 * i + 2]
            co[1 + 2 * i] = x[g + 4 * i + 1] + x[g + 4 * i + 2]
            si[7 - 2 * i] = x[g + 4 * i + 4] - x[g + 4 * i + 3]
            co[2 + 2 * i] = -(x[g + 4 * i + 3] + x[g + 4 * i + 4])
        _dct3_9(co)
        _dct3_9(si)
        si[1] = -si[1]
        si[3] = -si[3]
        si[5] = -si[5]
        si[7] = -si[7]
        for i in range(9):
            ovl = overlap[ob + i]
            s = co[i] * tw[9 + i] + si[i] * tw[i]
            overlap[ob + i] = co[i] * tw[i] - si[i] * tw[9 + i]
            x[g + i] = ovl * window[i] - s * window[9 + i]
            x[g + 17 - i] = ovl * window[9 + i] + s * window[i]


def _idct3(x0, x1, x2):
    m1 = x1 * 0.86602540
    a1 = x0 - x2 * 0.5
    return a1 + m1, x0 + x2, a1 - m1


def _imdct12(x, xo, dst, do, overlap, oo):
    tw = T.TWID3
    co = _idct3(-x[xo], x[xo + 6] + x[xo + 3], x[xo + 12] + x[xo + 9])
    si = list(_idct3(x[xo + 15], x[xo + 12] - x[xo + 9], x[xo + 6] - x[xo + 3]))
    si[1] = -si[1]
    for i in range(3):
        ovl = overlap[oo + i]
        s = co[i] * tw[3 + i] + si[i] * tw[i]
        overlap[oo + i] = co[i] * tw[i] - si[i] * tw[3 + i]
        dst[do + i] = ovl * tw[2 - i] - s * tw[5 - i]
        dst[do + 5 - i] = ovl * tw[5 - i] + s * tw[2 - i]


def _imdct_short(x, base, overlap, ov_base, nbands):
    for b in range(nbands):
        g = base + b * 18
        ob = ov_base + b * 9
        tmp = x[g:g + 18]
        x[g:g + 6] = overlap[ob:ob + 6]
        _imdct12(tmp, 0, x, g + 6, overlap, ob + 6)
        _imdct12(tmp, 1, x, g + 12, overlap, ob + 6)
        _imdct12(tmp, 2, overlap, ob, overlap, ob + 6)


def _imdct_gr(x, overlap, block_type, n_long_bands):
    w = T.MDCT_WINDOW
    w0, w1 = w[0:18], w[18:36]
    base = 0
    ob = 0
    if n_long_bands:
        _imdct36(x, base, overlap, ob, w0, n_long_bands)
        base += 18 * n_long_bands
        ob += 9 * n_long_bands
    if block_type == _SHORT:
        _imdct_short(x, base, overlap, ob, 32 - n_long_bands)
    else:
        _imdct36(x, base, overlap, ob, w1 if block_type == _STOP else w0, 32 - n_long_bands)


def _change_sign(x):
    for b in range(1, 32, 2):
        o = b * 18
        for i in range(1, 18, 2):
            x[o + i] = -x[o + i]


# ---------------------------------------------------------------- synthesis filter ------------------------------
def _dct_ii(x, n):
    sec = T.SEC
    for k in range(n):
        t = [[0.0] * 8 for _ in range(4)]
        for i in range(8):
            x0 = x[k + i * 18]
            x1 = x[k + (15 - i) * 18]
            x2 = x[k + (16 + i) * 18]
            x3 = x[k + (31 - i) * 18]
            t0 = x0 + x3
            t1 = x1 + x2
            t2 = (x1 - x2) * sec[3 * i]
            t3 = (x0 - x3) * sec[3 * i + 1]
            t[0][i] = t0 + t1
            t[1][i] = (t0 - t1) * sec[3 * i + 2]
            t[2][i] = t3 + t2
            t[3][i] = (t3 - t2) * sec[3 * i + 2]
        for r in range(4):
            row = t[r]
            x0, x1, x2, x3, x4, x5, x6, x7 = row
            xt = x0 - x7; x0 += x7
            x7 = x1 - x6; x1 += x6
            x6 = x2 - x5; x2 += x5
            x5 = x3 - x4; x3 += x4
            x4 = x0 - x3; x0 += x3
            x3 = x1 - x2; x1 += x2
            row[0] = x0 + x1
            row[4] = (x0 - x1) * 0.70710677
            x5 = x5 + x6
            x6 = (x6 + x7) * 0.70710677
            x7 = x7 + xt
            x3 = (x3 + x4) * 0.70710677
            x5 -= x7 * 0.198912367
            x7 += x5 * 0.382683432
            x5 -= x7 * 0.198912367
            x0 = xt - x6; xt += x6
            row[1] = (xt + x7) * 0.50979561
            row[2] = (x4 + x3) * 0.54119611
            row[3] = (x0 - x5) * 0.60134488
            row[5] = (x0 + x5) * 0.89997619
            row[6] = (x4 - x3) * 1.30656302
            row[7] = (xt - x7) * 2.56291556
        y = k
        for i in range(7):
            x[y] = t[0][i]
            x[y + 18] = t[2][i] + t[3][i] + t[3][i + 1]
            x[y + 36] = t[1][i] + t[1][i + 1]
            x[y + 54] = t[2][i + 1] + t[3][i] + t[3][i + 1]
            y += 72
        x[y] = t[0][7]
        x[y + 18] = t[2][7] + t[3][7]
        x[y + 36] = t[1][7]
        x[y + 54] = t[3][7]


def _synth_pair(pcm, po, nch, z, zo):
    a = (z[zo + 14 * 64] - z[zo]) * 29
    a += (z[zo + 64] + z[zo + 13 * 64]) * 213
    a += (z[zo + 12 * 64] - z[zo + 2 * 64]) * 459
    a += (z[zo + 3 * 64] + z[zo + 11 * 64]) * 2037
    a += (z[zo + 10 * 64] - z[zo + 4 * 64]) * 5153
    a += (z[zo + 5 * 64] + z[zo + 9 * 64]) * 6574
    a += (z[zo + 8 * 64] - z[zo + 6 * 64]) * 37489
    a += z[zo + 7 * 64] * 75038
    pcm[po] = a
    zo += 2
    a = z[zo + 14 * 64] * 104
    a += z[zo + 12 * 64] * 1567
    a += z[zo + 10 * 64] * 9727
    a += z[zo + 8 * 64] * 64019
    a += z[zo + 6 * 64] * -9975
    a += z[zo + 4 * 64] * -45
    a += z[zo + 2 * 64] * 146
    a += z[zo] * -5
    pcm[po + 16 * nch] = a


_W = T.WIN


def _synth(xl, xo, nch, pcm, po, lins, lo):
    """One call handles two time slots. xl is a channel buffer(s), xo an offset into it."""
    X0 = xl[0]
    X1 = xl[nch - 1]
    zo = lo + 15 * 64
    L = lins
    L[zo + 60] = X0[xo + 18 * 16]
    L[zo + 61] = X1[xo + 18 * 16]
    L[zo + 62] = X0[xo]
    L[zo + 63] = X1[xo]
    L[zo + 124] = X0[xo + 1 + 18 * 16]
    L[zo + 125] = X1[xo + 1 + 18 * 16]
    L[zo + 126] = X0[xo + 1]
    L[zo + 127] = X1[xo + 1]
    ro = po + (nch - 1)            # right channel base in the interleaved output
    _synth_pair(pcm, ro, nch, L, lo + 61)
    _synth_pair(pcm, ro + 32 * nch, nch, L, lo + 64 + 61)
    _synth_pair(pcm, po, nch, L, lo + 60)
    _synth_pair(pcm, po + 32 * nch, nch, L, lo + 64 + 60)
    w = 0
    for i in range(14, -1, -1):
        L[zo + 4 * i] = X0[xo + 18 * (31 - i)]
        L[zo + 4 * i + 1] = X1[xo + 18 * (31 - i)]
        L[zo + 4 * i + 2] = X0[xo + 1 + 18 * (31 - i)]
        L[zo + 4 * i + 3] = X1[xo + 1 + 18 * (31 - i)]
        L[zo + 4 * (i + 16)] = X0[xo + 1 + 18 * (1 + i)]
        L[zo + 4 * (i + 16) + 1] = X1[xo + 1 + 18 * (1 + i)]
        L[zo + 4 * (i - 16) + 2] = X0[xo + 18 * (1 + i)]
        L[zo + 4 * (i - 16) + 3] = X1[xo + 18 * (1 + i)]
        a = [0.0] * 4
        b = [0.0] * 4
        for k in range(8):
            w0 = _W[w]
            w1 = _W[w + 1]
            w += 2
            vz = zo + 4 * i - k * 64
            vy = zo + 4 * i - (15 - k) * 64
            for j in range(4):
                z = L[vz + j]
                y = L[vy + j]
                bb = z * w1 + y * w0
                if k == 0:
                    b[j] = bb
                    a[j] = z * w0 - y * w1
                elif k & 1:   # S2
                    b[j] += bb
                    a[j] += y * w1 - z * w0
                else:         # S1
                    b[j] += bb
                    a[j] += z * w0 - y * w1
        for off, v in ((ro + (15 - i) * nch, a[1]), (ro + (17 + i) * nch, b[1]),
                       (po + (15 - i) * nch, a[0]), (po + (17 + i) * nch, b[0]),
                       (ro + (47 - i) * nch, a[3]), (ro + (49 + i) * nch, b[3]),
                       (po + (47 - i) * nch, a[2]), (po + (49 + i) * nch, b[2])):
            pcm[off] = v


def _synth_granule(qmf, grbuf, nch, pcm, po):
    nb = 18
    for c in range(nch):
        _dct_ii(grbuf[c], nb)
    lins = qmf[:15 * 64] + [0.0] * (64 * nb + 64 * 2)
    for i in range(0, nb, 2):
        _synth(grbuf, i, nch, pcm, po + 32 * nch * i, lins, i * 64)
    if nch == 1:
        for i in range(0, 15 * 64, 2):
            qmf[i] = lins[nb * 64 + i]
    else:
        qmf[:] = lins[nb * 64:nb * 64 + 15 * 64]


# ---------------------------------------------------------------- the decoder ---------------------------------
class Decoder:
    def __init__(self):
        self.reserv = b""
        self.overlap = [[0.0] * (9 * 32) for _ in range(2)]
        self.qmf = [0.0] * (15 * 64)
        self.ist_pos = [[0] * 40 for _ in range(2)]

    def decode_frame(self, frame, h):
        """frame is the whole frame (header included). Returns interleaved float samples or None."""
        bs = _Bits(frame[4:], 0)
        if h.crc:
            bs.get(16)
        main_data_begin, grs = _read_side_info(bs, h)
        side_end = bs.pos
        have = min(len(self.reserv), main_data_begin)
        data = self.reserv[len(self.reserv) - have:] + bytes(frame[4 + side_end // 8:]) if have else \
            bytes(frame[4 + side_end // 8:])
        success = len(self.reserv) >= main_data_begin
        mb = _Bits(data, 0, len(data) * 8)
        out = []
        if success:
            nch = h.channels
            for igr in range(2 if h.mpeg1 else 1):
                gr = grs[igr * nch:(igr + 1) * nch]
                grbuf = [[0.0] * 576 for _ in range(2)]
                self._decode_granule(h, mb, gr, nch, grbuf)
                pcm = [0.0] * (576 * nch)
                _synth_granule(self.qmf, grbuf, nch, pcm, 0)
                out.extend(pcm)
        # save reservoir
        pos = (mb.pos + 7) // 8
        remains = mb.limit // 8 - pos
        if remains > 511:
            pos += remains - 511
            remains = 511
        self.reserv = data[pos:pos + remains] if remains > 0 else b""
        return np.asarray(out, dtype=np.float32) / 32768.0 if success else None

    def _decode_granule(self, h, bs, gr, nch, grbuf):
        for ch in range(nch):
            limit = bs.pos + gr[ch].part23
            scf = _decode_scalefactors(h, self.ist_pos[ch], bs, gr[ch], ch)
            _huffman(grbuf[ch], bs, gr[ch], scf, limit)
        if h.ist:
            _intensity(grbuf, self.ist_pos[1], gr, h)
        elif h.ms:
            _midside(grbuf, 0, 576)
        for ch in range(nch):
            g = gr[ch]
            x = grbuf[ch]
            aa_bands = 31
            n_long_bands = (2 if g.mixed else 0) << (1 if h.my_rate == 2 else 0)
            if g.n_short:
                aa_bands = n_long_bands - 1
                _reorder(x, n_long_bands * 18, g.sfbtab, g.n_long)
            _antialias(x, aa_bands)
            _imdct_gr(x, self.overlap[ch], g.block_type, n_long_bands)
            _change_sign(x)


def read_mp3(data):
    """Decode a whole MP3 file held in bytes. Returns (float32 samples shaped (frames, channels), sample rate)."""
    data = bytes(data)
    i = _skip_id3(data)
    n = len(data)
    dec = Decoder()
    chunks = []
    rate = None
    channels = None
    while i + 4 <= n:
        if not _valid(data[i:i + 4]):
            i += 1
            continue
        h = _Header(data[i:i + 4])
        size = h.frame_bytes + h.padding
        if h.layer != 3 or not h.hz or not size:
            i += 1
            continue
        if i + size < n and not _valid(data[i + size:i + size + 4]) and i + size + 128 != n \
                and data[i + size:i + size + 3] != b"TAG":
            i += 1
            continue
        if i + size > n:
            break
        if rate is None:
            rate, channels = h.hz, h.channels
        elif (h.hz, h.channels) != (rate, channels):
            raise Mp3Error("sample rate or channel count changes part way through")
        try:
            pcm = dec.decode_frame(data[i:i + size], h)
        except Mp3Error:
            dec = Decoder()
            pcm = None
        if pcm is not None:
            chunks.append(pcm)
        i += size
    if rate is None:
        raise Mp3Error("no MP3 audio found")
    flat = np.concatenate(chunks) if chunks else np.zeros(0, np.float32)
    return flat.reshape(-1, channels), rate
