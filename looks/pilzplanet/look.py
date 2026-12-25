# -*- coding: utf-8 -*-
"""
Look „Pilzplanet“ für Funghis Mix-Studio
========================================
Ein winziger Planet im All, ganz oben steht ein großer Fliegenpilz wie ein
König. Der Planet dreht sich langsam unter ihm weg (ganze Umdrehungen pro
Loop) und trägt kleine Pilze, Tannen und Laternen an ihm vorbei. Der Pilz
hüpft im Takt, seine Tupfen glimmen, die Atmosphäre leuchtet auf jedem Schlag
auf. Dahinter: Nebel, funkelnde Sterne, ein Mond und ab und zu eine
Sternschnuppe (feste Schläge pro Loop -> nahtlos).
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
PFX = "look_pilzplanet_"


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

NAME = "Pilzplanet"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

DREH_CYC = anim.cycles(LOOP, 50)       # Planeten-Umdrehungen pro Loop
NEBEL_CYC = anim.cycles(LOOP, 40)
DRIFT_CYC = anim.cycles(LOOP, 45)
SHEEN_CYC = anim.cycles(LOOP, 22)

PALETTES = {
    "Nacht": dict(bg=(0.006, 0.010, 0.030), nebel=((0.25, 0.15, 0.55), (0.10, 0.35, 0.55)),
                  boden=((0.10, 0.32, 0.22), (0.20, 0.50, 0.28), (0.05, 0.16, 0.14)), atmo=(0.35, 0.75, 1.00),
                  baum=(0.10, 0.34, 0.26), laterne=(1.00, 0.80, 0.40), mond=(0.95, 0.92, 0.80),
                  text=(0.95, 0.96, 1.00), glow=(0.45, 0.75, 1.00)),
    "Lila": dict(bg=(0.016, 0.006, 0.030), nebel=((0.55, 0.15, 0.55), (0.25, 0.15, 0.60)),
                 boden=((0.28, 0.14, 0.40), (0.45, 0.22, 0.55), (0.14, 0.06, 0.22)), atmo=(0.85, 0.45, 1.00),
                 baum=(0.28, 0.12, 0.38), laterne=(1.00, 0.70, 0.90), mond=(1.00, 0.90, 0.95),
                 text=(1.00, 0.94, 1.00), glow=(0.90, 0.50, 1.00)),
    "Morgenrot": dict(bg=(0.024, 0.008, 0.016), nebel=((0.65, 0.20, 0.25), (0.55, 0.30, 0.10)),
                      boden=((0.42, 0.22, 0.10), (0.60, 0.36, 0.14), (0.22, 0.10, 0.06)), atmo=(1.00, 0.55, 0.30),
                      baum=(0.30, 0.15, 0.08), laterne=(1.00, 0.85, 0.50), mond=(1.00, 0.88, 0.70),
                      text=(1.00, 0.94, 0.86), glow=(1.00, 0.55, 0.35)),
    "Mint": dict(bg=(0.004, 0.018, 0.020), nebel=((0.10, 0.45, 0.40), (0.15, 0.25, 0.50)),
                 boden=((0.14, 0.40, 0.36), (0.30, 0.62, 0.48), (0.06, 0.20, 0.20)), atmo=(0.40, 1.00, 0.85),
                 baum=(0.08, 0.34, 0.30), laterne=(1.00, 0.95, 0.60), mond=(0.92, 1.00, 0.95),
                 text=(0.94, 1.00, 0.98), glow=(0.45, 1.00, 0.85)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Nacht"},
    {"key": "SEED", "label": "Planet & Sterne", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 42},
    {"key": "STERNE", "label": "Sterne", "min": 0, "max": 100, "default": 65},
    {"key": "NEBEL", "label": "Nebel", "min": 0, "max": 100, "default": 55},
    {"key": "SCHNUPPEN", "label": "Sternschnuppen", "min": 0, "max": 100, "default": 50},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

PCX, PCY, PR = 960, 1150, 400        # Planet
KX, KY = 960, PCY - PR + 6           # Fuß des Königs-Pilzes
MOND = (1600, 250, 62)


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items() if k not in ("nebel", "boden")}
    S.nebel_c = [np.asarray(c, np.float32) for c in pal["nebel"]]
    S.boden_c = [np.asarray(c, np.float32) for c in pal["boden"]]
    for key in ("GLOW", "STERNE", "NEBEL", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    S.schnuppen_rate = anim.regler(REGLER, "SCHNUPPEN") / 100.0

    # König-Pilz
    nacht = dict(stiel=(0.72, 0.70, 0.70), stiel_dunkel=(0.16, 0.16, 0.24), lamellen=(0.55, 0.50, 0.50),
                 tupfen=(0.92, 0.92, 0.88))
    P = fp.pilz(0.80, seed=seed, farben=nacht)
    S.koenig = P["rgba"] * np.array([0.85, 0.85, 0.88, 1.0], np.float32)
    S.k_fuss = P["fuss"]
    tg = P["tupfen"]
    S.k_tupf = np.concatenate([(cv2.GaussianBlur(tg, (0, 0), 3.0) * 1.3)[..., None] * S.pal["laterne"],
                               np.zeros_like(tg)[..., None]], -1)
    a = P["rgba"][..., 3]
    rim = np.clip(a - cv2.GaussianBlur(a, (0, 0), 3.0), 0, 1) * 1.5
    S.k_rand = np.concatenate([rim[..., None] * S.pal["atmo"], np.zeros_like(rim)[..., None]], -1)

    # Bewohner des Planeten (Sprites mit Fußpunkt)
    S.dinge = _bewohner(S, seed)
    rng = np.random.default_rng(seed * 31 + 9)
    n = 14
    winkel = (np.arange(n) + rng.uniform(-0.25, 0.25, n)) / n * TAU
    S.platz = [(float(w), int(rng.integers(0, len(S.dinge))), float(rng.uniform(0.8, 1.15))) for w in winkel]

    S.textur = _planet_textur(S, seed)
    S.licht = _planet_licht()
    S.stars = anim.table(seed * 31 + 3, 900, 6)
    S.ringplanet = _ringplanet(S)
    S.dust = anim.table(seed * 31 + 1, 160, 8)
    S.schnuppen = anim.table(seed * 31 + 4, NB, 6)
    S.neb = [anim.noise(270, 480, 70, 50, seed * 7 + i) for i in range(3)]
    xn, yn = anim.lowres_grid()
    S.xn, S.yn = xn, yn
    S.clear = anim.clear_mask([])
    S.zone = anim.zone_map()
    S.text = anim.build_text(FONTS, dict(title="Fredoka-SemiBold.ttf", sub="Nunito-LightItalic.ttf", foot="Fredoka-Regular.ttf"),
                             dict(top=pal["text"], bot=tuple(0.55 * a + 0.45 * b for a, b in zip(pal["text"], pal["glow"])),
                                  glow=pal["glow"], sub=pal["text"], foot=pal["text"]),
                             "Pilzplanet", "Ein Mix vom kleinsten Planeten",
                             title_size=92, title_track=0.18, sub_size=40, sub_track=0.05, foot_size=30, foot_track=0.30)
    S.vign = anim.vignette(0.55)
    S.lut = anim.make_lut()
    return S


def _tanne(h, col, licht):
    """Kleine Tanne als RGBA-Sprite (Fuß unten Mitte)."""
    w = int(h * 0.62)
    cv = anim.Canvas(w, h, 1.0)
    m, d = cv.mask()
    for i in range(4):
        y0 = h * (0.05 + i * 0.18)
        y1 = y0 + h * 0.34
        half = w * (0.18 + i * 0.10)
        d.polygon(cv.pts([(w / 2, y0), (w / 2 + half, y1), (w / 2 - half, y1)]), fill=255)
    d.rectangle(cv.box(w / 2 - w * 0.06, h * 0.82, w / 2 + w * 0.06, h), fill=255)
    mask = cv.done(m)
    xx, yy = cv.coords()
    shade = 0.75 + 0.5 * np.clip((w / 2 - xx) / (w / 2), -1, 1)
    rgb = col[None, None] * shade[..., None]
    rim = np.clip(mask - cv2.GaussianBlur(mask, (0, 0), 1.6), 0, 1)
    rgb = rgb + licht[None, None] * rim[..., None] * 1.0
    return np.concatenate([rgb * mask[..., None], mask[..., None]], -1).astype(np.float32), (w / 2, h)


def _laterne(h, col, licht):
    w = int(h * 0.36)
    cv = anim.Canvas(w, h, 1.0)
    m, d = cv.mask()
    d.rectangle(cv.box(w / 2 - 1.2, h * 0.30, w / 2 + 1.2, h), fill=255)
    d.rounded_rectangle(cv.box(w * 0.18, h * 0.08, w * 0.82, h * 0.34), radius=cv.r(2), fill=255)
    mask = cv.done(m)
    g = np.zeros_like(mask)
    gm, gd = cv.mask()
    gd.ellipse(cv.box(w * 0.28, h * 0.12, w * 0.72, h * 0.30), fill=255)
    g = cv.done(gm)
    rgb = col[None, None] * mask[..., None] * 0.6 + licht[None, None] * g[..., None] * 1.6
    return np.concatenate([rgb, mask[..., None]], -1).astype(np.float32), (w / 2, h)


def _bewohner(S, seed):
    dinge = []
    for i, (k, farben, n) in enumerate([(0.20, None, 9), (0.15, None, 7), (0.17, dict(rot=(0.55, 0.32, 0.16),
                                        rot_hell=(0.85, 0.60, 0.35), rot_dunkel=(0.20, 0.10, 0.05)), 0),
                                        (0.13, dict(rot=(0.85, 0.75, 0.62), rot_hell=(1.0, 0.95, 0.85),
                                                    rot_dunkel=(0.35, 0.28, 0.22)), 0)]):
        P = fp.pilz(k, seed=seed + 17 * i, farben=farben, tupfen_n=n)
        dinge.append((anim.Sprite(P["rgba"]), P["fuss"]))
    for h in (92, 70):
        rgba, fuss = _tanne(h, S.pal["baum"], S.pal["atmo"])
        dinge.append((anim.Sprite(rgba), fuss))
    rgba, fuss = _laterne(60, S.pal["baum"] * 0.6, S.pal["laterne"])
    dinge.append((anim.Sprite(rgba), fuss))
    return dinge


def _planet_textur(S, seed):
    """Oberfläche (2R x 2R): Wiesen, dunkle Mulden, helle Flecken – wird pro Bild gedreht."""
    n = 2 * PR + 4
    a = anim.noise(n, n, 110, 110, seed * 13 + 1)
    b = anim.noise(n, n, 34, 34, seed * 13 + 2)
    c = anim.noise(n, n, 10, 10, seed * 13 + 3)
    v = 0.55 * a + 0.30 * b + 0.15 * c
    v = (v - v.min()) / (v.max() - v.min() + 1e-6)
    c0, c1, c2 = S.boden_c
    tex = np.where((v < 0.5)[..., None], c2 + (c0 - c2) * (v / 0.5)[..., None],
                   c0 + (c1 - c0) * ((v - 0.5) / 0.5)[..., None])
    # Krater
    rng = np.random.default_rng(seed * 13 + 4)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    for _ in range(14):
        cx, cy, r = rng.uniform(0, n), rng.uniform(0, n), rng.uniform(14, 46)
        d = np.hypot(xx - cx, yy - cy) / r
        tex *= (1 - 0.30 * np.exp(-d ** 4 * 3))[..., None]
        tex += (np.exp(-((d - 1.0) / 0.12) ** 2) * 0.05)[..., None] * c1
    return tex.astype(np.float32)


RP = (300, 340, 46)


def _ringplanet(S):
    """Kleiner Ringplanet in der Ferne (statisch, RGBA-Patch)."""
    x, y, r = RP
    n = int(r * 5)
    cv = anim.Canvas(n, n, 1.0)
    xx, yy = cv.coords()
    u, v = (xx - n / 2) / r, (yy - n / 2) / r
    rr = u * u + v * v
    disk = np.clip((1 - np.sqrt(rr)) * r, 0, 1)
    nz = np.sqrt(np.clip(1 - rr, 0, 1))
    lam = np.clip(-0.5 * u - 0.5 * v + 0.7 * nz, 0, 1)
    band = 0.5 + 0.5 * np.sin(v * 9.0 + 0.6 * np.sin(u * 3))
    col = (S.nebel_c[1] * (0.5 + 0.3 * band[..., None]) + S.nebel_c[0] * 0.35 + S.pal["mond"] * 0.12) * (0.15 + 0.9 * lam[..., None])
    # Ring: Ellipse, gekippt
    ang = math.radians(-18)
    ca, sa = math.cos(ang), math.sin(ang)
    ru = (u * ca - v * sa)
    rv = (u * sa + v * ca) / 0.28
    rd = np.sqrt(ru * ru + rv * rv)
    ring = (np.clip((rd - 1.35) * 30, 0, 1) * np.clip((2.05 - rd) * 30, 0, 1)) * (0.55 + 0.45 * np.sin(rd * 26) ** 2)
    vorn = (rv > 0).astype(np.float32)
    ring_col = S.pal["mond"] * 0.55 * ring[..., None]
    rgba = np.zeros((n, n, 4), np.float32)
    hinten = ring * (1 - vorn)
    rgba[..., :3] = ring_col * (1 - vorn)[..., None]
    rgba[..., 3] = hinten * 0.8
    rgba[..., :3] = rgba[..., :3] * (1 - disk[..., None]) + col * disk[..., None]
    rgba[..., 3] = rgba[..., 3] * (1 - disk) + disk
    fr = ring * vorn
    rgba[..., :3] = rgba[..., :3] * (1 - fr[..., None] * 0.8) + ring_col * vorn[..., None]
    rgba[..., 3] = rgba[..., 3] * (1 - fr * 0.8) + fr * 0.8
    rgba[..., :3] *= 0.6                      # weit weg: gedämpft
    rgba = cv2.GaussianBlur(rgba, (0, 0), 0.6)
    return (y - n // 2, x - n // 2, rgba.astype(np.float32))


def _planet_licht():
    """Feste Beleuchtung im sichtbaren Ausschnitt: Kugel, Licht von oben links, Rand."""
    y0 = PCY - PR - 140
    h = H - y0
    yy, xx = np.mgrid[0:h, 0:W].astype(np.float32)
    X, Y = xx + 0.5, yy + y0 + 0.5
    u, v = (X - PCX) / PR, (Y - PCY) / PR
    rr = u * u + v * v
    m = np.clip((1 - np.sqrt(rr)) * PR, 0, 1)
    nz = np.sqrt(np.clip(1 - rr, 0, 1))
    lam = np.clip(-0.45 * u - 0.55 * v + 0.70 * nz, 0, 1)
    rand = np.clip(1 - nz * 3.5, 0, 1)
    d = np.sqrt(rr)
    atmo = np.exp(-np.maximum(d - 1, 0) * PR / 26.0) * (d > 0.97) * 1.0
    return dict(y0=y0, h=h, m=m.astype(np.float32), lam=lam.astype(np.float32),
                rand=rand.astype(np.float32), atmo=atmo.astype(np.float32))


def _himmel(S, t, pulse):
    T = TAU * t
    img = S.pal["bg"][None, None] * (1.3 - 0.6 * S.yn[..., None])
    n1 = S.neb[0] * math.cos(NEBEL_CYC * T) + S.neb[1] * math.sin(NEBEL_CYC * T)
    w1 = np.clip(0.5 + 0.45 * n1, 0, 1)
    w2 = np.clip(0.5 + 0.5 * S.neb[2], 0, 1)
    band = np.exp(-((S.yn - 0.42 - 0.18 * (S.xn - 0.5)) / 0.28) ** 2)
    img += (w1 ** 2 * band)[..., None] * S.nebel_c[0] * 0.30 * S.nebel
    img += (w2 ** 3 * band)[..., None] * S.nebel_c[1] * 0.24 * S.nebel
    img *= (1 - 0.35 * S.clear)[..., None]
    return cv2.resize(img.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)


def _sterne(S, t, pulse):
    D = S.stars
    x, y = D[:, 0] * W, D[:, 1] * H
    tw = 0.5 + 0.5 * np.sin(TAU * (t * (2 + (D[:, 3] * 10).astype(np.int32)) + D[:, 4]))
    b = (0.15 + 0.85 * D[:, 2] ** 4) * (0.45 + 0.55 * tw) * (1 + 0.6 * pulse)
    c = np.zeros((H, W), np.float32)
    np.add.at(c, (y.astype(np.int32), x.astype(np.int32)), b * 3.2)
    c = cv2.GaussianBlur(c, (0, 0), 0.8)
    # die hellsten bekommen einen kleinen Kreuzschein
    big = D[:, 2] > 0.93
    for xi, yi, bi in zip(x[big].astype(int), y[big].astype(int), b[big]):
        L = 9
        if 10 < xi < W - 10 and 10 < yi < H - 10:
            g = np.exp(-np.abs(np.arange(-L, L + 1, dtype=np.float32)) / 3.0) * bi * 0.5
            c[yi, xi - L:xi + L + 1] += g
            c[yi - L:yi + L + 1, xi] += g
    return c * S.sterne * (1 - 0.5 * S.zone)


def _schnuppe(img, S, B, bi, bp):
    """Sternschnuppe: auf manchen Schlägen (Tabelle über alle Schläge des Loops), 1,5 Schläge lang."""
    for k in (0, 1):
        row = S.schnuppen[(bi - k) % NB]
        if row[0] > 0.03 + 0.12 * S.schnuppen_rate:
            continue
        age = (bp + k) / 1.5
        if age >= 1:
            continue
        x0, y0 = 300 + row[1] * 1320, 90 + row[2] * 240
        beta = math.radians(14 + row[3] * 22)
        sgn = -1.0 if row[5] < 0.5 else 1.0
        dx, dy = sgn * math.cos(beta), math.sin(beta)
        L = 380 + row[4] * 260
        hx, hy = x0 + dx * L * age, y0 + dy * L * age
        a = math.sin(math.pi * age) ** 0.7
        n = 48
        for i in range(n):
            q = i / (n - 1)
            px, py = int(hx - dx * 190 * (1 - q)), int(hy - dy * 190 * (1 - q))
            if 2 < px < W - 3 and 2 < py < H - 3:
                img[py - 1:py + 2, px - 1:px + 2] += (q ** 2.2 * a * 0.5) * S.pal["mond"]
        if 3 < int(hx) < W - 4 and 3 < int(hy) < H - 4:
            img[int(hy) - 2:int(hy) + 3, int(hx) - 2:int(hx) + 3] += a * 0.6 * S.pal["mond"]


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    img = _himmel(S, t, pulse)
    img += _sterne(S, t, pulse)[..., None] * (0.8 * S.pal["mond"] + 0.2 * S.pal["glow"])[None, None]
    if S.schnuppen_rate > 0:
        _schnuppe(img, S, B, bi, bp)

    # Mond
    mx, my, mr = MOND
    yy0, xx0 = my - mr * 3, mx - mr * 3
    ys = np.arange(yy0, my + mr * 3, dtype=np.float32)[:, None]
    xs = np.arange(xx0, mx + mr * 3, dtype=np.float32)[None, :]
    d = np.hypot(xs - mx, ys - my) / mr
    disk = np.clip((1 - d) * mr, 0, 1)
    sch = np.clip((np.hypot(xs - mx - mr * 0.45, ys - my + mr * 0.15) / mr - 0.92) * mr * 0.5, 0, 1)
    mond = disk * (0.25 + 0.75 * sch)
    halo = np.exp(-np.maximum(d - 1, 0) * 3.0) * (d > 0.9) * (0.10 + 0.05 * pulse)
    img[yy0:yy0 + ys.shape[0], xx0:xx0 + xs.shape[1]] += (mond * 0.55 + halo)[..., None] * S.pal["mond"]

    ry0, rx0, rp = S.ringplanet
    reg = img[ry0:ry0 + rp.shape[0], rx0:rx0 + rp.shape[1]]
    reg *= (1 - rp[..., 3:4])
    reg += rp[..., :3]

    # Planet: gedrehte Textur + feste Beleuchtung
    L = S.licht
    psi = TAU * DREH_CYC * t
    n = S.textur.shape[0]
    c, s = math.cos(psi), math.sin(psi)
    ctr = n / 2.0
    # Ziel-Pixel (x, y) -> Textur: um Planetenmitte drehen
    y0 = L["y0"]
    Mo = np.array([[c, s, ctr - c * PCX + s * (y0 - PCY)],
                   [-s, c, ctr + s * PCX + c * (y0 - PCY)]], np.float32)   # Bild -> Textur
    tex = cv2.warpAffine(S.textur, Mo, (W, L["h"]), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                         borderMode=cv2.BORDER_REFLECT)
    lit = tex * (0.25 + 1.05 * L["lam"])[..., None] + S.pal["atmo"][None, None] * (L["rand"] * (0.35 + 0.25 * pulse))[..., None]
    reg = img[L["y0"]:L["y0"] + L["h"]]
    reg *= (1 - L["m"])[..., None]
    reg += lit * L["m"][..., None]
    reg += S.pal["atmo"][None, None] * (L["atmo"] * (1 - L["m"]) * (0.30 + 0.25 * pulse))[..., None]

    # Bewohner auf dem Rand (drehen mit)
    for w0, idx, sc in S.platz:
        a = w0 + psi
        a = (a + math.pi) % TAU - math.pi
        if abs(a) > 1.25:
            continue
        spr, fuss = S.dinge[idx]
        x = PCX + (PR - 3) * math.sin(a)
        y = PCY - (PR - 3) * math.cos(a)
        anim.place(img, spr, [(x, y, sc, -math.degrees(a), 1.0)], anchor=fuss)

    # König-Pilz oben (hüpft im Takt)
    hit = math.exp(-bp * 9.0)
    hop = math.sin(math.pi * min(1.0, bp / 0.55)) if bp < 0.55 else 0.0
    sq = 0.05 * hit * (1.0 if bi % 2 == 0 else 0.6) * S.puls
    sx, sy = 1.0 + 0.6 * sq, 1.0 - sq
    lift = -12.0 * hop * S.puls * (1.0 if bi % 2 == 0 else 0.45)
    rot = 2.0 * math.sin(TAU * B / 4.0)
    fx, fy = S.k_fuss
    cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    A, Bm, C, D = cr * sx, -sr * sy, sr * sx, cr * sy
    M = np.array([[A, Bm, KX - (A * fx + Bm * fy)], [C, D, KY + lift - (C * fx + D * fy)]], np.float32)
    # Schatten auf dem Planeten
    sh_y0, sh_x0 = KY - 16, KX - 110
    ys = np.arange(sh_y0, sh_y0 + 32, dtype=np.float32)[:, None]
    xs = np.arange(sh_x0, sh_x0 + 220, dtype=np.float32)[None, :]
    g = np.exp(-(((xs - KX) / 80.0) ** 2 + ((ys - KY - 4) / 9.0) ** 2)) * 0.6 * (1 - 0.4 * hop)
    img[sh_y0:sh_y0 + 32, sh_x0:sh_x0 + 220] *= (1 - g)[..., None]
    anim.place_affine(img, S.koenig, M)
    tg = S.k_tupf.copy()
    tg[..., :3] *= 0.08 + 0.55 * pulse
    anim.place_affine(img, tg, M)
    rg = S.k_rand.copy()
    rg[..., :3] *= 0.30 + 0.25 * pulse
    anim.place_affine(img, rg, M)

    d = anim.dust(t, S.dust, DRIFT_CYC, pulse, amount=1.0)
    img += d[..., None] * (0.5 * S.pal["laterne"] + 0.5 * S.pal["atmo"])[None, None] * 0.45
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 2) % LOOP), ("Zwischen den Schlägen", (fb(49) + 6) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
