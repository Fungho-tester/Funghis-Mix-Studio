# -*- coding: utf-8 -*-
"""
Look „Fraktalrausch“ für Funghis Mix-Studio
===========================================
Eine lebendige Julia-Menge: Das Fraktal verformt sich ständig (der
Parameter c wandert auf einer Kreisbahn, ganze Zyklen pro Loop), dreht sich
langsam und leuchtet in durchlaufenden Regenbogen-Bändern. Auf jedem Schlag
zuckt die Form kurz und die Farben springen ein Stück weiter.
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
PFX = "look_fraktalrausch_"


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

NAME = "Fraktalrausch"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

FORM_CYC = anim.cycles(LOOP, 40)       # Formwandel des Fraktals
DREH_CYC = anim.cycles(LOOP, 90)       # ganze Drehungen
FARB_CYC = anim.cycles(LOOP, 10)       # Farbdurchläufe
ZOOM_CYC = anim.cycles(LOOP, 30)
DRIFT_CYC = anim.cycles(LOOP, 40)
SHEEN_CYC = anim.cycles(LOOP, 18)

PALETTES = {
    "Regenbogen": dict(farben=None, innen=(0.06, 0.0, 0.10), text=(1.0, 0.97, 1.0), glow=(1.0, 0.5, 0.95)),
    "Acid": dict(farben=((0.1, 0.0, 0.3), (0.9, 0.0, 0.9), (1.0, 0.9, 0.0), (0.2, 1.0, 0.3), (0.0, 0.7, 1.0)),
                 innen=(0.02, 0.0, 0.06), text=(1.0, 1.0, 0.92), glow=(0.9, 1.0, 0.3)),
    "Lava": dict(farben=((0.15, 0.0, 0.02), (0.9, 0.05, 0.05), (1.0, 0.55, 0.0), (1.0, 0.95, 0.5), (0.9, 0.1, 0.4)),
                 innen=(0.05, 0.0, 0.0), text=(1.0, 0.95, 0.88), glow=(1.0, 0.5, 0.2)),
    "Eisblume": dict(farben=((0.0, 0.05, 0.2), (0.1, 0.5, 1.0), (0.85, 0.95, 1.0), (0.6, 0.3, 1.0), (0.0, 0.9, 0.9)),
                     innen=(0.0, 0.02, 0.06), text=(0.94, 0.98, 1.0), glow=(0.4, 0.8, 1.0)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Regenbogen"},
    {"key": "SEED", "label": "Fraktal-Form", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 45},
    {"key": "BAENDER", "label": "Farbbänder (dicht)", "min": 0, "max": 100, "default": 55},
    {"key": "ZUCKEN", "label": "Zucken im Takt", "min": 0, "max": 100, "default": 55},
    {"key": "FUNKEN", "label": "Funken", "min": 0, "max": 100, "default": 50},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

RW, RH = 800, 450
ITER = 72
MX, MY = 960, 590


def farb_lut(farben, n=1024):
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
    for key in ("GLOW", "BAENDER", "ZUCKEN", "FUNKEN", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    rng = np.random.default_rng(seed * 31 + 11)
    # c kreist klein um eine Stelle am Rand der Mandelbrot-Menge (dort entstehen Spiralen)
    orte = [(0.37, 0.1), (-0.835, -0.2321), (-0.70176, -0.3842), (0.355, 0.355), (0.285, 0.01),
            (0.38, 0.12), (-0.84, -0.22)]
    S.c0 = complex(*orte[seed % len(orte)])
    S.c_rho = rng.uniform(0.010, 0.018)
    S.c_a0 = rng.uniform(0, TAU)
    yy, xx = np.mgrid[0:RH, 0:RW].astype(np.float32)
    S.px = ((xx + 0.5) / RW * W - MX) / H
    S.py = ((yy + 0.5) / RH * H - MY) / H
    S.zone = cv2.resize(anim.zone_map(), (RW, RH), interpolation=cv2.INTER_AREA)
    S.dust = anim.table(seed * 31 + 1, 160, 8)
    S.text = anim.build_text(FONTS, dict(title="Righteous-Regular.ttf", sub="Comfortaa-Light.ttf", foot="Comfortaa-Bold.ttf"),
                             dict(top=pal["text"], bot=tuple(0.5 * a + 0.5 * b for a, b in zip(pal["text"], pal["glow"])),
                                  glow=pal["glow"], sub=pal["text"], foot=pal["text"]),
                             "Fraktalrausch", "Ein Mix, der sich selbst ähnlich ist",
                             title_size=92, title_track=0.16, sub_size=36, sub_track=0.06, foot_size=28, foot_track=0.30,
                             title_glow=0.7)
    S.vign = anim.vignette(0.55)
    S.lut = anim.make_lut()
    return S


def _julia(S, c, rot, zoom):
    cr, sr = math.cos(rot), math.sin(rot)
    x = (S.px * cr - S.py * sr) * zoom
    y = (S.px * sr + S.py * cr) * zoom
    z = (x + 1j * y).astype(np.complex64).ravel()
    mu = np.zeros(z.shape, np.float32)
    innen = np.ones(z.shape, bool)
    idx = np.arange(z.size)
    c = np.complex64(c)
    for n in range(ITER):
        z = z * z + c
        a2 = z.real * z.real + z.imag * z.imag
        raus = a2 > 64.0
        if raus.any():
            ii = idx[raus]
            mu[ii] = n + 1 - np.log2(np.log2(np.maximum(a2[raus], 1.0001)) * 0.5)
            innen[ii] = False
            keep = ~raus
            z, idx = z[keep], idx[keep]
            if z.size == 0:
                break
    return mu.reshape(RH, RW), innen.reshape(RH, RW)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    ang = S.c_a0 + TAU * FORM_CYC * t
    rho = S.c_rho * (1.0 + 0.35 * S.zucken * pulse)
    c = S.c0 + rho * complex(math.cos(ang), math.sin(ang))
    rot = TAU * DREH_CYC * t
    zoom = 2.55 * (1.0 + 0.10 * math.sin(TAU * ZOOM_CYC * t)) * (1.0 - 0.03 * S.zucken * pulse)
    mu, innen = _julia(S, c, rot, zoom)

    dicht = 0.02 + 0.06 * S.baender
    phase = (mu * dicht + FARB_CYC * t + 0.06 * (bi % 4) / 4.0 * S.zucken) % 1.0
    col = S.lutc[(phase * len(S.lutc)).astype(np.int32) % len(S.lutc)]
    hell = 0.16 + 0.84 * np.clip(mu / 9.0, 0, 1) ** 1.3 * (0.55 + 0.45 * np.clip(mu / 30.0, 0, 1))
    img = col * (hell * (0.75 + 0.35 * pulse))[..., None]
    # Inneres: dunkel mit sanftem Farbschimmer am Rand
    rand = cv2.GaussianBlur(innen.astype(np.float32), (0, 0), 6.0)
    img = np.where(innen[..., None], S.pal["innen"] * (1.0 + 2.0 * rand[..., None]), img)
    img *= (1.0 - 0.65 * S.zone)[..., None]
    img = cv2.resize(img.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)

    if S.funken > 0:
        d = anim.dust(t, S.dust, DRIFT_CYC, pulse, amount=1.6)
        img += d[..., None] * np.array([1.0, 0.95, 1.0], np.float32) * 0.6 * S.funken
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 1) % LOOP), ("Zwischen den Schlägen", (fb(49) + 8) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
