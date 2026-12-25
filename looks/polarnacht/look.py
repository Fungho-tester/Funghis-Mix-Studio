# -*- coding: utf-8 -*-
"""
Look „Polarnacht“ für Mix-Studio
================================
Nordlicht-Vorhänge wehen über verschneite Berge, ein gefrorener See spiegelt
alles. Darüber schwebt ein großer Eiskristall mit Prisma-Glanz: Er dreht sich
pro Loop genau um 60° (Sechserstern -> nahtlos), pulsiert im Takt und schießt
auf jedem Schlag feine Eisnadeln aus seinen Spitzen (auf der Takt-Eins auch
aus den Seitenästen). Sterne funkeln, Schnee fällt in drei Tiefenebenen.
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
PFX = "look_polarnacht_"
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
kristall = _load("kristall")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Polarnacht"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

AUR_CYC = anim.cycles(LOOP, 48)
RAY_CYC = anim.cycles(LOOP, 12)
SNOW_CYC = anim.cycles(LOOP, 16)
DRIFT_CYC = anim.cycles(LOOP, 48)
SHEEN_CYC = anim.cycles(LOOP, 24)
ROT_TURNS = 1                     # Sechstel-Umdrehungen pro Loop

PALETTES = {
    "Nordlicht": dict(bg=(0.004, 0.008, 0.022), sky=(0.03, 0.10, 0.16), a=(0.30, 1.00, 0.60), b=(0.62, 0.38, 1.00),
                      ice=(0.82, 0.93, 1.00), rock=(0.030, 0.040, 0.060), fog=(0.10, 0.18, 0.24), text=(0.92, 1.00, 0.97)),
    "Rosa Dämmerung": dict(bg=(0.010, 0.006, 0.022), sky=(0.14, 0.06, 0.16), a=(1.00, 0.45, 0.72), b=(0.52, 0.46, 1.00),
                           ice=(0.95, 0.90, 1.00), rock=(0.040, 0.032, 0.060), fog=(0.20, 0.12, 0.24), text=(1.00, 0.95, 0.98)),
    "Eisblau": dict(bg=(0.003, 0.010, 0.024), sky=(0.04, 0.12, 0.20), a=(0.35, 0.85, 1.00), b=(0.62, 0.70, 1.00),
                    ice=(0.86, 0.95, 1.00), rock=(0.030, 0.040, 0.060), fog=(0.12, 0.20, 0.28), text=(0.94, 0.98, 1.00)),
    "Goldnacht": dict(bg=(0.008, 0.008, 0.016), sky=(0.10, 0.08, 0.10), a=(1.00, 0.78, 0.40), b=(0.30, 0.85, 0.75),
                      ice=(1.00, 0.96, 0.88), rock=(0.040, 0.036, 0.040), fog=(0.20, 0.17, 0.16), text=(1.00, 0.96, 0.88)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Nordlicht"},
    {"key": "SEED", "label": "Kristallform", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "NORDLICHT", "label": "Nordlicht", "min": 0, "max": 100, "default": 65},
    {"key": "SCHNEE", "label": "Schnee", "min": 0, "max": 100, "default": 55},
    {"key": "NADELN", "label": "Eisnadeln", "min": 0, "max": 100, "default": 60},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

HORIZON = 846
CX, CY, CR = 960, 572, 232


def _assets(pal_name, seed, pal):
    path = os.path.join(anim.cache_dir(HERE, seed), "assets_%s_v%d.npz" % (pal_name, CACHE_VERSION))
    z = anim.load_npz(path)
    if z is not None:
        return z
    c = kristall.crystal(pal, seed, CR)
    mt, top = kristall.mountains(pal, seed, HORIZON)
    data = dict(rgba=c["rgba"], emit=c["emit"], tips=c["tips"], branch=c["branch"], mt=mt, mt_top=np.array(top))
    anim.save_npz(path, **data)
    return data


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items()}
    for key in ("GLOW", "NORDLICHT", "SCHNEE", "NADELN", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    z = _assets(pal_name, seed, pal)
    S.rgba, S.emit, S.tips, S.branch = z["rgba"], z["emit"], z["tips"], z["branch"]
    S.mt, S.mt_top = z["mt"], int(z["mt_top"])
    S.xn, S.yn = anim.lowres_grid()
    hy = HORIZON / H
    S.skyg = (S.pal["bg"][None, None] + S.pal["sky"][None, None] * np.exp(-((S.yn - hy) / 0.35) ** 2)[..., None]).astype(np.float32)
    rng = np.random.default_rng(seed * 7919 + 13)
    S.ph = rng.uniform(0, TAU, 32)
    S.clear = anim.clear_mask([(0.5, CY / H, 0.16, 0.28, 0.55)])
    S.stars = anim.table(seed * 31 + 1, 300, 5)
    S.snow = anim.table(seed * 31 + 2, 260, 8)
    S.needle = anim.table(seed * 31 + 3, NB, 24)
    S.text = anim.build_text(FONTS, dict(title="Forum-Regular.ttf", sub="Raleway-Light.ttf", foot="Raleway-Medium.ttf"),
                             dict(top=pal["text"], bot=tuple(0.6 * t + 0.4 * a for t, a in zip(pal["text"], pal["a"])),
                                  glow=pal["a"], sub=pal["text"], foot=pal["text"]),
                             "Polarnacht", "Ein Mix unter dem Nordlicht",
                             title_size=92, title_track=0.26, sub_size=38, sub_track=0.10, foot_size=32, foot_track=0.32)
    S.vign = anim.vignette(0.60)
    S.lut = anim.make_lut()
    return S


def _aurora(S, t, pulse):
    """Nordlicht-Vorhänge mit Strahlen (480x270)."""
    T = TAU * t
    x, y, ph = S.xn, S.yn, S.ph
    img = S.skyg.copy()
    k = S.nordlicht
    for c in range(3):
        y0 = 0.40 + 0.10 * c
        yb = (y0 + 0.07 * np.sin(TAU * (0.6 + 0.3 * c) * x[0] + (1 if c % 2 else -1) * AUR_CYC * T + ph[c])
              + 0.025 * np.sin(TAU * 2.3 * x[0] - 2 * AUR_CYC * T + ph[c + 3]))[None, :]
        hgt = 0.16 + 0.06 * c
        above = np.clip(yb - y, 0, None)
        below = np.clip(y - yb, 0, None)
        prof = np.where(y < yb, np.exp(-above / hgt), np.exp(-(below / 0.012) ** 2))
        rays = (0.55 + 0.45 * np.sin(TAU * (34 + 9 * c) * x[0] + RAY_CYC * T * (1 + c % 2) + ph[c + 6])) ** 2 * \
               (0.6 + 0.4 * np.sin(TAU * (11 + 3 * c) * x[0] - RAY_CYC * T + ph[c + 9]))
        fold = 0.5 + 0.5 * np.sin(TAU * (1.4 + 0.5 * c) * x[0] + AUR_CYC * T + ph[c + 12])
        inten = prof * (0.35 + 0.65 * rays[None, :]) * (0.4 + 0.6 * fold[None, :]) * (0.85 + 0.25 * pulse)
        up = np.clip(above / (hgt * 1.8), 0, 1)
        col = S.pal["a"][None, None] * (1 - up[..., None]) + S.pal["b"][None, None] * up[..., None]
        img += inten[..., None] * col * (0.52 * k) * (1 - 0.45 * S.clear)[..., None]
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)


def _stars(S, t):
    st = S.stars
    x = st[:, 0] * W
    y = (st[:, 1] ** 1.3) * (HORIZON - 200)
    tw = 0.5 + 0.5 * np.sin(TAU * ((2 + (st[:, 3] * 9).astype(int)) * t + st[:, 4]))
    canvas = np.zeros((H, W), np.float32)
    np.add.at(canvas, (y.astype(int), x.astype(int)), (st[:, 2] ** 2) * tw * 2.2)
    return cv2.GaussianBlur(canvas, (0, 0), 0.8)


def _crystal(img, light, S, t, B, bi, bp, pulse):
    ang = -60.0 * ROT_TURNS * t
    sc = 1.0 + 0.022 * pulse
    spr = S.rgba.copy()
    spr[..., :3] += S.emit * (0.55 + 1.1 * pulse + 0.05 * math.sin(TAU * 17 * t))
    anim.place(img, anim.sprite1(spr), [(CX, CY, sc, ang, 1.0)])
    # Eisnadeln
    if S.nadeln <= 0:
        return
    a = math.radians(-ang)
    ca, sa = math.cos(a), math.sin(a)
    rot = lambda p: (CX + (p[0] * ca - p[1] * sa) * sc, CY + (p[0] * sa + p[1] * ca) * sc)
    col = np.clip(0.55 * S.pal["ice"] + 0.45 * S.pal["a"], 0, 1) * 255
    for bb in (bi - 1, bi):
        age = B - bb
        if not (0 <= age < 1.2):
            continue
        P = S.needle[bb % NB]
        ln = (60 + 150 * S.nadeln) * (1 - math.exp(-age * 7))
        k = math.exp(-age * 3.0) * (1.0 if bb % 4 == 0 else 0.75)
        for i, tip in enumerate(S.tips):
            L = math.hypot(*tip)
            u = (tip[0] / L, tip[1] / L)
            Li = ln * (0.8 + 0.4 * P[0])     # alle Spitzen gleich -> 60°-Symmetrie bleibt nahtlos
            p0 = rot((tip[0] + u[0] * 6, tip[1] + u[1] * 6))
            p1 = rot((tip[0] + u[0] * (6 + Li), tip[1] + u[1] * (6 + Li)))
            c = tuple(float(v) * k * (1 - anim.zone(*p1)) for v in col)
            cv2.line(light, (int(p0[0] * 16), int(p0[1] * 16)), (int(p1[0] * 16), int(p1[1] * 16)), c, 2, cv2.LINE_AA, 4)
            cv2.circle(light, (int(p1[0] * 16), int(p1[1] * 16)), int(3 * 16), c, -1, cv2.LINE_AA, 4)
            if bb % 4 == 0:
                for r, bl in S.branch:
                    for sgn in (-1, 1):
                        th = math.atan2(u[1], u[0]) + sgn * math.pi / 3
                        bx, by = tip[0] * r + math.cos(th) * bl, tip[1] * r + math.sin(th) * bl
                        q0 = rot((bx, by))
                        q1 = rot((bx + math.cos(th) * Li * 0.28, by + math.sin(th) * Li * 0.28))
                        cc = tuple(v * 0.35 for v in c)
                        cv2.line(light, (int(q0[0] * 16), int(q0[1] * 16)), (int(q1[0] * 16), int(q1[1] * 16)), cc, 1, cv2.LINE_AA, 4)
    # Funkelsterne an den Spitzen
    for i, tip in enumerate(S.tips):
        th_abs = math.atan2(tip[1], tip[0]) + a          # Funkeln hängt an der Bildrichtung, nicht am Arm
        v = max(0.0, math.sin(TAU * 3 * t + 2 * th_abs + S.ph[20])) ** 4
        if v < 0.05:
            continue
        x, y = rot(tip)
        Ls = 10 + 22 * v
        c = tuple(float(q) * v for q in np.clip(S.pal["ice"] * 1.0, 0, 1) * 255)
        cv2.line(light, (int((x - Ls) * 16), int(y * 16)), (int((x + Ls) * 16), int(y * 16)), c, 1, cv2.LINE_AA, 4)
        cv2.line(light, (int(x * 16), int((y - Ls) * 16)), (int(x * 16), int((y + Ls) * 16)), c, 1, cv2.LINE_AA, 4)


def _snow(S, t):
    n = int(len(S.snow) * S.schnee)
    if n == 0:
        return None, None
    D = S.snow[:n]
    z = D[:, 0]
    cyc = SNOW_CYC * (1 + (z > 0.55).astype(int) + (z > 0.85).astype(int))
    y = ((t * cyc + D[:, 1]) % 1.0) * (H + 60) - 30
    x = (D[:, 2] * W + 40 * np.sin(TAU * ((1 + (D[:, 3] * 3).astype(int)) * t + D[:, 4]))) % W
    far = np.zeros((H // 2, W // 2), np.float32)
    sel = z <= 0.55
    np.add.at(far, (np.clip(y[sel] / 2, 0, H // 2 - 1).astype(int), (x[sel] / 2).astype(int) % (W // 2)), 0.7 + 0.3 * D[sel, 5])
    far = cv2.resize(cv2.GaussianBlur(far, (0, 0), 1.2), (W, H)) * 2.2
    near = np.zeros((H, W), np.uint8)
    for i in np.nonzero(~sel)[0]:
        r = 2.0 + 3.0 * (z[i] - 0.55) / 0.45
        dy = (H + 60) * cyc[i] / LOOP * 0.8
        k = int(90 + 120 * D[i, 5])
        cv2.line(near, (int(x[i] * 16), int((y[i] - dy) * 16)), (int(x[i] * 16), int(y[i] * 16)), k, int(max(1, r)), cv2.LINE_AA, 4)
    near = cv2.GaussianBlur(near.astype(np.float32) / 255.0, (0, 0), 1.2)
    return far, near


def _reflect(img):
    hgt = H - HORIZON
    src = img[HORIZON - hgt:HORIZON][::-1]
    src = cv2.GaussianBlur(src, (0, 0), 2.2)
    depth = np.linspace(0, 1, hgt, dtype=np.float32)[:, None, None]
    return src * (0.42 * (1 - depth) ** 0.8 + 0.08)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    img = _aurora(S, t, pulse)
    img += _stars(S, t)[..., None] * (0.75 + 0.25 * S.pal["ice"])[None, None]
    m = S.mt
    reg = img[S.mt_top:S.mt_top + m.shape[0]]
    reg *= (1 - m[..., 3:4])
    reg += m[..., :3]
    halo = np.exp(-(((S.xn - CX / W) * 1.78) ** 2 + (S.yn - CY / H) ** 2) / 0.03) * (0.06 + 0.08 * pulse)
    img += cv2.resize(halo, (W, H))[..., None] * S.pal["a"][None, None]

    light = np.zeros((H, W, 3), np.uint8)
    _crystal(img, light, S, t, B, bi, bp, pulse)
    img += light.astype(np.float32) * (1.0 / 255.0)

    # gefrorener See: Spiegelung + feine Eisstreifen
    img[HORIZON:] = _reflect(img) + S.pal["bg"][None, None] * 0.5
    img[HORIZON:HORIZON + 2] += S.pal["a"][None, None] * 0.06
    far, near = _snow(S, t)
    if far is not None:
        img += (far * 0.55 + near * 0.9)[..., None] * S.pal["ice"][None, None]
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Eisnadeln auf der Eins", (fb(32) + 4) % LOOP), ("Nadeln verglühen", (fb(49) + 9) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
