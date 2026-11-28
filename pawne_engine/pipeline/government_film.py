# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""A music video of the recorded Pawn-E government played on the characters read from the art (see government.py).
One song; three acts, one per art page and structure page; what the walkers learned in one act is still linked in the next."""
from __future__ import annotations
import argparse, json
import numpy as np


def make_government_film(song, out, themes, structures, government, grammar=None, seed=0, seconds=130.0, fps=8, log=print, workers=0):
    from ..mp4.aac_encoder import AAC_SAMPLE_RATE
    from ..mp4.director_bridge import render_director_mp4
    from ..readers.formats import read_audio
    from ..director.chain import ChainDirector
    from ..director.toolkit import get_toolkit
    from ..ingest.sync import RATE, to_48k
    from ..characters.extract import read_page
    from .cutout_scene import cutout_scene
    from .art_scene import voices_audio
    from .story_film import _structure
    from .government import load_government, load_grammar, GovernmentHook
    s, r = read_audio(str(song)); pcm = to_48k(s, r); pcm = pcm if pcm.shape[0] == 2 else pcm.T
    pcm = pcm[:, : int(seconds * RATE)]; mix = pcm.copy(); seconds = pcm.shape[1] / RATE
    gov = load_government(government); gram = load_grammar(grammar)
    arts = [read_page(p, seed + i) for i, p in enumerate(themes)]; structs = [_structure(x, "doodle", ()) for x in structures]
    log("art read as characters: " + ", ".join(f"{len(a['characters'])} characters" for a in arts))
    tk = get_toolkit("doodle"); chain = ChainDirector("Pawn-E government film"); runs = []; carry = []
    edges = [seconds * k / len(arts) for k in range(len(arts) + 1)]
    for k in range(len(arts)):
        t0, t1 = edges[k], edges[k + 1]
        hook = GovernmentHook(gov, gram, t0, t1, seed + k, carry)
        sc = {"beat": "party", "start": 0.0, "end": t1 - t0}
        d, voices, run = cutout_scene(tk, sc, arts[k], structs[k % len(structs)], {}, fps, seed + k, 5, False, True, True, hook)
        carry = hook.learned; runs.append({"act": k, "from": round(t0, 2), "to": round(t1, 2), "art_page": k, **run})
        st = voices_audio(voices, t1 - t0, fps); a = int(round(t0 * RATE)); b = min(mix.shape[1], a + st.shape[1])
        if b > a:
            mix[:, a:b] += 0.35 * st[:, : b - a]
        chain.add(d)
    peak = float(np.abs(mix).max())
    if peak > 0.92:
        mix *= 0.92 / peak
    chain_ms = sum(ms for _, ms in chain.specs); count = max(1, round(chain_ms * fps / 1000)); want = count * AAC_SAMPLE_RATE // fps
    mix = mix[:, :want] if mix.shape[1] >= want else np.pad(mix, ((0, 0), (0, want - mix.shape[1])))
    log(f"film {chain_ms / 1000:.1f} s, {count} frames")
    render_director_mp4(chain, out, fps=fps, width=720, height=480, pcm=mix, channels=2, workers=workers)
    with open(str(out) + ".ledger.json", "w") as fh:
        json.dump({"what": "for every act: the walkers (which character stands for which), every recorded exchange as it was played (delivered, learned, whether it opened a link, loops and pieces after), "
                           "the open offers, the topology, and the clocks' agreement and plane speeds every half second", "acts": runs}, fh)
    return {"output": str(out), "seconds": round(chain_ms / 1000, 2), "acts": runs}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="pawne_engine.pipeline.government_film")
    ap.add_argument("song"); ap.add_argument("--government", required=True, help="the record a Pawn-E run wrote (meetings, exchanges, codebook, agency)")
    ap.add_argument("--grammar", help="the grammar file, rules written out"); ap.add_argument("--themes", nargs="+", required=True); ap.add_argument("--structures", nargs="+", required=True)
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--seconds", type=float, default=130.0); ap.add_argument("--fps", type=int, default=8); ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    r = make_government_film(a.song, a.out, a.themes, a.structures, a.government, a.grammar, a.seed, a.seconds, a.fps, workers=a.workers)
    print(r["output"], r["seconds"], "s")
