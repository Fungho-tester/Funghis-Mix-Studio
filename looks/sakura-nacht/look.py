# -*- coding: utf-8 -*-
"""
Look „Sakura-Nacht“ für Mix-Studio
==================================
Japanischer Garten bei Vollmond: Ein blühender Kirschzweig ragt ins Bild,
an ihm hängt eine Papierlaterne, die im Takt aufglüht und sanft pendelt.
Blütenblätter trudeln herab (sie drehen und wenden sich), feine Wolken ziehen
am Mond vorbei, und auf dem Teich breitet sich auf jedem Schlag ein Wellenring
aus. Ein Torii steht im Wasser, alles spiegelt sich mit leichtem Wellengang.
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
PFX = "look_sakura_"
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
sakura = _load("sakura")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Sakura-Nacht"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

SWAY_CYC = max(1, round(NB / 8))
CLOUD_CYC = anim.cycles(LOOP, 48)
FALL_CYC = anim.cycles(LOOP, 16)
WAVE_CYC = anim.cycles(LOOP, 6)
DRIFT_CYC = anim.cycles(LOOP, 48)
SHEEN_CYC = anim.cycles(LOOP, 24)

PALETTES = {
    "Mondnacht": dict(sky_top=(0.006, 0.010, 0.040), sky_low=(0.10, 0.08, 0.22), moon=(0.95, 0.94, 1.00),
                      petal=(1.00, 0.72, 0.84), petal_edge=(0.85, 0.30, 0.50), bark=(0.035, 0.022, 0.030),
                      paper=(1.00, 0.86, 0.72), glow=(1.00, 0.58, 0.26), hill=(0.020, 0.025, 0.060),
                      mist=(0.35, 0.35, 0.60), torii=(0.30, 0.03, 0.04), water=(0.01, 0.015, 0.04), text=(1.00, 0.95, 0.97)),
    "Morgenrot": dict(sky_top=(0.030, 0.012, 0.050), sky_low=(0.45, 0.18, 0.22), moon=(1.00, 0.92, 0.82),
                      petal=(1.00, 0.76, 0.84), petal_edge=(0.90, 0.36, 0.48), bark=(0.045, 0.025, 0.030),
                      paper=(1.00, 0.70, 0.55), glow=(1.00, 0.42, 0.22), hill=(0.050, 0.025, 0.060),
                      mist=(0.70, 0.40, 0.50), torii=(0.40, 0.05, 0.05), water=(0.03, 0.015, 0.04), text=(1.00, 0.95, 0.92)),
    "Pflaumenblüte": dict(sky_top=(0.020, 0.006, 0.040), sky_low=(0.20, 0.05, 0.25), moon=(0.98, 0.92, 1.00),
                          petal=(0.98, 0.52, 0.80), petal_edge=(0.62, 0.10, 0.42), bark=(0.035, 0.018, 0.030),
                          paper=(1.00, 0.84, 0.86), glow=(1.00, 0.45, 0.55), hill=(0.040, 0.015, 0.060),
                          mist=(0.55, 0.30, 0.65), torii=(0.30, 0.03, 0.10), water=(0.02, 0.01, 0.04), text=(1.00, 0.94, 0.98)),
    "Silberblüte": dict(sky_top=(0.004, 0.016, 0.030), sky_low=(0.06, 0.14, 0.20), moon=(0.92, 0.98, 1.00),
                        petal=(0.95, 0.96, 1.00), petal_edge=(0.55, 0.70, 0.80), bark=(0.025, 0.028, 0.032),
                        paper=(1.00, 0.95, 0.82), glow=(1.00, 0.80, 0.45), hill=(0.015, 0.035, 0.050),
                        mist=(0.40, 0.55, 0.65), torii=(0.25, 0.05, 0.05), water=(0.008, 0.02, 0.035), text=(0.95, 0.98, 1.00)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Mondnacht"},
    {"key": "SEED", "label": "Zweigform", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "BLUETEN", "label": "Blütenblätter", "min": 0, "max": 100, "default": 60},
    {"key": "WOLKEN", "label": "Wolken", "min": 0, "max": 100, "default": 50},
    {"key": "RINGE", "label": "Wellenringe", "min": 0, "max": 100, "default": 60},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

HORIZON = 850
MOON = (1450, 330, 120)
BR_X, BR_Y = 0, 220            # Lage des Zweig-Sprites
BR_PIVOT = (0.0, 0.86 * 600)    # Drehpunkt am linken Rand
TORII = (1460, HORIZON + 6)


def _assets(pal_name, seed, pal):
    path = os.path.join(anim.cache_dir(HERE, seed), "assets_%s_v%d.npz" % (pal_name, CACHE_VERSION))
    z = anim.load_npz(path)
    if z is not None:
        return z
    br, be, hook = sakura.branch(pal, seed)
    ln, le, la = sakura.lantern(pal)
    hills, top = sakura.backdrop(pal, seed, HORIZON)
    data = dict(br=br, be=be, hook=np.array(hook, np.float32), ln=ln, le=le, la=np.array(la, np.float32),
                petal=sakura.petal(pal), hills=hills, h_top=np.array(top), torii=sakura.torii(pal))
    anim.save_npz(path, **data)
    return data


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items()}
    for key in ("GLOW", "BLUETEN", "WOLKEN", "RINGE", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    z = _assets(pal_name, seed, pal)
    br = z["br"].copy()
    # Zweig im Titelbereich ausblenden
    zone = anim.zone_map()[BR_Y:BR_Y + br.shape[0], BR_X:BR_X + br.shape[1]]
    br *= (1 - zone[..., None])
    S.br, S.be = br, z["be"] * (1 - zone[..., None])
    S.hook = tuple(z["hook"])
    S.ln, S.le, S.la = z["ln"], z["le"], tuple(z["la"])
    S.petal = z["petal"]
    S.foot_water = (1.0 - 0.7 * anim.zone_map()[HORIZON:])[..., None].astype(np.float32)
    S.hills, S.h_top = z["hills"], int(z["h_top"])
    S.torii = z["torii"]
    S.xn, S.yn = anim.lowres_grid()
    hy = HORIZON / H
    v = np.clip(S.yn / hy, 0, 1)
    S.sky = (S.pal["sky_top"][None, None] * (1 - v[..., None]) + S.pal["sky_low"][None, None] * v[..., None] ** 1.5).astype(np.float32)
    mx, my, mr = MOON
    d = np.hypot((S.xn - mx / W) * 1.78, S.yn - my / H)
    S.halo = (np.exp(-d / 0.08) * 0.28 + np.exp(-d / 0.30) * 0.09).astype(np.float32)
    # Mondscheibe (volle Auflösung, Ausschnitt)
    n = 2 * mr + 4
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + 0.5
    rr = np.hypot(xx - n / 2, yy - n / 2)
    a = np.clip(mr - rr + 0.5, 0, 1)
    tex = 0.92 + 0.04 * anim.noise(n, n, 40, 40, seed) + 0.02 * anim.noise(n, n, 8, 8, seed + 1)
    tex = tex - 0.08 * np.clip(anim.noise(n, n, 55, 55, seed + 7), 0, None)
    S.moon = np.concatenate([S.pal["moon"][None, None] * (a * tex * 0.72)[..., None], a[..., None]], -1).astype(np.float32)
    rng = np.random.default_rng(seed * 7919 + 21)
    S.ph = rng.uniform(0, TAU, 16)
    S.petals = anim.table(seed * 31 + 1, 90, 10)
    S.rings = anim.table(seed * 31 + 2, NB, 6)
    S.dust = anim.table(seed * 31 + 3, 160, 8)
    S.text = anim.build_text(FONTS, dict(title="CormorantGaramond-SemiBold.ttf", sub="CormorantGaramond-MediumItalic.ttf",
                                         foot="JosefinSans-SemiBold.ttf"),
                             dict(top=pal["text"], bot=tuple(0.6 * t + 0.4 * p for t, p in zip(pal["text"], pal["petal"])),
                                  glow=pal["petal"], sub=pal["text"], foot=pal["text"]),
                             "Sakura-Nacht", "Ein Mix unter Kirschblüten",
                             title_size=92, title_track=0.24, sub_size=42, sub_track=0.05, foot_size=30, foot_track=0.32)
    S.vign = anim.vignette(0.62)
    S.lut = anim.make_lut()
    return S


def _sky(S, t, pulse, lx, ly):
    T = TAU * t
    x, y = S.xn, S.yn
    img = S.sky + S.halo[..., None] * S.pal["moon"][None, None] * 0.5
    if S.wolken > 0:
        cl = np.zeros_like(x)
        for k, (y0, hgt, kx) in enumerate(((0.26, 0.035, 1.3), (0.36, 0.025, 2.1), (0.18, 0.03, 0.8))):
            band = np.exp(-((y - y0 - 0.015 * np.sin(TAU * x * 1.5 + k)) / hgt) ** 2)
            tex = (0.5 + 0.5 * np.sin(TAU * (kx * x - (k % 2 * 2 - 1) * CLOUD_CYC * t) + S.ph[k])) ** 2
            cl += band * tex
        cl *= S.wolken
        lit = np.clip(S.halo * 3, 0, 1)
        img = img * (1 - 0.35 * cl[..., None]) + cl[..., None] * (S.pal["mist"] * 0.10 + S.pal["moon"] * 0.25 * lit[..., None])
    g = np.exp(-(((x - lx / W) * 1.78) ** 2 + (y - ly / H) ** 2) / 0.012) * (0.10 + 0.16 * pulse)
    img += g[..., None] * S.pal["glow"][None, None]
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)


def _branch_matrix(t):
    ang = 0.6 * math.sin(TAU * (SWAY_CYC * t)) + 0.25 * math.sin(TAU * (2 * SWAY_CYC * t + 0.3))
    a = math.radians(ang)
    c, s = math.cos(a), math.sin(a)
    M = np.array([[c, -s, 0], [s, c, 0]], np.float32)
    piv = np.array([BR_X + BR_PIVOT[0], BR_Y + BR_PIVOT[1]], np.float32)
    M[:, 2] = piv - M[:, :2] @ np.array(BR_PIVOT, np.float32)
    return M


def _petals(img, S, t):
    n = int(round(90 * S.blueten))
    for i in range(n):
        P = S.petals[i]
        cyc = FALL_CYC * (1 + int(P[0] * 2))
        u = (t * cyc + P[1]) % 1.0
        y = -40 + u * (HORIZON + 60)
        x = (P[2] * 1.3 - 0.15) * W + u * 220 + 50 * math.sin(TAU * (u * (2 + int(P[3] * 3)) + P[4]))
        if y > HORIZON + 8:
            continue
        sc = 0.6 + 0.9 * P[5]
        spin = TAU * (u * (2 + int(P[6] * 4)) + P[7])
        flip = TAU * (u * (3 + int(P[8] * 3)) + P[9])
        sx = sc * (0.25 + 0.75 * abs(math.cos(flip)))
        c, s = math.cos(spin), math.sin(spin)
        M = np.array([[sx * c, -sc * s, 0], [sx * s, sc * c, 0]], np.float32)
        M[:, 2] = np.array([x, y], np.float32) - M[:, :2] @ np.array([11, 11], np.float32)
        op = (1 - anim.zone(x, y) * 0.9) * (0.55 + 0.45 * P[5])
        anim.place_affine(img, S.petal * op, M)


def _water(img, S, t, B):
    hgt = H - HORIZON
    yy, xx = np.mgrid[0:hgt, 0:W].astype(np.float32)
    depth = yy / hgt
    T = TAU * t * WAVE_CYC
    mx = xx + (2 + 7 * depth) * np.sin(yy * 0.25 + T + xx * 0.004)
    my = HORIZON - 1 - yy * 1.25 - (1 + 3 * depth) * np.sin(yy * 0.4 - 2 * T)
    ref = cv2.remap(img[:HORIZON], mx, np.clip(my, 0, HORIZON - 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    out = S.pal["water"][None, None] + ref * (0.55 * (1 - depth[..., None]) ** 0.8 + 0.1)
    # Wellenringe auf jedem Schlag
    if S.ringe > 0:
        rl = np.zeros((hgt, W), np.uint8)
        bi = math.floor(B)
        for bb in range(bi - 3, bi + 1):
            age = B - bb
            if not (0 <= age < 3.5):
                continue
            P = S.rings[bb % NB]
            cx = 200 + 1520 * P[0]
            cy = 40 + (hgt - 70) * P[1]
            persp = 0.25 + 0.5 * (cy / hgt)
            for k in range(2):
                r = 20 + 95 * (age - k * 0.35)
                if r <= 4:
                    continue
                a = (1 - age / 3.5) ** 1.6 * (1.0 if bb % 4 == 0 else 0.7) * (1 - 0.4 * k)
                cv2.ellipse(rl, (int(cx * 16), int(cy * 16)), (int(r * 16), int(r * persp * 16)), 0, 0, 360,
                            int(255 * a), 1, cv2.LINE_AA, 4)
        out += (rl.astype(np.float32) / 255.0 * S.ringe * 0.45)[..., None] * (0.6 * S.pal["moon"] + 0.4 * S.pal["glow"])[None, None]
    img[HORIZON:] = out * S.foot_water


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    M = _branch_matrix(t)
    hook = M[:, :2] @ np.array(S.hook, np.float32) + M[:, 2]
    swing = 3.5 * math.sin(TAU * (SWAY_CYC * t + 0.15)) + 2.0 * pulse
    ang = math.radians(swing)
    L = 70.0
    lx = hook[0] + math.sin(ang) * L + S.ln.shape[1] * 0
    ly = hook[1] + math.cos(ang) * L

    img = _sky(S, t, pulse, lx, ly + S.ln.shape[0] * 0.55)
    mx, my, mr = MOON
    m = S.moon
    n = m.shape[0]
    reg = img[my - n // 2:my - n // 2 + n, mx - n // 2:mx - n // 2 + n]
    reg *= (1 - m[..., 3:4])
    reg += m[..., :3]
    h = S.hills
    reg = img[S.h_top:S.h_top + h.shape[0]]
    reg *= (1 - h[..., 3:4])
    reg += h[..., :3]
    tr = S.torii
    tx, ty = TORII
    reg = img[ty - tr.shape[0]:ty, tx - tr.shape[1] // 2:tx - tr.shape[1] // 2 + tr.shape[1]]
    reg *= (1 - tr[..., 3:4])
    reg += tr[..., :3]

    br = S.br.copy()
    br[..., :3] += S.be * (1.0 + 0.6 * pulse)
    anim.place_affine(img, br, M)

    # Schnur + Laterne (pendelt um den Haken)
    cv2.line(img, (int(hook[0] * 16), int(hook[1] * 16)), (int(lx * 16), int(ly * 16)),
             tuple(float(v) for v in S.pal["bark"] * 2), 2, cv2.LINE_AA, 4)
    ln = S.ln.copy()
    ln[..., :3] += S.le * (0.75 + 1.0 * pulse + 0.04 * math.sin(TAU * 29 * t))
    c, s = math.cos(-ang), math.sin(-ang)
    Ml = np.array([[c, -s, 0], [s, c, 0]], np.float32)
    Ml[:, 2] = np.array([lx, ly], np.float32) - Ml[:, :2] @ np.array(S.la, np.float32)
    anim.place_affine(img, ln, Ml)

    _petals(img, S, t)
    _water(img, S, t, B)
    d = anim.dust(t, S.dust, DRIFT_CYC, pulse, amount=1.0)
    img += d[..., None] * (0.5 * S.pal["glow"] + 0.5 * S.pal["moon"])[None, None] * 0.5
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Laterne glüht", (fb(32) + 3) % LOOP), ("Wellenringe", (fb(49) + 12) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
