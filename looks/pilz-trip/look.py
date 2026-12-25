# -*- coding: utf-8 -*-
"""
Look „Pilz-Trip“ für Funghis Mix-Studio
=======================================
Ein Pilz-Karussell vor einer hypnotischen Regenbogen-Spirale: Acht bunte
Fliegenpilze (jeder mit eigener Hutfarbe) kreisen um einen großen roten
Fliegenpilz und hüpfen im Wechsel auf den Schlägen. Die Spirale dreht sich
in ganzen Zyklen pro Loop nach innen, der große Pilz wippt und seine Tupfen
glühen im Takt.
"""
import colorsys
import importlib.util
import math
import os
import sys
import types

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
PFX = "look_pilz_trip_"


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
fp = _load("fliegenpilz")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Pilz-Trip"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

SPIRAL_CYC = anim.cycles(LOOP, 4)      # Spirale läuft nach innen
KARUSSELL_CYC = anim.cycles(LOOP, 20)  # Umläufe des Karussells
FARB_CYC = anim.cycles(LOOP, 30)
DRIFT_CYC = anim.cycles(LOOP, 40)
SHEEN_CYC = anim.cycles(LOOP, 18)
ARME = 6
N_PILZE = 8

PALETTES = {
    "Regenbogen": dict(spirale=None, bg=(0.02, 0.0, 0.04), text=(1.0, 0.97, 1.0), glow=(1.0, 0.5, 0.9)),
    "Hippie": dict(spirale=((1.0, 0.45, 0.0), (1.0, 0.85, 0.1), (0.2, 0.75, 0.3), (0.1, 0.55, 0.9), (0.8, 0.2, 0.7)),
                   bg=(0.03, 0.01, 0.0), text=(1.0, 0.95, 0.85), glow=(1.0, 0.65, 0.2)),
    "Schwarzlicht": dict(spirale=((1.0, 0.0, 0.7), (0.05, 0.0, 0.12), (0.2, 1.0, 0.3), (0.05, 0.0, 0.12),
                                  (0.1, 0.6, 1.0), (0.05, 0.0, 0.12)),
                         bg=(0.01, 0.0, 0.03), text=(0.95, 1.0, 0.95), glow=(0.6, 1.0, 0.3)),
    "Zuckerwatte": dict(spirale=((1.0, 0.6, 0.8), (0.7, 0.85, 1.0), (1.0, 0.95, 0.7), (0.75, 1.0, 0.85), (0.85, 0.7, 1.0)),
                        bg=(0.04, 0.02, 0.05), text=(1.0, 0.97, 1.0), glow=(1.0, 0.6, 0.85)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Regenbogen"},
    {"key": "SEED", "label": "Tupfen-Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 45},
    {"key": "SPIRALE", "label": "Spirale", "min": 0, "max": 100, "default": 60},
    {"key": "HUEPFEN", "label": "Pilze hüpfen", "min": 0, "max": 100, "default": 65},
    {"key": "FUNKEN", "label": "Sporen-Funken", "min": 0, "max": 100, "default": 50},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

MX, MY = 960, 620           # Mitte der Spirale
KX, KY = 960, 800           # Fuß des großen Pilzes
RING_RX, RING_RY, RING_Y = 560, 115, 770
RW, RH = 640, 360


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


def _hsv(h, s, v):
    return tuple(colorsys.hsv_to_rgb(h % 1.0, s, v))


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.lutc = farb_lut(pal["spirale"])
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items() if k != "spirale"}
    for key in ("GLOW", "SPIRALE", "HUEPFEN", "FUNKEN", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)

    yy, xx = np.mgrid[0:RH, 0:RW].astype(np.float32)
    dx = (xx + 0.5) / RW * W - MX
    dy = (yy + 0.5) / RH * H - MY
    r = np.sqrt(dx * dx + dy * dy) + 1.0
    S.sp_ang = (np.arctan2(dy, dx) / TAU) % 1.0
    S.sp_log = np.log(r / 60.0)
    S.sp_r = r
    S.zone = cv2.resize(anim.zone_map(), (RW, RH), interpolation=cv2.INTER_AREA)

    # großer Fliegenpilz in der Mitte
    P = fp.pilz(0.86, seed=seed, farben=dict(stiel=(0.74, 0.68, 0.66), stiel_dunkel=(0.22, 0.16, 0.22),
                                             lamellen=(0.62, 0.52, 0.50)))
    S.gross = P["rgba"] * np.array([0.88, 0.86, 0.88, 1.0], np.float32)
    S.g_fuss = P["fuss"]
    tg = P["tupfen"]
    S.g_tupf = np.concatenate([(cv2.GaussianBlur(tg, (0, 0), 3.5) * 1.5)[..., None] * np.array([1.0, 0.95, 0.8], np.float32),
                               np.zeros_like(tg)[..., None]], -1)
    a = P["rgba"][..., 3]
    S.g_rand = np.clip(a - cv2.GaussianBlur(a, (0, 0), 3.0), 0, 1) * 1.8
    # acht bunte Karussell-Pilze
    S.klein = []
    for i in range(N_PILZE):
        h = i / N_PILZE
        farben = dict(rot=_hsv(h, 0.92, 0.85), rot_hell=_hsv(h + 0.04, 0.55, 1.0), rot_dunkel=_hsv(h - 0.03, 1.0, 0.28))
        Q = fp.pilz(0.42, seed=seed + 5 * i + 1, farben=farben, tupfen_n=11)
        al = Q["rgba"][..., 3]
        rim = np.clip(al - cv2.GaussianBlur(al, (0, 0), 2.0), 0, 1) * 1.6
        glow = np.concatenate([(rim[..., None] * np.array(_hsv(h, 0.6, 1.0), np.float32)) * 0.8,
                               np.zeros_like(al)[..., None]], -1)
        S.klein.append((anim.Sprite(Q["rgba"]), anim.Sprite(glow), Q["fuss"]))
    S.dust = anim.table(seed * 31 + 1, 200, 8)
    S.text = anim.build_text(FONTS, dict(title="Fredoka-SemiBold.ttf", sub="Comfortaa-Light.ttf", foot="Comfortaa-Bold.ttf"),
                             dict(top=pal["text"], bot=tuple(0.5 * a + 0.5 * b for a, b in zip(pal["text"], pal["glow"])),
                                  glow=pal["glow"], sub=pal["text"], foot=pal["text"]),
                             "Pilz-Trip", "Ein Mix, bei dem sich alles dreht",
                             title_size=96, title_track=0.14, sub_size=38, sub_track=0.05, foot_size=28, foot_track=0.30,
                             title_glow=0.7)
    S.vign = anim.vignette(0.55)
    S.lut = anim.make_lut()
    return S


def _spirale(S, t, pulse):
    s = S.sp_ang * ARME + S.sp_log * 2.2 - SPIRAL_CYC * t * ARME
    band = np.floor(s)
    fr = s - band
    idx = ((band / ARME + FARB_CYC * t) % 1.0 * len(S.lutc)).astype(np.int32) % len(S.lutc)   # 1/ARME: nahtlos rundherum
    col = S.lutc[idx]
    kante = np.exp(-((np.minimum(fr, 1 - fr)) / 0.06) ** 2)
    hell = (0.55 + 0.15 * pulse) * S.spirale * (0.55 + 0.45 * np.sin(math.pi * fr)) + kante * 0.20 * S.spirale
    nah = np.clip(S.sp_r / 260.0, 0, 1)                   # zur Mitte hin weich ausblenden
    img = col * (hell * nah)[..., None] + S.pal["bg"]
    halo = np.exp(-(S.sp_r / 300.0) ** 2) * (0.18 + 0.12 * pulse)
    img += halo[..., None] * np.array([1.0, 0.8, 0.9], np.float32)
    img *= (1.0 - 0.70 * S.zone)[..., None]
    return cv2.resize(img.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)


def _matrix(sx, sy, rot_deg, X, Y, fuss):
    fx, fy = fuss
    c, s = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    a, b, d, e = c * sx, -s * sy, s * sx, c * sy
    return np.array([[a, b, X - (a * fx + b * fy)], [d, e, Y - (d * fx + e * fy)]], np.float32)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)
    img = _spirale(S, t, pulse)

    # Karussell-Pilze vorbereiten (Tiefe = cos)
    hop = math.sin(math.pi * min(1.0, bp / 0.5)) if bp < 0.5 else 0.0
    plaetze = []
    for i in range(N_PILZE):
        phi = TAU * i / N_PILZE + TAU * KARUSSELL_CYC * t
        tiefe = math.cos(phi)
        x = KX + RING_RX * math.sin(phi)
        y = RING_Y + RING_RY * tiefe
        sc = 0.78 + 0.30 * tiefe
        h = hop * S.huepfen * 46 * sc if (bi + i) % 2 == 0 else 0.0
        plaetze.append((tiefe, i, x, y - h, sc, 4.0 * math.sin(TAU * B / 2.0 + i)))
    plaetze.sort()

    # Leuchtring der Karussellbahn
    ring = np.zeros((H // 2, W // 2), np.float32)
    cv2.ellipse(ring, (KX * 4, RING_Y * 4), (RING_RX * 4, RING_RY * 4), 0, 0, 360, 1.0, 2, cv2.LINE_AA, 3)
    ring = cv2.GaussianBlur(ring, (0, 0), 2.0) * 1.2
    img += cv2.resize(ring, (W, H))[..., None] * S.lutc[int((FARB_CYC * t % 1.0) * len(S.lutc)) % len(S.lutc)] * (0.4 + 0.5 * pulse)

    def zeichne(tiefe, i, x, y, sc, rot):
        spr, glow, fuss = S.klein[i]
        dunkel = 0.55 + 0.45 * (tiefe + 1) / 2
        anim.place(img, spr, [(x, y, sc, rot, 1.0)], anchor=fuss)
        anim.place(img, glow, [(x, y, sc, rot, 0.4 + 0.6 * pulse)], anchor=fuss)

    for p in plaetze:
        if p[0] < 0:
            zeichne(*p)

    # großer Pilz
    hit = math.exp(-bp * 9.0)
    sq = 0.05 * hit * (1.0 if bi % 2 == 0 else 0.6) * S.huepfen
    M = _matrix(1 + 0.6 * sq, 1 - sq, 2.5 * math.sin(TAU * B / 4.0), KX, KY, S.g_fuss)
    anim.place_affine(img, S.gross, M)
    tg = S.g_tupf.copy()
    tg[..., :3] *= 0.10 + 0.70 * pulse
    anim.place_affine(img, tg, M)
    rim_col = S.lutc[int(((FARB_CYC * t + 0.5) % 1.0) * len(S.lutc)) % len(S.lutc)]
    rg = np.concatenate([S.g_rand[..., None] * rim_col * (0.5 + 0.5 * pulse), np.zeros_like(S.g_rand)[..., None]], -1)
    anim.place_affine(img, rg, M)

    for p in plaetze:
        if p[0] >= 0:
            zeichne(*p)

    if S.funken > 0:
        d = anim.dust(t, S.dust, DRIFT_CYC, pulse, amount=1.8)
        img += d[..., None] * np.array([1.0, 0.95, 0.85], np.float32) * 0.6 * S.funken
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 3) % LOOP), ("Zwischen den Schlägen", (fb(49) + 8) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
