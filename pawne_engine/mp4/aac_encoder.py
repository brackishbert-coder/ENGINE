"""Pawn-E experimental, self-contained AAC-LC (long-window) encoder.

Pure Python standard library, no media encoder dependencies. AudioSpecificConfig,
raw single_channel_element / channel_pair_element and spectral codebook 1.

This is an intentionally narrow, low-bitrate encoder (48 kHz; 1 or 2 independent
channels) designed to establish original bitstream production, not high-fidelity
music compression. It supports a small range of quantized spectral coefficients.
"""
from __future__ import annotations
from dataclasses import dataclass
import math

AAC_SAMPLE_RATE = 48000
AAC_FRAME_SAMPLES = 1024
AAC_SAMPLE_RATE_INDEX = 3  # 48000 Hz
# ISO/IEC 14496-3: 48 kHz long-window scale-factor-band boundaries.
SFB_OFFSETS = (0,4,8,12,16,20,24,28,32,36,40,48,56,64,72,80,88,96,
               108,120,132,144,160,176,196,216,240,264,292,320,352,384,
               416,448,480,512,544,576,608,640,672,704,736,768,800,832,864,896,928,1024)
# AAC spectral Huffman codebook 1 normative codes: all-zero and singleton quads.
# Other quads are not used by the narrow encoder; any other pattern is rejected.
CB1 = {
    (0,0,0,0): (0,1),
    (1,0,0,0): (16,5), (-1,0,0,0): (17,5),
    (0,0,0,-1): (18,5), (0,1,0,0): (19,5),
    (0,0,0,1): (20,5), (0,0,-1,0): (21,5),
    (0,0,1,0): (22,5), (0,-1,0,0): (23,5),
}

# Scale-factor delta codes (delta -> bit string). Found by feeding test frames to a decoder and seeing what each string means.
SF_DELTA = {0:'0',-1:'100',1:'1010',-2:'1011',2:'1100',-3:'11010',3:'11011',-4:'111000',4:'111001',-5:'111010',5:'111011',
            6:'1111000',-6:'1111001',7:'1111010',-7:'11110110',8:'11110111',-8:'11111000',9:'11111001',-9:'11111010'}
SF_BITS = {d: len(c) for d, c in SF_DELTA.items()}


class Bits:
    def __init__(self): self.bits = []
    def put(self, val: int, width: int):
        if width < 0 or val < 0 or val >= 1 << width: raise ValueError((val,width))
        self.bits.extend((val >> i)&1 for i in range(width-1,-1,-1))
    def bytes(self) -> bytes:
        self.bits.extend([0] * ((-len(self.bits)) % 8))
        return bytes(sum(self.bits[i+j] << (7-j) for j in range(8)) for i in range(0,len(self.bits),8))


def asc(channels: int=1) -> bytes:
    if channels not in (1,2): raise ValueError('mono and stereo only')
    b = Bits(); b.put(2,5); b.put(AAC_SAMPLE_RATE_INDEX,4); b.put(channels,4); b.put(0,3)
    return b.bytes()


def _channel(b: Bits, q: list[int], gain: int, max_sfb: int):
    """One individual_channel_stream. All active bands use cb1, delta SF zero."""
    if len(q)!=1024 or not (0<=gain<=255) or not (0<=max_sfb<=49): raise ValueError('invalid ICS')
    b.put(gain,8)
    b.put(0,1) # reserved
    b.put(0,2) # ONLY_LONG_SEQUENCE
    b.put(0,1) # window_shape=SINE
    b.put(max_sfb,6)
    b.put(0,1) # predictor_data_present
    # section data, split segments of at most 31 bands (5-bit escape=31)
    if max_sfb:
        b.put(1,4)    # section codebook 1
        remaining=max_sfb
        while remaining>=31:
            b.put(31,5); remaining-=31
        b.put(remaining,5)
    # Each active sfb has a scalefactor. Coded delta 0 is 1 bit '0'.
    for _ in range(max_sfb): b.put(0,1)
    b.put(0,1) # pulse_data_present
    b.put(0,1) # tns_data_present
    b.put(0,1) # gain_control_data_present
    for k in range(0,SFB_OFFSETS[max_sfb],4):
        quad=tuple(q[k:k+4]); code=CB1.get(quad)
        if code is None: raise ValueError(f'unsupported codebook-1 quad {quad} at {k}')
        b.put(*code)


def encode_spectral(quantized: list[list[int]], gain: int=170, max_sfb: int=30) -> bytes:
    """Encode exactly 1024 quantized MDCT coefficients per channel."""
    if len(quantized) not in (1,2): raise ValueError('mono/stereo only')
    b=Bits()
    if len(quantized)==1:
        b.put(0,3); b.put(0,4) # ID_SCE, element_instance_tag
        _channel(b,quantized[0],gain,max_sfb)
    else:
        b.put(1,3); b.put(0,4) # ID_CPE
        b.put(0,1) # common_window=0
        _channel(b,quantized[0],gain,max_sfb)
        _channel(b,quantized[1],gain,max_sfb)
    b.put(7,3) # ID_END
    return b.bytes()


