# -*- coding: utf-8 -*-
"""
Look „Orbit“ für Mix-Studio
===========================
Ein Ringplanet im farbigen Sternennebel. Sein Bänderwolken-Mantel rotiert in
ganzen Umdrehungen pro Loop, drei Monde laufen auf geneigten Bahnen (ganze
Umläufe -> nahtlos) und tauchen hinter dem Planeten ab. Im Takt glimmt die
Atmosphäre auf, Glitzer huscht über die Ringe, auf jeder Takt-Eins läuft eine
Welle durch die Ringebene, alle zwei Takte zieht ein Komet vorbei.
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
PFX = "look_orbit_"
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
planet = _load("planet")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Orbit"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

ROT_CYC = anim.cycles(LOOP, 24)       # Planetenrotation
NEB_CYC = anim.cycles(LOOP, 48)
SHIM_CYC = anim.cycles(LOOP, 12)
DRIFT_CYC = anim.cycles(LOOP, 48)
SHEEN_CYC = anim.cycles(LOOP, 24)

PALETTES = {
    "Saturn-Gold": dict(bg=(0.006, 0.006, 0.016), a=(1.00, 0.78, 0.42), b=(0.45, 0.35, 0.95), c=(0.20, 0.70, 0.80),
                        p1=(0.55, 0.38, 0.22), p2=(0.95, 0.85, 0.62), p3=(0.85, 0.45, 0.25),
                        ring1=(0.80, 0.70, 0.52), ring2=(0.95, 0.88, 0.72), moon=(0.75, 0.72, 0.70), text=(1.00, 0.96, 0.88)),
    "Kosmos-Violett": dict(bg=(0.008, 0.005, 0.020), a=(0.75, 0.55, 1.00), b=(1.00, 0.40, 0.70), c=(0.30, 0.55, 1.00),
                           p1=(0.32, 0.26, 0.60), p2=(0.78, 0.72, 0.95), p3=(0.95, 0.55, 0.80),
                           ring1=(0.65, 0.60, 0.90), ring2=(0.92, 0.85, 1.00), moon=(0.74, 0.72, 0.82), text=(0.97, 0.95, 1.00)),
    "Eisriese": dict(bg=(0.004, 0.008, 0.018), a=(0.45, 0.85, 1.00), b=(0.30, 0.45, 1.00), c=(0.55, 1.00, 0.85),
                     p1=(0.22, 0.45, 0.62), p2=(0.78, 0.92, 0.98), p3=(0.40, 0.70, 0.90),
                     ring1=(0.62, 0.78, 0.90), ring2=(0.90, 0.96, 1.00), moon=(0.72, 0.76, 0.80), text=(0.94, 0.98, 1.00)),
    "Mars-Glut": dict(bg=(0.012, 0.005, 0.008), a=(1.00, 0.50, 0.28), b=(0.75, 0.20, 0.45), c=(1.00, 0.80, 0.45),
                      p1=(0.50, 0.18, 0.10), p2=(0.95, 0.62, 0.40), p3=(1.00, 0.85, 0.60),
                      ring1=(0.85, 0.55, 0.40), ring2=(1.00, 0.85, 0.70), moon=(0.78, 0.68, 0.64), text=(1.00, 0.94, 0.90)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Saturn-Gold"},
    {"key": "SEED", "label": "Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "NEBEL", "label": "Sternennebel", "min": 0, "max": 100, "default": 60},
    {"key": "MONDE", "label": "Monde", "min": 0, "max": 3, "default": 3},
    {"key": "KOMETEN", "label": "Kometen", "min": 0, "max": 100, "default": 60},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

CX, CY, R = 960, 612, 150
TILT, FLAT = -14.0, 0.26
MOONS = [  # Bahnradius (in R), Umläufe pro Loop, Mondradius, Phase
    (2.70, 3, 16, 0.10),
    (3.25, 2, 24, 0.55),
    (3.90, 1, 13, 0.80),
]


def _assets(pal_name, seed, pal):
    path = os.path.join(anim.cache_dir(HERE, seed), "assets_%s_v%d.npz" % (pal_name, CACHE_VERSION))
    z = anim.load_npz(path)
    if z is not None:
        return z
    tex = planet.texture(pal, seed)
    back, front, th, hw, hh = planet.rings(pal, seed, R, TILT, FLAT)
    data = dict(tex=tex, back=back, front=front, th=th, rhw=np.array([hw, hh]))
    for i, (orb, cyc, mr, ph) in enumerate(MOONS):
        data["moon%d" % i] = planet.moon(pal, seed + 10 * i, mr, pal["moon"])
    anim.save_npz(path, **data)
    return data


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items()}
    for key in ("GLOW", "NEBEL", "KOMETEN", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    S.n_moons = anim.regler(REGLER, "MONDE")
    z = _assets(pal_name, seed, pal)
    S.tex, S.back, S.front, S.th = z["tex"], z["back"], z["front"], z["th"]
    S.rhw, S.rhh = int(z["rhw"][0]), int(z["rhw"][1])
    S.moons = [anim.sprite1(z["moon%d" % i]) for i in range(len(MOONS))]
    S.planet = planet.Planet(R, TILT)
    # Ringschatten auf der Planetenkugel (vorderer Ring, leicht nach oben versetzt)
    fa = S.front[..., 3]
    sh = cv2.GaussianBlur(np.roll(fa, -16, 0), (0, 0), 3.5)
    pa = np.zeros_like(fa)
    n = S.planet.n
    oy, ox = S.rhh - n // 2, S.rhw - n // 2
    pa[oy:oy + n, ox:ox + n] = S.planet.alpha
    S.ring_shadow = (sh * pa * 0.65)[..., None].astype(np.float32)
    S.front_on_planet = (1.0 - 0.10 * pa)[..., None].astype(np.float32)
    S.xn, S.yn = anim.lowres_grid()
    rng = np.random.default_rng(seed * 7919 + 17)
    S.ph = rng.uniform(0, TAU, 24)
    S.clear = anim.clear_mask([(0.5, CY / H, 0.20, 0.22, 0.6)])
    S.stars = anim.table(seed * 31 + 1, 420, 6)
    S.glint = anim.table(seed * 31 + 2, NB, 24)
    S.comet = anim.table(seed * 31 + 3, NB, 6)
    S.dust = anim.table(seed * 31 + 4, 200, 8)
    S.text = anim.build_text(FONTS, dict(title="JuliusSansOne-Regular.ttf", sub="Raleway-Light.ttf", foot="Raleway-Medium.ttf"),
                             dict(top=pal["text"], bot=tuple(0.6 * t + 0.4 * a for t, a in zip(pal["text"], pal["a"])),
                                  glow=pal["a"], sub=pal["text"], foot=pal["text"]),
                             "Orbit", "Ein Mix in der Umlaufbahn",
                             title_size=96, title_track=0.55, sub_size=36, sub_track=0.14, foot_size=32, foot_track=0.32)
    S.vign = anim.vignette(0.62)
    S.lut = anim.make_lut()
    return S


def _space(S, t, pulse):
    """Sternennebel (verzerrte Sinusfelder, 3 Farben) in 480x270."""
    T = TAU * t
    x, y, ph = S.xn * 1.78, S.yn, S.ph
    c = NEB_CYC
    wx = 0.6 * np.sin(1.7 * y + 1.2 * x + c * T + ph[0]) + 0.35 * np.sin(3.3 * x - 2.1 * y - 2 * c * T + ph[1])
    wy = 0.6 * np.sin(1.5 * x - 2.2 * y - c * T + ph[2]) + 0.35 * np.sin(2.9 * y + 2.4 * x + 2 * c * T + ph[3])
    u, v = x + 0.4 * wx, y + 0.4 * wy
    n1 = (0.5 + 0.5 * np.sin(2.2 * u + 1.4 * v + ph[4])) ** 3
    n2 = (0.5 + 0.5 * np.sin(1.8 * v - 2.6 * u + ph[5])) ** 3
    n3 = (0.5 + 0.5 * np.sin(4.1 * u - 3.3 * v + c * T + ph[6])) ** 4
    band = np.exp(-((y - 0.55 - 0.25 * (x - 0.89) - 0.06 * wx) / 0.30) ** 2)
    k = S.nebel * (1 - 0.55 * S.clear) * (0.4 + 0.6 * band)
    img = S.pal["bg"][None, None] + (n1[..., None] * S.pal["b"][None, None] * 0.30
                                     + n2[..., None] * S.pal["c"][None, None] * 0.20
                                     + n3[..., None] * S.pal["a"][None, None] * 0.10) * k[..., None]
    halo = np.exp(-(((S.xn - CX / W) * 1.78) ** 2 + (S.yn - CY / H) ** 2) / 0.02)
    img += halo[..., None] * S.pal["a"][None, None] * (0.05 + 0.06 * pulse)
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)


def _stars(S, t):
    st = S.stars
    x, y = st[:, 0] * W, st[:, 1] * H
    tw = 0.55 + 0.45 * np.sin(TAU * ((2 + (st[:, 3] * 10).astype(int)) * t + st[:, 4]))
    b = (st[:, 2] ** 2.2) * tw * 5.0
    canvas = np.zeros((H, W), np.float32)
    np.add.at(canvas, (y.astype(int), x.astype(int)), b)
    return cv2.GaussianBlur(canvas, (0, 0), 0.75)


def _moon_pos(i, t):
    orb, cyc, mr, ph = MOONS[i]
    ang = TAU * (cyc * t + ph)
    xr, yr = math.cos(ang) * orb * R, math.sin(ang) * orb * R * FLAT
    a = math.radians(TILT)
    x = CX + xr * math.cos(a) - yr * math.sin(a)
    y = CY + xr * math.sin(a) + yr * math.cos(a)
    return x, y, math.sin(ang) < 0          # True = hinter dem Planeten


def _comet(light, S, B):
    if S.kometen <= 0:
        return
    bi = math.floor(B)
    for bb in range(bi - 8, bi + 1):
        if bb % 8:
            continue
        P = S.comet[bb % NB]
        if P[0] > 0.3 + 0.7 * S.kometen:
            continue
        age = B - bb
        life = 7.0
        if not (0 <= age < life):
            continue
        left = P[1] < 0.5
        y0 = 260 + 300 * P[2]
        x0, x1 = (-150, W + 150) if left else (W + 150, -150)
        y1 = y0 + (180 + 200 * P[3])
        u = age / life
        hx, hy = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
        dx, dy = (x1 - x0), (y1 - y0)
        L = math.hypot(dx, dy)
        ux, uy = dx / L, dy / L
        col = np.clip(0.6 * S.pal["c"] + 0.4, 0, 1) * 255
        fade = math.sin(math.pi * u) ** 0.5 * (1 - anim.zone(hx, hy))
        for k in range(14):
            a0, a1 = k * 16, (k + 1) * 16
            kk = (1 - k / 14) ** 2 * fade
            c = tuple(float(v) * kk for v in col)
            cv2.line(light, (int((hx - ux * a0) * 16), int((hy - uy * a0) * 16)),
                     (int((hx - ux * a1) * 16), int((hy - uy * a1) * 16)), c, max(1, 3 - k // 5), cv2.LINE_AA, 4)
        cv2.circle(light, (int(hx * 16), int(hy * 16)), 3 * 16, tuple(float(v) * fade for v in col), -1, cv2.LINE_AA, 4)


def _wave(light, S, B):
    bi = math.floor(B)
    for bb in range(bi - 2, bi + 1):
        if bb % 4:
            continue
        age = B - bb
        if not (0 <= age < 2.5):
            continue
        r = R * (1.4 + 2.6 * age ** 0.8)
        k = (1 - age / 2.5) ** 2 * (0.4 + 0.6 * S.puls)
        col = tuple(float(v) * k for v in np.clip(S.pal["a"], 0, 1) * 255)
        cv2.ellipse(light, (CX * 16, CY * 16), (int(r * 16), int(r * FLAT * 16)), TILT, 0, 360, col, 2, cv2.LINE_AA, 4)


def _orbits(light, S):
    for i in range(S.n_moons):
        orb = MOONS[i][0] * R
        col = tuple(float(v) * 0.13 for v in np.clip(S.pal["a"], 0, 1) * 255)
        cv2.ellipse(light, (CX * 16, CY * 16), (int(orb * 16), int(orb * FLAT * 16)), TILT, 0, 360, col, 1, cv2.LINE_AA, 4)


def _ring_layer(img, rgba, S, t, B, bi, bp, pulse):
    shim = 0.82 + 0.18 * np.sin(3 * S.th - TAU * SHIM_CYC * t)
    # Glitzer im Takt
    spark = np.zeros_like(S.th)
    rgba2 = rgba.copy()
    rgba2[..., :3] *= (shim * (1 + 0.25 * pulse))[..., None]
    y0, x0 = CY - S.rhh, CX - S.rhw
    reg = img[y0:y0 + rgba.shape[0], x0:x0 + rgba.shape[1]]
    reg *= (1 - rgba2[..., 3:4])
    reg += rgba2[..., :3]


def _glints(light, S, B, front):
    bi = math.floor(B)
    for bb in (bi - 1, bi):
        age = B - bb
        if not (0 <= age < 0.9):
            continue
        P = S.glint[bb % NB]
        n = 6 if bb % 4 == 0 else 3
        for k in range(n):
            ang = P[k] * TAU
            if (math.sin(ang) >= 0) != front:
                continue
            rr = R * (1.45 + 0.85 * P[8 + k])
            xr, yr = math.cos(ang) * rr, math.sin(ang) * rr * FLAT
            a = math.radians(TILT)
            x = CX + xr * math.cos(a) - yr * math.sin(a)
            y = CY + xr * math.sin(a) + yr * math.cos(a)
            v = math.exp(-age * 4) * (1.0 if bb % 4 == 0 else 0.7)
            Ls = 6 + 16 * v
            c = tuple(float(q) * v for q in np.clip(S.pal["ring2"] * 0.6 + 0.4, 0, 1) * 255)
            cv2.line(light, (int((x - Ls) * 16), int(y * 16)), (int((x + Ls) * 16), int(y * 16)), c, 1, cv2.LINE_AA, 4)
            cv2.line(light, (int(x * 16), int((y - Ls) * 16)), (int(x * 16), int((y + Ls) * 16)), c, 1, cv2.LINE_AA, 4)
            cv2.circle(light, (int(x * 16), int(y * 16)), 2 * 16, c, -1, cv2.LINE_AA, 4)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    img = _space(S, t, pulse)
    img += _stars(S, t)[..., None] * (0.8 + 0.2 * S.pal["c"])[None, None]
    d = anim.dust(t, S.dust, DRIFT_CYC, 0.0, amount=1.0)
    img += d[..., None] * S.pal["a"][None, None] * 0.4

    light = np.zeros((H, W, 3), np.uint8)
    _comet(light, S, B)
    _orbits(light, S)
    _wave(light, S, B)
    _glints(light, S, B, front=False)
    img += light.astype(np.float32) * (1.0 / 255.0)

    for i in range(S.n_moons):
        x, y, behind = _moon_pos(i, t)
        if behind:
            anim.place(img, S.moons[i], [(x, y, 1.0, 0.0, 1.0)])
    _ring_layer(img, S.back, S, t, B, bi, bp, pulse)
    pl = S.planet.render(S.tex, ROT_CYC * t, S.pal["a"], 0.55 + 0.9 * pulse)
    n = pl.shape[0]
    y0, x0 = CY - n // 2, CX - n // 2
    reg = img[y0:y0 + n, x0:x0 + n]
    reg *= (1 - pl[..., 3:4])
    reg += pl[..., :3]
    ry0, rx0 = CY - S.rhh, CX - S.rhw
    reg = img[ry0:ry0 + S.front.shape[0], rx0:rx0 + S.front.shape[1]]
    reg *= (1 - S.ring_shadow)
    fr = S.front.copy()
    fr[..., :3] *= S.front_on_planet
    _ring_layer(img, fr, S, t, B, bi, bp, pulse)
    for i in range(S.n_moons):
        x, y, behind = _moon_pos(i, t)
        if not behind:
            anim.place(img, S.moons[i], [(x, y, 1.0, 0.0, 1.0)])
    light2 = np.zeros((H, W, 3), np.uint8)
    _glints(light2, S, B, front=True)
    img += light2.astype(np.float32) * (1.0 / 255.0)
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Welle auf der Eins", (fb(32) + 8) % LOOP), ("Komet", (fb(40) + 40) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
