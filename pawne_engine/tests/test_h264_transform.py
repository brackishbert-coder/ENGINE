import numpy as np
from pawne_engine.mp4.h264_transform import TransformEncoder, forward, inverse, dequantize, quantize, write_block, Bits
from pawne_engine.mp4 import cavlc_tables as T


def test_unchanged_picture_is_all_skipped_and_tiny():
    W, H = 64, 48; a = np.random.default_rng(0).integers(0, 256, (H, W, 3)).astype(np.uint8).tobytes()
    e = TransformEncoder(W, H, 10, keyframe_interval=100, qp=28)
    k, _ = e.encode_frame(a); p, key = e.encode_frame(a)
    assert not key and len(p) < 20 and e.stats["coded"] == 0


def test_rebuild_tracks_the_picture_and_never_drifts():
    W, H = 64, 48; rng = np.random.default_rng(1); base = rng.integers(0, 256, (H, W, 3)).astype(np.int16)
    e = TransformEncoder(W, H, 10, keyframe_interval=1000, qp=24)
    for i in range(30):
        a = np.clip(np.roll(base, i, 1) + rng.integers(-2, 3, base.shape), 0, 255).astype(np.uint8)
        e.encode_frame(a.tobytes())
    from pawne_engine.mp4.h264_motion import rgb_to_yuv420_np
    y = rgb_to_yuv420_np(a.tobytes(), W, H)[0]
    assert np.abs(e.reference[0].astype(int) - y.astype(int)).mean() < 4.0


def test_transform_round_trip_is_close_at_fine_quantizer():
    x = np.random.default_rng(2).integers(-60, 60, (8, 4, 4)).astype(np.int64)
    r = inverse(dequantize(quantize(forward(x), 4), 4))
    assert np.abs(r - x).max() <= 2


def test_cavlc_known_codes():
    """single +1 at the start of a block, nC 0: coeff_token '01', sign 0, total_zeros(1, 0) '1' -> '0101'"""
    B = Bits(); assert write_block(B, [1] + [0] * 15, 0, 16) == 1 and "".join(B.p) == "0101"
    B = Bits(); write_block(B, [0] * 16, 0, 16); assert "".join(B.p) == "1"
    assert T.TOTAL_ZEROS_LEN[0][:3] == [1, 3, 3] and T.GOLOMB_TO_INTER_CBP[0] == 0
