# -*- coding: utf-8 -*-
"""
Look „Säurebad“ für Funghis Mix-Studio
======================================
Schillernde Flüssigkeit wie ein Ölfilm auf Wasser: Farben fließen in sich
verwirbelnden Schlieren (zweifach verzerrtes Rauschen, Strömung in ganzen
Zyklen pro Loop), mit glänzenden Lichtkanten wie auf nassem Lack. Auf jedem
Schlag wallt die Flüssigkeit auf, die Farben rücken weiter und schillernde
Seifenblasen steigen nach oben.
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
PFX = "look_saeurebad_"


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

NAME = "Säurebad"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

FLUSS_CYC = anim.cycles(LOOP, 14)      # Strömung
FLUSS2_CYC = anim.cycles(LOOP, 23)
FARB_CYC = anim.cycles(LOOP, 20)       # Farbwanderung
BLASEN_CYC = anim.cycles(LOOP, 9)
SHEEN_CYC = anim.cycles(LOOP, 18)

PALETTES = {
    "Ölfilm": dict(farben=None, text=(1.0, 0.97, 1.0), glow=(1.0, 0.6, 1.0)),
    "Acid": dict(farben=((0.55, 1.0, 0.0), (1.0, 0.0, 0.75), (0.0, 0.85, 1.0), (1.0, 0.9, 0.0), (0.45, 0.0, 1.0)),
                 text=(1.0, 1.0, 0.92), glow=(0.7, 1.0, 0.2)),
    "Bonbon": dict(farben=((1.0, 0.45, 0.75), (0.55, 1.0, 0.85), (0.75, 0.6, 1.0), (1.0, 0.8, 0.55), (0.4, 0.85, 1.0)),
                   text=(1.0, 0.97, 1.0), glow=(1.0, 0.6, 0.85)),
    "Galaxie": dict(farben=((0.25, 0.05, 0.6), (0.0, 0.45, 1.0), (1.0, 0.75, 0.25), (0.85, 0.1, 0.6), (0.1, 0.9, 0.9)),
                    text=(0.98, 0.96, 1.0), glow=(0.6, 0.5, 1.0)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Ölfilm"},
    {"key": "SEED", "label": "Schlieren-Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 40},
    {"key": "WIRBEL", "label": "Verwirbelung", "min": 0, "max": 100, "default": 60},
    {"key": "GLANZ", "label": "Glanz", "min": 0, "max": 100, "default": 60},
    {"key": "BLASEN", "label": "Seifenblasen", "min": 0, "max": 100, "default": 55},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

RW, RH = 640, 360


def farb_lut(farben, n=1024):
    if farben is None:
        h = np.linspace(0, 1, n, endpoint=False)
        rgb = np.stack([np.clip(np.abs((h * 6 + k) % 6 - 3) - 1, 0, 1) for k in (0, 4, 2)], -1)
        return (0.15 + 0.85 * rgb).astype(np.float32)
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
    for key in ("GLOW", "WIRBEL", "GLANZ", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    S.blasen_k = anim.regler(REGLER, "BLASEN") / 100.0
    pad = 120
    S.pad = pad
    S.n = [anim.noise(RH + 2 * pad, RW + 2 * pad, 150, 150, seed * 13 + i) for i in range(4)]
    S.basis = [anim.noise(RH + 2 * pad, RW + 2 * pad, 110, 110, seed * 13 + 10 + i) for i in range(3)]
    for a in S.n + S.basis:
        a /= (np.abs(a).max() + 1e-6)
    yy, xx = np.mgrid[0:RH, 0:RW].astype(np.float32)
    S.gx, S.gy = xx + pad, yy + pad
    S.zone = cv2.resize(anim.zone_map(), (RW, RH), interpolation=cv2.INTER_AREA)
    S.blasen = anim.table(seed * 31 + 5, 14, 6)
    S.text = anim.build_text(FONTS, dict(title="Shrikhand-Regular.ttf", sub="Nunito-LightItalic.ttf", foot="Nunito-Bold.ttf"),
                             dict(top=pal["text"], bot=tuple(0.5 * a + 0.5 * b for a, b in zip(pal["text"], pal["glow"])),
                                  glow=pal["glow"], sub=pal["text"], foot=pal["text"]),
                             "Säurebad", "Ein Mix zum Eintauchen", upper=False,
                             title_size=104, title_track=0.02, sub_size=42, sub_track=0.04, foot_size=28, foot_track=0.30,
                             title_glow=0.8)
    S.vign = anim.vignette(0.45)
    S.lut = anim.make_lut()
    return S


def _blase(img, x, y, r, phase, lutc, k):
    """Seifenblase: dünner Regenbogen-Rand, Glanzpunkt, fast durchsichtig."""
    n = int(r * 2 + 8)
    x0, y0 = int(x - n / 2), int(y - n / 2)
    if x0 < 0 or y0 < 0 or x0 + n > W or y0 + n > H:
        return
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    u, v = (xx - n / 2) / r, (yy - n / 2) / r
    d = np.sqrt(u * u + v * v)
    rand = np.exp(-((d - 0.96) / 0.06) ** 2)
    film = np.clip(1 - d, 0, 1) ** 0.5 * 0.08
    hue = ((np.arctan2(v, u) / TAU + phase + d * 0.6) % 1.0 * len(lutc)).astype(np.int32)
    col = lutc[hue]
    glanz = np.exp(-(((u + 0.38) / 0.18) ** 2 + ((v + 0.42) / 0.12) ** 2)) * 0.9
    img[y0:y0 + n, x0:x0 + n] += (col * (rand * 0.9 + film)[..., None] + glanz[..., None]) * k


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    T1, T2 = TAU * FLUSS_CYC * t, TAU * FLUSS2_CYC * t
    A = (25 + 70 * S.wirbel) * (1.0 + 0.18 * pulse)
    qx = A * (math.cos(T1) * S.n[0] + math.sin(T1) * S.n[1])
    qy = A * (math.cos(T1) * S.n[2] + math.sin(T1) * S.n[3])
    mx = (S.gx + qx[S.pad:-S.pad, S.pad:-S.pad]).astype(np.float32)
    my = (S.gy + qy[S.pad:-S.pad, S.pad:-S.pad]).astype(np.float32)
    b = S.basis[0] * math.cos(T2) + S.basis[1] * math.sin(T2)
    v1 = cv2.remap(b, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    # zweite Verzerrung, angetrieben vom ersten Ergebnis
    mx2 = mx + 0.8 * A * v1
    my2 = my - 0.8 * A * cv2.remap(S.basis[2], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    v = cv2.remap(b, mx2, my2, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT) * 0.65 + v1 * 0.35

    phase = (v * 1.6 + FARB_CYC * t + 0.05 * pulse) % 1.0
    col = S.lutc[(phase * len(S.lutc)).astype(np.int32) % len(S.lutc)]
    film = 0.62 + 0.38 * np.cos(TAU * v * 5.0)                    # Interferenz-Streifen wie beim Ölfilm
    gy, gx = np.gradient(v)
    nx, ny = -gx * 60.0, -gy * 60.0
    nz = 1.0 / np.sqrt(1 + nx * nx + ny * ny)
    spec = np.clip((nx * -0.4 + ny * -0.55) * nz + nz * 0.73, 0, 1) ** 90
    img = col * (film * (0.60 + 0.20 * pulse))[..., None] + spec[..., None] * S.glanz * 1.3
    img *= (1.0 - 0.74 * S.zone)[..., None]
    img = cv2.resize(img.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)

    if S.blasen_k > 0:
        for i, (x0, ph, sz, wob, sp, hue) in enumerate(S.blasen):
            k = 1 + int(sp * 2)
            p = (BLASEN_CYC * t * k + ph) % 1.0
            y = H + 120 - p * (H + 260)
            x = 140 + x0 * (W - 280) + 40 * math.sin(TAU * (p * 3 + wob))
            r = 26 + 60 * sz
            _blase(img, x, y, r * (1 + 0.06 * pulse), hue + FARB_CYC * t, S.lutc, 0.8 * S.blasen_k)
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 2) % LOOP), ("Zwischen den Schlägen", (fb(49) + 8) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
