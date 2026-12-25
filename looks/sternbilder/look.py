# -*- coding: utf-8 -*-
"""
Look „Sternbilder“ für Funghis Mix-Studio
=========================================
Ein klarer Nachthimmel mit Milchstraße und Tausenden Sternen, davor ein
feines goldenes Astrolabium, das sich langsam dreht. Nach und nach zeichnen
sich Sternbilder Linie für Linie in den Himmel: Großer Wagen, Orion,
Kassiopeia, Schwan, Leier – und zwei ganz eigene: der Pilz und der
Kopfhörer. Ihre Sterne funkeln im Takt, ab und zu fällt eine Sternschnuppe.
Alles in ganzen Zyklen pro Loop (nahtlos).
"""
import importlib.util
import math
import os
import sys
import types

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
PFX = "look_sternbilder_"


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

NAME = "Sternbilder"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

FENSTER = max(2, int(round(BARS / 4)))      # Sternbild-Wechsel pro Loop (ganzzahlig)
RING_CYC = 1
SCHNUPPE_CYC = anim.cycles(LOOP, 12)
SHEEN_CYC = anim.cycles(LOOP, 20)

# Sternbilder: Punkte (x, y in etwa -1..1, Helligkeit) und Linien
STERNBILDER = [
    ("Großer Wagen", [(-1.0, -0.2, 1.0), (-0.55, -0.05, 0.9), (-0.15, 0.05, 0.9), (0.2, 0.0, 0.9), (0.35, 0.4, 1.0),
                      (0.95, 0.45, 1.0), (1.0, 0.05, 0.9)], [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 3)]),
    ("Orion", [(-0.45, -0.9, 1.0), (0.45, -0.8, 0.9), (-0.15, -0.05, 0.8), (0.0, 0.0, 0.8), (0.15, 0.05, 0.8),
               (-0.5, 0.85, 0.9), (0.55, 0.9, 1.0), (0.0, -1.15, 0.6)],
     [(7, 0), (7, 1), (0, 2), (1, 4), (2, 3), (3, 4), (2, 5), (4, 6)]),
    ("Kassiopeia", [(-1.0, -0.2, 0.9), (-0.5, 0.35, 1.0), (0.0, -0.05, 0.9), (0.5, 0.4, 1.0), (1.0, -0.25, 0.9)],
     [(0, 1), (1, 2), (2, 3), (3, 4)]),
    ("Schwan", [(0.0, -1.0, 1.0), (0.0, -0.4, 0.8), (0.0, 0.15, 0.9), (0.0, 0.85, 0.9), (-0.9, -0.05, 0.8),
                (-0.45, 0.05, 0.7), (0.45, 0.1, 0.7), (0.95, 0.25, 0.8)],
     [(0, 1), (1, 2), (2, 3), (4, 5), (5, 2), (2, 6), (6, 7)]),
    ("Der Pilz", [(-0.95, 0.0, 0.9), (-0.65, -0.55, 0.8), (0.0, -0.8, 1.0), (0.65, -0.55, 0.8), (0.95, 0.0, 0.9),
                  (-0.25, 0.05, 0.7), (0.25, 0.05, 0.7), (-0.3, 0.9, 0.8), (0.3, 0.9, 0.8), (-0.3, -0.35, 0.6),
                  (0.35, -0.45, 0.6)],
     [(0, 1), (1, 2), (2, 3), (3, 4), (4, 0), (5, 7), (6, 8), (7, 8)]),
    ("Kopfhörer", [(-0.8, 0.5, 0.9), (-0.85, -0.2, 0.8), (-0.55, -0.75, 0.8), (0.0, -1.0, 1.0), (0.55, -0.75, 0.8),
                   (0.85, -0.2, 0.8), (0.8, 0.5, 0.9), (-0.55, 0.55, 0.7), (0.55, 0.55, 0.7), (-0.6, 0.0, 0.6),
                   (0.6, 0.0, 0.6)],
     [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (0, 7), (7, 9), (9, 1), (6, 8), (8, 10), (10, 5)]),
    ("Leier", [(0.0, -1.0, 1.0), (-0.3, -0.35, 0.7), (0.3, -0.35, 0.7), (-0.4, 0.7, 0.7), (0.4, 0.75, 0.7)],
     [(0, 1), (0, 2), (1, 2), (1, 3), (2, 4), (3, 4)]),
]
PLAETZE = [(480, 545, 185), (1440, 545, 185), (960, 745, 180)]


