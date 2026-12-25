# -*- coding: utf-8 -*-
"""
Look „Neonregen“ für Mix-Studio
===============================
Regennacht hinter einer Scheibe: Ein Neonschild in Kopfhörerform leuchtet über
der unscharfen Stadt. Auf jedem Schlag pulsieren die Lautsprecherringe in den
Hörmuscheln von innen nach außen, der Bügel atmet mit, und alle vier Takte
stottert der Schriftzug kurz wie eine echte Neonröhre. Regen fällt, Tropfen
perlen an der Scheibe herab, die nasse Straße spiegelt das Licht.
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
PFX = "look_neonregen_"
CACHE_VERSION = 3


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
neon = _load("neon")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Neonregen"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

RAIN_CYC = anim.cycles(LOOP, 1.0)
SLIDE_CYC = anim.cycles(LOOP, 12)
CAR_CYC = anim.cycles(LOOP, 8)
SHEEN_CYC = anim.cycles(LOOP, 24)

PALETTES = {
    "Pink-Cyan": dict(bg=(0.010, 0.010, 0.030), haze=(0.20, 0.08, 0.30), a=(1.00, 0.22, 0.62), b=(0.20, 0.88, 1.00),
                      warm=(1.00, 0.60, 0.25), text=(0.96, 0.96, 1.00)),
    "Rot-Blau": dict(bg=(0.012, 0.010, 0.026), haze=(0.20, 0.06, 0.12), a=(1.00, 0.18, 0.22), b=(0.30, 0.48, 1.00),
                     warm=(1.00, 0.62, 0.30), text=(0.98, 0.95, 0.96)),
    "Grün-Violett": dict(bg=(0.006, 0.012, 0.020), haze=(0.08, 0.16, 0.20), a=(0.30, 1.00, 0.52), b=(0.72, 0.38, 1.00),
                         warm=(1.00, 0.70, 0.35), text=(0.94, 1.00, 0.97)),
    "Bernstein-Blau": dict(bg=(0.012, 0.010, 0.020), haze=(0.20, 0.12, 0.08), a=(1.00, 0.60, 0.20), b=(0.40, 0.80, 1.00),
                           warm=(1.00, 0.80, 0.45), text=(1.00, 0.96, 0.90)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Pink-Cyan"},
    {"key": "SEED", "label": "Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "SCHILD", "label": "Schriftzug", "choices": ["on air", "live mix", "dj funghi", "turn it up"], "default": "on air"},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "REGEN", "label": "Regen", "min": 0, "max": 100, "default": 60},
    {"key": "TROPFEN", "label": "Tropfen an der Scheibe", "min": 0, "max": 100, "default": 60},
    {"key": "FLACKERN", "label": "Neon-Flackern", "min": 0, "max": 100, "default": 50},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

BOX = (600, 300, 1320, 905)          # Bereich des Schilds
STREET = 910                         # ab hier: nasse Straße


def _assets(pal_name, seed, pal, sign_text):
    tag = sign_text.replace(" ", "_")
    path = os.path.join(anim.cache_dir(HERE, seed), "assets_%s_%s_v%d.npz" % (pal_name, tag, CACHE_VERSION))
    z = anim.load_npz(path)
    if z is not None:
        return z
    band, cups, rings, txt = neon.sign_masks(BOX, sign_text, os.path.join(FONTS, "Sacramento-Regular.ttf"))
    data = {}
    for name, m, col in (("band", band, pal["a"]), ("cups", cups, pal["b"]), ("txt", txt, pal["a"])):
        rgb, glow = neon.tube(m, col)
        data[name] = (rgb + glow).astype(np.float16)
    for k, r in enumerate(rings):
        rgb, glow = neon.tube(r, pal["b"])
        data["ring%d" % k] = (rgb + glow).astype(np.float16)
    data["bokeh"] = neon.bokeh(pal, seed).astype(np.float16)
    hl, dk = neon.droplets(seed)
    data["hl"], data["dk"] = hl.astype(np.float16), dk.astype(np.float16)
    anim.save_npz(path, **data)
    return data


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items()}
    for key in ("GLOW", "REGEN", "TROPFEN", "FLACKERN", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    z = _assets(pal_name, seed, pal, anim.regler(REGLER, "SCHILD"))
    S.band, S.cups, S.txt = (z[k].astype(np.float32) for k in ("band", "cups", "txt"))
    S.rings = [z["ring%d" % k].astype(np.float32) for k in range(3)]
    S.bokeh = z["bokeh"].astype(np.float32)
    S.hl, S.dk = z["hl"].astype(np.float32), z["dk"].astype(np.float32)
    # Bereich hinter Schild und Titel abdunkeln
    xn, yn = anim.lowres_grid()
    cl = anim.clear_mask([(0.5, 0.55, 0.22, 0.30, 0.75)])
    S.zone = anim.zone_map()
    S.clear = (cv2.resize(1.0 - 0.6 * cl, (W, H)) * (1 - 0.5 * S.zone))[..., None].astype(np.float32)
    S.rain = anim.table(seed * 31 + 1, 260, 6)
    S.slide = anim.table(seed * 31 + 2, 26, 6)
    S.cars = anim.table(seed * 31 + 3, 8, 6)
    S.text = anim.build_text(FONTS, dict(title="BebasNeue-Regular.ttf", sub="Montserrat-Light.ttf", foot="Montserrat-Medium.ttf"),
                             dict(top=pal["text"], bot=pal["text"], glow=pal["a"], sub=pal["text"], foot=pal["text"]),
                             "Neonregen", "Ein Mix für nasse Straßen",
                             title_size=108, title_track=0.30, sub_size=32, sub_track=0.30, foot_size=30, foot_track=0.32)
    S.vign = anim.vignette(0.62)
    S.lut = anim.make_lut()
    return S


def _hash(*v):
    x = 0
    for a in v:
        x = (x * 1000003 + int(a)) & 0xFFFFFFFF
    x ^= x >> 13
    x = (x * 0x5bd1e995) & 0xFFFFFFFF
    x ^= x >> 15
    return (x & 0xFFFF) / 65535.0


def _levels(S, f, B, bi, bp):
    """Helligkeit der Neon-Teile: Puls, Lautsprecherringe, Stottern."""
    acc = 1.0 if bi % 4 == 0 else 0.7
    env = (1 - math.exp(-bp * 30)) * math.exp(-bp * 4.0) * acc * S.puls
    band = 0.85 + 0.35 * env
    cups = 0.75 + 0.45 * env
    rings = []
    for k in range(3):
        d = bp - k * 0.09
        rings.append(0.12 + (1.2 * math.exp(-max(0.0, d) * 6.0) * acc * S.puls if d >= 0 else 0.0))
    txt = 1.0
    fl = S.flackern
    if fl > 0:
        if bi % 16 == 0 and (0.06 < bp < 0.12 or 0.18 < bp < 0.21 or 0.30 < bp < 0.33):
            txt = 0.08
        buzz = _hash(S.seed, int(f) % LOOP, 7)
        if buzz < 0.03 * fl:
            band *= 0.6
        txt *= 1.0 - 0.15 * fl * _hash(S.seed, int(f) % LOOP, 3) ** 3
    return band, cups, rings, txt


def _rain(light, S, t):
    n = int(round(260 * S.regen))
    for i in range(n):
        P = S.rain[i]
        cyc = RAIN_CYC * (1 + int(P[0] * 2))
        u = (t * cyc + P[1]) % 1.0
        x = P[2] * (W + 200) - 100 + u * 120
        y = u * (H + 200) - 100
        L = 18 + 30 * P[3]
        k = 0.10 + 0.22 * P[4]
        if S.zone[int(min(H - 1, max(0, y))), int(min(W - 1, max(0, x)))] > 0.5:
            k *= 0.3
        k = float(k)
        c = (210 * k, 220 * k, 255 * k)
        cv2.line(light, (int(x * 16), int(y * 16)), (int((x - L * 0.12) * 16), int((y - L) * 16)), c, 1, cv2.LINE_AA, 4)


def _slides(light, S, t):
    """An der Scheibe herabrinnende Tropfen mit Spur."""
    n = int(round(26 * S.tropfen))
    for i in range(n):
        P = S.slide[i]
        cyc = SLIDE_CYC * (1 + int(P[0] * 2))
        u = (t * cyc + P[1]) % 1.0
        x = P[2] * W + 6 * math.sin(TAU * (u * 3 + P[3]))
        y0 = -40 + P[4] * 300
        y = y0 + u * (H + 80)
        r = 3 + 3 * P[5]
        k = float(1 - S.zone[int(min(H - 1, max(0, y))), int(min(W - 1, max(0, x)))] * 0.8)
        for s in range(4):
            ya, yb = y - r - 18 * (s + 1), y - r - 18 * s
            kk = k * (1 - s / 4) ** 2 * 0.5
            cv2.line(light, (int(x * 16), int(ya * 16)), (int(x * 16), int(yb * 16)), (60 * kk, 70 * kk, 90 * kk), 1, cv2.LINE_AA, 4)
        cv2.circle(light, (int(x * 16), int(y * 16)), int(r * 16), (90 * k, 100 * k, 130 * k), 1, cv2.LINE_AA, 4)
        cv2.circle(light, (int((x - r * 0.3) * 16), int((y - r * 0.3) * 16)), int(max(1, r * 0.3) * 16),
                   (230 * k, 235 * k, 255 * k), -1, cv2.LINE_AA, 4)


def _cars(S, t):
    """Vorbeiziehende, unscharfe Scheinwerfer/Rücklichter am unteren Bildrand (480x270)."""
    small = np.zeros((270, 480, 3), np.float32)
    for i in range(6):
        P = S.cars[i]
        d = 1 if P[0] < 0.5 else -1
        u = (t * CAR_CYC * (1 + int(P[1] * 2)) + P[2]) % 1.0
        x = (-60 + u * 600) if d > 0 else (540 - u * 600)
        y = 205 + 20 * P[3]
        col = S.pal["warm"] * 1.2 if d > 0 else np.array([1.0, 0.15, 0.12], np.float32)
        for dx in (-7, 7):
            cv2.circle(small, (int((x + dx) * 16), int(y * 16)), int(4 * 16), tuple(float(c) for c in col), -1, cv2.LINE_AA, 4)
    small = cv2.GaussianBlur(small, (0, 0), 3.0)
    return cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    img = S.bokeh * (0.92 + 0.08 * math.sin(TAU * 2 * t)) * S.clear
    img += _cars(S, t) * 0.5

    band, cups, rings, txt = _levels(S, f, B, bi, bp)
    x0, y0, x1, y1 = BOX
    sign = S.band * band + S.cups * cups + S.txt * txt
    for k in range(3):
        sign += S.rings[k] * rings[k]
    img[y0:y1, x0:x1] += sign

    # nasse Straße: Spiegelung des Schilds, gestreckt und verwischt
    hgt = H - STREET
    ref = sign[::-1][: min(sign.shape[0], hgt * 2)]
    ref = cv2.resize(ref, (ref.shape[1], hgt), interpolation=cv2.INTER_AREA)
    ref = cv2.blur(ref, (3, 25))
    fade = np.linspace(0.42, 0.05, hgt, dtype=np.float32)[:, None, None]
    img[STREET:, x0:x1] += ref * fade * (1 - S.zone[STREET:, x0:x1, None] * 0.8)
    img[STREET:STREET + 2] += S.pal["haze"][None, None] * 0.3

    light = np.zeros((H, W, 3), np.uint8)
    _rain(light, S, t)
    _slides(light, S, t)
    img += light.astype(np.float32) * (1.0 / 255.0)
    # Tropfen an der Scheibe: brechen das Licht (hell) und dunkeln leicht ab
    if S.tropfen > 0:
        k = S.tropfen
        img *= (1 - S.dk[..., None] * 0.25 * k)
        img += S.hl[..., None] * (0.18 * k) * (0.6 + 0.4 * S.pal["b"])[None, None]
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Lautsprecher-Puls", (fb(33) + 2) % LOOP), ("Neon stottert", (fb(32) + 3) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
