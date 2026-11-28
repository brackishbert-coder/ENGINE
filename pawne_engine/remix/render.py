# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Cut bars out of the recording and join them in the planned order. Joins use a short equal-power crossfade, so no clicks."""
from __future__ import annotations
import numpy as np
from .analysis import analyse
from .plan import make_plan

FADE = 480          # 10 milliseconds


def render_plan(pcm, analysis, plan, mode="remix"):
    """Mode 'both' joins the untouched original and then the remix of it. Style is applied by arrange()."""
    bars = analysis["bars"]
    if mode == "both":
        return _join([pcm, render_plan(pcm, analysis, plan, "remix")])
    if mode == "whole":
        return pcm.copy()                                                       # whole means untouched, intro and tail included
    pieces = []
    for st in plan:
        a, b = bars[st["bar"]]
        n = b - a
        lo, hi = a + int(st["part"][0] * n), a + int(st["part"][1] * n)
        seg = pcm[:, lo:hi].copy()
        if st["reverse"]:
            seg = seg[:, ::-1].copy()
        pieces.append(seg * st["gain"])
    first = bars[0][0]
    out = [pcm[:, :first]] if first > 0 else []
    out += pieces
    out.append(pcm[:, bars[-1][1]:])
    result = _join(out)
    peak = float(np.abs(result).max())
    return result * (0.92 / peak) if peak > 0.92 else result


def _join(out):
    result = out[0]
    t = np.linspace(0, np.pi / 2, FADE)
    fo, fi = np.cos(t), np.sin(t)
    for seg in out[1:]:
        if result.shape[1] >= FADE and seg.shape[1] >= FADE:
            mix = result[:, -FADE:] * fo + seg[:, :FADE] * fi
            result = np.concatenate([result[:, :-FADE], mix, seg[:, FADE:]], axis=1)
        else:
            result = np.concatenate([result, seg], axis=1)
    return result


def arrange(pcm, analysis, mode="remix", seed=0, intensity=0.5, style=None):
    """The one call used by the command lines: plan, cut, and (if a style is named) lay the style over the remixed part only.
    Returns (audio, plan). For mode 'both' the original is untouched and the styled remix follows it."""
    plan = make_plan(analysis, mode, seed, intensity)
    if mode == "whole":
        return pcm.copy(), plan
    remixed = render_plan(pcm, analysis, plan, "remix")
    if style:
        from .styles import apply_style
        bars = analyse(remixed)["bars"]
        remixed = apply_style(remixed, bars, style, seed, intensity)
    return (_join([pcm, remixed]) if mode == "both" else remixed), plan


def remix_file(path, out, mode="remix", seed=0, intensity=0.5, style=None):
    from ..readers.formats import read_audio
    from ..ingest.sync import to_48k
    from ..music import write_wav
    s, r = read_audio(path)
    pcm = to_48k(s, r).T if to_48k(s, r).shape[0] != 2 else to_48k(s, r)
    a = analyse(pcm)
    res, plan = arrange(pcm, a, mode, seed, intensity, style)
    write_wav(out, res)
    return a, plan, res
