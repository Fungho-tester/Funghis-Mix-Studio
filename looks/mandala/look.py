# -*- coding: utf-8 -*-
"""
Look „Mandala“ für Mix-Studio
=============================
Ein goldenes Mandala aus fünf Schichten heiliger Geometrie. Die Schichten
drehen sich gegeneinander (jede um ganze Symmetrie-Schritte pro Loop ->
nahtlos), auf jedem Schlag blühen Lotusbögen und Tropfenkranz auf, der Kern
glüht, vier Lauflichter jagen im Sechzehntel-Takt über den Perlenkranz, und
auf jeder Takt-Eins läuft eine Lichtwelle von innen nach außen. Dahinter: ein
feines Blume-des-Lebens-Muster, ein großer, langsam kreisender Stern,
Goldstaub.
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
PFX = "look_mandala_"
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
geo = _load("geometrie")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Mandala"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

DRIFT_CYC = anim.cycles(LOOP, 48)
SHEEN_CYC = anim.cycles(LOOP, 24)
# Symmetrie-Schritte pro Loop je Schicht (Vorzeichen = Richtung). Außen 8 x 11,25° = 90°,
# damit die Lauflichter (Muster alle 16 Perlen = 90°) an der Loop-Naht exakt anschließen.
SPIN = [1, -1, 1, -1, 8]
BLOOM = [0.020, 0.0, 0.040, 0.010, 0.030]

PALETTES = {
    "Gold-Indigo": dict(bg=(0.010, 0.010, 0.040), bg2=(0.08, 0.06, 0.22), gold=(1.00, 0.78, 0.40), shine=(1.00, 0.96, 0.85),
                        accent=(0.10, 0.62, 0.70), glow=(1.00, 0.70, 0.35), text=(1.00, 0.95, 0.84)),
    "Lotus": dict(bg=(0.030, 0.008, 0.030), bg2=(0.22, 0.05, 0.18), gold=(1.00, 0.74, 0.62), shine=(1.00, 0.94, 0.92),
                  accent=(0.95, 0.35, 0.60), glow=(1.00, 0.55, 0.65), text=(1.00, 0.94, 0.92)),
    "Türkis-Kupfer": dict(bg=(0.004, 0.022, 0.026), bg2=(0.02, 0.14, 0.16), gold=(0.95, 0.60, 0.35), shine=(1.00, 0.88, 0.75),
                          accent=(0.20, 0.85, 0.80), glow=(1.00, 0.60, 0.35), text=(0.98, 0.95, 0.90)),
    "Smaragd-Silber": dict(bg=(0.004, 0.020, 0.012), bg2=(0.02, 0.14, 0.08), gold=(0.85, 0.90, 0.92), shine=(1.00, 1.00, 1.00),
                           accent=(0.10, 0.75, 0.45), glow=(0.70, 1.00, 0.85), text=(0.94, 1.00, 0.96)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Gold-Indigo"},
    {"key": "SEED", "label": "Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "DREHUNG", "label": "Drehung", "min": 0, "max": 4, "default": 1},
    {"key": "LAUFLICHT", "label": "Lauflichter", "min": 0, "max": 100, "default": 70},
    {"key": "HINTERGRUND", "label": "Hintergrund-Muster", "min": 0, "max": 100, "default": 50},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

CX, CY, R = 960, 655, 360


def _assets(pal_name, seed, pal):
    path = os.path.join(anim.cache_dir(HERE, seed), "assets_%s_v%d.npz" % (pal_name, CACHE_VERSION))
    z = anim.load_npz(path)
    if z is not None:
        return z
    L = geo.layers(pal, seed, R)
    data = {"n": np.array(len(L))}
    for i, (rgba, emit, n) in enumerate(L):
        data["l%d" % i], data["e%d" % i], data["s%d" % i] = rgba, emit, np.array(n)
    data["fol"] = geo.flower_of_life((W, H), 90, pal).astype(np.float16)
    anim.save_npz(path, **data)
    return data


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items()}
    for key in ("GLOW", "LAUFLICHT", "HINTERGRUND", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    S.turn = anim.regler(REGLER, "DREHUNG")
    z = _assets(pal_name, seed, pal)
    S.layers = [(z["l%d" % i], z["e%d" % i], int(z["s%d" % i])) for i in range(int(z["n"]))]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.hypot(xx - CX, yy - CY)
    zone = anim.zone_map()
    S.fol = (z["fol"].astype(np.float32) * np.clip((d - R * 1.02) / 60, 0, 1) * np.exp(-d / 900) * (1 - 0.9 * zone))
    xn, yn = anim.lowres_grid()
    dn = np.hypot((xn - CX / W) * 1.78, yn - CY / H)
    base = S.pal["bg"][None, None] + S.pal["bg2"][None, None] * np.exp(-dn / 0.40)[..., None]
    S.base = cv2.resize(base.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    S.calm = (1.0 - 0.95 * zone)[..., None].astype(np.float32)
    S.halo = cv2.resize((np.exp(-dn / 0.12)).astype(np.float32), (W, H))
    # großer Hintergrund-Stern (zwei Quadrate, 8 Spitzen)
    st = np.zeros((1400, 1400), np.uint8)
    c = 700
    for off in (0, math.pi / 4):
        pts = [(c + math.cos(off + k * math.pi / 2) * 680, c + math.sin(off + k * math.pi / 2) * 680) for k in range(4)]
        cv2.polylines(st, [(np.array(pts) * 16).astype(np.int32)], True, 255, 2, cv2.LINE_AA, 4)
    cv2.circle(st, (c * 16, c * 16), 480 * 16, 255, 1, cv2.LINE_AA, 4)
    star = st.astype(np.float32) / 255.0
    S.star_rgba = np.concatenate([np.repeat(star[..., None], 3, -1) * S.pal["gold"][None, None] * 0.10, star[..., None] * 0.0], -1).astype(np.float32)
    S.dust = anim.table(seed * 31 + 1, 240, 8)
    S.orbs = anim.table(seed * 31 + 2, 18, 8)
    S.text = anim.build_text(FONTS, dict(title="CinzelDecorative-Bold.ttf", sub="Raleway-LightItalic.ttf", foot="Raleway-Medium.ttf"),
                             dict(top=pal["shine"], bot=pal["gold"], glow=pal["gold"], sub=pal["text"], foot=pal["text"]),
                             "Mandala", "Ein Mix in goldener Geometrie",
                             title_size=86, title_track=0.22, sub_size=38, sub_track=0.08, foot_size=32, foot_track=0.32)
    S.vign = anim.vignette(0.62)
    S.lut = anim.make_lut()
    return S


def _chase(light, S, B, rot_deg):
    """Vier Lauflichter auf dem Perlenkranz – ein Schritt pro Sechzehntel, Muster wiederholt sich pro Takt."""
    if S.lauflicht <= 0:
        return
    pos = (B * 4) % 16
    col = np.clip(S.pal["shine"] * 0.6 + S.pal["glow"] * 0.4, 0, 1) * 255
    for head in range(4):
        for tail in range(6):
            p = pos - tail * 0.5
            k = (1 - tail / 6) ** 2 * S.lauflicht
            idx = head * 16 + p
            a = (idx + 0.5) * TAU / 64 + math.radians(-rot_deg)
            x, y = CX + math.cos(a) * R * 0.875, CY + math.sin(a) * R * 0.875
            c = tuple(float(v) * k for v in col)
            cv2.circle(light, (int(x * 16), int(y * 16)), int((4.5 - tail * 0.5) * 16), c, -1, cv2.LINE_AA, 4)


def _wave(light, S, B):
    bi = math.floor(B)
    for bb in range(bi - 1, bi + 1):
        if bb % 4:
            continue
        age = B - bb
        if not (0 <= age < 1.6):
            continue
        r = R * (0.1 + 1.05 * (age / 1.6) ** 0.7)
        k = (1 - age / 1.6) ** 1.5 * (0.4 + 0.6 * S.puls)
        c = tuple(float(v) * k for v in np.clip(S.pal["glow"], 0, 1) * 255)
        cv2.circle(light, (CX * 16, CY * 16), int(r * 16), c, 3, cv2.LINE_AA, 4)
        cv2.circle(light, (CX * 16, CY * 16), int(max(1, r - 14) * 16), tuple(v * 0.4 for v in c), 1, cv2.LINE_AA, 4)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    img = S.base.copy()
    img += S.fol[..., None] * S.pal["gold"][None, None] * (0.10 + 0.08 * pulse) * S.hintergrund * 2
    sa = 45.0 * t * (1 if S.turn else 0)       # 8-zähliger Stern: 45° pro Loop
    star = anim.sprite1(S.star_rgba)
    sl = np.zeros((H, W, 3), np.float32)
    anim.place(sl, star, [(CX, CY, 1.0, sa, 1.0)])
    img += sl * S.calm
    img += S.halo[..., None] * S.pal["glow"][None, None] * (0.10 + 0.12 * pulse)
    d = anim.dust(t, S.dust, DRIFT_CYC, pulse, amount=1.2)
    img += d[..., None] * S.pal["gold"][None, None] * 0.6
    img += anim.orbs(t, S.orbs, DRIFT_CYC, 0.18)[..., None] * (0.5 * S.pal["accent"] + 0.5 * S.pal["glow"])[None, None]

    light = np.zeros((H, W, 3), np.uint8)
    _wave(light, S, B)
    img += light.astype(np.float32) * (1.0 / 255.0)

    rot4 = 0.0
    for i, (rgba, emit, n) in enumerate(S.layers):
        ang = SPIN[i] * S.turn * 360.0 / n * t
        if i == 4:
            rot4 = ang
        k = 1.0 + BLOOM[i] * pulse * 1.6
        spr = rgba.copy()
        spr[..., :3] += emit * (0.5 + (1.6 if i in (0, 2, 4) else 0.6) * pulse)
        anim.place(img, anim.sprite1(spr), [(CX, CY, k, ang, 1.0)])

    light = np.zeros((H, W, 3), np.uint8)
    _chase(light, S, B, rot4)
    img += light.astype(np.float32) * (1.0 / 255.0)
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["shine"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Lichtwelle auf der Eins", (fb(32) + 5) % LOOP), ("Aufblühen", (fb(49) + 2) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
