# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Robot speech: the espeak-ng library (from the espeakng-loader package) called directly, rendering to a numpy array."""
import ctypes, numpy as np, espeakng_loader as L

_lib = ctypes.CDLL(L.get_library_path())
_buf = []
CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p)

def _cb(wav, n, ev):
    if wav and n > 0:
        _buf.append(np.ctypeslib.as_array(wav, shape=(n,)).copy())
    return 0
_cbf = CB(_cb)
_sr = _lib.espeak_Initialize(1, 0, L.get_data_path().encode(), 0)   # AUDIO_OUTPUT_SYNCHRONOUS
_lib.espeak_SetSynthCallback(_cbf)
_lib.espeak_SetVoiceByName(b"en-us")

def say(text, speed=150, pitch=55):
    _buf.clear()
    _lib.espeak_SetParameter(1, speed, 0)   # rate
    _lib.espeak_SetParameter(3, pitch, 0)   # pitch
    t = text.encode()
    _lib.espeak_Synth(t, len(t) + 1, 0, 0, 0, 1, None, None)   # espeakCHARS_UTF8 = 1
    _lib.espeak_Synchronize()
    x = np.concatenate(_buf).astype(np.float32) / 32768.0 if _buf else np.zeros(1, np.float32)
    return x, _sr

if __name__ == "__main__":
    import soundfile as sf
    x, sr = say("Hello, world. This is Claude.")
    print(len(x) / sr, sr)
    sf.write("tts_test.wav", x, sr)
