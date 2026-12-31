"""Speaks fixed sentences of the website in advance, so that they start at once even on a slow server.

    python Allgemein/stimme_vorsprechen.py texte.json STIMME.onnx ZIELORDNER [TEIL ANZAHL]

texte.json: [["jarvis", "Ein Satz."], ...]. Needs piper-tts and ffmpeg. The files belong into the private folder
of the website under stimme/fest. Whoever changes a sentence loses nothing: the server speaks it when it is needed.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def tools():
    """Only the names and the word list of the website, without starting it."""
    import types
    stand_in = types.ModuleType("social_api")
    for name in ("ApiError", "one_line", "read_json", "route", "signed_in"):
        setattr(stand_in, name, (lambda handler: handler) if name == "route" else Exception)
    web = types.ModuleType("aiohttp")
    web.web = None
    sys.modules.setdefault("social_api", stand_in)
    sys.modules.setdefault("aiohttp", web)
    sys.path.insert(0, str(ROOT / "Webseite"))
    import stimme_api
    import stimme_arbeiter
    return stimme_api, stimme_arbeiter


def main():
    texts, model, target = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2], Path(sys.argv[3])
    part, count = (int(value) for value in sys.argv[4:6]) if len(sys.argv) > 5 else (0, 1)
    api, worker = tools()
    from piper_tts import PiperVoice
    voice = PiperVoice.load(model)
    target.mkdir(parents=True, exist_ok=True)
    done = 0
    with tempfile.TemporaryDirectory() as folder:
        for who, text in texts[part::count]:
            file, words = target / (api.identity(who, text) + ".mp3"), api.spoken(text)
            if file.exists() or not words:
                continue
            sound = str(Path(folder) / "satz.wav")
            worker.speak(voice, {"text": words, "ziel": sound, **api.VOICES[who]})
            new = file.with_suffix(".teil.mp3")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", sound, "-af", "loudnorm=I=-17:TP=-2", "-ar", "44100", "-ac", "1", "-b:a", "56k", str(new)], check=True)
            new.replace(file)
            done += 1
    print(f"Teil {part + 1}: {done} Sätze gesprochen.")


if __name__ == "__main__":
    main()
