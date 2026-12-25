# -*- coding: utf-8 -*-
"""
Look „Myzel-Leuchten“ für Mix-Studio
====================================
Ein Ring biolumineszenter Pilze auf einem Moos-Hügel im nächtlichen Nebelwald.
Auf jedem Schlag glühen die Hüte auf (der große auf jedem Schlag, die kleinen
im Wechsel), Lichtimpulse laufen durch das Myzel-Netz im Waldboden, und aus
den Lamellen steigen Sporenwolken. Glühwürmchen ziehen ihre Bahnen,
Nebelbänder und Mondlicht-Strahlen wandern langsam durch den Wald.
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
PFX = "look_myzel_"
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
pilze = _load("pilze")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Myzel-Leuchten"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

SWAY_CYC = max(1, round(NB / 8))          # Wiegen ca. alle 2 Takte
FOG_CYC = anim.cycles(LOOP, 48)
DRIFT_CYC = anim.cycles(LOOP, 48)
FLY_CYC = anim.cycles(LOOP, 24)
SHEEN_CYC = anim.cycles(LOOP, 24)

PALETTES = {
    "Biolumineszenz": dict(bg=(0.010, 0.016, 0.022), a=(0.22, 0.95, 0.85), b=(0.52, 0.40, 1.00), c=(0.80, 0.98, 0.45),
                           cap=(0.05, 0.11, 0.13), stem=(0.50, 0.66, 0.64), fog=(0.40, 0.70, 0.75),
                           moss=(0.05, 0.10, 0.08), fire=(0.85, 1.00, 0.50), text=(0.90, 1.00, 0.97)),
    "Glühwürmchen": dict(bg=(0.016, 0.012, 0.010), a=(1.00, 0.70, 0.28), b=(0.45, 0.85, 0.35), c=(1.00, 0.55, 0.45),
                         cap=(0.12, 0.07, 0.04), stem=(0.72, 0.62, 0.48), fog=(0.75, 0.60, 0.40),
                         moss=(0.08, 0.09, 0.05), fire=(1.00, 0.92, 0.45), text=(1.00, 0.96, 0.88)),
    "Mondpilz": dict(bg=(0.010, 0.012, 0.024), a=(0.55, 0.76, 1.00), b=(0.76, 0.56, 1.00), c=(0.92, 0.94, 1.00),
                     cap=(0.06, 0.07, 0.12), stem=(0.66, 0.68, 0.80), fog=(0.55, 0.62, 0.85),
                     moss=(0.05, 0.06, 0.09), fire=(0.85, 0.95, 1.00), text=(0.94, 0.96, 1.00)),
    "Zauberwald": dict(bg=(0.016, 0.008, 0.020), a=(1.00, 0.40, 0.80), b=(0.30, 0.85, 1.00), c=(1.00, 0.85, 0.45),
                       cap=(0.10, 0.04, 0.09), stem=(0.72, 0.60, 0.72), fog=(0.70, 0.50, 0.85),
                       moss=(0.07, 0.05, 0.09), fire=(1.00, 0.86, 0.50), text=(1.00, 0.94, 0.98)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Biolumineszenz"},
    {"key": "SEED", "label": "Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "NEBEL", "label": "Nebel", "min": 0, "max": 100, "default": 55},
    {"key": "SPOREN", "label": "Sporen", "min": 0, "max": 100, "default": 60},
    {"key": "MYZEL", "label": "Myzel-Impulse", "min": 0, "max": 100, "default": 60},
    {"key": "GLUEH", "label": "Glühwürmchen", "min": 0, "max": 100, "default": 50},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

GROUND = (960.0, 1010.0, 600.0, 120.0)     # Hügel: Mitte x, y, Radius x, y
# Pilze: Fuß x, Fuß y, Hutbreite, Huthöhe, Stiellänge, Neigung
SHROOMS = [
    (960, 912, 300, 132, 300, 0.00),
    (760, 922, 190, 88, 200, -0.16),
    (1160, 918, 212, 96, 232, 0.13),
    (640, 936, 112, 54, 110, -0.22),
    (1290, 934, 122, 60, 122, 0.24),
    (862, 944, 82, 40, 70, -0.05),
    (1052, 946, 72, 36, 62, 0.08),
]
SPORE_LIFE = 4.5
PULSE_SPEED = 430.0


def _assets(pal_name, seed, pal):
    path = os.path.join(anim.cache_dir(HERE, seed), "assets_%s_v%d.npz" % (pal_name, CACHE_VERSION))
    z = anim.load_npz(path)
    if z is not None:
        return z
    data = {}
    for i, (bx, by, cw, ch, sh, lean) in enumerate(SHROOMS):
        m = pilze.mushroom(pal, seed * 100 + i, cw, ch, sh, lean)
        data["m%d_rgba" % i], data["m%d_emit" % i] = m["rgba"], m["emit"]
        data["m%d_meta" % i] = np.array([*m["pivot"], *m["cap"]], np.float32)
    data["bg"] = pilze.backdrop(pal, seed, GROUND).astype(np.float16)
    g = pilze.grass(seed, GROUND, pal)
    ys, xs = np.nonzero(g[..., 3] > 0.002)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    data["grass"] = g[y0:y1, x0:x1]
    data["grass_pos"] = np.array([y0, x0], np.int32)
    anim.save_npz(path, **data)
    return data


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items()}
    for key in ("GLOW", "NEBEL", "SPOREN", "MYZEL", "GLUEH", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    z = _assets(pal_name, seed, pal)
    S.bg = z["bg"].astype(np.float32)
    S.shrooms = []
    for i, (bx, by, cw, ch, sh, lean) in enumerate(SHROOMS):
        meta = z["m%d_meta" % i]
        S.shrooms.append(dict(rgba=z["m%d_rgba" % i], emit=z["m%d_emit" % i],
                              pivot=(float(meta[0]), float(meta[1])), cap=(float(meta[2]), float(meta[3])),
                              base=(bx, by), size=cw))
    S.grass, S.grass_pos = z["grass"], tuple(int(v) for v in z["grass_pos"])
    S.paths = pilze.network(seed, [(s[0], s[1]) for s in SHROOMS[:5]], GROUND)
    S.net = pilze.network_image(S.paths, pal)
    xn, yn = anim.lowres_grid()
    S.xn, S.yn = xn, yn
    S.clear = anim.clear_mask([(0.5, 0.66, 0.22, 0.28, 0.7)])
    S.zone_lr = anim.zone_map(480, 270)
    S.text = anim.build_text(FONTS, dict(title="Marcellus-Regular.ttf", sub="JosefinSans-LightItalic.ttf",
                                         foot="JosefinSans-SemiBold.ttf"),
                             dict(top=pal["text"], bot=tuple(0.6 * t + 0.4 * a for t, a in zip(pal["text"], pal["a"])),
                                  glow=pal["a"], sub=pal["text"], foot=pal["text"]),
                             "Myzel-Leuchten", "Ein Mix aus dem Waldboden",
                             title_size=84, title_track=0.20, sub_size=42, sub_track=0.06)
    S.vign = anim.vignette(0.62)
    S.lut = anim.make_lut()
    S.pt = anim.table(seed * 31 + 1, NB, max(1, len(S.paths)))
    S.sp = anim.table(seed * 31 + 2, NB, 64)
    S.ff = anim.table(seed * 31 + 3, 24, 10)
    S.dust = anim.table(seed * 31 + 4, 260, 8)
    S.orbs = anim.table(seed * 31 + 5, 18, 8)
    S.sw = anim.table(seed * 31 + 6, len(SHROOMS), 4)
    return S


# ---------------------------------------------------------------- Ebenen
def _atmosphere(S, t, pulse):
    """Nebelbänder, Mondlicht-Strahlen und Lichtschein unter den Pilzen (480x270)."""
    T = TAU * t
    x, y = S.xn, S.yn
    fog = np.zeros_like(x)
    for k, (y0, hgt, kx, c, ph) in enumerate(((0.55, 0.10, 1.3, 1, 0.3), (0.72, 0.08, 2.1, -1, 1.7),
                                               (0.40, 0.12, 0.9, 1, 4.0))):
        band = np.exp(-((y - y0 - 0.02 * np.sin(TAU * x * 1.7 + c * FOG_CYC * T + ph)) / hgt) ** 2)
        tex = (0.5 + 0.5 * np.sin(TAU * kx * x + c * FOG_CYC * T + ph)) * (0.6 + 0.4 * np.sin(TAU * 2.7 * x - c * 2 * FOG_CYC * T + 2 * ph))
        fog += band * tex * (1.0 if k != 1 else 0.0)
        fogb = band * tex if k == 1 else (fogb if k else 0)
    fog *= S.nebel * 0.30 * (1 - 0.5 * S.clear)
    fogb = fogb * S.nebel * 0.26 * (1 - 0.5 * S.clear)
    rays = np.zeros_like(x)
    for k, (x0, w, ph) in enumerate(((0.22, 0.035, 0.0), (0.33, 0.05, 2.1), (0.70, 0.04, 4.2))):
        xc = x0 + (0.0 - y) * 0.35
        flick = 0.65 + 0.35 * math.sin(T * FOG_CYC * (k + 1) + ph)
        rays += np.exp(-((x - xc) / w) ** 2) * (1 - y) ** 1.5 * flick
    rays *= 0.085 * (1 - 0.8 * S.clear)
    pool = np.exp(-(((x - 0.5) / 0.20) ** 2 + ((y - 0.84) / 0.10) ** 2)) * (0.10 + 0.10 * pulse)
    img = fog[..., None] * S.pal["fog"][None, None] + fogb[..., None] * S.pal["b"][None, None] * 0.7 + rays[..., None] * (0.6 * S.pal["fog"] + 0.4)[None, None] \
        + pool[..., None] * S.pal["a"][None, None]
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)


def _mycel_pulses(light, S, B):
    if S.myzel <= 0 or not S.paths:
        return
    bi = math.floor(B)
    col = np.clip(0.7 * S.pal["a"] + 0.3, 0, 1) * 255
    p = S.myzel * 1.1
    for bb in range(bi - 3, bi + 1):
        age = B - bb
        if age < 0:
            continue
        thr = p * (0.55 if bb % 4 == 0 else 0.18)
        row = S.pt[bb % NB]
        for i in np.nonzero(row < thr)[0]:
            path = S.paths[i]
            head = age * PULSE_SPEED
            ln = (len(path) - 1) * 5.0
            if head > ln + 80:
                continue
            hi = int(min(len(path) - 1, head / 5.0))
            lo = int(max(0, (head - 80) / 5.0))
            if hi - lo < 1:
                continue
            fade = 1.0 - anim.sstep(0.7 * ln, ln + 80, head)
            edges = np.linspace(lo, hi, 5).astype(int)
            for k in range(4):
                a, b = edges[k], edges[k + 1]
                if b <= a:
                    continue
                f = ((k + 1) / 4) ** 2 * fade
                cv2.polylines(light, [(path[a:b + 1] * 16).astype(np.int32).reshape(-1, 1, 2)], False,
                              tuple(float(c) * f for c in col), 2, cv2.LINE_AA, 4)


def _shroom_pulse(S, i, bi, bp):
    """Hauptpilz auf jedem Schlag, die anderen im Wechsel."""
    if i == 0:
        hit = True
    else:
        hit = (bi + i) % 3 == 0 or bi % 4 == 0
    acc = 1.0 if bi % 4 == 0 else 0.7
    env = (1 - math.exp(-bp * 30)) * math.exp(-bp * 4.0) * acc
    return env * S.puls * (1.0 if hit else 0.25)


def _shrooms(img, S, t, bi, bp):
    for i, m in enumerate(S.shrooms):
        p = _shroom_pulse(S, i, bi, bp)
        R = S.sw[i]
        ang = (1.8 if i else 1.1) * math.sin(TAU * (SWAY_CYC * t + R[0])) + 0.8 * math.sin(TAU * (2 * SWAY_CYC * t + R[1]))
        sx = 1.0 + 0.020 * p
        sy = 1.0 + 0.030 * p
        spr = m["rgba"].copy()
        spr[..., :3] += m["emit"] * (0.55 + 1.15 * p + 0.08 * math.sin(TAU * (7 * t + R[2])))
        px, py = m["pivot"]
        a = math.radians(ang)
        c, s = math.cos(a), math.sin(a)
        Mx = np.array([[sx * c, -sy * s, 0], [sx * s, sy * c, 0]], np.float32)
        Mx[:, 2] = np.array(m["base"], np.float32) - Mx[:, :2] @ np.array([px, py], np.float32)
        anim.place_affine(img, spr, Mx)


def _cap_screen(S, i):
    m = S.shrooms[i]
    return (m["base"][0] + (m["cap"][0] - m["pivot"][0]), m["base"][1] + (m["cap"][1] - m["pivot"][1]))


def _spores(canvas, S, B):
    if S.sporen <= 0:
        return
    bi = math.floor(B)
    n = int(6 + 22 * S.sporen)
    for bb in range(bi - int(SPORE_LIFE) - 1, bi + 1):
        age = B - bb
        if not (0 <= age < SPORE_LIFE):
            continue
        P = S.sp[bb % NB]
        i = 0 if bb % 2 == 0 else 1 + int(P[0] * (len(SHROOMS) - 1))
        cx, cy = _cap_screen(S, i)
        w = S.shrooms[i]["size"] * 0.4
        r = P[1:1 + n]
        r2 = P[30:30 + n]
        xs = cx + (r - 0.5) * 2 * w + (r2 - 0.5) * 120 * (1 - math.exp(-age * 0.8)) \
            + 14 * np.sin(TAU * (age / 2.2 + r))
        ys = cy - (40 + 90 * r2) * (1 - math.exp(-age * 0.7)) / 0.7 - 6 * age
        br = anim.sstep(0, 0.3, age) * (1 - anim.sstep(0.5 * SPORE_LIFE, SPORE_LIFE, age)) * (0.5 + 0.5 * r)
        ok = (xs > 0) & (xs < W - 1) & (ys > 0) & (ys < H - 1)
        np.add.at(canvas, (ys[ok].astype(np.int32), xs[ok].astype(np.int32)), br[ok] * 7.0)


def _fireflies(t, S):
    n = int(round(24 * S.glueh))
    if n == 0:
        return None
    F = S.ff[:n]
    small = np.zeros((540, 960), np.float32)
    ax = 1 + (F[:, 2] * 2).astype(int)
    ay = 1 + (F[:, 3] * 3).astype(int)
    x = (F[:, 0] * 0.9 + 0.05) * 960 + 120 * np.sin(TAU * (ax * FLY_CYC * t + F[:, 4]))
    y = (0.35 + 0.5 * F[:, 1]) * 540 + 60 * np.sin(TAU * (ay * FLY_CYC * t + F[:, 5]))
    bl = 3 + (F[:, 6] * 6).astype(int)
    blink = np.clip(np.sin(TAU * (bl * t + F[:, 7])), 0, 1) ** 3
    zone = np.array([anim.zone(xx * 2, yy * 2) for xx, yy in zip(x, y)])
    b = blink * (1 - zone)
    ok = (x > 0) & (x < 959) & (y > 0) & (y < 539)
    np.add.at(small, (y[ok].astype(int), x[ok].astype(int)), b[ok])
    core = cv2.GaussianBlur(small, (0, 0), 1.0) * 6.0
    halo = cv2.GaussianBlur(small, (0, 0), 7.0) * 60.0
    return cv2.resize(core + halo, (W, H), interpolation=cv2.INTER_LINEAR)


# ------------------------------------------------------------------ render
def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    img = S.bg.copy()
    img += _atmosphere(S, t, pulse)
    img += S.net * (1.0 + 0.6 * pulse)

    light = np.zeros((H, W, 3), np.uint8)
    _mycel_pulses(light, S, B)
    img += light.astype(np.float32) * (1.0 / 255.0)

    _shrooms(img, S, t, bi, bp)

    y0, x0 = S.grass_pos
    g = S.grass
    reg = img[y0:y0 + g.shape[0], x0:x0 + g.shape[1]]
    reg *= (1 - g[..., 3:4])
    reg += g[..., :3]

    sp = np.zeros((H, W), np.float32)
    _spores(sp, S, B)
    sp = cv2.GaussianBlur(sp, (0, 0), 1.5)
    img += sp[..., None] * (0.6 * S.pal["c"] + 0.4 * S.pal["a"])[None, None]
    d = anim.dust(t, S.dust, DRIFT_CYC, pulse)
    img += d[..., None] * (0.5 * S.pal["fog"] + 0.5 * S.pal["a"])[None, None] * 0.8
    img += anim.orbs(t, S.orbs, DRIFT_CYC, 0.22)[..., None] * (0.5 * S.pal["a"] + 0.5 * S.pal["b"])[None, None]
    ff = _fireflies(t, S)
    if ff is not None:
        img += ff[..., None] * S.pal["fire"][None, None]

    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 2) % LOOP), ("Sporenwolke", (fb(49) + 14) % LOOP),
            ("Zwischen den Schlägen", (fb(66) + 8) % LOOP), ("Spät", (3 * LOOP) // 4)]
