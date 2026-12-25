# -*- coding: utf-8 -*-
"""
Look „Papierkraniche“ für Funghis Mix-Studio
============================================
Eine Landschaft aus geschnittenem Papier: Sechs Lagen Hügel mit Schatten und
Papierstruktur ziehen wie in einem Diorama gegeneinander vorbei (ganze
Bildbreiten pro Loop), darüber eine Papiersonne aus Ringen und Wolken aus
Karton. Origami-Kraniche fliegen durchs Bild und schlagen auf jedem Schlag
mit den Flügeln, die Papierlagen wippen in einer Welle von vorn nach hinten.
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
PFX = "look_papierkraniche_"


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

NAME = "Papierkraniche"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

FLUG_CYC = anim.cycles(LOOP, 50)
WOLKEN_CYC = 1
SHEEN_CYC = anim.cycles(LOOP, 20)


def _c(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


PALETTES = {
    "Abendrot": dict(himmel=("#2c1a4a", "#a8577e", "#f5a77a"), sonne=("#ffe3b3", "#ffc58a", "#ff9b73"),
                     lagen=("#e98a7a", "#d46a73", "#b4506e", "#8c3d68", "#5e2c5c", "#3a1d47"),
                     kranich=("#fff8ef", "#f1e3d3", "#d9c3b0"), text="#fff4ea", glow="#ffb48a"),
    "Ozean": dict(himmel=("#0b1f3a", "#2e6a8a", "#9fd8d0"), sonne=("#f4fbf2", "#d6f2e6", "#b0e2d6"),
                  lagen=("#7fcfc0", "#4fb0a8", "#2f8c92", "#1f6a7e", "#164c66", "#0d3049"),
                  kranich=("#fffdf6", "#f3e6cf", "#e8c46a"), text="#f0fbff", glow="#9fe3e0"),
    "Kirschblüte": dict(himmel=("#3a1f3d", "#c76f9a", "#ffd1dc"), sonne=("#fff6f2", "#ffe1e8", "#ffc2d3"),
                        lagen=("#ffb3c7", "#f38fae", "#de6e98", "#b8527f", "#8a3a66", "#5a2449"),
                        kranich=("#ffffff", "#f6e9ee", "#e7cfd8"), text="#fff5f8", glow="#ff9fc0"),
    "Herbst": dict(himmel=("#1f1a2e", "#7a4b3a", "#e8a85c"), sonne=("#fff0c9", "#ffd98a", "#f5b35a"),
                   lagen=("#e3a23f", "#cf7b33", "#b35a2e", "#8e3f2c", "#672c28", "#3f1d22"),
                   kranich=("#fbf3e4", "#c9302c", "#9e2421"), text="#fff3e0", glow="#ffb35a"),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Abendrot"},
    {"key": "SEED", "label": "Landschaft", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 25},
    {"key": "KRANICHE", "label": "Anzahl Kraniche", "min": 0, "max": 8, "default": 5},
    {"key": "WIPPEN", "label": "Papierlagen wippen", "min": 0, "max": 100, "default": 55},
    {"key": "SCHATTEN", "label": "Schattentiefe", "min": 0, "max": 100, "default": 60},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 50},
]

LAGEN_Y = (560, 640, 720, 800, 880, 960)       # Grundhöhe der sechs Lagen (hinten -> vorn)
LAGEN_TEMPO = (1, 2, 3, 4, 6, 8)               # ganze Bildbreiten pro Loop
SONNE = (960, 470, 190)


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: (tuple(_c(c) for c in v) if isinstance(v, tuple) else _c(v)) for k, v in pal.items()}
    for key in ("GLOW", "WIPPEN", "SCHATTEN", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    S.n_kraniche = int(anim.regler(REGLER, "KRANICHE"))
    rng = np.random.default_rng(seed * 31 + 7)
    papier = anim.noise(H, W, 3, 3, seed * 7 + 1) * 0.6 + anim.noise(H, W, 40, 40, seed * 7 + 2) * 0.4
    S.papier = (1.0 + 0.035 * papier).astype(np.float32)

    # Himmel
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    h0, h1, h2 = S.pal["himmel"]
    g = np.clip(y / 0.75, 0, 1)
    S.himmel = np.where(g < 0.5, h0 + (h1 - h0) * (g / 0.5), h1 + (h2 - h1) * ((g - 0.5) / 0.5)) * np.ones((1, W, 1), np.float32)
    # Papiersonne: drei Ringe mit Schatten
    sx, sy, sr = SONNE
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.hypot(xx - sx, yy - sy)
    for i, (col, rr) in enumerate(zip(S.pal["sonne"][::-1], (sr, sr * 0.78, sr * 0.56))):
        sch = np.clip((rr - np.hypot(xx - sx - 6, yy - sy - 9)) / 10, 0, 1) * 0.25
        S.himmel *= (1 - sch[..., None])
        m = np.clip(rr - d, 0, 1)
        S.himmel = S.himmel * (1 - m[..., None]) + col * m[..., None]
    S.himmel *= S.papier[..., None]

    # Wolken (kachelbar über die Breite)
    S.wolke = np.zeros((H, W), np.float32)
    for _ in range(5):
        cx, cy, w = rng.uniform(0, W), rng.uniform(300, 430), rng.uniform(120, 220)
        for k in range(4):
            ex, ey, r = cx + (k - 1.5) * w * 0.35, cy - (k in (1, 2)) * w * 0.12, w * (0.22 + 0.08 * (k in (1, 2)))
            dx = np.minimum(np.abs(xx - ex), W - np.abs(xx - ex))
            S.wolke = np.maximum(S.wolke, np.clip((r - np.sqrt(dx ** 2 + ((yy - ey) * 1.6) ** 2)), 0, 1))
        S.wolke[(yy > cy + w * 0.08)] *= 0   # flache Unterkante
    S.wolke_schatten = np.roll(np.roll(cv2.GaussianBlur(S.wolke, (0, 0), 6), 8, 0), 5, 1) * 0.3

    # Papierlagen: Maske, Schatten, Farbe (kachelbar)
    S.lagen = []
    xs = np.arange(W) / W
    for i, (y0, col) in enumerate(zip(LAGEN_Y, S.pal["lagen"])):
        linie = np.full(W, float(y0))
        for k in (1, 2, 3, 5, 7):
            linie += rng.uniform(10, 46) / (1 + 0.25 * k) * np.sin(TAU * (k * xs + rng.random()))
        top = int(linie.min()) - 30
        hoehe = H - top + 40
        yy2 = np.arange(top, top + hoehe, dtype=np.float32)[:, None]
        m = np.clip(yy2 - linie[None, :], 0, 1).astype(np.float32)
        kante = np.clip(1 - (yy2 - linie[None, :]) / 3.0, 0, 1) * m
        tiefe = np.clip((yy2 - linie[None, :]) / 300, 0, 1)
        rgb = col[None, None] * (1.0 - 0.10 * tiefe[..., None]) + 0.25 * kante[..., None]
        sch = np.roll(cv2.GaussianBlur(m, (0, 0), 9), 12, axis=0)
        sch[:12] = 0
        S.lagen.append(dict(top=top, m=m, rgb=rgb.astype(np.float32), sch=sch.astype(np.float32)))

    S.kraniche = anim.table(seed * 31 + 5, 8, 6)
    S.zone = anim.zone_map()
    tc, gc = tuple(float(v) for v in S.pal["text"]), tuple(float(v) for v in S.pal["glow"])
    S.text = anim.build_text(FONTS, dict(title="AbrilFatface-Regular.ttf", sub="CormorantGaramond-MediumItalic.ttf",
                                         foot="JosefinSans-SemiBold.ttf"),
                             dict(top=tc, bot=tc, glow=gc, sub=tc, foot=tc),
                             "Papierkraniche", "Ein Mix, leicht wie Papier", upper=False,
                             title_size=104, title_track=0.03, sub_size=46, sub_track=0.02, foot_size=28, foot_track=0.30,
                             title_glow=0.3)
    S.vign = anim.vignette(0.40)
    S.lut = anim.make_lut()
    return S


def _kranich(img, S, x, y, groesse, schlag, richtung):
    """Origami-Kranich in Seitenansicht, flache Facetten, Flügelschlag 0..1."""
    s = groesse
    n = int(s * 2.6)
    x0, y0 = int(x - n / 2), int(y - n / 2)
    if x0 < 0 or y0 < 0 or x0 + n > W or y0 + n > H:
        return
    c = n / 2
    def P(px, py):
        return (int((c + richtung * px * s) * 8), int((c + py * s) * 8))
    fl = -0.95 + 1.7 * schlag                       # Flügelspitze: oben (-) bis unten (+)
    flaechen = [
        ([P(-0.55, 0.05), P(0.45, 0.05), P(0.0, 0.32)], S.pal["kranich"][1]),           # Körper unten
        ([P(-0.55, 0.05), P(0.45, 0.05), P(0.0, -0.12)], S.pal["kranich"][0]),          # Körper oben
        ([P(0.30, 0.02), P(0.42, 0.10), P(0.95, -0.55), P(1.08, -0.60)], S.pal["kranich"][1]),  # Hals
        ([P(0.95, -0.55), P(1.08, -0.60), P(1.22, -0.48)], S.pal["kranich"][2]),         # Kopf
        ([P(-0.40, 0.02), P(-0.50, 0.10), P(-1.05, -0.42)], S.pal["kranich"][1]),        # Schwanz
        ([P(-0.25, 0.0), P(0.25, 0.0), P(-0.05 - 0.3 * schlag, fl)], S.pal["kranich"][0]),  # Flügel vorn
        ([P(-0.25, 0.0), P(0.25, 0.0), P(0.15 - 0.3 * schlag, fl * 0.85)], S.pal["kranich"][2]),  # Flügel hinten
    ]
    patch = img[y0:y0 + n, x0:x0 + n]
    sch = np.zeros((n, n), np.uint8)
    for pts, _ in flaechen:
        cv2.fillPoly(sch, [np.array(pts, np.int32)], 255, cv2.LINE_AA, 3)
    sch = np.roll(np.roll(cv2.GaussianBlur(sch.astype(np.float32) / 255, (0, 0), 3), int(s * 0.18), 0), int(s * 0.1), 1)
    patch *= (1 - 0.30 * S.schatten * sch)[..., None]
    for pts, col in flaechen:
        m = np.zeros((n, n), np.uint8)
        cv2.fillPoly(m, [np.array(pts, np.int32)], 255, cv2.LINE_AA, 3)
        m = m.astype(np.float32)[..., None] / 255
        patch[:] = patch * (1 - m) + col * m


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    img = S.himmel.copy()
    # Wolken ziehen (eine Bildbreite pro Loop)
    o = int(round(WOLKEN_CYC * t * W)) % W
    wk = np.roll(S.wolke, -o, axis=1)
    ws = np.roll(S.wolke_schatten, -o, axis=1)
    img *= (1 - ws * S.schatten)[..., None]
    img = img * (1 - wk[..., None]) + (S.pal["sonne"][0] * 0.96)[None, None] * wk[..., None] * S.papier[..., None]

    # Kraniche hinter den vorderen Lagen: die hinteren fliegen weiter oben
    kraniche = []
    for i in range(S.n_kraniche):
        a, b, c, d, e, g = S.kraniche[i]
        k = 1 + int(c * 2)
        p = (FLUG_CYC * t * k + a) % 1.0
        richtung = 1 if i % 2 == 0 else -1
        x = -150 + p * (W + 300) if richtung > 0 else W + 150 - p * (W + 300)
        y = 300 + b * 260 + 26 * math.sin(TAU * (p * 3 + d))
        groesse = 52 + 46 * e
        schlag = 0.5 + 0.5 * math.cos(TAU * (B + g))        # ein Flügelschlag pro Schlag
        kraniche.append((groesse, x, y, schlag, richtung))
    kraniche.sort()

    for i, L in enumerate(S.lagen):
        o = int(round(LAGEN_TEMPO[i] * t * W)) % W
        dy = int(round(S.wippen * 7 * math.sin(TAU * B / 4.0 - i * 0.6) + S.wippen * 4 * pulse * (i / 5)))
        top = L["top"] + dy
        m = np.roll(L["m"], -o, axis=1)
        sch = np.roll(L["sch"], -o, axis=1)
        rgb = np.roll(L["rgb"], -o, axis=1)
        h = min(H - top, m.shape[0])
        if h <= 0:
            continue
        reg = img[top:top + h]
        reg *= (1 - 0.45 * S.schatten * sch[:h])[..., None]
        reg[:] = reg * (1 - m[:h, :, None]) + rgb[:h] * S.papier[top:top + h, :, None] * m[:h, :, None]
        if i == 2:                                     # Kraniche fliegen zwischen den Lagen
            for gr, x, y, sl, ri in kraniche:
                _kranich(img, S, x, y, gr, sl, ri)
    img *= (0.95 + 0.07 * pulse)
    img *= (1.0 - 0.25 * S.zone)[..., None]
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 1) % LOOP), ("Zwischen den Schlägen", (fb(49) + 8) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
