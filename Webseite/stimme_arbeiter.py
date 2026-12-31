"""Speaks sentences with Piper. Its own process: it needs a lot of memory and is only started when somebody listens.

One JSON line in, one JSON line out. The website keeps running if this ends.
"""
from __future__ import annotations

import json
import os
import sys
import wave

RATE = 24000


def speak(voice, order):
    import numpy as np
    from piper_tts import SynthesisConfig
    settings = SynthesisConfig(length_scale=order["laenge"], noise_scale=order["leben"], noise_w_scale=order["rhythmus"])
    sound = np.concatenate([np.frombuffer(piece.audio_int16_bytes, dtype=np.int16) for piece in voice.synthesize(order["text"], settings)] or [np.zeros(1, np.int16)])
    # Another pitch: play it faster or slower. "laenge" makes up for the changed length.
    count = max(1, int(len(sound) * RATE / (voice.config.sample_rate * order["hoehe"])))
    sound = np.interp(np.linspace(0, len(sound) - 1, count), np.arange(len(sound)), sound)
    sound = np.concatenate([sound, np.zeros(int(RATE * order["pause"]))]).astype("<i2")
    part = order["ziel"] + ".teil"
    with wave.open(part, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(sound.tobytes())
    os.replace(part, order["ziel"])


def main():
    if hasattr(os, "nice"):
        os.nice(5)  # The live chat is more important.
    import onnxruntime
    from piper_tts import PiperVoice
    voice = PiperVoice.load(sys.argv[1])
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads, options.inter_op_num_threads = min(4, max(1, (os.cpu_count() or 2) // 2)), 1
    voice.session = onnxruntime.InferenceSession(sys.argv[1], sess_options=options, providers=["CPUExecutionProvider"])
    print(json.dumps({"bereit": True}), flush=True)
    for line in sys.stdin:
        try:
            speak(voice, json.loads(line))
            print(json.dumps({"ok": True}), flush=True)
        except Exception as exc:  # The text may be private: only the kind of fault leaves this place.
            print(json.dumps({"ok": False, "art": type(exc).__name__}), flush=True)


if __name__ == "__main__":
    main()
