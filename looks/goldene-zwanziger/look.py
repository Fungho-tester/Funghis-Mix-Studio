# -*- coding: utf-8 -*-
"""
Look „Goldene Zwanziger“ für Mix-Studio
=======================================
Art déco mit Champagner: Ein goldener Strahlenfächer in einem Stufen-Bogen,
davor eine Champagnerschale. Im Takt fahren die Strahlen auf (die kurzen
kräftiger als die langen), die Perlen steigen stärker und auf jedem Schlag
sprüht ein feiner Perlenschauer über den Rand. Hinter allem liegt ein
goldenes Fächerschuppen-Muster, über das ein Glanz wandert; Goldglitzer
funkelt, Goldstaub rieselt.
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
PFX = "look_zwanziger_"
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
deco = _load("deco")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Goldene Zwanziger"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

SHINE_CYC = anim.cycles(LOOP, 16)
BUB_CYC = anim.cycles(LOOP, 2.4)
DRIFT_CYC = anim.cycles(LOOP, 48)
SHEEN_CYC = anim.cycles(LOOP, 24)

PALETTES = {
    "Gatsby-Gold": dict(bg=(0.010, 0.010, 0.012), gold=(1.00, 0.78, 0.42), cream=(1.00, 0.95, 0.82), accent=(0.10, 0.45, 0.34),
                        glass=(0.90, 0.95, 1.00), champ=(1.00, 0.82, 0.42), text=(1.00, 0.95, 0.84)),
    "Smaragd": dict(bg=(0.004, 0.020, 0.015), gold=(1.00, 0.80, 0.45), cream=(1.00, 0.96, 0.84), accent=(0.05, 0.50, 0.36),
                    glass=(0.88, 1.00, 0.95), champ=(1.00, 0.84, 0.46), text=(1.00, 0.96, 0.86)),
    "Champagner-Rosé": dict(bg=(0.016, 0.006, 0.010), gold=(1.00, 0.70, 0.58), cream=(1.00, 0.92, 0.88), accent=(0.45, 0.08, 0.18),
                            glass=(1.00, 0.94, 0.95), champ=(1.00, 0.70, 0.62), text=(1.00, 0.93, 0.90)),
    "Nachtblau": dict(bg=(0.006, 0.010, 0.024), gold=(1.00, 0.80, 0.46), cream=(0.95, 0.96, 1.00), accent=(0.10, 0.22, 0.55),
                      glass=(0.90, 0.95, 1.00), champ=(1.00, 0.84, 0.48), text=(0.98, 0.96, 0.92)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Gatsby-Gold"},
    {"key": "SEED", "label": "Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "MUSTER", "label": "Déco-Muster", "min": 0, "max": 100, "default": 55},
    {"key": "PERLEN", "label": "Champagnerperlen", "min": 0, "max": 100, "default": 65},
    {"key": "GLITZER", "label": "Glitzer", "min": 0, "max": 100, "default": 55},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

FX, FY, FR = 960, 790, 360        # Fächer: Mittelpunkt unten, Radius
ARCH_R, ARCH_CY, ARCH_BASE = 420, 790, 880
GLASS_X, GLASS_FOOT = 960, 900
N_RAYS = 27


def _assets(pal_name, seed, pal):
    path = os.path.join(anim.cache_dir(HERE, seed), "assets_%s_v%d.npz" % (pal_name, CACHE_VERSION))
    z = anim.load_npz(path)
    if z is not None:
        return z
    fl, anchor = deco.fan(pal, FR, N_RAYS, long=True)
    fs, _ = deco.fan(pal, FR, N_RAYS, long=False)
    med = deco.medallion(pal, FR)
    frame = deco.frame_lines(pal, FX, ARCH_CY, ARCH_R, ARCH_BASE)
    pat = deco.pattern(seed)
    g = deco.coupe(pal, seed)
    data = dict(fan_l=fl, fan_s=fs, med=med, anchor=np.array(anchor, np.float32), frame=frame.astype(np.float16),
                pattern=pat.astype(np.float16), g_rgba=g["rgba"], g_emit=g["emit"], g_liq=g["liquid"],
                g_meta=np.array([*g["anchor"], g["liq_y"], g["bottom_y"], g["lx"], *g["rim"]], np.float32))
    anim.save_npz(path, **data)
    return data


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items()}
    for key in ("GLOW", "MUSTER", "PERLEN", "GLITZER", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    z = _assets(pal_name, seed, pal)
    S.fan_l, S.fan_s = anim.sprite1(z["fan_l"]), anim.sprite1(z["fan_s"])
    S.med = anim.sprite1(z["med"])
    S.anchor = tuple(float(v) for v in z["anchor"])
    S.frame = z["frame"].astype(np.float32)
    zone = anim.zone_map()
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    inside = np.clip((ARCH_R + 40 - np.hypot(xx - FX, np.minimum(yy - ARCH_CY, 0))) / 40, 0, 1) * (yy < ARCH_BASE + 20)
    S.pattern = (z["pattern"].astype(np.float32) * (1 - 0.9 * zone) * (1 - 0.85 * inside))
    S.g_rgba, S.g_emit, S.g_liq = z["g_rgba"], z["g_emit"], z["g_liq"]
    m = z["g_meta"]
    S.g_anchor = (float(m[0]), float(m[1]))
    S.g_liq_y, S.g_bottom, S.g_lx = float(m[2]), float(m[3]), float(m[4])
    S.g_rim = (float(m[5]), float(m[6]), float(m[7]))
    S.g_off = (int(GLASS_X - S.g_anchor[0]), int(GLASS_FOOT - S.g_anchor[1]))
    S.xn, S.yn = anim.lowres_grid()
    S.clear = anim.clear_mask([(0.5, 0.62, 0.22, 0.30, 0.5)])
    S.bub = anim.table(seed * 31 + 1, 14, 8)
    S.spray = anim.table(seed * 31 + 2, NB, 40)
    S.glit = anim.table(seed * 31 + 3, 70, 8)
    S.dust = anim.table(seed * 31 + 4, 260, 8)
    S.text = anim.build_text(FONTS, dict(title="Limelight-Regular.ttf", sub="JosefinSans-LightItalic.ttf",
                                         foot="JosefinSans-SemiBold.ttf"),
                             dict(top=pal["cream"], bot=pal["gold"], glow=pal["gold"], sub=pal["cream"], foot=pal["cream"]),
                             "Goldene Zwanziger", "Ein Mix mit Champagner und Charleston",
                             title_size=78, title_track=0.16, sub_size=40, sub_track=0.06, foot_size=32, foot_track=0.32)
    S.vign = anim.vignette(0.62)
    S.lut = anim.make_lut()
    return S


def _backdrop(S, t, pulse):
    T = TAU * t
    x, y = S.xn, S.yn
    base = S.pal["bg"][None, None] + S.pal["accent"][None, None] * (0.10 * np.exp(-(((x - 0.5) * 1.78) ** 2 + (y - 0.62) ** 2) / 0.18))[..., None]
    sweep = ((t * SHINE_CYC) % 1.0) * 2.6 - 0.8
    shine = np.exp(-(((x * 1.78 + y * 0.8) / 2.58 - sweep) / 0.09) ** 2)
    halo = np.exp(-(((x - FX / W) * 1.78) ** 2 + (y - 0.62) ** 2) / 0.05) * (0.06 + 0.08 * pulse)
    img = base + halo[..., None] * S.pal["gold"][None, None]
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC), cv2.resize(shine, (W, H), interpolation=cv2.INTER_LINEAR)


def _bubbles(S, t, pulse):
    """Perlen in der Schale (geclippt auf die Flüssigkeit) als Ebene in Glas-Koordinaten."""
    hh, ww = S.g_liq.shape
    canvas = np.zeros((hh, ww), np.uint8)
    cx = S.g_anchor[0]
    n = int(round(14 * S.perlen))
    for i in range(n):
        P = S.bub[i]
        sx = cx + (P[0] - 0.5) * 1.6 * S.g_lx
        for j in range(5):
            u = (t * BUB_CYC * (1 + int(P[1] * 2)) + j / 5 + P[2]) % 1.0
            y = S.g_bottom - 6 - u * (S.g_bottom - S.g_liq_y + 4)
            x = sx + 3 * math.sin(TAU * (u * 2 + P[3]))
            r = 1.2 + 1.6 * u + 1.2 * pulse
            cv2.circle(canvas, (int(x * 16), int(y * 16)), int(r * 16), int(150 + 100 * u), 1, cv2.LINE_AA, 4)
    return (canvas.astype(np.float32) / 255.0) * S.g_liq


def _spray(light, S, B):
    bi = math.floor(B)
    cx, rim_y, rx = S.g_rim
    ox, oy = S.g_off
    col = np.clip(0.6 * S.pal["champ"] + 0.4, 0, 1) * 255
    for bb in (bi - 1, bi):
        age = B - bb
        if not (0 <= age < 1.3):
            continue
        P = S.spray[bb % NB]
        n = int((8 if bb % 4 else 16) * (0.3 + S.perlen))
        for k in range(min(n, 19)):
            x0 = ox + cx + (P[k] - 0.5) * 1.5 * rx
            y0 = oy + rim_y + 10
            vx = (P[20 + k] - 0.5) * 160
            vy = -(140 + 160 * P[(k + 7) % 20])
            x = x0 + vx * age
            y = y0 + vy * age + 380 * age * age
            k2 = max(0.0, 1 - age / 1.3) ** 1.5
            c = tuple(float(v) * k2 for v in col)
            cv2.circle(light, (int(x * 16), int(y * 16)), int(1.8 * 16), c, -1, cv2.LINE_AA, 4)


def _glitter(light, S, t):
    n = int(round(70 * S.glitzer))
    col = np.clip(0.5 * S.pal["gold"] + 0.5 * S.pal["cream"], 0, 1) * 255
    for i in range(n):
        P = S.glit[i]
        x = P[0] * W
        y = ((P[1] + t * DRIFT_CYC * (0.5 if P[2] < 0.5 else 1.0)) % 1.0) * H
        v = max(0.0, math.sin(TAU * ((3 + int(P[3] * 8)) * t + P[4]))) ** 6
        v *= (1 - anim.zone(x, y))
        if v < 0.04:
            continue
        L = 4 + 14 * v * (0.5 + P[5])
        c = tuple(float(q) * v for q in col)
        cv2.line(light, (int((x - L) * 16), int(y * 16)), (int((x + L) * 16), int(y * 16)), c, 1, cv2.LINE_AA, 4)
        cv2.line(light, (int(x * 16), int((y - L) * 16)), (int(x * 16), int((y + L) * 16)), c, 1, cv2.LINE_AA, 4)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    img, shine = _backdrop(S, t, pulse)
    pat_k = S.muster * (0.17 + 0.65 * shine)
    img += (S.pattern * pat_k)[..., None] * S.pal["gold"][None, None]

    # Medaillon, Fächer (kurze Strahlen pulsieren stärker), Rahmen
    anim.place(img, S.med, [(FX, FY, 1.0, 0.0, 1.0)], anchor=S.anchor)
    anim.place(img, S.fan_l, [(FX, FY, 1.0 + 0.035 * pulse, 0.0, 1.0)], anchor=S.anchor)
    anim.place(img, S.fan_s, [(FX, FY, 1.0 + 0.10 * pulse, 0.0, 1.0)], anchor=S.anchor)
    img += (S.frame * (0.55 + 0.25 * pulse))[..., None] * S.pal["gold"][None, None]

    # Champagnerschale
    ox, oy = S.g_off
    g = S.g_rgba.copy()
    g[..., :3] += S.g_emit * (0.6 + 0.8 * pulse)
    bub = _bubbles(S, t, pulse)
    g[..., :3] += bub[..., None] * np.clip(S.pal["cream"] * 1.4, 0, 1.4)[None, None]
    reg = img[oy:oy + g.shape[0], ox:ox + g.shape[1]]
    reg *= (1 - g[..., 3:4])
    reg += g[..., :3]

    light = np.zeros((H, W, 3), np.uint8)
    _spray(light, S, B)
    _glitter(light, S, t)
    img += light.astype(np.float32) * (1.0 / 255.0)
    d = anim.dust(t, S.dust, DRIFT_CYC, pulse, fall=True, amount=1.4)
    img += d[..., None] * S.pal["gold"][None, None] * 0.7
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["cream"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 3) % LOOP), ("Perlenschauer", (fb(49) + 6) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