def encode_silence(channels: int=1) -> bytes:
    return encode_spectral([[0]*1024 for _ in range(channels)],gain=100,max_sfb=0)


_MDCT_CACHE = {}


def _mdct_matrix(max_bins: int):
    """Window folded into the MDCT basis for the first max_bins bins: a (2048, max_bins) table, built once."""
    m = _MDCT_CACHE.get(max_bins)
    if m is None:
        import numpy as np
        n = np.arange(2048)[:, None]
        k = np.arange(max_bins)[None, :]
        window = np.sin(np.pi / 2048 * (np.arange(2048) + 0.5))[:, None]
        m = window * np.cos(np.pi / 1024 * (n + 0.5 + 512) * (k + 0.5))
        _MDCT_CACHE[max_bins] = m
    return m


def _mdct_sparse(pcm2048, max_bins: int):
    """MDCT of 2048 overlapped samples at the first max_bins bins (AAC long sine window)."""
    if len(pcm2048)!=2048: raise ValueError('need 2048 overlapped samples')
    import numpy as np
    return (np.asarray(pcm2048, dtype=float) @ _mdct_matrix(max_bins)).tolist()


def _choose_gain(spectra, top: int):
    """Pick the global gain whose one-per-four-bin quantization leaves the least squared error."""
    import numpy as np
    groups = [np.asarray(v[:top // 4 * 4], dtype=float).reshape(-1, 4) for v in spectra]
    peak = max(float(np.abs(g).max()) for g in groups)
    g0 = int(round(100 + 4 * math.log2(max(peak, 1.e-20))))
    best, best_err = g0, None
    for gain in range(max(0, g0 - 24), min(255, g0 + 4) + 1):
        scale = 2 ** ((gain - 100) / 4)
        err = 0.0
        for g in groups:
            mag = np.abs(g)
            top1 = mag.max(axis=1)
            keep = top1 >= 0.5 * scale
            err += float((mag ** 2).sum() - (top1[keep] ** 2).sum() + ((top1[keep] - scale) ** 2).sum())
        if best_err is None or err < best_err:
            best, best_err = gain, err
    return max(0, min(255, best))


def _channel2(b: Bits, q: list[int], sfs: list, max_sfb: int):
    """One individual_channel_stream. sfs[i] is the scale factor of band i, or None when the band is silent (codebook 0)."""
    if len(q)!=1024 or not (0<=max_sfb<=49) or len(sfs)!=max_sfb: raise ValueError('invalid ICS')
    coded=[v for v in sfs if v is not None]
    gain=coded[0] if coded else 100
    b.put(gain,8)
    b.put(0,1); b.put(0,2); b.put(0,1)
    b.put(max_sfb,6)
    b.put(0,1)
    i=0
    while i<max_sfb:               # sections: runs of the same codebook (0 silent, 1 coded)
        cb=0 if sfs[i] is None else 1
        j=i
        while j<max_sfb and (sfs[j] is None)==(cb==0): j+=1
        b.put(cb,4)
        run=j-i
        while run>=31:
            b.put(31,5); run-=31
        b.put(run,5)
        i=j
    prev=gain
    for v in sfs:
        if v is None: continue
        d=v-prev
        if d not in SF_DELTA: raise ValueError(f'scale factor step {d} out of range')
        for ch in SF_DELTA[d]: b.put(int(ch),1)
        prev=v
    b.put(0,1); b.put(0,1); b.put(0,1)
    for band in range(max_sfb):
        if sfs[band] is None: continue
        for k in range(SFB_OFFSETS[band],SFB_OFFSETS[band+1],4):
            quad=tuple(q[k:k+4]); code=CB1.get(quad)
            if code is None: raise ValueError(f'unsupported codebook-1 quad {quad} at {k}')
            b.put(*code)


def encode_bands(channels_data: list, max_sfb: int) -> bytes:
    """channels_data: per channel (quantized 1024 ints, scale factor per band or None)."""
    b=Bits()
    if len(channels_data)==1:
        b.put(0,3); b.put(0,4)
        _channel2(b,channels_data[0][0],channels_data[0][1],max_sfb)
    else:
        b.put(1,3); b.put(0,4); b.put(0,1)
        for q,sfs in channels_data: _channel2(b,q,sfs,max_sfb)
    b.put(7,3)
    return b.bytes()


STEP_OFFSET = 164   # a coded +-1 has size 2 ** ((scale factor - 164) / 4) in the units of _mdct_sparse


def shape_channel(values, max_sfb: int, keep=0.55, floor_db=-68.0, span=64, change_cost=0.35, bias_db=1.5):
    """Pick one scale factor per band and the +-1 pulses so each band keeps the energy it has in the source.
    values: MDCT bins from _mdct_sparse. Returns (quantized list of 1024 ints, scale factors with None for silent bands)."""
    import numpy as np
    x = np.asarray(values, float)
    edges = SFB_OFFSETS[:max_sfb + 1]
    sq = x * x
    band_e = np.array([float(sq[edges[i]:edges[i + 1]].sum()) for i in range(max_sfb)])
    peak_e = band_e.max()
    q = np.zeros(1024, int)
    if peak_e < 1e-18:
        return q.tolist(), [None] * max_sfb
    active = [i for i in range(max_sfb) if band_e[i] > peak_e * 10 ** (floor_db / 10)]
    if not active:
        return q.tolist(), [None] * max_sfb
    top = int(round(STEP_OFFSET + 4 * np.log2(max(float(np.sqrt(peak_e)), 1e-12)) + 4))
    cands = np.arange(max(0, top - span), min(255, top) + 1)
    steps = 2.0 ** ((cands - STEP_OFFSET) / 4)
    # every band and every candidate at once. A band shorter than the widest is padded with zeros, which
    # are below every step and so add no pulses; the arithmetic on each real entry is the same, in the same
    # order, as doing one band at a time.
    widths = [(edges[i + 1] - edges[i]) // 4 for i in active]
    quads = np.zeros((len(active), max(widths)))
    for r, i in enumerate(active):
        quads[r, :widths[r]] = np.abs(x[edges[i]:edges[i + 1]]).reshape(-1, 4).max(1)
    n = (quads[:, :, None] >= keep * steps[None, None, :]).sum(1)             # (bands, candidates)
    with np.errstate(divide="ignore", invalid="ignore"):
        every = np.abs(10 * np.log10(n * steps[None, :] * steps[None, :] / band_e[active][:, None]) - bias_db)
    cost = np.where(n > 0, every, 1e9)
    # path over bands, scale factor may move by at most 9 steps between coded bands.
    # The C writer does this when it is built (it is four fifths of this encoder and only adds and
    # comparisons, so it gives the same answer to the bit); the numpy below stays as the reference.
    deltas = sorted(SF_DELTA)
    from . import aac_fast
    path = aac_fast.sf_path(cost, deltas, [change_cost * SF_BITS[d] for d in deltas])
    if path is None:
        best = cost[0].copy(); back = []
        for r in range(1, len(active)):
            new = np.full(len(cands), 1e18); arg = np.zeros(len(cands), int)
            for d in deltas:
                pen = change_cost * SF_BITS[d]
                if d >= 0:
                    cand = best[:len(cands) - d] + pen if d else best + pen
                    idx = np.arange(d, len(cands)) if d else np.arange(len(cands))
                    src = np.arange(len(cands) - d)
                else:
                    cand = best[-d:] + pen; idx = np.arange(len(cands) + d); src = np.arange(-d, len(cands))
                better = cand < new[idx]
                new[idx[better]] = cand[better]; arg[idx[better]] = src[better]
            best = new + cost[r]; back.append(arg)
        k = int(best.argmin()); path = [k]
        for arg in reversed(back):
            k = int(arg[k]); path.append(k)
        path.reverse()
    sfs = [None] * max_sfb
    for r, i in enumerate(active):
        c = path[r]; st = steps[c]
        seg = x[edges[i]:edges[i + 1]].reshape(-1, 4)
        j = np.abs(seg).argmax(1); m = np.abs(seg)[np.arange(len(seg)), j]
        on = m >= keep * st
        if not on.any():
            continue
        sfs[i] = int(cands[c])
        pos = edges[i] + np.arange(len(seg)) * 4 + j
        q[pos[on]] = np.sign(seg[np.arange(len(seg)), j][on]).astype(int)
    # a silent band between coded bands must not break the step limit: re-link by clamping
    prev = None
    for i in range(max_sfb):
        if sfs[i] is None: continue
        if prev is not None and abs(sfs[i] - prev) > 9:
            sfs[i] = prev + (9 if sfs[i] > prev else -9)
            # a clamped band keeps its pulses; its level is only a little off
        prev = sfs[i]
    return q.tolist(), sfs


@dataclass
class AACLCEncoder:
    channels: int=1
    max_sfb: int=40
    def __post_init__(self):
        if self.channels not in (1,2): raise ValueError('channels must be 1 or 2')
        if not 1<=self.max_sfb<=49: raise ValueError('max_sfb range')
        self.previous=[[0.]*1024 for _ in range(self.channels)]
    @property
    def audio_specific_config(self): return asc(self.channels)
    def encode(self, pcm: list[list[float]]) -> bytes:
        if len(pcm)!=self.channels or any(len(x)!=1024 for x in pcm):
            raise ValueError('1024 samples per channel required')
        spectra=[]
        for c in range(self.channels):
            samples=self.previous[c]+list(pcm[c]); self.previous[c]=list(pcm[c])
            spectra.append(_mdct_sparse(samples,SFB_OFFSETS[self.max_sfb]))
        if max(abs(v) for values in spectra for v in values) < 1.e-10: return encode_silence(self.channels)
        return encode_bands([shape_channel(values,self.max_sfb) for values in spectra],self.max_sfb)