def _c(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


PALETTES = {
    "Mitternacht": dict(himmel=("#01030d", "#06102a", "#122452"), milch=("#3b4a8a", "#8a6aa8"), linie="#f3cf7a", stern="#fff6e0",
                        ring="#c9a45a", text="#fff3dc", glow="#f3cf7a"),
    "Nordlicht": dict(himmel=("#000a0c", "#04202a", "#0b3a44"), milch=("#2a8a7a", "#6a4aa8"), linie="#8ff0d8", stern="#eaffff",
                      ring="#5fc9b4", text="#eafffb", glow="#7ff0d0"),
    "Bernstein": dict(himmel=("#0a0402", "#1e0d06", "#3a1a0c"), milch=("#8a4a2a", "#a87a4a"), linie="#ffb45a", stern="#fff0d6",
                      ring="#d98a3a", text="#fff0dc", glow="#ffb45a"),
    "Silber": dict(himmel=("#020306", "#0c0f18", "#1c2232"), milch=("#4a5262", "#6a7282"), linie="#e6ecf5", stern="#ffffff",
                   ring="#a9b2c2", text="#f2f5fa", glow="#cfd8e8"),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Mitternacht"},
    {"key": "SEED", "label": "Sternenhimmel", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 45},
    {"key": "MILCHSTRASSE", "label": "Milchstraße", "min": 0, "max": 100, "default": 60},
    {"key": "ASTROLABIUM", "label": "Astrolabium", "min": 0, "max": 100, "default": 55},
    {"key": "NAMEN", "label": "Namen der Sternbilder", "min": 0, "max": 100, "default": 60},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 55},
]


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: (tuple(_c(c) for c in v) if isinstance(v, tuple) else _c(v)) for k, v in pal.items()}
    for key in ("GLOW", "MILCHSTRASSE", "ASTROLABIUM", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    S.namen = anim.regler(REGLER, "NAMEN") / 100.0
    rng = np.random.default_rng(seed * 31 + 5)

    # Himmel mit Milchstraße (diagonales Band aus Rauschen) und festen Sternen
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = yy / H
    h0, h1, h2 = S.pal["himmel"]
    g = v[..., None]
    himmel = np.where(g < 0.6, h0 + (h1 - h0) * (g / 0.6), h1 + (h2 - h1) * ((g - 0.6) / 0.4))
    band = np.exp(-(((yy - 0.62 * xx - 120) / 300) ** 2))
    n1 = anim.noise(H, W, 60, 60, seed * 7 + 1)
    n2 = anim.noise(H, W, 14, 14, seed * 7 + 2)
    wolke = np.clip(band * (0.55 + 0.45 * n1) * (0.8 + 0.3 * n2), 0, 1.2)
    staub = np.clip(band * (n2 - 0.3), 0, 1) * 0.4
    himmel = himmel + wolke[..., None] * (S.pal["milch"][0] * 0.16 + S.pal["milch"][1] * 0.08 * n1[..., None]) * S.milchstrasse
    himmel *= (1 - staub[..., None] * 0.5 * S.milchstrasse)
    sterne = np.zeros((H, W), np.float32)
    n = 2600
    sx, sy = rng.uniform(0, W, n), rng.uniform(0, H, n)
    dicht = np.exp(-(((sy - 0.62 * sx - 120) / 300) ** 2))
    keep = rng.random(n) < (0.35 + 0.65 * dicht)
    sb = rng.random(n) ** 6 * 1.6 + 0.08
    np.add.at(sterne, (sy[keep].astype(int), sx[keep].astype(int)), sb[keep])
    sterne = cv2.GaussianBlur(sterne, (0, 0), 0.7) * 2.2
    S.himmel = (himmel + sterne[..., None] * S.pal["stern"][None, None]).astype(np.float32)
    S.funkel = anim.table(seed * 31 + 3, 60, 5)

    # Astrolabium (statisch gezeichnet, wird gedreht)
    S.ring = _astrolabium(S)
    # Namensschilder der Sternbilder
    S.schilder = []
    f = ImageFont.truetype(os.path.join(FONTS, "Cinzel-Medium.ttf"), 26)
    for name, _, _ in STERNBILDER:
        tw = int(f.getlength(name.upper()) + 12 * len(name)) + 20
        im = Image.new("L", (tw, 44), 0)
        d = ImageDraw.Draw(im)
        x = 10
        for ch in name.upper():
            d.text((x, 6), ch, font=f, fill=255)
            x += f.getlength(ch) + 5
        S.schilder.append(np.asarray(im.crop((0, 0, int(x) + 10, 44)), np.float32) / 255)
    # Reihenfolge: je drei gleichzeitig sichtbare Sternbilder sind immer verschieden (auch über die Naht)
    n_sl = FENSTER * len(PLAETZE)
    folge = []
    for k in range(n_sl):
        verboten = set(folge[-2:])
        if k >= n_sl - 2:
            verboten |= set(folge[:2 - (n_sl - 1 - k)])
        wahl = [c for c in rng.permutation(len(STERNBILDER)) if c not in verboten]
        folge.append(int(wahl[0]))
    S.folge = folge
    S.schnuppen = anim.table(seed * 31 + 4, 8, 6)
    S.zone = anim.zone_map()
    tc, gc = tuple(float(x) for x in S.pal["text"]), tuple(float(x) for x in S.pal["glow"])
    S.text = anim.build_text(FONTS, dict(title="Cinzel-SemiBold.ttf", sub="CormorantGaramond-MediumItalic.ttf", foot="Cinzel-Medium.ttf"),
                             dict(top=tc, bot=gc, glow=gc, sub=tc, foot=tc),
                             "Sternbilder", "Ein Mix unter freiem Himmel",
                             title_size=88, title_track=0.18, sub_size=44, sub_track=0.02, foot_size=28, foot_track=0.30,
                             title_glow=0.5)
    S.vign = anim.vignette(0.55)
    S.lut = anim.make_lut()
    return S


def _astrolabium(S):
    n = 1100
    c = np.zeros((n, n), np.uint8)
    m = n // 2
    for r, w in ((520, 2), (505, 1), (430, 1), (300, 1)):
        cv2.circle(c, (m * 4, m * 4), r * 4, 255, w, cv2.LINE_AA, 2)
    for i in range(360):
        a = math.radians(i)
        l = 18 if i % 30 == 0 else (10 if i % 10 == 0 else 5)
        p0 = (m + (505 - l) * math.cos(a), m + (505 - l) * math.sin(a))
        p1 = (m + 505 * math.cos(a), m + 505 * math.sin(a))
        cv2.line(c, (int(p0[0] * 4), int(p0[1] * 4)), (int(p1[0] * 4), int(p1[1] * 4)), 255, 1, cv2.LINE_AA, 2)
    for i in range(12):
        a = math.radians(i * 30 + 15)
        cv2.line(c, (int((m + 300 * math.cos(a)) * 4), int((m + 300 * math.sin(a)) * 4)),
                 (int((m + 430 * math.cos(a)) * 4), int((m + 430 * math.sin(a)) * 4)), 255, 1, cv2.LINE_AA, 2)
    cv2.ellipse(c, (m * 4, m * 4), (430 * 4, 160 * 4), 20, 0, 360, 255, 1, cv2.LINE_AA, 2)
    return c.astype(np.float32) / 255.0


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    img = S.himmel.copy()
    # funkelnde helle Sterne
    for x, y, k, p, s in S.funkel:
        hell = (0.4 + 0.6 * (0.5 + 0.5 * math.sin(TAU * (t * (3 + int(k * 9)) + p)))) * (0.6 + 0.6 * pulse) * (0.3 + s)
        px, py = int(x * (W - 40) + 20), int(y * (H - 40) + 20)
        L = int(6 + 10 * s)
        g = np.exp(-np.abs(np.arange(-L, L + 1, dtype=np.float32)) / (L * 0.3)) * hell * 0.5
        img[py, px - L:px + L + 1] += g[:, None] * S.pal["stern"]
        img[py - L:py + L + 1, px] += g[:, None] * S.pal["stern"]

    # Astrolabium dreht sich (eine Umdrehung pro Loop, Gegenrichtung für den inneren Teil nicht nötig)
    if S.astrolabium > 0:
        n = S.ring.shape[0]
        M = cv2.getRotationMatrix2D((n / 2, n / 2), 360.0 * RING_CYC * t, 1.0)
        M[0, 2] += 960 - n / 2
        M[1, 2] += 640 - n / 2
        r = cv2.warpAffine(S.ring, M, (W, H), flags=cv2.INTER_LINEAR)
        img += r[..., None] * S.pal["ring"][None, None] * (0.22 + 0.10 * pulse) * S.astrolabium * (1 - 0.6 * S.zone)[..., None]

    # Sternbilder: Fenster mit ganzzahliger Anzahl pro Loop, pro Platz versetzt
    lin = np.zeros((H // 2, W // 2), np.float32)
    punkte = np.zeros((H // 2, W // 2), np.float32)
    for pi, (cx, cy, sz) in enumerate(PLAETZE):
        fpos = (t * FENSTER + pi / len(PLAETZE)) % 1.0
        nr = int(math.floor(t * FENSTER + pi / len(PLAETZE))) % FENSTER
        idx = S.folge[(3 * nr + 2 - pi) % len(S.folge)]
        name, sterne, linien = STERNBILDER[idx]
        ein = min(1.0, fpos / 0.12)
        aus = min(1.0, (1.0 - fpos) / 0.12)
        sicht = min(ein, aus)
        zeichnen = min(1.0, fpos / 0.45) * len(linien)          # Linien erscheinen nacheinander
        P = [(cx + x * sz, cy + y * sz, b) for x, y, b in sterne]
        for li, (a, b) in enumerate(linien):
            anteil = min(1.0, max(0.0, zeichnen - li))
            if anteil <= 0:
                continue
            x0, y0 = P[a][0], P[a][1]
            x1, y1 = x0 + (P[b][0] - x0) * anteil, y0 + (P[b][1] - y0) * anteil
            cv2.line(lin, (int(x0 * 8), int(y0 * 8)), (int(x1 * 8), int(y1 * 8)), sicht, 1, cv2.LINE_AA, 4)
        for si, (x, y, b) in enumerate(P):
            funkel = 0.7 + 0.3 * math.sin(TAU * (B * 0.5 + si * 0.37)) + 0.6 * pulse
            cv2.circle(punkte, (int(x * 8), int(y * 8)), int(2.2 * 16 * b), sicht * funkel * b, -1, cv2.LINE_AA, 4)
        if S.namen > 0 and sicht > 0.01:
            sch = S.schilder[idx]
            h, w = sch.shape
            x0, y0 = int(cx - w / 2), int(cy + sz * 1.05 + 28)
            if 0 <= x0 and x0 + w <= W and y0 + h <= H:
                img[y0:y0 + h, x0:x0 + w] += (sch * sicht * min(1.0, max(0.0, (fpos - 0.35) / 0.15)) * 0.9 * S.namen)[..., None] * S.pal["text"]
    glow_l = cv2.GaussianBlur(lin, (0, 0), 2.5)
    glow_p = cv2.GaussianBlur(punkte, (0, 0), 3.5)
    lay_l = cv2.resize(lin * 0.8 + glow_l * 0.9, (W, H), interpolation=cv2.INTER_LINEAR)
    lay_p = cv2.resize(punkte * 1.2 + glow_p * 2.0, (W, H), interpolation=cv2.INTER_LINEAR)
    img += lay_l[..., None] * S.pal["linie"][None, None] * 0.55
    img += lay_p[..., None] * S.pal["stern"][None, None]

    # Sternschnuppen (ganze Durchläufe pro Loop)
    for x0, y0, k, p, l, d in S.schnuppen[:3]:
        ph = (SCHNUPPE_CYC * t * (1 + int(k * 2)) + p) % 1.0
        if ph > 0.12:
            continue
        q = ph / 0.12
        sx, sy = 300 + x0 * 1300, 150 + y0 * 300
        dx, dy = (-1 if d < 0.5 else 1) * 0.85, 0.5
        hx, hy = sx + dx * 520 * q, sy + dy * 520 * q
        a = math.sin(math.pi * q)
        for i in range(40):
            s = i / 39
            px, py = int(hx - dx * 160 * (1 - s)), int(hy - dy * 160 * (1 - s))
            if 1 < px < W - 2 and 1 < py < H - 2:
                img[py - 1:py + 1, px - 1:px + 1] += (s ** 2 * a * 0.6) * S.pal["stern"]
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    return [("Sternbild entsteht", int(LOOP * 0.12) % LOOP), ("Vollständig", int(LOOP * 0.3) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
