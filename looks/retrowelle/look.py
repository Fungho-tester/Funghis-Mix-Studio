# -*- coding: utf-8 -*-
"""
Look „Retrowelle“ für Mix-Studio
================================
Synthwave wie aus dem 80er-Jahre-Videothekenregal: Eine riesige Retro-Sonne
mit wandernden Streifen versinkt hinter Neon-Bergen, Palmen wiegen sich im
Abendwind, und das Neon-Gitter rast auf jedem Schlag eine Zeile nach vorn
(ganze Zeilen pro Schlag -> nahtlos). Sterne, Sternschnuppen, feine
Scanlines und ein Chrom-Titel.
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
PFX = "look_retrowelle_"
CACHE_VERSION = 2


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
szene = _load("szene")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Retrowelle"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

STRIPE_CYC = anim.cycles(LOOP, 6)
SWAY_CYC = max(1, round(NB / 8))
SHEEN_CYC = anim.cycles(LOOP, 24)

PALETTES = {
    "Miami": dict(sky_top=(0.020, 0.008, 0.060), sky_mid=(0.16, 0.04, 0.26), horizon=(1.00, 0.32, 0.48),
                  sun_top=(1.00, 0.88, 0.32), sun_bot=(1.00, 0.22, 0.56), grid=(1.00, 0.24, 0.76), grid2=(0.20, 0.85, 1.00),
                  mount=(0.07, 0.02, 0.13), edge=(0.25, 0.85, 1.00), palm=(0.015, 0.005, 0.03), floor=(0.05, 0.01, 0.09),
                  chrome=(0.75, 0.92, 1.00), text=(1.00, 0.95, 1.00)),
    "Outrun": dict(sky_top=(0.030, 0.006, 0.040), sky_mid=(0.22, 0.03, 0.20), horizon=(1.00, 0.45, 0.22),
                   sun_top=(1.00, 0.95, 0.40), sun_bot=(1.00, 0.30, 0.18), grid=(1.00, 0.20, 0.60), grid2=(1.00, 0.62, 0.20),
                   mount=(0.09, 0.02, 0.10), edge=(1.00, 0.35, 0.70), palm=(0.02, 0.005, 0.02), floor=(0.06, 0.01, 0.06),
                   chrome=(1.00, 0.90, 0.75), text=(1.00, 0.95, 0.90)),
    "Cyber-Grün": dict(sky_top=(0.004, 0.020, 0.020), sky_mid=(0.02, 0.10, 0.10), horizon=(0.20, 0.90, 0.60),
                       sun_top=(0.80, 1.00, 0.50), sun_bot=(0.10, 0.80, 0.72), grid=(0.20, 1.00, 0.60), grid2=(0.25, 0.70, 1.00),
                       mount=(0.01, 0.05, 0.06), edge=(0.30, 1.00, 0.70), palm=(0.004, 0.015, 0.015), floor=(0.01, 0.04, 0.04),
                       chrome=(0.80, 1.00, 0.92), text=(0.92, 1.00, 0.96)),
    "Eis-Neon": dict(sky_top=(0.006, 0.010, 0.050), sky_mid=(0.05, 0.08, 0.26), horizon=(0.45, 0.62, 1.00),
                     sun_top=(0.92, 0.96, 1.00), sun_bot=(0.58, 0.45, 1.00), grid=(0.40, 0.70, 1.00), grid2=(0.80, 0.50, 1.00),
                     mount=(0.02, 0.03, 0.12), edge=(0.55, 0.85, 1.00), palm=(0.005, 0.008, 0.03), floor=(0.02, 0.03, 0.09),
                     chrome=(0.85, 0.92, 1.00), text=(0.95, 0.97, 1.00)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Miami"},
    {"key": "SEED", "label": "Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "GITTER", "label": "Gitter-Tempo", "min": 0, "max": 100, "default": 60},
    {"key": "PALMEN", "label": "Palmen", "min": 0, "max": 100, "default": 100},
    {"key": "SCANLINES", "label": "Scanlines", "min": 0, "max": 100, "default": 40},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

HORIZON = 700
SUN_R, SUN_CY = 250, 590
N_HLINES = 26
PALMS = [(170, 920, 430, 0.18, 1), (380, 860, 300, -0.10, 2), (1560, 870, 320, 0.12, 3), (1760, 935, 460, -0.20, 4)]


def _assets(pal_name, seed, pal):
    path = os.path.join(anim.cache_dir(HERE, seed), "assets_%s_v%d.npz" % (pal_name, CACHE_VERSION))
    z = anim.load_npz(path)
    if z is not None:
        return z
    sun, rows = szene.sun(pal, SUN_R)
    mt, top = szene.mountains(pal, seed, HORIZON)
    data = dict(sun=sun, rows=rows, mt=mt, mt_top=np.array(top))
    for i, (x, y, h, lean, s) in enumerate(PALMS):
        p, piv = szene.palm(pal, seed * 10 + s, h, lean)
        data["palm%d" % i] = p
        data["piv%d" % i] = np.array(piv, np.float32)
    anim.save_npz(path, **data)
    return data


def _chrome_title(S, pal):
    """Titel nachträglich verchromen: Himmel oben, harte Horizontkante, Sonnenfarben unten."""
    if S.text.title is None:
        return
    y0, x0, rgba = S.text.patches[S.text.title]
    pad = 30
    a = rgba[..., 3].copy()
    h = a.shape[0]
    v = np.clip((np.arange(h, dtype=np.float32) - pad) / max(1, h - 2 * pad), 0, 1)[:, None]
    chrome = np.asarray(pal["chrome"], np.float32)
    top = chrome * 0.55 + 0.45
    mid = np.asarray([0.10, 0.08, 0.25], np.float32)
    low = np.asarray(pal["sun_bot"], np.float32)
    lo2 = np.asarray(pal["sun_top"], np.float32)
    col = np.where(v[..., None] < 0.55,
                   top[None, None] * (1 - v[..., None] / 0.55) + chrome[None, None] * 0.35 * (v[..., None] / 0.55),
                   mid[None, None] * np.exp(-(v[..., None] - 0.55) * 18) + (low[None, None] * (1 - (v[..., None] - 0.55) / 0.45) + lo2[None, None] * ((v[..., None] - 0.55) / 0.45)) * (1 - np.exp(-(v[..., None] - 0.55) * 18)))
    glow = cv2.GaussianBlur(a, (0, 0), 10) * 0.55
    rgba[..., :3] = col * a[..., None] + glow[..., None] * np.asarray(pal["grid"], np.float32)[None, None]
    edge = np.clip(a - np.roll(a, 2, 0), 0, 1)
    rgba[..., :3] += edge[..., None] * 0.35


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items()}
    for key in ("GLOW", "GITTER", "PALMEN", "SCANLINES", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    z = _assets(pal_name, seed, pal)
    S.sun, S.rows = z["sun"], z["rows"]
    S.mt, S.mt_top = z["mt"], int(z["mt_top"])
    S.palms = [(anim.sprite1(z["palm%d" % i]), tuple(z["piv%d" % i])) for i in range(len(PALMS))]
    xn, yn = anim.lowres_grid()
    hy = HORIZON / H
    v = np.clip(yn / hy, 0, 1)
    sky = (S.pal["sky_top"][None, None] * (1 - v[..., None]) + S.pal["sky_mid"][None, None] * v[..., None])
    sky += S.pal["horizon"][None, None] * (np.exp(-((yn - hy) / 0.09) ** 2) * 0.55 * (yn < hy))[..., None]
    fl = np.clip((yn - hy) / (1 - hy), 0, 1)
    floor = S.pal["floor"][None, None] * (0.6 + 0.8 * fl[..., None]) + S.pal["horizon"][None, None] * (np.exp(-fl / 0.08) * 0.35)[..., None]
    base = np.where((yn < hy)[..., None], sky, floor)
    S.base = cv2.resize(base.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    sg = np.exp(-(((xn - 0.5) * 1.78) ** 2 + (yn - SUN_CY / H) ** 2) / 0.06) * (yn < hy)
    S.sun_glow = cv2.resize(sg.astype(np.float32), (W, H))
    refl = np.exp(-(((xn - 0.5) / 0.10) ** 2)) * np.exp(-(yn - hy) / 0.18) * (yn >= hy)
    S.refl = cv2.resize(refl.astype(np.float32), (W, H))
    # Senkrechte Gitterlinien (statisch, laufen im Fluchtpunkt zusammen)
    vm = np.zeros((H, W), np.uint8)
    for j in range(-26, 27):
        xb = W / 2 + j * 150
        cv2.line(vm, (int(W / 2 * 16), int(HORIZON * 16)), (int((W / 2 + (xb - W / 2) * 3.2) * 16), int((H + 300) * 16)),
                 255, 2, cv2.LINE_AA, 4)
    vf = vm.astype(np.float32) / 255.0
    yy = np.arange(H, dtype=np.float32)[:, None]
    vf *= np.clip((yy - HORIZON) / 160, 0, 1) ** 1.5
    S.vlines = vf
    S.foot = (1.0 - 0.8 * anim.zone_map())[..., None].astype(np.float32)
    S.stars = anim.table(seed * 31 + 1, 260, 5)
    S.shoot = anim.table(seed * 31 + 2, NB, 6)
    S.sw = anim.table(seed * 31 + 3, len(PALMS), 3)
    yy2 = np.arange(H)
    S.scan = (1.0 - 0.12 * S.scanlines * (yy2 % 3 == 0)).astype(np.float32)[:, None, None]
    S.text = anim.build_text(FONTS, dict(title="Audiowide-Regular.ttf", sub="Montserrat-Light.ttf", foot="Montserrat-Medium.ttf"),
                             dict(top=pal["text"], bot=pal["text"], glow=pal["grid"], sub=pal["text"], foot=pal["text"]),
                             "Retrowelle", "Ein Mix aus der Neon-Ära",
                             title_size=92, title_track=0.16, sub_size=34, sub_track=0.30, foot_size=30, foot_track=0.32,
                             title_glow=0.0)
    _chrome_title(S, pal)
    S.vign = anim.vignette(0.55)
    S.lut = anim.make_lut()
    return S


def _grid_lines(light, S, B):
    """Waagerechte Linien: rücken pro Schlag genau eine Zeile vor (mit Schwung am Schlaganfang)."""
    bp = B - math.floor(B)
    k = 0.35 + 0.65 * S.gitter
    e = 1 - (1 - bp) ** (1.5 + 3 * k)
    col = np.clip(S.pal["grid"], 0, 1) * 255
    for i in range(N_HLINES):
        w = i + 1 - e                       # Weltabstand (1 Zeile pro Schlag)
        if w <= 0.02:
            continue
        z = w * 0.55
        y = HORIZON + 420 / (z + 0.9) - 25         # Perspektive: 1/z
        if y <= HORIZON + 1:
            continue
        fog = np.clip((y - HORIZON) / 260, 0, 1) ** 1.3
        c = tuple(float(v) * fog for v in col)
        cv2.line(light, (0, int(y * 16)), (W * 16, int(y * 16)), c, 2, cv2.LINE_AA, 4)


def _stars(S, t):
    st = S.stars
    x = st[:, 0] * W
    y = (st[:, 1] ** 1.4) * (HORIZON - 260)
    tw = 0.5 + 0.5 * np.sin(TAU * ((2 + (st[:, 3] * 9).astype(int)) * t + st[:, 4]))
    canvas = np.zeros((H, W), np.float32)
    np.add.at(canvas, (y.astype(int), x.astype(int)), (st[:, 2] ** 2) * tw * 2.5)
    return cv2.GaussianBlur(canvas, (0, 0), 0.8)


def _shooting(light, S, B):
    bi = math.floor(B)
    for bb in range(bi - 3, bi + 1):
        if bb % 8 != 4:
            continue
        P = S.shoot[bb % NB]
        age = B - bb
        if not (0 <= age < 1.6):
            continue
        x0 = 200 + 1500 * P[0]
        y0 = 260 + 200 * P[1]
        dx = (1 if P[2] < 0.5 else -1) * 900
        u = age / 1.6
        hx, hy = x0 + dx * u, y0 + 260 * u
        if anim.zone(hx, hy) > 0.5:
            continue
        L = math.hypot(dx, 260)
        ux, uy = dx / L, 260 / L
        k = math.sin(math.pi * u)
        for s in range(8):
            c = tuple(float(v) * k * (1 - s / 8) ** 2 for v in (240, 240, 255))
            cv2.line(light, (int((hx - ux * s * 18) * 16), int((hy - uy * s * 18) * 16)),
                     (int((hx - ux * (s + 1) * 18) * 16), int((hy - uy * (s + 1) * 18) * 16)), c, 2, cv2.LINE_AA, 4)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    img = S.base.copy()
    img += _stars(S, t)[..., None] * 0.9
    img += S.sun_glow[..., None] * S.pal["sun_bot"][None, None] * (0.22 + 0.18 * pulse)

    # Sonne mit wandernden Streifen (nur untere Hälfte)
    sun = S.sun.copy()
    v = S.rows
    ph = (t * STRIPE_CYC) % 1.0
    lower = np.clip((v - 0.45) / 0.55, 0, 1)
    band = ((lower * 7.0 + ph) % 1.0)
    gap = (band < (0.10 + 0.50 * lower)) & (lower > 0)
    keep = (1.0 - gap.astype(np.float32))[:, None, None]
    sun[..., :3] *= keep * (0.82 + 0.22 * pulse)          # Streifen dunkel, Scheibe bleibt deckend
    sun[..., :3] += (1 - keep) * S.pal["sky_mid"][None, None] * sun[..., 3:4] * 0.8
    n = sun.shape[0]
    y0, x0 = SUN_CY - n // 2, W // 2 - n // 2
    hcut = min(n, HORIZON - y0)
    reg = img[y0:y0 + hcut, x0:x0 + n]
    s2 = sun[:hcut]
    reg *= (1 - s2[..., 3:4])
    reg += s2[..., :3]

    m = S.mt
    reg = img[S.mt_top:S.mt_top + m.shape[0]]
    reg *= (1 - m[..., 3:4])
    reg += m[..., :3]

    # Boden: Spiegelschein der Sonne, Gitter
    img += S.refl[..., None] * S.pal["sun_bot"][None, None] * (0.25 + 0.15 * pulse)
    light = np.zeros((H, W, 3), np.uint8)
    _grid_lines(light, S, B)
    _shooting(light, S, B)
    grid = light.astype(np.float32) * ((0.75 + 0.45 * pulse) / 255.0) + \
        S.vlines[..., None] * S.pal["grid2"][None, None] * (0.55 + 0.25 * pulse)
    img += grid * S.foot
    img[HORIZON - 1:HORIZON + 2] += S.pal["horizon"][None, None] * 0.6

    # Palmen
    if S.palmen > 0:
        for i, (x, y, h, lean, s) in enumerate(PALMS):
            spr, piv = S.palms[i]
            R = S.sw[i]
            ang = 2.2 * math.sin(TAU * (SWAY_CYC * t + R[0])) + 0.8 * math.sin(TAU * (2 * SWAY_CYC * t + R[1]))
            anim.place(img, spr, [(x, y, 1.0, ang, S.palmen)], anchor=piv)

    img *= S.scan
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["chrome"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 2) % LOOP), ("Sternschnuppe", (fb(36) + 12) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
