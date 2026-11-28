# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Outside check (an outside decoder is the judge, never part of making a film): frames encoded by the engine's compressing
H.264 encoder are decoded by ffmpeg and compared sample by sample with the encoder's own rebuild. Every frame must match exactly.

    python3 -m pawne_engine.qa_outside_tools.h264_exactness [width height frames qp keyframe_every]"""
import subprocess, sys, tempfile
import numpy as np
from ..mp4.h264_transform import TransformEncoder
from ..mp4.mp4_writer import MP4Writer


def check(W=200, H=120, n=24, qp=28, key=10, seed=1):
    rng = np.random.default_rng(seed); base = rng.integers(0, 256, (H, W, 3)).astype(np.int16)
    base[:, : W // 2] //= 8                                                      # a dark half, like the films' black ground
    enc = TransformEncoder(W, H, 10, keyframe_interval=key, qp=qp); recs, samples = [], []
    for i in range(n):
        a = np.roll(base, (i * 3, i * 5), (0, 1)); a[(i * 7) % H:(i * 7) % H + 9] = 255 - a[(i * 7) % H:(i * 7) % H + 9]
        d, k = enc.encode_frame(np.clip(a + rng.integers(-3, 4, a.shape), 0, 255).astype(np.uint8).tobytes())
        samples.append((d, k)); recs.append(tuple(p.copy() for p in enc.reference))
    with tempfile.TemporaryDirectory() as td:
        path = f"{td}/t.mp4"
        with MP4Writer() as w:
            vt = w.add_h264_track(W, H, 10, enc.sps, enc.pps)
            for d, k in samples:
                w.add_sample(vt, d, 1, keyframe=k)
            w.write(path)
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], capture_output=True)
    fs = W * H * 3 // 2; got = r.stdout; frames = len(got) // fs; worst = 0
    for i in range(frames):
        f = np.frombuffer(got[i * fs:(i + 1) * fs], np.uint8); ry, rcb, rcr = recs[i]
        y = f[:W * H].reshape(H, W); cb = f[W * H:W * H * 5 // 4].reshape(H // 2, W // 2); cr = f[W * H * 5 // 4:].reshape(H // 2, W // 2)
        worst = max(worst, int(np.abs(y.astype(int) - ry[:H, :W]).max()), int(np.abs(cb.astype(int) - rcb[:H // 2, :W // 2]).max()), int(np.abs(cr.astype(int) - rcr[:H // 2, :W // 2]).max()))
    return {"frames": n, "decoded": frames, "largest_difference": worst, "decoder_messages": r.stderr.decode()[:300]}


if __name__ == "__main__":
    args = [int(x) for x in sys.argv[1:]]
    res = check(*args); print(res)
    sys.exit(0 if res["decoded"] == res["frames"] and res["largest_difference"] == 0 and not res["decoder_messages"] else 1)
