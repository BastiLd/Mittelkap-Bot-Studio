"""Stands in for the real voice: writes a short tone. "kaputt" in a text ends it, "langsam" takes a while."""
import json
import os
import sys
import time
import wave

with open(sys.argv[1], "a", encoding="utf-8") as file:
    file.write(" ".join(sorted(os.environ)) + "\n")
print(json.dumps({"bereit": True}), flush=True)
for line in sys.stdin:
    order = json.loads(line)
    if "kaputt" in order["text"]:
        raise SystemExit(1)
    if "ewig" in order["text"]:
        time.sleep(60)
    if "langsam" in order["text"]:
        time.sleep(.6)
    with wave.open(order["ziel"], "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(8000)
        file.writeframes(b"\x10\x00" * 800)
    with open(os.path.join(os.path.dirname(order["ziel"]), "..", "gesagt.txt"), "a", encoding="utf-8") as file:
        file.write(order["text"] + "\n")
    print(json.dumps({"ok": True}), flush=True)
