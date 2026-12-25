# -*- coding: utf-8 -*-
"""
Look „Pixel-Arcade“ für Funghis Mix-Studio
==========================================
Ein 8-Bit-Spiel als Musikvideo: Ein Pixel-Fliegenpilz hüpft auf jedem Schlag
durch eine Landschaft mit Parallax-Ebenen (Berge, Pixel-Stadt mit blinkenden
Fenstern im Sechzehntel-Raster, Wolken, Boden). Alle Ebenen scrollen in
ganzen Kachelbreiten pro Loop (nahtlos). Die Szene ist in 320 x 180 Pixeln
gemalt und sechsfach vergrößert, dazu Röhrenbildschirm-Zeilen.
Palette „Gameboy“ rechnet alles in vier Grüntöne um.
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
PFX = "look_pixel_arcade_"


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

NAME = "Pixel-Arcade"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

PW, PH, SC = 320, 180, 6               # Pixelbild und Vergrößerung
BODEN_Y = 150
SHEEN_CYC = anim.cycles(LOOP, 20)

# Scroll-Geschwindigkeit je Ebene: ganze Kachelbreiten pro Loop
SCROLL = {"wolken": 1, "berge": 2, "stadt": 5, "huegel": 9, "boden": 40}


def _c(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


PALETTES = {
    "Sonnenuntergang": dict(himmel=("#1a0b3b", "#4b1d6b", "#a3296b", "#f0506e", "#ff9e5e"), sonne=("#ffd36b", "#ff7a59"),
                            berge="#3b1450", stadt="#24103a", fenster="#ffd36b", huegel="#2b0f3f", boden=("#1c0a29", "#4a1d5e"),
                            stern="#ffe9c4", text="#fff1e0", glow="#ff7a9a"),
    "Nacht": dict(himmel=("#020414", "#06103a", "#0d2260", "#1a3d84", "#27609c"), sonne=("#f4f1d8", "#c9d2e0"),
                  berge="#0f1f4a", stadt="#0a1433", fenster="#ffe28a", huegel="#081028", boden=("#050a1c", "#14306a"),
                  stern="#ffffff", text="#e8f0ff", glow="#6aa8ff"),
    "Gameboy": dict(himmel=("#0f380f", "#306230", "#306230", "#8bac0f", "#9bbc0f"), sonne=("#9bbc0f", "#8bac0f"),
                    berge="#306230", stadt="#0f380f", fenster="#9bbc0f", huegel="#0f380f", boden=("#0f380f", "#306230"),
                    stern="#9bbc0f", text="#9bbc0f", glow="#8bac0f", gb=True),
    "Neon": dict(himmel=("#05000d", "#120030", "#2a0058", "#4a0080", "#7a00a8"), sonne=("#00f0ff", "#ff2bd6"),
                 berge="#22004a", stadt="#12002a", fenster="#00f0ff", huegel="#160030", boden=("#0a0018", "#ff2bd6"),
                 stern="#ffffff", text="#f6e8ff", glow="#ff2bd6"),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Sonnenuntergang"},
    {"key": "SEED", "label": "Landschaft", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 35},
    {"key": "HUEPFEN", "label": "Pilz hüpft", "min": 0, "max": 100, "default": 70},
    {"key": "TEMPO", "label": "Scroll-Tempo", "min": 1, "max": 3, "default": 2},
    {"key": "ROEHRE", "label": "Röhrenbild-Zeilen", "min": 0, "max": 100, "default": 55},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 55},
]

PILZ = [
    "......RRRR......",
    "....RRWWRRRR....",
    "...RRRWWRRRRR...",
    "..RRRRRRRRWWRR..",
    ".RRWWRRRRRWWRRR.",
    ".RRWWRRRRRRRRRR.",
    "RRRRRRRWWRRRRRRR",
    "RRRRRRRWWRRRRRrR",
    ".DDDDDDDDDDDDDD.",
    "....SSSSSSSs....",
    "....SSSSSSSs....",
    "....SSSSSSSs....",
    "...SSSSSSSSss...",
    "...SSSSSSSSss...",
    "...SSSSSSSSss...",
    "....SSSSSSss....",
]
NOTE = [
    "....XX",
    "....XXX",
    "....X.XX",
    "....X..X",
    "....X...",
    ".XXXX...",
    "XXXXX...",
    "XXXX....",
    ".XX.....",
]
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16.0


def _sprite(rows, farben):
    h, w = len(rows), max(len(r) for r in rows)
    rgb = np.zeros((h, w, 3), np.float32)
    a = np.zeros((h, w), np.float32)
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch in farben:
                rgb[y, x] = farben[ch]
                a[y, x] = 1.0
    return rgb, a


def _hoehe(breite, seed, frequenzen, amp, basis):
    """Kachelbare Höhenlinie (ganze Frequenzen über die Kachelbreite)."""
    rng = np.random.default_rng(seed)
    x = np.arange(breite) / breite
    y = np.zeros(breite)
    for k, a in zip(frequenzen, amp):
        y += a * np.sin(TAU * (k * x + rng.random()))
    return (basis - y).astype(np.int32)


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.gb = pal.get("gb", False)
    S.pal = {k: (tuple(_c(c) for c in v) if isinstance(v, tuple) else _c(v)) for k, v in pal.items() if k != "gb"}
    for key in ("GLOW", "HUEPFEN", "ROEHRE", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    S.tempo = int(anim.regler(REGLER, "TEMPO"))

    # Himmel: Bänder mit geordnetem Dithering
    yy = np.arange(PH, dtype=np.float32)[:, None]
    stufen = len(S.pal["himmel"])
    pos = np.clip(yy / 130.0, 0, 0.999) * (stufen - 1)
    bay = np.tile(BAYER, (PH // 4 + 1, PW // 4 + 1))[:PH, :PW]
    idx = np.floor(pos + bay).astype(int).clip(0, stufen - 1)
    S.himmel = np.stack(S.pal["himmel"])[idx]

    # Sonne mit Streifen-Aussparungen
    sy, sx, sr = 86, PW // 2, 34
    Y, X = np.mgrid[0:PH, 0:PW]
    d = np.sqrt((X - sx) ** 2 + (Y - sy) ** 2)
    sonne = d <= sr
    streifen = ((Y - sy) > 4) & (((Y - sy) % 7) < (1 + (Y - sy) // 9))
    S.sonne = (sonne & ~streifen).astype(np.float32)
    g = np.clip((Y - (sy - sr)) / (2 * sr), 0, 1)[..., None]
    S.sonne_rgb = S.pal["sonne"][0] * (1 - g) + S.pal["sonne"][1] * g

    rng = np.random.default_rng(seed * 31 + 3)
    # Ebenen (kachelbar, Breite = PW)
    S.berge_h = _hoehe(PW, seed + 1, (1, 2, 3, 5), (10, 8, 5, 3), 112)
    S.huegel_h = _hoehe(PW // 2, seed + 2, (1, 2, 4), (6, 4, 2), 138)
    # Pixel-Stadt: Häuser mit Fenstern (Kachelbreite PW)
    S.stadt = np.zeros((PH, PW), np.float32)
    S.fenster = []
    x = 0
    while x < PW:
        bw = int(rng.integers(10, 22))
        bh = int(rng.integers(18, 46))
        top = 132 - bh
        S.stadt[top:132, x:min(PW, x + bw)] = 1.0
        S.stadt[top:132, min(PW - 1, x + bw - 1)] = 0.6          # Fuge zwischen den Häusern
        for fy in range(top + 3, 128, 4):
            for fx in range(x + 2, min(PW, x + bw - 3), 3):
                S.fenster.append((fy, fx, rng.random()))
        x += bw
    S.fenster = np.array(S.fenster, np.float32)
    # Wolken
    S.wolken = np.zeros((PH, PW), np.float32)
    for _ in range(6):
        cx, cy, w = rng.integers(0, PW), rng.integers(18, 60), rng.integers(14, 30)
        for i in range(3):
            ex, ey, r = cx + (i - 1) * w // 3, cy - (i == 1) * 3, w // 3 + (i == 1) * 2
            yy2, xx2 = np.mgrid[0:PH, 0:PW]
            dx = np.minimum(np.abs(xx2 - ex), PW - np.abs(xx2 - ex))
            S.wolken[((dx ** 2) / (r * r) + ((yy2 - ey) ** 2) / ((r * 0.6) ** 2)) <= 1] = 1.0
    # Boden-Muster (Kachel 16)
    S.sterne = anim.table(seed * 31 + 4, 70, 4)
    S.noten = anim.table(seed * 31 + 5, 8, 4)

    rot, hell = np.array([0.86, 0.12, 0.16], np.float32), np.array([0.62, 0.06, 0.12], np.float32)
    S.pilz_rgb, S.pilz_a = _sprite(PILZ, {"R": rot, "r": hell, "W": np.ones(3, np.float32),
                                          "D": np.array([0.35, 0.18, 0.2], np.float32),
                                          "S": np.array([0.98, 0.93, 0.82], np.float32),
                                          "s": np.array([0.78, 0.70, 0.62], np.float32)})
    S.note_rgb, S.note_a = _sprite(NOTE, {"X": S.pal["fenster"]})
    zeilen = np.ones((H, 1), np.float32)
    zeilen[SC - 1::SC] = 0.55
    zeilen[SC - 2::SC] = 0.85
    S.zeilen = zeilen
    S.zone = anim.zone_map()
    tc = tuple(float(v) for v in S.pal["text"])
    gc = tuple(float(v) for v in S.pal["glow"])
    S.text = anim.build_text(FONTS, dict(title="PressStart2P-Regular.ttf", sub="ShareTechMono-Regular.ttf",
                                         foot="PressStart2P-Regular.ttf"),
                             dict(top=tc, bot=gc, glow=gc, sub=tc, foot=tc),
                             "Pixel-Arcade", "Level 1: Der Mix beginnt",
                             title_size=64, title_track=0.06, sub_size=40, sub_track=0.04, foot_size=18, foot_track=0.10,
                             title_glow=0.5)
    S.vign = anim.vignette(0.45)
    S.lut = anim.make_lut()
    return S


def _blit(img, rgb, a, x, y, scale=1):
    if scale != 1:
        rgb = np.repeat(np.repeat(rgb, scale, 0), scale, 1)
        a = np.repeat(np.repeat(a, scale, 0), scale, 1)
    h, w = a.shape
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(0, x), max(0, y), min(img.shape[1], x + w), min(img.shape[0], y + h)
    if x1 <= x0 or y1 <= y0:
        return
    sa = a[y0 - y:y1 - y, x0 - x:x1 - x, None]
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - sa) + rgb[y0 - y:y1 - y, x0 - x:x1 - x] * sa


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    img = S.himmel.copy()
    # Sterne blinken (nur am oberen Himmel)
    for x, y, k, p in S.sterne:
        on = math.sin(TAU * (t * (4 + int(k * 8)) + p)) > 0.2 or pulse > 0.6
        if on:
            img[int(y * 70), int(x * PW)] = S.pal["stern"]
    # Sonne
    img = img * (1 - S.sonne[..., None]) + S.sonne_rgb * S.sonne[..., None]

    def scroll(name, periode):
        return int(round(SCROLL[name] * S.tempo * t * periode)) % periode

    # Wolken
    w = np.roll(S.wolken, -scroll("wolken", PW), axis=1)
    wolke = S.pal["himmel"][-1] * 0.55 + S.pal["stern"] * 0.45
    img = img * (1 - 0.85 * w[..., None]) + wolke * 0.85 * w[..., None]
    # Berge
    o = scroll("berge", PW)
    bh = np.roll(S.berge_h, -o)
    Y = np.arange(PH)[:, None]
    m = (Y >= bh[None, :])
    img[m] = S.pal["berge"]
    # Stadt mit Fenstern (Sechzehntel-Raster)
    o = scroll("stadt", PW)
    st = np.roll(S.stadt, -o, axis=1)
    img[st > 0.8] = S.pal["stadt"]
    img[(st > 0) & (st <= 0.8)] = S.pal["stadt"] * 0.6
    schritt = int(math.floor(B * 4)) % (NB * 4)
    for fy, fx, r in S.fenster:
        if (r * 997 + schritt * 0.37) % 1.0 < 0.42:
            x = int((fx - o) % PW)
            img[int(fy), x] = S.pal["fenster"]
    # Hügel (Kachel PW/2)
    o = scroll("huegel", PW // 2)
    hh = np.tile(np.roll(S.huegel_h, -o), 2)
    img[Y >= hh[None, :]] = S.pal["huegel"]
    # Boden mit Kachelmuster
    o = scroll("boden", 16)
    bx = (np.arange(PW) + o) % 16
    for y in range(BODEN_Y, PH):
        img[y] = S.pal["boden"][0]
        if y == BODEN_Y or y == BODEN_Y + 1:
            img[y] = S.pal["boden"][1]
        elif (y - BODEN_Y) % 8 == 0:
            img[y, :] = S.pal["boden"][1] * 0.6 + S.pal["boden"][0] * 0.4
    for y in range(BODEN_Y + 2, PH):
        img[y, bx == ((y - BODEN_Y) * 2) % 16] = S.pal["boden"][1] * 0.6 + S.pal["boden"][0] * 0.4

    # Noten fliegen vorbei (ganze Durchläufe pro Loop) und hüpfen im Takt
    for i, (x0, y0, k, p) in enumerate(S.noten):
        nx = PW - ((t * (6 + int(k * 6)) * S.tempo + x0) % 1.0) * (PW + 30)
        ny = 40 + y0 * 60 + (-3 if (bi + i) % 2 == 0 and bp < 0.3 else 0)
        _blit(img, S.note_rgb, S.note_a, nx, ny)

    # Pixel-Pilz hüpft auf jedem Schlag
    hoch = 4.0 * bp * (1 - bp) * 26 * S.huepfen
    staucht = bp < 0.08 and S.huepfen > 0
    rgb, a = S.pilz_rgb, S.pilz_a
    if staucht:
        rgb, a = rgb[1:], a[1:]
    _blit(img, rgb, a, 84, BODEN_Y - 48 - hoch + (3 if staucht else 0), scale=3)
    # Schatten
    sw = int(28 - hoch * 0.4)
    img[BODEN_Y + 1:BODEN_Y + 3, 84 + 24 - sw // 2:84 + 24 + sw // 2] *= 0.5

    if S.gb:                                          # Gameboy: vier Grüntöne
        lum = img @ np.array([0.3, 0.59, 0.11], np.float32)
        stufen = np.stack([_c("#0f380f"), _c("#306230"), _c("#8bac0f"), _c("#9bbc0f")])
        img = stufen[np.clip((lum * 4.2).astype(int), 0, 3)]

    big = np.repeat(np.repeat(img.astype(np.float32), SC, 0), SC, 1)
    big *= (1.0 - S.roehre + S.roehre * S.zeilen)[..., None]          # Röhrenbild-Zeilen
    big *= (0.92 + 0.12 * pulse)
    big *= (1.0 - 0.45 * S.zone)[..., None]
    return anim.finish_frame(big, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 1) % LOOP), ("Sprung", (fb(49) + 6) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
