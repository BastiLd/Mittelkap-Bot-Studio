"""Vor jedem Commit ausführen: python Allgemein/abgleichen.py

1. Kopiert die Oberfläche aus Webseite/public nach Webseite/static (dort liegt die Fassung des Backends).
2. Setzt eine Versionsnummer an alle Skripte und Stile. Sonst mischt der Zwischenspeicher
   im Handy nach einem Update alte und neue Dateien.
3. Prüft alle Dateien auf Zugangsdaten und private Adressen.
4. Schreibt die Prüfsummen neu.

Mit --pruefen wird nichts geändert; Rückgabewert 1 bedeutet: Es ist noch etwas offen.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
PUBLIC, STATIC = ROOT / "Webseite" / "public", ROOT / "Webseite" / "static"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_repository import MANIFEST, REPORT, normalize_file, scan  # noqa: E402

STAMP = re.compile(r"(/static/[a-z0-9_-]+\.(?:js|css))(?:\?v=[0-9a-f]+)?(?=[\"'])")
PRIVATE_HOST = re.compile(rb"(?i)\b[a-z0-9-]+\.[a-z0-9-]+\.ts\.net\b")  # Networks may have a name of their own.


def read(path):
    return normalize_file(path.name, path.read_bytes())


def version():
    digest = hashlib.sha256()
    for path in sorted((PUBLIC / "static").rglob("*")):
        if path.suffix in {".js", ".css", ".json"} and path.name not in {"manifest.json", "sw.js"}:
            digest.update(path.relative_to(PUBLIC).as_posix().encode() + b"\0" + read(path))
    return digest.hexdigest()[:10]


def surface():
    """Every generated file and its wanted content."""
    number, result = version(), {}
    page = STAMP.sub(rf"\1?v={number}", read(PUBLIC / "index.html").decode("utf-8")).encode("utf-8")
    worker = STAMP.sub(rf"\1?v={number}", read(PUBLIC / "sw.js").decode("utf-8"))
    worker = re.sub(r"const VERSION='[^']*'", f"const VERSION='mk-{number}'", worker).encode("utf-8")
    result[PUBLIC / "index.html"] = page
    result[PUBLIC / "sw.js"] = worker
    for path in (PUBLIC / "static").rglob("*"):
        if path.is_file():
            result[STATIC / path.relative_to(PUBLIC / "static")] = read(path)
    # The same page is reachable below /static/ and, in the backend, at the root.
    for folder in (PUBLIC / "static", STATIC):
        result[folder / "index.html"] = page
        result[folder / "sw.js"] = worker
    result[ROOT / "Allgemein" / "start.py"] = read(ROOT / "start.py")
    return result


def repository_files():
    listed = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8").stdout
    return {name: normalize_file(name, (ROOT / name).read_bytes()) for name in sorted(set(listed.splitlines())) if (ROOT / name).is_file()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pruefen", action="store_true")
    check = parser.parse_args().pruefen
    wanted, changed = surface(), []
    for path, content in wanted.items():
        if not path.is_file() or read(path) != content:
            changed.append(path.relative_to(ROOT).as_posix())
            if not check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
    orphans = [path for path in STATIC.rglob("*") if path.is_file() and path not in wanted]
    for path in orphans:
        changed.append(path.relative_to(ROOT).as_posix() + " (entfällt)")
        if not check:
            path.unlink()
    plan = repository_files()
    # Both bots and the website must agree on rights and orders.
    for leaf in ("control_bus.py", "dashboard_auth.py"):
        if (ROOT / "Jarvis" / "botapp" / leaf).read_bytes() != (ROOT / "Ultron" / "botapp" / leaf).read_bytes():
            print(f"Jarvis und Ultron haben verschiedene {leaf}.", file=sys.stderr)
            return 1
    report = scan({name: content for name, content in plan.items() if name not in {MANIFEST, REPORT}})
    problems = report["blocked_paths"] + report["potential_secrets"] + report["other_snowflake_locations"]
    problems += [{"path": name, "kind": "private_host"} for name, content in plan.items() if PRIVATE_HOST.search(content)]
    if problems:
        print("Bitte zuerst entfernen:", json.dumps(problems, ensure_ascii=False, indent=1), file=sys.stderr)
        return 1
    plan[REPORT] = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    hashes = {name: hashlib.sha256(content).hexdigest() for name, content in sorted(plan.items()) if name != MANIFEST}
    manifest = (json.dumps({"format": 1, "files": hashes}, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    for name, content in ((REPORT, plan[REPORT]), (MANIFEST, manifest)):
        if not (ROOT / name).is_file() or normalize_file(name, (ROOT / name).read_bytes()) != content:
            changed.append(name)
            if not check:
                (ROOT / name).write_bytes(content)
    print(f"{len(hashes)} Dateien geprüft, {len(changed)} {'offen' if check else 'angepasst'}.")
    if check and changed:
        print("\n".join(changed[:40]))
    return 1 if check and changed else 0


if __name__ == "__main__":
    raise SystemExit(main())
