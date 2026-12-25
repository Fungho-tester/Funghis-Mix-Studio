# -*- coding: utf-8 -*-
"""
Look „Lavalampe“ für Mix-Studio
===============================
Groovy 70er: Eine große Lavalampe glüht in der Mitte, ihr Wachs steigt und
sinkt in weichen Blasen, die verschmelzen und sich wieder trennen
(Metaballs, ganze Zyklen pro Loop -> nahtlos). Im Takt pumpt die Glühbirne
im Sockel, die Blasen schwellen leicht an, und der Lichtschein im Raum
pulsiert. Links und rechts stehen zwei kleinere Lampen in der Unschärfe,
dahinter atmen 70er-Jahre-Ringwellen in Orange, Senf und Braun.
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
PFX = "look_lavalampe_"


def _load(name):
    modname = PFX + name
    if modname in sys.modules:
        return sys.modules[modname]
    spec = importlib.util.spec_from_file_location(modname, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    if PFX + "anim" in sys.modules:
        mod.anim = sys.modules[PFX + "anim"]
    sys.modules[modname] = mod
    spec.loader.exec_module(mod)
    return mod


anim = _load("anim")
lava = _load("lava")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Lavalampe"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

RING_CYC = anim.cycles(LOOP, 24)
DRIFT_CYC = anim.cycles(LOOP, 48)
SHEEN_CYC = anim.cycles(LOOP, 24)

PALETTES = {
    "Klassik": dict(bg=(0.030, 0.012, 0.008), r1=(0.95, 0.45, 0.10), r2=(0.85, 0.62, 0.12), r3=(0.45, 0.20, 0.08),
                    liquid=(1.00, 0.70, 0.18), wax=(0.95, 0.18, 0.08), wax_hi=(1.00, 0.55, 0.25), metal=(0.85, 0.70, 0.45),
                    side=((0.30, 0.55, 1.00), (0.95, 0.30, 0.65)), text=(1.00, 0.92, 0.78)),
    "Lila-Pink": dict(bg=(0.022, 0.008, 0.030), r1=(0.85, 0.30, 0.70), r2=(0.55, 0.25, 0.85), r3=(0.30, 0.10, 0.35),
                      liquid=(0.55, 0.25, 1.00), wax=(1.00, 0.25, 0.60), wax_hi=(1.00, 0.65, 0.85), metal=(0.80, 0.75, 0.85),
                      side=((1.00, 0.55, 0.20), (0.25, 0.80, 1.00)), text=(1.00, 0.92, 0.98)),
    "Grün-Blau": dict(bg=(0.006, 0.018, 0.026), r1=(0.15, 0.65, 0.75), r2=(0.35, 0.80, 0.45), r3=(0.08, 0.25, 0.35),
                      liquid=(0.20, 0.50, 1.00), wax=(0.35, 1.00, 0.45), wax_hi=(0.80, 1.00, 0.70), metal=(0.75, 0.80, 0.82),
                      side=((1.00, 0.45, 0.20), (0.85, 0.35, 1.00)), text=(0.92, 1.00, 0.96)),
    "Gold": dict(bg=(0.024, 0.010, 0.010), r1=(0.80, 0.55, 0.15), r2=(0.65, 0.20, 0.10), r3=(0.30, 0.12, 0.06),
                 liquid=(0.85, 0.12, 0.10), wax=(1.00, 0.72, 0.22), wax_hi=(1.00, 0.92, 0.55), metal=(0.90, 0.75, 0.45),
                 side=((0.20, 0.60, 1.00), (0.40, 1.00, 0.50)), text=(1.00, 0.94, 0.80)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Klassik"},
    {"key": "SEED", "label": "Blasen-Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "RINGE", "label": "70er-Ringe", "min": 0, "max": 100, "default": 55},
    {"key": "NEBENLAMPEN", "label": "Nebenlampen", "min": 0, "max": 100, "default": 70},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

CX, TOP = 960, 292


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items() if k != "side"}
    S.side_cols = [np.asarray(c, np.float32) for c in pal["side"]]
    for key in ("GLOW", "RINGE", "NEBENLAMPEN", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    S.lamp = lava.Lamp(pal, seed, 1.0)
    S.sides = [lava.Lamp(pal, seed + 11, 0.62, liquid=pal["liquid"], wax=S.side_cols[0], wax_hi=S.side_cols[0] * 0.5 + 0.5),
               lava.Lamp(pal, seed + 23, 0.62, liquid=pal["liquid"], wax=S.side_cols[1], wax_hi=S.side_cols[1] * 0.5 + 0.5)]
    S.side_pos = [(390, 460), (1530, 470)]
    xn, yn = anim.lowres_grid()
    S.xn, S.yn = xn, yn
    S.dist = np.hypot((xn - 0.5) * 1.78, yn - 0.62).astype(np.float32)
    S.ang = np.arctan2(yn - 0.62, (xn - 0.5) * 1.78).astype(np.float32)
    S.clear = anim.clear_mask([(0.5, 0.58, 0.12, 0.34, 0.6)])
    S.dust = anim.table(seed * 31 + 1, 180, 8)
    S.orbs = anim.table(seed * 31 + 2, 22, 8)
    S.text = anim.build_text(FONTS, dict(title="Righteous-Regular.ttf", sub="JosefinSans-LightItalic.ttf", foot="JosefinSans-SemiBold.ttf"),
                             dict(top=pal["text"], bot=tuple(0.55 * t + 0.45 * w for t, w in zip(pal["text"], pal["wax_hi"])),
                                  glow=pal["wax"], sub=pal["text"], foot=pal["text"]),
                             "Lavalampe", "Ein Mix mit Groove aus den Siebzigern",
                             title_size=96, title_track=0.14, sub_size=40, sub_track=0.05, foot_size=32, foot_track=0.32)
    S.vign = anim.vignette(0.62)
    S.lut = anim.make_lut()
    return S


def _room(S, t, pulse):
    """70er-Ringwellen (drei Farben) + warmes Raumlicht, 480x270."""
    T = TAU * t
    d, a = S.dist, S.ang
    wob = 0.025 * np.sin(6 * a + RING_CYC * T) + 0.015 * np.sin(3 * a - 2 * RING_CYC * T + 1.3)
    ph = (d + wob) * 7.0 - RING_CYC * t * 3.0          # Bandperiode 3 -> ganze Perioden pro Loop
    band = ph % 3.0
    c1 = np.clip(1 - np.abs(band - 0.5) * 2.2, 0, 1)
    c2 = np.clip(1 - np.abs(band - 1.5) * 2.2, 0, 1)
    c3 = np.clip(1 - np.abs(band - 2.5) * 2.2, 0, 1)
    k = S.ringe * 0.30 * np.exp(-d * 1.0) * (1 - 0.7 * S.clear)
    img = S.pal["bg"][None, None] + (c1[..., None] * S.pal["r1"] + c2[..., None] * S.pal["r2"] + c3[..., None] * S.pal["r3"]) * k[..., None]
    glow = np.exp(-(((S.xn - 0.5) * 1.78) ** 2 / 0.05 + (S.yn - 0.55) ** 2 / 0.12)) * (0.16 + 0.16 * pulse)
    img += glow[..., None] * (0.5 * S.pal["liquid"] + 0.5 * S.pal["wax"])[None, None]
    return cv2.resize(img.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    img = _room(S, t, pulse)
    img += anim.orbs(t, S.orbs, DRIFT_CYC, 0.25)[..., None] * (0.5 * S.pal["wax"] + 0.5 * S.pal["liquid"])[None, None]

    # Nebenlampen (halbe Auflösung, unscharf, etwas dunkler)
    if S.nebenlampen > 0:
        far = np.zeros((H // 2, W // 2, 4), np.float32)
        for lamp, (x, y) in zip(S.sides, S.side_pos):
            p = lamp.render(t, 0.4 * pulse, light=0.75 + 0.2 * pulse)
            p = cv2.resize(p, (p.shape[1] // 2, p.shape[0] // 2), interpolation=cv2.INTER_AREA) * (0.55 * S.nebenlampen)
            x0, y0 = int(x / 2 - p.shape[1] / 2), int(y / 2)
            reg = far[y0:y0 + p.shape[0], x0:x0 + p.shape[1]]
            reg *= (1 - p[..., 3:4])
            reg += p
        far = cv2.GaussianBlur(far, (0, 0), 2.2)
        far = cv2.resize(far, (W, H), interpolation=cv2.INTER_LINEAR)
        img *= (1 - far[..., 3:4])
        img += far[..., :3]

    # Hauptlampe: Bewegungsunschärfe der Blasen ist bei dem Tempo unnötig
    lp = S.lamp.render(t, pulse, light=0.85 + 0.45 * pulse)
    x0 = int(CX - lp.shape[1] / 2)
    reg = img[TOP:TOP + lp.shape[0], x0:x0 + lp.shape[1]]
    reg *= (1 - lp[..., 3:4])
    reg += lp[..., :3]

    d = anim.dust(t, S.dust, DRIFT_CYC, pulse, amount=1.0)
    img += d[..., None] * (0.6 * S.pal["text"] + 0.4 * S.pal["wax_hi"])[None, None] * 0.5
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 2) % LOOP), ("Blasen steigen", (fb(48) + 8) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
