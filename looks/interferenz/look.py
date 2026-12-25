# -*- coding: utf-8 -*-
"""
Look „Interferenz“ für Funghis Mix-Studio
=========================================
Op-Art in Farbe: Drei Wellenzentren senden scharfe Ringe aus, jedes in seiner
eigenen Farbe. Wo sich die Ringe überlagern, entstehen flirrende Moiré-Muster
und neue Mischfarben. Die Zentren tanzen auf Lissajous-Bahnen (ganze Zyklen
pro Loop), auf jedem Schlag springen die Ringe ein Viertel nach außen
(vier Schläge = ein Ring -> nahtlos).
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
PFX = "look_interferenz_"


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

NAME = "Interferenz"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

BAHN_CYC = anim.cycles(LOOP, 30)       # Grundtakt der Lissajous-Bahnen
DRIFT_CYC = anim.cycles(LOOP, 40)
SHEEN_CYC = anim.cycles(LOOP, 18)

PALETTES = {
    "RGB": dict(farben=((1.0, 0.08, 0.15), (0.1, 1.0, 0.25), (0.15, 0.3, 1.0)), bg=(0.01, 0.01, 0.02),
                text=(1.0, 1.0, 1.0), glow=(0.7, 0.7, 1.0)),
    "Neon": dict(farben=((1.0, 0.1, 0.7), (0.5, 1.0, 0.0), (0.0, 0.85, 1.0)), bg=(0.015, 0.0, 0.03),
                 text=(1.0, 0.97, 1.0), glow=(1.0, 0.4, 0.9)),
    "Pop-Art": dict(farben=((1.0, 0.85, 0.0), (1.0, 0.1, 0.45), (0.0, 0.6, 1.0)), bg=(0.02, 0.01, 0.02),
                    text=(1.0, 0.98, 0.9), glow=(1.0, 0.8, 0.2)),
    "Sonnenuntergang": dict(farben=((1.0, 0.35, 0.0), (0.9, 0.0, 0.5), (0.45, 0.1, 1.0)), bg=(0.02, 0.0, 0.02),
                            text=(1.0, 0.95, 0.88), glow=(1.0, 0.45, 0.3)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Neon"},
    {"key": "SEED", "label": "Tanzbahnen", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 40},
    {"key": "DICHTE", "label": "Ringdichte", "min": 0, "max": 100, "default": 55},
    {"key": "SCHAERFE", "label": "Schärfe der Linien", "min": 0, "max": 100, "default": 65},
    {"key": "TANZ", "label": "Zentren tanzen", "min": 0, "max": 100, "default": 60},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

RW, RH = 960, 540
MX, MY = 960, 600


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.farben = [np.asarray(c, np.float32) for c in pal["farben"]]
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items() if k != "farben"}
    for key in ("GLOW", "DICHTE", "SCHAERFE", "TANZ", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    rng = np.random.default_rng(seed * 31 + 7)
    # je Zentrum: Grundposition (Dreieck um die Mitte), Lissajous-Faktoren (ganzzahlig), Phasen
    S.zentren = []
    for i in range(3):
        a = TAU * i / 3 - math.pi / 2 + rng.uniform(-0.3, 0.3)
        S.zentren.append(dict(x=MX + 210 * math.cos(a), y=MY + 150 * math.sin(a),
                              fx=int(rng.integers(1, 4)), fy=int(rng.integers(1, 4)),
                              px=rng.uniform(0, TAU), py=rng.uniform(0, TAU),
                              ax=rng.uniform(140, 260), ay=rng.uniform(90, 170),
                              richtung=1 if i != 1 else -1))
    yy, xx = np.mgrid[0:RH, 0:RW].astype(np.float32)
    S.X = (xx + 0.5) / RW * W
    S.Y = (yy + 0.5) / RH * H
    S.zone = cv2.resize(anim.zone_map(), (RW, RH), interpolation=cv2.INTER_AREA)
    S.mitte = np.exp(-(((S.X - MX) / 1100) ** 2 + ((S.Y - MY) / 700) ** 2))
    S.dust = anim.table(seed * 31 + 1, 120, 8)
    S.text = anim.build_text(FONTS, dict(title="BungeeShade-Regular.ttf", sub="Montserrat-Light.ttf", foot="Montserrat-Medium.ttf"),
                             dict(top=pal["text"], bot=pal["text"], glow=pal["glow"], sub=pal["text"], foot=pal["text"]),
                             "Interferenz", "Ein Mix in Wellen, die sich kreuzen",
                             title_size=88, title_track=0.06, sub_size=36, sub_track=0.08, foot_size=28, foot_track=0.30,
                             title_glow=0.5)
    S.vign = anim.vignette(0.50)
    S.lut = anim.make_lut()
    return S


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    lam = 74.0 - 36.0 * S.dichte                       # Ringabstand in Pixeln
    schub = 1.0 - (1.0 - min(1.0, bp / 0.4)) ** 3
    ringlauf = (bi + schub) * 0.25                     # Viertelring pro Schlag
    k = 2.0 + 14.0 * S.schaerfe
    img = np.zeros((RH, RW, 3), np.float32)
    for z, col in zip(S.zentren, S.farben):
        T = TAU * BAHN_CYC * t
        cx = z["x"] + S.tanz * z["ax"] * math.sin(z["fx"] * T + z["px"])
        cy = z["y"] + S.tanz * z["ay"] * math.sin(z["fy"] * T + z["py"])
        d = np.sqrt((S.X - cx) ** 2 + (S.Y - cy) ** 2)
        w = np.cos(TAU * (d / lam - ringlauf * z["richtung"]))
        ring = 1.0 / (1.0 + np.exp(-k * (w - 0.5)))   # schmale Leuchtlinien (weich bis scharf)
        img += ring[..., None] * col
    img *= (0.64 + 0.15 * pulse)
    img *= (0.55 + 0.45 * S.mitte)[..., None]
    img += S.pal["bg"]
    img *= (1.0 - 0.72 * S.zone)[..., None]
    img = cv2.resize(img, (W, H), interpolation=cv2.INTER_LINEAR)
    d = anim.dust(t, S.dust, DRIFT_CYC, pulse, amount=1.0)
    img += d[..., None] * S.pal["text"][None, None] * 0.4
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 2) % LOOP), ("Zwischen den Schlägen", (fb(49) + 8) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
