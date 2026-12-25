# -*- coding: utf-8 -*-
"""
Look „Pilz-Disco“ für Funghis Mix-Studio
========================================
Ein Fliegenpilz als Star auf der Bühne: Er steht auf einem glänzenden runden
Podest, wippt im Takt (staucht sich auf jedem Schlag kurz, das Wippen dauert
einen Takt) und seine weißen Tupfen blitzen mit. Vier Scheinwerfer schwenken
einmal pro Takt durch den Dunst, eine Spiegelkugel über der Bühne wirft ihre
Lichtpunkte über die Wände (ganze Umdrehungen pro Loop), am Podestrand läuft
ein Lauflicht und von oben rieselt Glitzer. Der Boden spiegelt den Pilz.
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
PFX = "look_pilz_disco_"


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

NAME = "Pilz-Disco"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

KUGEL_CYC = anim.cycles(LOOP, 16)      # Umdrehungen der Spiegelkugel pro Loop
DUNST_CYC = anim.cycles(LOOP, 30)
DRIFT_CYC = anim.cycles(LOOP, 40)
SHEEN_CYC = anim.cycles(LOOP, 20)

PALETTES = {
    "Disco": dict(bg=(0.030, 0.010, 0.050), haze=(0.30, 0.12, 0.40),
                  beams=((1.00, 0.25, 0.62), (0.20, 0.80, 1.00), (1.00, 0.72, 0.22), (0.62, 0.36, 1.00)),
                  speck=(1.00, 0.92, 1.00), rim=(1.00, 0.30, 0.70), stage=(0.10, 0.05, 0.14),
                  text=(1.00, 0.93, 0.98), glow=(1.00, 0.35, 0.70)),
    "Gold": dict(bg=(0.030, 0.016, 0.010), haze=(0.40, 0.24, 0.10),
                 beams=((1.00, 0.70, 0.25), (1.00, 0.45, 0.15), (1.00, 0.88, 0.55), (0.95, 0.55, 0.30)),
                 speck=(1.00, 0.92, 0.75), rim=(1.00, 0.72, 0.30), stage=(0.12, 0.07, 0.04),
                 text=(1.00, 0.94, 0.80), glow=(1.00, 0.70, 0.30)),
    "Eis": dict(bg=(0.008, 0.016, 0.040), haze=(0.12, 0.22, 0.40),
                beams=((0.30, 0.75, 1.00), (0.85, 0.92, 1.00), (0.45, 0.45, 1.00), (0.25, 1.00, 0.90)),
                speck=(0.85, 0.95, 1.00), rim=(0.35, 0.85, 1.00), stage=(0.04, 0.07, 0.12),
                text=(0.94, 0.98, 1.00), glow=(0.40, 0.80, 1.00)),
    "Wald": dict(bg=(0.010, 0.026, 0.016), haze=(0.14, 0.30, 0.16),
                 beams=((0.55, 1.00, 0.35), (1.00, 0.80, 0.30), (0.25, 0.90, 0.70), (0.85, 1.00, 0.55)),
                 speck=(0.95, 1.00, 0.85), rim=(0.55, 1.00, 0.45), stage=(0.05, 0.09, 0.05),
                 text=(0.96, 1.00, 0.92), glow=(0.60, 1.00, 0.45)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Disco"},
    {"key": "SEED", "label": "Tupfen & Glitzer", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 45},
    {"key": "STRAHLEN", "label": "Scheinwerfer", "min": 0, "max": 100, "default": 65},
    {"key": "KUGEL", "label": "Spiegelkugel-Punkte", "min": 0, "max": 100, "default": 60},
    {"key": "HUEPFEN", "label": "Pilz wippt", "min": 0, "max": 100, "default": 60},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

PX, PY = 960, 852            # Fußpunkt des Pilzes (Podest-Oberseite)
POD_RX, POD_RY = 340, 58     # Podest-Ellipse
POD_H = 46                   # Podesthöhe
PILZ_K = 1.18
SOURCES = [(-60, 140, 0.95), (520, -60, 0.30), (1400, -60, -0.30), (1980, 140, -0.95)]  # x, y, Grundwinkel


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items() if k != "beams"}
    S.beams = [np.asarray(c, np.float32) for c in pal["beams"]]
    for key in ("GLOW", "STRAHLEN", "KUGEL", "HUEPFEN", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)

    P = fp.pilz(PILZ_K, seed=seed, farben=dict(stiel=(0.74, 0.68, 0.66), stiel_dunkel=(0.24, 0.17, 0.22),
                                                 lamellen=(0.62, 0.52, 0.50), tupfen=(0.95, 0.92, 0.88)))
    S.pilz = P["rgba"] * np.array([0.86, 0.84, 0.86, 1.0], np.float32)     # Bühnenlicht statt Tageslicht
    S.fuss = P["fuss"]
    t_rgb = P["tupfen"][..., None] * S.pal["speck"][None, None]
    S.tupfen_glow = np.concatenate([cv2.GaussianBlur(t_rgb, (0, 0), 3.0) * 1.4 + t_rgb * 0.6,
                                    np.zeros_like(P["tupfen"])[..., None]], -1)
    alpha = P["rgba"][..., 3]
    rim = np.clip(alpha - cv2.GaussianBlur(alpha, (0, 0), 4.0), 0, 1) * 1.6
    S.rand_glow = np.concatenate([rim[..., None] * S.pal["rim"][None, None] * 1.4,
                                  np.zeros_like(rim)[..., None]], -1)
    S.spiegel = S.pilz.copy()
    S.spiegel = cv2.GaussianBlur(S.spiegel, (0, 0), 2.0)

    xn, yn = anim.lowres_grid()
    S.xn, S.yn = xn, yn
    S.px, S.py = xn * W, yn * H
    S.clear = anim.clear_mask([(0.5, 0.60, 0.16, 0.30, 0.55)])
    S.haze = [anim.noise(270, 480, 40, 30, seed * 7 + i) for i in range(2)]
    S.zone = anim.zone_map()
    # Podest (statisch)
    S.podest = _podest(S)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    S.pod_top = (((xx - PX) / POD_RX) ** 2 + ((yy - PX * 0 - PY) / POD_RY) ** 2 <= 1.0).astype(np.float32)
    S.pod_top = cv2.GaussianBlur(S.pod_top, (0, 0), 1.0)
    # Spiegelkugel-Punkte: Länge, Breite, Größe, Funkeln
    S.specks = anim.table(seed * 31 + 3, 420, 6)
    S.dust = anim.table(seed * 31 + 1, 220, 8)
    S.text = anim.build_text(FONTS, dict(title="Monoton-Regular.ttf", sub="Nunito-LightItalic.ttf", foot="Nunito-Bold.ttf"),
                             dict(top=pal["text"], bot=tuple(0.5 * a + 0.5 * b for a, b in zip(pal["text"], pal["glow"])),
                                  glow=pal["glow"], sub=pal["text"], foot=pal["text"]),
                             "Pilz-Disco", "Ein Mix für die Tanzfläche im Wald",
                             title_size=88, title_track=0.10, sub_size=40, sub_track=0.04, foot_size=30, foot_track=0.30)
    S.vign = anim.vignette(0.60)
    S.lut = anim.make_lut()
    return S


def _podest(S):
    """Rundes Podest: dunkler Lack, heller Rand oben, Lichtband an der Seite (RGBA)."""
    x0, x1 = PX - POD_RX - 10, PX + POD_RX + 10
    y0, y1 = PY - POD_RY - 10, PY + POD_RY + POD_H + 14
    h, w = y1 - y0, x1 - x0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    X, Y = xx + x0 + 0.5, yy + y0 + 0.5
    e_top = ((X - PX) / POD_RX) ** 2 + ((Y - PY) / POD_RY) ** 2
    e_bot = ((X - PX) / POD_RX) ** 2 + ((Y - PY - POD_H) / POD_RY) ** 2
    side = (np.abs(X - PX) <= POD_RX) & (Y >= PY) & (Y <= PY + POD_H)
    m_top = np.clip((1.0 - e_top) * POD_RY * 0.9, 0, 1)
    m_all = np.clip(np.maximum(m_top, np.maximum(side.astype(np.float32), np.clip((1.0 - e_bot) * POD_RY * 0.9, 0, 1))), 0, 1)
    u = np.clip((X - PX) / POD_RX, -1, 1)
    st = S.pal["stage"]
    # Seite: Zylinder-Schattierung
    shade = 0.35 + 0.65 * np.sqrt(np.clip(1 - u * u, 0, 1))
    rgb = st[None, None] * shade[..., None] * 1.3
    # Oberseite: Lack mit Glanz-Verlauf
    top_shade = 0.9 + 0.7 * np.exp(-(((X - PX + 90) / 180) ** 2 + ((Y - PY + 20) / 30) ** 2))
    rgb = np.where(m_top[..., None] > 0.5, st[None, None] * top_shade[..., None] * 1.5, rgb)
    # Kante oben: feine helle Linie
    edge = np.exp(-((np.sqrt(e_top) - 1.0) * POD_RY / 1.4) ** 2) * (Y >= PY - POD_RY * 0.2)
    rgb += S.pal["rim"][None, None] * edge[..., None] * 0.55
    rgba = np.concatenate([rgb * m_all[..., None], m_all[..., None]], -1).astype(np.float32)
    return (y0, x0, rgba)


def _beams(S, t, B, pulse):
    """Scheinwerferkegel im Dunst, 480x270."""
    T = TAU * t
    haze = 0.55 + 0.30 * (S.haze[0] * math.cos(DUNST_CYC * T) + S.haze[1] * math.sin(DUNST_CYC * T))
    acc = np.zeros((270, 480, 3), np.float32)
    for i, (sx, sy, base) in enumerate(SOURCES):
        swing = 0.30 * math.sin(TAU * B / 4.0 + i * 1.7)      # ein Schwenk pro Takt
        a = base + swing
        dx, dy = S.px - sx, S.py - sy
        ang = np.arctan2(dx, dy) - a
        dist = np.hypot(dx, dy)
        cone = np.exp(-(ang / (0.075 + 0.00002 * dist)) ** 2)
        core = np.exp(-(ang / 0.012) ** 2) * 0.35
        fall = np.exp(-dist / 1900.0)
        hit = pulse if (int(math.floor(B)) + i) % 2 == 0 else 0.4 * pulse
        k = (0.42 + 0.55 * hit) * S.strahlen
        acc += ((cone * haze + core) * fall * k)[..., None] * S.beams[i][None, None]
    acc *= (1.0 - 0.75 * S.clear)[..., None]
    return acc


def _specks(S, t, pulse):
    """Lichtpunkte der Spiegelkugel auf den Wänden (Vollauflösung)."""
    D = S.specks
    lon = D[:, 0] * TAU + TAU * KUGEL_CYC * t
    lat = (D[:, 1] - 0.5) * 2.3
    vis = np.cos(lon)
    x = W / 2 + 1150 * np.sin(lon) * np.cos(lat * 0.6)
    y = 430 + 520 * np.sin(lat) + 60 * np.cos(lon)
    tw = 0.6 + 0.4 * np.sin(TAU * (t * (3 + (D[:, 3] * 9).astype(np.int32)) + D[:, 4]))
    b = np.clip(vis, 0, 1) ** 1.5 * (0.35 + 0.65 * D[:, 2] ** 2) * tw * (0.8 + 1.2 * pulse)
    ok = (vis > 0) & (x > 0) & (x < W - 1) & (y > 0) & (y < H - 1)
    canvas = np.zeros((H // 2, W // 2), np.float32)
    np.add.at(canvas, ((y[ok] / 2).astype(np.int32), (x[ok] / 2).astype(np.int32)), b[ok] * 22.0)
    canvas = cv2.GaussianBlur(canvas, (0, 0), 2.0)
    full = cv2.resize(canvas, (W, H), interpolation=cv2.INTER_LINEAR)
    return full * S.kugel * (1.0 - 0.7 * S.zone)


KUGELN = [(372, 236, 64), (1548, 236, 64)]


def _kugel(img, S, t, pulse, cx, cy, r, phase):
    """Spiegelkugel mit Facetten, dreht sich (ganze Umdrehungen pro Loop), hängt an einer Schnur."""
    img[0:cy - r + 2, cx - 1:cx + 1] = img[0:cy - r + 2, cx - 1:cx + 1] * 0.6 + 0.10 * S.pal["speck"]
    n = 2 * r + 8
    x0, y0 = cx - n // 2, cy - n // 2
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    u, v = (xx + 0.5 - n / 2) / r, (yy + 0.5 - n / 2) / r
    rr = u * u + v * v
    m = np.clip((1.0 - np.sqrt(rr)) * r, 0, 1)
    nz = np.sqrt(np.clip(1 - rr, 0, 1))
    lat = np.arcsin(np.clip(v, -1, 1))
    lon = np.arctan2(u, nz) + TAU * KUGEL_CYC * t + phase
    st = math.pi / 14
    fi, fj = np.floor(lat / st), np.floor(lon / st)
    fl, fo = lat / st - fi, lon / st - fj
    fuge = 0.35 + 0.65 * np.clip(np.minimum(np.minimum(fl, 1 - fl), np.minimum(fo, 1 - fo)) * 16, 0, 1)
    hsh = np.sin(fi * 12.9898 + (fj % 28) * 78.233) * 43758.5453
    val = hsh - np.floor(hsh)
    blink = 0.5 + 0.5 * np.sin(TAU * (t * KUGEL_CYC * 4 + val * 5.0))
    diff = np.clip(-0.4 * u - 0.5 * v + 0.75 * nz, 0, 1)
    b = (0.05 + 0.30 * diff + 0.08 * (0.5 - v) + 1.5 * val ** 6 * blink * (0.6 + 0.8 * pulse)) * fuge
    wahl = (val * 13.0).astype(np.int32) % 6
    tint = np.where((wahl < 4)[..., None], np.stack(S.beams)[np.clip(wahl, 0, 3)], S.pal["speck"][None, None])
    col = b[..., None] * (0.6 * S.pal["speck"] + 0.4 * tint)
    reg = img[y0:y0 + n, x0:x0 + n]
    reg *= (1 - m)[..., None]
    reg += col * m[..., None]
    # kleiner Funkelstern auf dem Schlag
    if pulse > 0.05:
        k = pulse * 0.9
        sx, sy = cx - int(r * 0.35), cy - int(r * 0.4)
        L = int(r * 1.4)
        xs = np.arange(-L, L, dtype=np.float32)
        g = np.exp(-np.abs(xs) / (L * 0.25)) * k
        img[sy, sx - L:sx + L] += g[:, None] * S.pal["speck"]
        img[sy - L:sy + L, sx] += g[:, None] * S.pal["speck"]


def _pilz_matrix(sx, sy, rot_deg, X, Y, fuss):
    fx, fy = fuss
    c, s = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    a, b = c * sx, -s * sy
    d, e = s * sx, c * sy
    return np.array([[a, b, X - (a * fx + b * fy)], [d, e, Y - (d * fx + e * fy)]], np.float32)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    # Raum: dunkler Verlauf + Dunst + Scheinwerfer
    small = S.pal["bg"][None, None] * (1.25 - 0.55 * S.yn[..., None])
    small += S.pal["haze"][None, None] * (0.05 + 0.04 * S.haze[0][..., None]) * (1 - S.yn[..., None])
    halo = np.exp(-(((S.xn - 0.5) * 1.78) ** 2 / 0.06 + (S.yn - 0.58) ** 2 / 0.10))
    small += S.pal["glow"][None, None] * (halo * (0.07 + 0.06 * pulse))[..., None]
    small += _beams(S, t, B, pulse)
    img = cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC)
    img += _specks(S, t, pulse)[..., None] * S.pal["speck"][None, None]
    for i, (kx, ky, kr) in enumerate(KUGELN):
        _kugel(img, S, t, pulse, kx, ky, kr, i * 1.3)

    # Podest
    y0, x0, pod = S.podest
    reg = img[y0:y0 + pod.shape[0], x0:x0 + pod.shape[1]]
    reg *= (1.0 - pod[..., 3:4])
    reg += pod[..., :3]
    # Lauflicht am Podestrand: 24 Lämpchen, ein Umlauf pro Takt (ganze Umläufe pro Loop)
    n = 24
    lauf = (B / 4.0) % 1.0
    for i in range(n):
        a = TAU * i / n
        if math.sin(a) < -0.05:
            continue                         # nur vordere Hälfte sichtbar
        x = PX + POD_RX * 0.985 * math.cos(a)
        y = PY + POD_H * 0.55 + POD_RY * math.sin(a)
        d = (i / n - lauf) % 1.0
        hell = 0.25 + 0.95 * math.exp(-d * 9) + 0.5 * pulse
        r = 5
        xi, yi = int(x), int(y)
        sub = img[yi - 3 * r:yi + 3 * r, xi - 3 * r:xi + 3 * r]
        if sub.shape[0] != 6 * r or sub.shape[1] != 6 * r:
            continue
        g = np.exp(-((np.arange(6 * r) - 3 * r + 0.5)[:, None] ** 2 + (np.arange(6 * r) - 3 * r + 0.5)[None, :] ** 2) / (2 * 2.2 ** 2))
        sub += (g * hell)[..., None] * S.pal["rim"][None, None]

    # Bewegung des Pilzes
    hit = math.exp(-bp * 9.0)                          # kurzes Stauchen auf dem Schlag
    hop = math.sin(math.pi * min(1.0, bp / 0.6)) if bp < 0.6 else 0.0
    sq = S.huepfen * (0.055 * hit * (1.0 if bi % 2 == 0 else 0.6))
    sx, sy = 1.0 + 0.6 * sq, 1.0 - sq + 0.02 * S.huepfen * hop
    rot = 2.6 * S.huepfen * math.sin(TAU * B / 4.0)
    lift = -10.0 * S.huepfen * hop * (1.0 if bi % 2 == 0 else 0.5)

    # Spiegelung auf dem Podest (gestaucht, schwach)
    refl = np.zeros((H, W, 4), np.float32)
    anim.place_affine(refl, S.spiegel, _pilz_matrix(sx, -0.34 * sy, -rot, PX, PY + 6 - lift * 0.4, S.fuss))
    refl *= (S.pod_top * 0.22)[..., None]
    img *= (1.0 - refl[..., 3:4])
    img += refl[..., :3]
    # Schatten unter dem Pilz
    yy0, yy1, xx0, xx1 = PY - 30, PY + 30, PX - 140, PX + 140
    ys = np.arange(yy0, yy1, dtype=np.float32)[:, None]
    xs = np.arange(xx0, xx1, dtype=np.float32)[None, :]
    sh = np.exp(-(((xs - PX) / (95 * (1 + 0.15 * hop))) ** 2 + ((ys - PY - 2) / 13) ** 2)) * 0.75 * (1 - 0.3 * hop)
    img[yy0:yy1, xx0:xx1] *= (1.0 - sh)[..., None]

    M = _pilz_matrix(sx, sy, rot, PX, PY + lift, S.fuss)
    anim.place_affine(img, S.pilz, M)
    # Tupfen blitzen im Takt, Hutrand bekommt farbiges Gegenlicht
    tg = S.tupfen_glow.copy()
    tg[..., :3] *= (0.04 + 0.55 * pulse)
    anim.place_affine(img, tg, M)
    rg = S.rand_glow.copy()
    rg[..., :3] *= (0.55 + 0.6 * pulse)
    anim.place_affine(img, rg, M)

    # Glitzer rieselt
    d = anim.dust(t, S.dust, DRIFT_CYC, pulse, fall=True, amount=1.4)
    img += d[..., None] * (0.5 * S.pal["speck"] + 0.5 * S.pal["glow"])[None, None] * 0.55
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 1) % LOOP), ("Zwischen den Schlägen", (fb(49) + 6) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
