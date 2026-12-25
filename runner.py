# -*- coding: utf-8 -*-
"""Führt einen Look aus. Wird von Mix-Studio als eigener Prozess gestartet.

  runner.py info    <look-ordner>                      -> JSON mit Name, Reglern, Loop-Länge
  runner.py prepare <look-ordner>                      -> Caches anlegen (z. B. Fließfeld)
  runner.py preview <look-ordner> <ziel-ordner>        -> Vorschaubilder als PNG
  runner.py render  <look-ordner> <out.mp4> <start> <anzahl>

Einstellungen kommen als Umgebungsvariablen (BPM, BARS, OFFSET, TITLE, SUB, DATE, Regler-Werte).
Meldungen an Mix-Studio beginnen mit "@@".
"""
import json
import os
import subprocess
import sys

import numpy as np


def melde(art, daten=""):
    sys.stdout.write(f"@@{art} {daten}\n")
    sys.stdout.flush()


def lade_look(ordner):
    sys.path.insert(0, ordner)
    os.chdir(ordner)
    import look  # noqa: E402
    return look


def main():
    befehl, ordner = sys.argv[1], os.path.abspath(sys.argv[2])
    if befehl == "render":
        import cv2
        cv2.setNumThreads(1)
    look = lade_look(ordner)

    if befehl == "info":
        melde("INFO", json.dumps({
            "name": getattr(look, "NAME", os.path.basename(ordner)),
            "name_en": getattr(look, "NAME_EN", None),
            "beat_sync": bool(getattr(look, "BEAT_SYNC", False)),
            "regler": getattr(look, "REGLER", []),
            "loop": int(look.LOOP),
        }, ensure_ascii=False))
        return

    state = look.setup()
    if befehl == "prepare":
        melde("OK")
        return

    offset = int(os.environ.get("OFFSET", 0)) if getattr(look, "BEAT_SYNC", False) else 0

    if befehl == "preview":
        from PIL import Image
        ziel = sys.argv[3]
        os.makedirs(ziel, exist_ok=True)
        if hasattr(look, "preview_frames"):
            bilder = look.preview_frames()
        else:
            L = look.LOOP
            bilder = [("Anfang", 0), ("Viertel", L // 4), ("Mitte", L // 2), ("Dreiviertel", 3 * L // 4)]
        ergebnis = []
        for i, (name, f) in enumerate(bilder):
            pfad = os.path.join(ziel, f"vorschau_{i}.png")
            Image.fromarray(np.asarray(look.render(int(f) % look.LOOP, state), np.uint8)).save(pfad)
            ergebnis.append([name, pfad])
            melde("BILD", i + 1)
        melde("PREVIEW", json.dumps(ergebnis, ensure_ascii=False))
        return

    if befehl == "render":
        ziel, start, anzahl = sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
        enc = subprocess.Popen(
            ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", "1920x1080", "-r", "30", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "14",
             "-pix_fmt", "yuv420p", "-g", "60", ziel],
            stdin=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for f in range(start, start + anzahl):
            bild = np.ascontiguousarray(np.asarray(look.render((f + offset) % look.LOOP, state), np.uint8))
            enc.stdin.write(bild.tobytes())
            melde("F", f)
        enc.stdin.close()
        if enc.wait() != 0:
            melde("FEHLER", "ffmpeg")
            sys.exit(1)
        melde("OK")
        return

    raise SystemExit(f"Unbekannter Befehl: {befehl}")


if __name__ == "__main__":
    main()
