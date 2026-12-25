# -*- coding: utf-8 -*-
"""
Look „Farbtunnel“ für Funghis Mix-Studio
========================================
Flug durch einen endlosen Regenbogen-Tunnel: Kacheln mit Leuchtkanten ziehen
an der Kamera vorbei, der Tunnel dreht sich spiralförmig, am Ende wartet ein
helles Licht. Auf jedem Schlag macht der Flug einen Satz nach vorn (eine
Ringbreite pro Schlag -> ganze Ringe pro Loop, nahtlos), Lichtstreifen
schießen nach außen, die Farben laufen in ganzen Zyklen durch.
"""
import importlib.util
import math
import os
import sys
import types

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
PFX = "look_farbtunnel_"


def _load(name):
    modname = PFX + name
    if modname in sys.modules:
        return sys.modules[modname]
    spec = importlib.util.spec_from_file_location(modname, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[modname] = mod
    spec.loader.exec_module(mod)
    return mod


anim = _load("anim")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Farbtunnel"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

FARB_CYC = anim.cycles(LOOP, 16)       # Farbdurchläufe pro Loop
DREH_CYC = anim.cycles(LOOP, 24)       # Tunnel-Drehungen pro Loop
STREIF_CYC = anim.cycles(LOOP, 3)      # Lichtstreifen-Wellen pro Loop
SHEEN_CYC = anim.cycles(LOOP, 18)
SEG = 16                               # Kacheln rundherum

PALETTES = {
    "Regenbogen": dict(farben=None, bg=(0.02, 0.0, 0.04), licht=(1.0, 0.95, 1.0), text=(1.0, 0.97, 1.0), glow=(1.0, 0.45, 0.9)),
    "Neon": dict(farben=((1.0, 0.1, 0.6), (0.6, 0.2, 1.0), (0.1, 0.8, 1.0), (0.2, 1.0, 0.6)), bg=(0.01, 0.0, 0.04),
                 licht=(0.85, 0.95, 1.0), text=(0.96, 0.97, 1.0), glow=(0.3, 0.8, 1.0)),
    "Feuer": dict(farben=((1.0, 0.1, 0.05), (1.0, 0.45, 0.0), (1.0, 0.85, 0.1), (0.9, 0.1, 0.35)), bg=(0.03, 0.0, 0.0),
                  licht=(1.0, 0.92, 0.7), text=(1.0, 0.95, 0.85), glow=(1.0, 0.5, 0.15)),
    "Gift": dict(farben=((0.4, 1.0, 0.1), (0.0, 0.9, 0.6), (0.75, 0.2, 1.0), (1.0, 0.95, 0.2)), bg=(0.0, 0.02, 0.01),
                 licht=(0.9, 1.0, 0.8), text=(0.95, 1.0, 0.92), glow=(0.5, 1.0, 0.3)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Regenbogen"},
    {"key": "SEED", "label": "Lichtstreifen", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 50},
    {"key": "SPIRALE", "label": "Spiralen-Drall", "min": 0, "max": 100, "default": 50},
    {"key": "KANTEN", "label": "Leuchtkanten", "min": 0, "max": 100, "default": 70},
    {"key": "STREIFEN", "label": "Lichtstreifen", "min": 0, "max": 100, "default": 60},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 65},
]

MX, MY = 960, 590
RW, RH = 960, 540


def farb_lut(farben, n=512):
    """Zyklische Farbtabelle: Regenbogen (HSV) oder Verlauf durch die Palettenfarben."""
    if farben is None:
        h = np.linspace(0, 1, n, endpoint=False)
        rgb = np.stack([np.clip(np.abs((h * 6 + k) % 6 - 3) - 1, 0, 1) for k in (0, 4, 2)], -1)
        return rgb.astype(np.float32)
    c = np.asarray(farben, np.float32)
    m = len(c)
    x = np.linspace(0, m, n, endpoint=False)
    i = np.floor(x).astype(int)
    f = (x - i)[:, None]
    f = f * f * (3 - 2 * f)
    return (c[i % m] * (1 - f) + c[(i + 1) % m] * f).astype(np.float32)


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.lutc = farb_lut(pal["farben"])
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items() if k != "farben"}
    for key in ("GLOW", "SPIRALE", "KANTEN", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    S.streifen_k = anim.regler(REGLER, "STREIFEN") / 100.0
    yy, xx = np.mgrid[0:RH, 0:RW].astype(np.float32)
    dx = (xx + 0.5) / RW * W - MX
    dy = ((yy + 0.5) / RH * H - MY) * 1.08
    r = np.sqrt(dx * dx + dy * dy) + 1e-3
    S.r = r
    S.ang = (np.arctan2(dy, dx) / TAU) % 1.0
    S.z = 260.0 / r                                   # Tiefe (1 = nah, groß = fern)
    S.nah = np.clip((r - 30) / 900, 0, 1)
    S.zone = cv2.resize(anim.zone_map(), (RW, RH), interpolation=cv2.INTER_AREA)
    S.streifen = anim.table(seed * 31 + 3, 90, 5)
    S.text = anim.build_text(FONTS, dict(title="TiltWarp-Regular.ttf", sub="Montserrat-Light.ttf", foot="Montserrat-Medium.ttf"),
                             dict(top=pal["text"], bot=tuple(0.5 * a + 0.5 * b for a, b in zip(pal["text"], pal["glow"])),
                                  glow=pal["glow"], sub=pal["text"], foot=pal["text"]),
                             "Farbtunnel", "Ein Mix mit Vollgas durch den Regenbogen",
                             title_size=96, title_track=0.06, sub_size=38, sub_track=0.06, foot_size=28, foot_track=0.30,
                             title_glow=0.7)
    S.vign = anim.vignette(0.50)
    S.lut = anim.make_lut()
    return S


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    # Flugposition: ein Ring pro Schlag, mit Schub am Schlaganfang
    schub = 1.0 - (1.0 - min(1.0, bp / 0.55)) ** 3
    flug = bi + schub                                         # 0..NB, NB ist gerade -> Schachbrett nahtlos
    drall = S.spirale * 0.35
    u = S.ang * SEG + S.z * drall * SEG * 0.25 + DREH_CYC * t * SEG
    v = S.z * 5.0 + flug
    iu, iv = np.floor(u), np.floor(v)
    fu, fv = u - iu, v - iv
    schach = ((iu + iv) % 2).astype(np.float32)
    # Farbe: Regenbogen entlang der Tiefe, läuft in ganzen Zyklen durch
    hue = (S.z * 0.16 + S.ang * 0.0 + FARB_CYC * t + 0.08 * schach + 0.04 * pulse) % 1.0
    col = S.lutc[(hue * len(S.lutc)).astype(np.int32) % len(S.lutc)]
    # Kachel-Füllung + Leuchtkanten
    ku = np.minimum(fu, 1 - fu) * S.r * TAU / SEG / 4.0            # Abstand zur Kante in Pixeln / Linienbreite
    kv = np.minimum(fv, 1 - fv) * S.r * S.r / 1300.0 / 4.0
    kante = np.exp(-ku * ku) + np.exp(-kv * kv)
    fuell = 0.20 + 0.30 * schach
    licht = (fuell + S.kanten * kante * (0.9 + 0.8 * pulse))
    nebel = np.exp(-S.z * 0.035)                              # weit hinten dunkler (bis zum Licht)
    img = col * (licht * nebel * (0.35 + 0.65 * S.nah ** 0.3))[..., None]
    # Licht am Ende des Tunnels
    end = np.exp(-(S.r / (70 + 40 * pulse)) ** 2) * (0.9 + 0.5 * pulse) + np.exp(-(S.r / 220) ** 2) * 0.25
    img += end[..., None] * S.pal["licht"]
    img += S.pal["bg"]
    img *= (1.0 - 0.55 * S.zone)[..., None]
    img = cv2.resize(img.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)

    # Lichtstreifen schießen nach außen (Phase in ganzen Wellen pro Loop)
    if S.streifen_k > 0:
        lay = np.zeros((H // 2, W // 2), np.float32)
        for a, p, k, s, c in S.streifen:
            ph = (STREIF_CYC * t * (1 + int(k * 4)) + p) % 1.0
            rr0 = 40 * math.exp(ph * 4.2)
            rr1 = rr0 * (1.25 + 0.6 * pulse)
            ang = a * TAU
            x0, y0 = MX + rr0 * math.cos(ang), MY + rr0 * math.sin(ang)
            x1, y1 = MX + rr1 * math.cos(ang), MY + rr1 * math.sin(ang)
            hell = min(1.0, ph * 3) * (0.35 + 0.65 * s)
            cv2.line(lay, (int(x0 * 8), int(y0 * 8)), (int(x1 * 8), int(y1 * 8)), hell, 1, cv2.LINE_AA, 4)
        lay = cv2.GaussianBlur(lay, (0, 0), 1.0) * 1.6
        lay = cv2.resize(lay, (W, H), interpolation=cv2.INTER_LINEAR)
        img += (lay * S.streifen_k)[..., None] * S.pal["licht"]
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 2) % LOOP), ("Im Flug", (fb(49) + 8) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
