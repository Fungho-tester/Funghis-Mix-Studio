# -*- coding: utf-8 -*-
"""Steuerung: Looks finden, Vorschau, Loop parallel rendern, kodieren, Mix drunterlegen."""
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

from sprache import T

ORDNER = Path(__file__).resolve().parent
LOOKS = ORDNER / "looks"
ARBEIT = ORDNER / "_arbeit"
RUNNER = ORDNER / "runner.py"
KEIN_FENSTER = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PYTHON = sys.executable.replace("pythonw.exe", "python.exe")


def kerne():
    return max(1, min((os.cpu_count() or 4) - 2, 10))


def finde_looks():
    return sorted(p for p in LOOKS.iterdir() if (p / "look.py").exists()) if LOOKS.exists() else []


def _umgebung(werte):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    for k, v in werte.items():
        env[str(k)] = str(v)
    return env


def _starte(args, werte):
    if getattr(sys, "frozen", False):          # fertige .exe: sich selbst als Runner starten (app_start.py)
        befehl = [sys.executable, "--runner"]
    else:
        befehl = [PYTHON, "-u", str(RUNNER)]
    return subprocess.Popen(befehl + [str(a) for a in args], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                            env=_umgebung(werte), creationflags=KEIN_FENSTER)


def _laufen_lassen(args, werte, bei_meldung=None, abbruch=None):
    """Startet runner.py, gibt alle @@-Meldungen weiter, wirft bei Fehler mit dem Python-Fehlertext."""
    proz = _starte(args, werte)
    fehler = []
    threading.Thread(target=lambda: fehler.extend(proz.stderr), daemon=True).start()
    meldungen = []
    for zeile in proz.stdout:
        if abbruch is not None and abbruch.is_set():
            proz.kill()
            raise InterruptedError
        if zeile.startswith("@@"):
            art, _, daten = zeile[2:].rstrip("\n").partition(" ")
            meldungen.append((art, daten))
            if bei_meldung:
                bei_meldung(art, daten)
    proz.wait()
    if proz.returncode != 0:
        raise RuntimeError(T("Der Look ist mit einem Fehler abgebrochen:") + "\n\n" + "".join(fehler)[-1500:])
    return meldungen


def look_info(look_ordner, werte):
    for art, daten in _laufen_lassen(["info", look_ordner], werte):
        if art == "INFO":
            return json.loads(daten)
    raise RuntimeError(T("Der Look hat keine Infos geliefert."))


def vorschau(look_ordner, werte, ziel, bei_bild=None, abbruch=None):
    erg = None
    for art, daten in _laufen_lassen(["preview", look_ordner, ziel], werte,
                                      lambda a, d: bei_bild and a == "BILD" and bei_bild(int(d)), abbruch):
        if art == "PREVIEW":
            erg = json.loads(daten)
    return erg


def _ffmpeg(args, was, abbruch=None, dauer=None, fortschritt=None):
    befehl = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y"] + [str(a) for a in args]
    if fortschritt:
        befehl[-1:-1] = ["-progress", "pipe:1", "-nostats"]
    proz = subprocess.Popen(befehl, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            creationflags=KEIN_FENSTER, cwd=str(ARBEIT))
    fehler = []
    threading.Thread(target=lambda: fehler.extend(proz.stderr), daemon=True).start()
    for zeile in proz.stdout:
        if abbruch is not None and abbruch.is_set():
            proz.kill()
            proz.wait()
            raise InterruptedError
        if fortschritt and dauer and zeile.startswith("out_time_us="):
            try:
                fortschritt(min(int(zeile.split("=", 1)[1]) / 1e6 / dauer, 1.0))
            except ValueError:
                pass
    proz.wait()
    if proz.returncode != 0:
        raise RuntimeError(T("FFmpeg ist beim Schritt „{was}“ gescheitert:", was=T(was)) + "\n" + "".join(fehler)[-800:])


