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


@dataclass
class AACLCEncoder:
    channels: int=1
    max_sfb: int=30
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
        peak=max(abs(v) for values in spectra for v in values)
        if peak < 1.e-10: return encode_silence(self.channels)
        # Quantize to at most one nonzero coefficient per 4-bin group.
        # The magnitude of q=1 dequantizes to 2^((global_gain-100)/4).
        gain=_choose_gain(spectra,SFB_OFFSETS[self.max_sfb])
        scale=2**((gain-100)/4)
        quants=[]
        for values in spectra:
            q=[0]*1024
            for k in range(0,len(values),4):
                part=values[k:k+4]
                j=max(range(len(part)),key=lambda i:abs(part[i]))
                if abs(part[j])>=0.5*scale: q[k+j]=1 if part[j]>0 else -1
            quants.append(q)
        return encode_spectral(quants,min(gain+64,255),self.max_sfb)
