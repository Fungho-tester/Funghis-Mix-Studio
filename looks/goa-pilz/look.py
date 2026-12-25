# -*- coding: utf-8 -*-
"""
Look „Goa-Pilz“ für Funghis Mix-Studio
======================================
Schwarzlicht-Party: Ein Fliegenpilz in UV-Farben schwebt vor einem
Kaleidoskop, das endlos nach innen zoomt (ganze Zoom- und Drehzyklen pro
Loop). Um den Pilz spannt sich ein Fadenbild aus Leuchtfäden wie auf einer
Goa-Deko, das sich langsam dreht. Auf jedem Schlag läuft eine Lichtwelle
vom Pilz nach außen, die Tupfen glühen auf und leuchtende Sporen steigen.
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
PFX = "look_goa_pilz_"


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
fp = _load("fliegenpilz")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Goa-Pilz"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

ZOOM_CYC = anim.cycles(LOOP, 7)        # Kaleidoskop-Zoom
DREH_CYC = anim.cycles(LOOP, 40)       # Kaleidoskop-Drehung (in Sektoren)
FADEN_CYC = anim.cycles(LOOP, 60)      # Fadenbild-Drehung
DRIFT_CYC = anim.cycles(LOOP, 36)
SHEEN_CYC = anim.cycles(LOOP, 20)
SEKTOREN = 8

PALETTES = {
    "Schwarzlicht": dict(bg=(0.012, 0.004, 0.030), k=((1.00, 0.15, 0.75), (0.20, 0.85, 1.00), (0.60, 1.00, 0.20)),
                         faden=((1.00, 0.20, 0.80), (0.25, 0.90, 1.00)), welle=(0.70, 0.40, 1.00),
                         pilz=dict(rot=(0.95, 0.05, 0.45), rot_hell=(1.00, 0.35, 0.80), rot_dunkel=(0.25, 0.00, 0.18),
                                   tupfen=(0.85, 1.00, 0.45), stiel=(0.80, 0.78, 1.00), stiel_dunkel=(0.20, 0.10, 0.40),
                                   lamellen=(0.55, 0.45, 0.90), licht=(1.0, 0.8, 1.0)),
                         tupf_glow=(0.70, 1.00, 0.30), rand=(0.20, 0.90, 1.00), text=(0.96, 0.92, 1.00), glow=(1.00, 0.30, 0.85)),
    "Psy-Grün": dict(bg=(0.004, 0.020, 0.010), k=((0.40, 1.00, 0.20), (1.00, 0.85, 0.10), (0.10, 0.80, 0.70)),
                     faden=((0.55, 1.00, 0.25), (1.00, 0.70, 0.15)), welle=(0.70, 1.00, 0.30),
                     pilz=dict(rot=(0.90, 0.25, 0.04), rot_hell=(1.00, 0.60, 0.15), rot_dunkel=(0.25, 0.04, 0.00),
                               tupfen=(1.00, 1.00, 0.60), stiel=(0.85, 1.00, 0.80), stiel_dunkel=(0.10, 0.30, 0.15),
                               lamellen=(0.60, 0.80, 0.50), licht=(1.0, 1.0, 0.8)),
                     tupf_glow=(1.00, 1.00, 0.35), rand=(0.40, 1.00, 0.30), text=(0.95, 1.00, 0.90), glow=(0.55, 1.00, 0.25)),
    "Sonnenaufgang": dict(bg=(0.030, 0.008, 0.012), k=((1.00, 0.45, 0.10), (1.00, 0.20, 0.50), (1.00, 0.85, 0.30)),
                          faden=((1.00, 0.55, 0.15), (1.00, 0.25, 0.55)), welle=(1.00, 0.60, 0.25),
                          pilz=dict(rot=(0.90, 0.10, 0.10), rot_hell=(1.00, 0.45, 0.25), rot_dunkel=(0.25, 0.01, 0.04),
                                    tupfen=(1.00, 0.95, 0.70), stiel=(1.00, 0.90, 0.80), stiel_dunkel=(0.35, 0.15, 0.15),
                                    lamellen=(0.90, 0.65, 0.50), licht=(1.0, 0.9, 0.7)),
                          tupf_glow=(1.00, 0.85, 0.40), rand=(1.00, 0.55, 0.20), text=(1.00, 0.94, 0.86), glow=(1.00, 0.45, 0.25)),
    "Ozean": dict(bg=(0.002, 0.012, 0.030), k=((0.10, 0.70, 1.00), (0.45, 0.30, 1.00), (0.20, 1.00, 0.80)),
                  faden=((0.20, 0.80, 1.00), (0.60, 0.40, 1.00)), welle=(0.30, 0.90, 1.00),
                  pilz=dict(rot=(0.70, 0.08, 0.55), rot_hell=(1.00, 0.40, 0.85), rot_dunkel=(0.18, 0.00, 0.20),
                            tupfen=(0.80, 1.00, 1.00), stiel=(0.80, 0.92, 1.00), stiel_dunkel=(0.10, 0.18, 0.40),
                            lamellen=(0.50, 0.60, 0.95), licht=(0.8, 0.95, 1.0)),
                  tupf_glow=(0.40, 1.00, 1.00), rand=(0.30, 0.90, 1.00), text=(0.92, 0.98, 1.00), glow=(0.30, 0.80, 1.00)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Schwarzlicht"},
    {"key": "SEED", "label": "Tupfen & Sporen", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "KALEIDO", "label": "Kaleidoskop", "min": 0, "max": 100, "default": 60},
    {"key": "FAEDEN", "label": "Fadenbild", "min": 0, "max": 100, "default": 70},
    {"key": "WELLEN", "label": "Lichtwellen", "min": 0, "max": 100, "default": 60},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

MX, MY = 960, 600            # Mitte von Pilz und Kaleidoskop
PILZ_K = 1.0
FADEN_R = 340


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items() if k not in ("k", "faden", "pilz")}
    S.kcols = [np.asarray(c, np.float32) for c in pal["k"]]
    S.fcols = [np.asarray(c, np.float32) for c in pal["faden"]]
    for key in ("GLOW", "KALEIDO", "FAEDEN", "WELLEN", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)

    P = fp.pilz(PILZ_K, seed=seed, farben=pal["pilz"])
    S.pilz = P["rgba"] * np.array([0.62, 0.62, 0.62, 1.0], np.float32)     # Schwarzlicht: Farbe kommt vom Leuchten
    S.fuss = P["fuss"]
    tg = P["tupfen"]
    S.tupf = np.concatenate([(cv2.GaussianBlur(tg, (0, 0), 5.0) * 1.6 + tg * 0.5)[..., None] * S.pal["tupf_glow"],
                             np.zeros_like(tg)[..., None]], -1)
    a = P["rgba"][..., 3]
    rim = np.clip(a - cv2.GaussianBlur(a, (0, 0), 3.0), 0, 1) * 2.0
    S.rand = np.concatenate([(rim + cv2.GaussianBlur(rim, (0, 0), 6.0) * 0.8)[..., None] * S.pal["rand"],
                             np.zeros_like(rim)[..., None]], -1)
    S.ph, S.pw = S.pilz.shape[:2]

    xn, yn = anim.lowres_grid()
    dx, dy = (xn - MX / W) * (W / H), yn - MY / H
    S.r = np.hypot(dx, dy).astype(np.float32)
    S.th = np.arctan2(dy, dx).astype(np.float32)
    S.lr = np.log(S.r + 0.03).astype(np.float32)
    S.clear = anim.clear_mask([(0.5, 0.56, 0.16, 0.30, 0.85)])
    x2, y2 = anim.lowres_grid(960, 540)
    dx2, dy2 = (x2 - MX / W) * (W / H), y2 - MY / H
    S.r2 = np.hypot(dx2, dy2).astype(np.float32)
    S.th2 = np.arctan2(dy2, dx2).astype(np.float32)
    S.lr2 = np.log(S.r2 + 0.03).astype(np.float32)
    S.clear2 = cv2.resize(S.clear, (960, 540), interpolation=cv2.INTER_LINEAR)
    S.fade2 = (np.clip(S.r2 / 0.55, 0, 1) ** 1.5).astype(np.float32)
    S.fade = (np.clip(S.r / 0.55, 0, 1) ** 1.5).astype(np.float32)
    S.dust = anim.table(seed * 31 + 1, 240, 8)
    S.orbs = anim.table(seed * 31 + 2, 26, 8)
    rng = np.random.default_rng(seed * 31 + 5)
    S.faden_m = [int(rng.integers(5, 9)), int(rng.integers(11, 16))]
    S.text = anim.build_text(FONTS, dict(title="Comfortaa-Bold.ttf", sub="Comfortaa-Light.ttf", foot="Comfortaa-Bold.ttf"),
                             dict(top=pal["text"], bot=tuple(0.5 * a + 0.5 * b for a, b in zip(pal["text"], pal["glow"])),
                                  glow=pal["glow"], sub=pal["text"], foot=pal["text"]),
                             "Goa-Pilz", "Ein Mix in Schwarzlicht",
                             title_size=84, title_track=0.30, sub_size=36, sub_track=0.10, foot_size=28, foot_track=0.32,
                             title_glow=0.6)
    S.vign = anim.vignette(0.62)
    S.lut = anim.make_lut()
    return S


def _kaleido(S, t, pulse):
    """Kaleidoskop-Tunnel (960x540): Bögen-Ringe zoomen nach innen, in Sektoren gespiegelt."""
    T = TAU * t
    th = S.th2 + TAU * DREH_CYC * t / SEKTOREN
    seg = (th * SEKTOREN / TAU) % 1.0
    a = np.abs(seg - 0.5) * 2.0                    # 0 Sektormitte .. 1 Sektorrand
    z = S.lr2 * 2.4 - ZOOM_CYC * t * 3.0          # Verschiebung um 3 pro Zyklus -> Bänder (mod 3) nahtlos
    q1 = z + 0.42 * a * a                          # Bögen (Blütenblätter)
    q2 = z * 1.0 + 0.5 - 0.30 * a * a + 0.12 * np.sin(a * 9.0 + z * TAU / 3.0)
    l1 = np.exp(-np.sin(math.pi * q1) ** 2 * 60.0)
    l2 = np.exp(-np.sin(math.pi * q2) ** 2 * 90.0) * 0.7
    ray = np.exp(-((1.0 - a) * S.r2 * 60.0) ** 2) * 0.6
    band = np.floor(q1) % 3
    c0, c1, c2 = S.kcols
    feld = np.where((band == 0)[..., None], c0, np.where((band == 1)[..., None], c1, c2))
    fr = q1 - np.floor(q1)
    fill = (0.10 + 0.12 * np.sin(math.pi * fr) ** 2)[..., None] * feld
    img = fill + l1[..., None] * (0.6 * feld + 0.4) * 0.9 + l2[..., None] * c1 + ray[..., None] * c2
    k = S.kaleido * (0.44 + 0.22 * pulse) * S.fade2 * (1.0 - 0.85 * S.clear2)
    out = S.pal["bg"][None, None] + img * k[..., None]
    halo = np.exp(-(S.r2 / 0.28) ** 2) * (0.10 + 0.08 * pulse)
    out += halo[..., None] * (0.5 * S.pal["glow"] + 0.5 * S.pal["rand"])
    return out


def _wellen(S, B, bi, bp):
    """Lichtwelle pro Schlag (480x270)."""
    acc = np.zeros((270, 480), np.float32)
    for k in range(2):
        age = bp + k
        if age > 1.8:
            continue
        R = 0.10 + 0.55 * age ** 0.8
        w = 0.006 + 0.010 * age
        amp = (1.0 - age / 1.8) ** 2 * (1.0 if (bi - k) % 4 == 0 else 0.6)
        acc += np.exp(-((S.r - R) / w) ** 2) * amp
    return acc * S.wellen * (1.0 - 0.7 * S.clear)


def _faeden(S, t, pulse):
    """Fadenbild: zwei Sternvielecke aus Leuchtfäden (960x540, Linien mit Kantenglättung)."""
    n = 48
    rot = TAU * FADEN_CYC * t
    pts = [(MX / 2 + FADEN_R / 2 * math.cos(TAU * i / n + rot), MY / 2 + FADEN_R / 2 * math.sin(TAU * i / n + rot))
           for i in range(n)]
    layers = []
    for j, m in enumerate(S.faden_m):
        c = np.zeros((540, 960), np.uint8)
        for i in range(n):
            p, q = pts[i], pts[(i * m + j * 3) % n] if j else pts[(i + m) % n]
            cv2.line(c, (int(p[0] * 16), int(p[1] * 16)), (int(q[0] * 16), int(q[1] * 16)), 255, 1, cv2.LINE_AA, 4)
        for p in pts[::2]:
            cv2.circle(c, (int(p[0] * 16), int(p[1] * 16)), 2 * 16, 255, -1, cv2.LINE_AA, 4)
        layers.append(c.astype(np.float32) / 255.0)
    return layers


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    half = _kaleido(S, t, pulse)
    half += cv2.resize(_wellen(S, B, bi, bp), (960, 540), interpolation=cv2.INTER_LINEAR)[..., None] * S.pal["welle"][None, None] * 0.55
    img = cv2.resize(half, (W, H), interpolation=cv2.INTER_LINEAR)
    img += anim.orbs(t, S.orbs, DRIFT_CYC, 0.18)[..., None] * S.kcols[1][None, None]

    # Fadenbild hinter dem Pilz
    if S.faeden > 0:
        fl = _faeden(S, t, pulse)
        hell = S.faeden * (0.55 + 0.40 * pulse)
        half = np.zeros((540, 960, 3), np.float32)
        for j, layer in enumerate(fl):
            half += layer[..., None] * S.fcols[j][None, None] * hell * (1.0 if j == 0 else 0.75)
        img += cv2.resize(half, (W, H), interpolation=cv2.INTER_LINEAR)

    # Pilz: schwebt leicht, wiegt sich pro Takt, atmet im Takt
    schweb = 8.0 * math.sin(TAU * B / 4.0)
    rot = 2.0 * math.sin(TAU * B / 4.0 + 0.8)
    sc = 1.0 + 0.022 * pulse
    fx, fy = S.fuss
    X, Y = MX, MY + 215 + schweb
    c, s = math.cos(math.radians(rot)) * sc, math.sin(math.radians(rot)) * sc
    M = np.array([[c, -s, X - (c * fx - s * fy)], [s, c, Y - (s * fx + c * fy)]], np.float32)
    # weicher Schatten/Leuchten darunter
    yy0, yy1, xx0, xx1 = int(Y) - 26, int(Y) + 26, MX - 130, MX + 130
    ys = np.arange(yy0, yy1, dtype=np.float32)[:, None]
    xs = np.arange(xx0, xx1, dtype=np.float32)[None, :]
    g = np.exp(-(((xs - MX) / 95.0) ** 2 + ((ys - Y) / 12.0) ** 2))
    img[yy0:yy1, xx0:xx1] += g[..., None] * S.pal["rand"] * (0.25 + 0.3 * pulse)
    anim.place_affine(img, S.pilz, M)
    rg = S.rand.copy()
    rg[..., :3] *= 0.22 + 0.35 * pulse
    anim.place_affine(img, rg, M)
    tg = S.tupf.copy()
    tg[..., :3] *= 0.12 + 0.6 * pulse
    anim.place_affine(img, tg, M)

    # leuchtende Sporen steigen
    d = anim.dust(t, S.dust, DRIFT_CYC, pulse, amount=1.6)
    img += d[..., None] * (0.5 * S.pal["tupf_glow"] + 0.5 * S.pal["glow"])[None, None] * 0.6
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 2) % LOOP), ("Welle läuft", (fb(48) + 6) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