def render_loop(look_ordner, werte, loop_frames, ziel, fortschritt, abbruch, meldung=lambda t: None, start=0):
    """Rendert loop_frames Bilder ab start auf mehreren Kernen in Teilstücken und fügt sie zusammen."""
    ARBEIT.mkdir(exist_ok=True)
    meldung(T("Look wird vorbereitet …"))
    _laufen_lassen(["prepare", look_ordner], werte, abbruch=abbruch)

    n = min(kerne(), loop_frames)
    grenzen = [round(i * loop_frames / n) for i in range(n + 1)]
    teile = [(start + grenzen[i], grenzen[i + 1] - grenzen[i], ARBEIT / f"teil_{i:02d}.mp4") for i in range(n)]
    fertig = [0] * n
    prozesse, fehler = [], [[] for _ in range(n)]
    lock = threading.Lock()

    def lese(i, proz):
        for zeile in proz.stdout:
            if zeile.startswith("@@F "):
                with lock:
                    fertig[i] += 1
                    fortschritt(sum(fertig), loop_frames)

    for i, (start, anzahl, pfad) in enumerate(teile):
        proz = _starte(["render", look_ordner, pfad, start, anzahl], werte)
        prozesse.append(proz)
        threading.Thread(target=lese, args=(i, proz), daemon=True).start()
        threading.Thread(target=lambda p=proz, f=fehler[i]: f.extend(p.stderr), daemon=True).start()
    try:
        while any(p.poll() is None for p in prozesse):
            if abbruch.is_set():
                raise InterruptedError
            abbruch.wait(0.3)
    except BaseException:
        for p in prozesse:
            p.kill()
        raise
    for i, p in enumerate(prozesse):
        if p.returncode != 0:
            raise RuntimeError(T("Teilstück {nr} ist abgebrochen:", nr=i + 1) + "\n\n" + "".join(fehler[i])[-1500:])

    liste = ARBEIT / "teile.txt"
    liste.write_text("".join(f"file '{p.name}'\n" for _, _, p in teile), encoding="utf-8")
    _ffmpeg(["-f", "concat", "-safe", "0", "-i", liste.name, "-c", "copy", ziel], "Zusammenfügen", abbruch)
    for _, _, p in teile:
        p.unlink(missing_ok=True)


def kodieren(master, ziel, qualitaet, abbruch, fortschritt, dauer):
    """2-Pass, damit auch 90 Minuten Video handlich bleiben (1080p ~6 Mbit/s, 720p ~3 Mbit/s)."""
    x = ["-c:v", "libx264", "-preset", "slow", "-g", "60", "-keyint_min", "60", "-sc_threshold", "0",
         "-flags", "+cgop", "-pix_fmt", "yuv420p", "-r", "30", "-passlogfile", "pass"]
    if qualitaet == "720p":
        x = ["-vf", "scale=1280:720:flags=lanczos"] + x + ["-b:v", "3M"]
        rate = ["-maxrate", "4.5M", "-bufsize", "6M"]
    else:
        x = x + ["-b:v", "6M"]
        rate = ["-maxrate", "9M", "-bufsize", "12M"]
    _ffmpeg(["-i", master] + x + ["-pass", "1", "-an", "-f", "null", "-"], "Kodieren (1/2)", abbruch,
            dauer, lambda a: fortschritt(a * 0.5))
    _ffmpeg(["-i", master] + x + rate + ["-pass", "2", "-an", "-movflags", "+faststart", ziel],
            "Kodieren (2/2)", abbruch, dauer, lambda a: fortschritt(0.5 + a * 0.5))


def mix_drunter(loop, audio, ziel, dauer, abbruch, fortschritt):
    """Loop wiederholen (nur kopieren), Mix als AAC 320k. -t als Ausgangsoption (wichtig!)."""
    _ffmpeg(["-stream_loop", "-1", "-i", loop, "-i", audio, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "320k", "-t", f"{dauer:.3f}", "-movflags", "+faststart", ziel],
            "Zusammenbau", abbruch, dauer, fortschritt)


def probe_clip(loop_teil, audio, ab_sek, sek, ziel, abbruch):
    """Kurzer Clip zum Ansehen: gerendertes Stück + passender Ausschnitt aus dem Mix."""
    if audio:
        _ffmpeg(["-i", loop_teil, "-ss", f"{ab_sek:.3f}", "-t", f"{sek:.3f}", "-i", audio, "-map", "0:v", "-map", "1:a",
                 "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", ziel],
                "Probe-Clip", abbruch)
    else:
        _ffmpeg(["-i", loop_teil, "-c", "copy", "-movflags", "+faststart", ziel], "Probe-Clip", abbruch)


def thumbnail(loop, ziel, sek=2.0):
    _ffmpeg(["-ss", f"{sek:.2f}", "-i", loop, "-frames:v", "1", "-vf", "scale=1280:720:flags=lanczos", "-q:v", "2",
             ziel], "Thumbnail")


def audio_laenge(pfad):
    erg = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                          "default=nw=1:nk=1", str(pfad)], capture_output=True, text=True, creationflags=KEIN_FENSTER)
    return float(erg.stdout.strip())
