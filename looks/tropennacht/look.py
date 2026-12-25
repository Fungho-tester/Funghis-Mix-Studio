# -*- coding: utf-8 -*-
"""
Look „Tropennacht“ für Funghis Mix-Studio
=========================================
Ein Abend am Meer unter Palmen: Ein großer Mond (oder die Abendsonne) steht
über dem Horizont, auf dem Wasser glitzert seine Lichtstraße, dünne
Wolkenschleier ziehen vorbei. Palmwedel hängen von oben ins Bild,
Monstera-Blätter ragen von den Seiten herein und wiegen sich im Takt
(ein Wiegen pro Takt). Auf jedem Schlag atmet das Mondlicht auf, die
Lichtstraße funkelt stärker, Glühwürmchen tanzen zwischen den Blättern.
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
PFX = "look_tropennacht_"


def _load(name):
    modname = PFX + name
    if modname in sys.modules:
        return sys.modules[modname]
    spec = importlib.util.spec_from_file_location(modname, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[modname] = mod
    spec.loader.exec_module(mod)
    return mod


anim = _load("anim")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Tropennacht"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

WOLKEN_CYC = anim.cycles(LOOP, 90)
WASSER_CYC = anim.cycles(LOOP, 8)
WIND_CYC = anim.cycles(LOOP, 14)
DRIFT_CYC = anim.cycles(LOOP, 40)
SHEEN_CYC = anim.cycles(LOOP, 20)

PALETTES = {
    "Mondnacht": dict(top=(0.020, 0.035, 0.090), hor=(0.110, 0.190, 0.300), mond=(1.00, 0.94, 0.78), halo=(0.55, 0.65, 0.85),
                      wasser=(0.020, 0.050, 0.090), blatt=(0.004, 0.010, 0.010), rand=(0.55, 0.75, 0.80),
                      glueh=(0.85, 1.00, 0.55), sonne=False, text=(1.00, 0.96, 0.88), glow=(0.95, 0.85, 0.55)),
    "Sonnenuntergang": dict(top=(0.060, 0.020, 0.080), hor=(0.55, 0.20, 0.12), mond=(1.00, 0.62, 0.25), halo=(1.00, 0.40, 0.20),
                            wasser=(0.070, 0.030, 0.060), blatt=(0.008, 0.003, 0.006), rand=(1.00, 0.50, 0.30),
                            glueh=(1.00, 0.85, 0.45), sonne=True, text=(1.00, 0.93, 0.84), glow=(1.00, 0.55, 0.30)),
    "Lagune": dict(top=(0.010, 0.050, 0.075), hor=(0.080, 0.280, 0.290), mond=(0.88, 1.00, 0.95), halo=(0.35, 0.85, 0.80),
                   wasser=(0.010, 0.070, 0.080), blatt=(0.003, 0.012, 0.010), rand=(0.45, 0.95, 0.85),
                   glueh=(0.70, 1.00, 0.80), sonne=False, text=(0.94, 1.00, 0.98), glow=(0.45, 1.00, 0.85)),
    "Violett": dict(top=(0.045, 0.018, 0.085), hor=(0.260, 0.110, 0.300), mond=(1.00, 0.88, 0.96), halo=(0.80, 0.50, 0.95),
                    wasser=(0.045, 0.020, 0.070), blatt=(0.008, 0.003, 0.012), rand=(0.90, 0.60, 1.00),
                    glueh=(1.00, 0.75, 0.95), sonne=False, text=(1.00, 0.94, 1.00), glow=(0.95, 0.60, 1.00)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Mondnacht"},
    {"key": "SEED", "label": "Blätter & Wolken", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 50},
    {"key": "BLAETTER", "label": "Blätter wiegen", "min": 0, "max": 100, "default": 60},
    {"key": "GLITZER", "label": "Glitzern auf dem Wasser", "min": 0, "max": 100, "default": 65},
    {"key": "WOLKEN", "label": "Wolkenschleier", "min": 0, "max": 100, "default": 45},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

MX, MY, MR = 960, 505, 112           # Mond
HORIZONT = 660


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.sonne = pal["sonne"]
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items() if k != "sonne"}
    for key in ("GLOW", "WOLKEN", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    S.blaetter_k = anim.regler(REGLER, "BLAETTER") / 100.0
    S.glitzer_regler = anim.regler(REGLER, "GLITZER") / 100.0
    xn, yn = anim.lowres_grid()
    S.xn, S.yn = xn, yn
    S.wn = [anim.noise(270, 480, 30, 3, seed * 7 + i) for i in range(2)]
    S.mond_tex = anim.noise(2 * MR + 8, 2 * MR + 8, 26, 26, seed * 7 + 5) * 0.6 + anim.noise(2 * MR + 8, 2 * MR + 8, 9, 9, seed * 7 + 6) * 0.4
    rng = np.random.default_rng(seed * 31 + 7)
    S.wolken_k = [(k, rng.uniform(0, TAU), rng.uniform(0.4, 1.0) / k ** 0.6) for k in range(1, 9)]
    S.glitzer = anim.table(seed * 31 + 3, 1400, 5)
    S.sterne = anim.table(seed * 31 + 4, 360, 5)
    S.dust = anim.table(seed * 31 + 1, 60, 8)
    S.blaetter = _blaetter(S, seed)
    S.clear = anim.clear_mask([])
    S.zone = anim.zone_map()
    S.text = anim.build_text(FONTS, dict(title="DMSerifDisplay-Regular.ttf", sub="DMSerifDisplay-Italic.ttf", foot="Montserrat-Medium.ttf"),
                             dict(top=pal["text"], bot=tuple(0.55 * a + 0.45 * b for a, b in zip(pal["text"], pal["glow"])),
                                  glow=pal["glow"], sub=pal["text"], foot=pal["text"]),
                             "Tropennacht", "Ein Mix unter Palmen",
                             title_size=96, title_track=0.12, upper=False, sub_size=42, sub_track=0.04,
                             foot_size=28, foot_track=0.30)
    S.vign = anim.vignette(0.55)
    S.lut = anim.make_lut()
    return S


# ------------------------------------------------------------------ Blätter
def _bez(p0, p1, p2, n):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * np.array(p0) + 2 * (1 - t) * t * np.array(p1) + t ** 2 * np.array(p2)


def _palmwedel(L, krumm, seed):
    """Palmwedel als Maske, Basis links Mitte, wächst nach rechts. Gibt (Maske, Anker) zurück."""
    w, h = int(L * 1.08), int(L * 0.62)
    cv = anim.Canvas(w, h, 1.0)
    m, d = cv.mask()
    rng = np.random.default_rng(seed)
    p0, p2 = (10, h * 0.35), (L, h * 0.35 + krumm * L * 0.42)
    p1 = (L * 0.5, h * 0.35 - krumm * L * 0.05)
    rach = _bez(p0, p1, p2, 60)
    d.line(cv.pts([tuple(p) for p in rach]), fill=255, width=cv.r(5))
    n = 34
    for i in range(2, n):
        q = i / n
        p = rach[int(q * 59)]
        tang = rach[min(59, int(q * 59) + 1)] - rach[max(0, int(q * 59) - 1)]
        tang = tang / (np.linalg.norm(tang) + 1e-6)
        norm = np.array([-tang[1], tang[0]])
        ln = L * 0.30 * math.sin(math.pi * min(1.0, q * 1.15)) ** 0.8 * (0.85 + 0.3 * rng.random())
        for sgn in (1, -1):
            hang = 0.55 + 0.35 * q                       # Fiedern hängen nach unten
            dirv = tang * 0.55 + norm * sgn * 0.75
            dirv = dirv + np.array([0, hang]) * (0.6 if sgn == 1 else 0.9)
            dirv = dirv / np.linalg.norm(dirv)
            tip = p + dirv * ln
            mid = p + dirv * ln * 0.5 + tang * ln * 0.10
            breit = 5.5 * (1 - 0.5 * q)
            d.polygon(cv.pts([tuple(p - tang * breit), tuple(mid + norm * breit * 0.3), tuple(tip),
                              tuple(mid - norm * breit * 0.3), tuple(p + tang * breit)]), fill=255)
    return cv.done(m), (10, h * 0.35)


def _monstera(L, seed):
    """Monstera-Blatt: Herzform (Spitze oben, Stiel unten) mit tiefen Schlitzen und Löchern."""
    w, h = int(L * 1.0), int(L * 1.3)
    cv = anim.Canvas(w, h, 1.0)
    rng = np.random.default_rng(seed)
    cx, cy = w / 2, h * 0.44
    k = L / 34.0
    umriss = []
    for i in range(160):
        th = TAU * i / 160
        x = 16 * math.sin(th) ** 3
        y = 13 * math.cos(th) - 5 * math.cos(2 * th) - 2 * math.cos(3 * th) - math.cos(4 * th)
        umriss.append((cx + x * k, cy - y * k * -1))
    m, d = cv.mask()
    d.polygon(cv.pts(umriss), fill=255)
    stiel_y = max(p[1] for p in umriss)
    d.line(cv.pts([(cx, cy + 4 * k), (cx + 6, h - 4)]), fill=255, width=cv.r(9))
    blatt = cv.done(m)
    # Schlitze: vom Rand keilförmig Richtung Mittelrippe
    m2, d2 = cv.mask()
    for i in range(160):
        if i % 11 != 5:
            continue
        px, py = umriss[i]
        if abs(px - cx) < L * 0.12:
            continue
        qx, qy = cx, py - (py - cy) * 0.1 - L * 0.05
        tief = 0.55 + 0.25 * rng.random()
        ex, ey = px + (qx - px) * tief, py + (qy - py) * tief
        nx, ny = -(qy - py), (qx - px)
        nl = math.hypot(nx, ny) + 1e-6
        nx, ny = nx / nl, ny / nl
        b0, b1 = 10 + 6 * rng.random(), 2.0
        d2.polygon(cv.pts([(px + nx * b0, py + ny * b0), (ex + nx * b1, ey + ny * b1),
                           (ex - nx * b1, ey - ny * b1), (px - nx * b0, py - ny * b0)]), fill=255)
        if rng.random() < 0.8:
            hx, hy = px + (qx - px) * (tief + 0.18), py + (qy - py) * (tief + 0.18)
            d2.ellipse(cv.box(hx - 6, hy - 9, hx + 6, hy + 9), fill=255)
    maske = np.clip(blatt - cv.done(m2), 0, 1)
    m3, d3 = cv.mask()
    d3.line(cv.pts([(cx, cy - 12 * k), (cx, cy + 4 * k)]), fill=255, width=cv.r(3))
    rippe = cv.done(m3) * maske
    return maske, rippe, (cx + 6, h - 4)


def _blatt_sprite(S, maske, rippe=None, hell=1.0):
    rim = np.clip(maske - cv2.GaussianBlur(maske, (0, 0), 2.2), 0, 1)
    rgb = S.pal["blatt"][None, None] * hell * np.ones_like(maske)[..., None]
    rgb = rgb + S.pal["rand"][None, None] * rim[..., None] * 0.22
    if rippe is not None:
        rgb = rgb + S.pal["rand"][None, None] * rippe[..., None] * 0.08
    return anim.sprite1(np.concatenate([rgb * maske[..., None], maske[..., None]], -1).astype(np.float32))


def _blaetter(S, seed):
    """Liste (Sprite, Anker, x, y, Grundwinkel, Wiegen, Phase, Spiegeln)."""
    liste = []
    m, a = _palmwedel(820, 0.55, seed + 1)
    liste.append([_blatt_sprite(S, m), a, -40, 40, -8, 2.2, 0.0, False])
    m, a = _palmwedel(700, 0.45, seed + 2)
    liste.append([_blatt_sprite(S, m, hell=1.4), a, -60, 160, 12, 2.6, 1.1, False])
    m, a = _palmwedel(820, 0.55, seed + 3)
    liste.append([_blatt_sprite(S, m[:, ::-1].copy()), (m.shape[1] - a[0], a[1]), W + 40, 40, 8, 2.2, 2.1, True])
    m, a = _palmwedel(700, 0.45, seed + 4)
    liste.append([_blatt_sprite(S, m[:, ::-1].copy(), hell=1.4), (m.shape[1] - a[0], a[1]), W + 60, 170, -12, 2.6, 3.0, True])
    m, r, a = _monstera(400, seed + 5)
    liste.append([_blatt_sprite(S, m, r, hell=1.2), a, -70, 800, 58, 1.8, 0.6, False])
    m, r, a = _monstera(360, seed + 6)
    liste.append([_blatt_sprite(S, m, r, hell=1.2), a, W + 70, 790, -56, 1.8, 2.5, False])
    return liste


# ------------------------------------------------------------------ Himmel & Wasser
def _himmel(S, t, pulse):
    yn, xn = S.yn, S.xn
    hy = HORIZONT / H
    g = np.clip(yn / hy, 0, 1)[..., None]
    img = S.pal["top"] * (1 - g ** 1.6) + S.pal["hor"] * g ** 1.6
    d = np.hypot((xn - MX / W) * 1.78, yn - MY / H)
    halo = np.exp(-(d / 0.20) ** 2) * (0.22 + 0.10 * pulse) + np.exp(-(d / 0.55) ** 2) * 0.10
    img = img + halo[..., None] * S.pal["halo"]
    # Wolkenschleier (horizontal kachelbar, ganze Wanderungen pro Loop)
    T = TAU * t
    x = xn + WOLKEN_CYC * t
    v = np.zeros_like(xn)
    for k, ph, amp in S.wolken_k:
        v += amp * np.sin(TAU * k * x + ph + 1.7 * np.sin(TAU * yn * 3 + k))
    band = np.exp(-((yn - 0.27) / 0.05) ** 2) + 0.7 * np.exp(-((yn - 0.56) / 0.025) ** 2)
    wolke = np.clip(v * 0.6 + 0.2, 0, 1) * band * S.wolken
    licht = np.exp(-(d / 0.30) ** 2)
    img = img * (1 - 0.45 * wolke[..., None]) + wolke[..., None] * (S.pal["hor"] * 0.8 + S.pal["halo"] * licht[..., None] * 0.9) * 0.6
    return img.astype(np.float32), wolke


def _wasser(S, t, pulse):
    T = TAU * t
    yn, xn = S.yn, S.xn
    hy = HORIZONT / H
    tiefe = np.clip((yn - hy) / (1 - hy), 0, 1)
    rip = S.wn[0] * math.cos(WASSER_CYC * T) + S.wn[1] * math.sin(WASSER_CYC * T)
    img = S.pal["wasser"] * (1 - 0.4 * tiefe[..., None]) + S.pal["hor"] * (0.35 * (1 - tiefe) ** 3)[..., None]
    img = img * (1 + 0.25 * rip[..., None] * (0.3 + tiefe[..., None]))
    # Lichtstraße (weich)
    breite = 0.035 + 0.16 * tiefe
    strasse = np.exp(-((xn - MX / W) / breite) ** 2) * (0.5 + 0.5 * np.clip(rip, -1, 1) ** 2)
    img = img + strasse[..., None] * S.pal["mond"] * (0.14 + 0.08 * pulse)
    img = img + (np.exp(-((yn - hy) / 0.012) ** 2) * 0.10)[..., None] * S.pal["halo"]
    return img.astype(np.float32)


def _glitzer(S, t, pulse):
    D = S.glitzer
    tiefe = D[:, 0] ** 1.8
    y = HORIZONT + 4 + tiefe * (H - HORIZONT - 4)
    spread = 30 + 330 * tiefe
    x = MX + (D[:, 1] - 0.5) * 2 * spread * (0.4 + 0.6 * D[:, 2])
    k = 2 + (D[:, 3] * 9).astype(np.int32)
    tw = np.clip(np.sin(TAU * (t * k * WASSER_CYC + D[:, 4])), 0, 1) ** 6
    nah = np.exp(-((x - MX) / spread) ** 2 * 1.5)
    b = tw * nah * (0.6 + 0.8 * pulse) * (1.2 - 0.6 * tiefe)
    ok = (x > 0) & (x < W - 1)
    c = np.zeros((H, W), np.float32)
    np.add.at(c, (y[ok].astype(np.int32), x[ok].astype(np.int32)), b[ok] * 12.0)
    c = cv2.GaussianBlur(c, (0, 0), sigmaX=3.5, sigmaY=0.7)
    return c * S.glitzer_k


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    sky, wolke = _himmel(S, t, pulse)
    wat = _wasser(S, t, pulse)
    hy = HORIZONT / H
    m_w = np.clip((S.yn - hy) * 270 * 1.5, 0, 1)[..., None]
    small = sky * (1 - m_w) + wat * m_w
    img = cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC)

    # Sterne (über dem Horizont, nicht hinter dem Mond)
    D = S.sterne
    sx, sy = D[:, 0] * W, D[:, 1] * (HORIZONT - 40)
    tw = 0.5 + 0.5 * np.sin(TAU * (t * (2 + (D[:, 3] * 8).astype(np.int32)) + D[:, 4]))
    sb = (0.15 + 0.85 * D[:, 2] ** 5) * tw * (0.0 if S.sonne else 1.0)
    st = np.zeros((H, W), np.float32)
    np.add.at(st, (sy.astype(np.int32), sx.astype(np.int32)), sb * 2.2)
    st = cv2.GaussianBlur(st, (0, 0), 0.8)
    img += st[..., None] * S.pal["mond"][None, None] * (1 - 0.6 * S.zone)[..., None]

    # Mond bzw. Sonne
    y0, y1, x0, x1 = MY - MR - 4, min(HORIZONT, MY + MR + 4), MX - MR - 4, MX + MR + 4
    ys = np.arange(y0, y1, dtype=np.float32)[:, None]
    xs = np.arange(x0, x1, dtype=np.float32)[None, :]
    dd = np.hypot(xs - MX, ys - MY) / MR
    disk = np.clip((1 - dd) * MR, 0, 1)
    if S.sonne:
        ton = 1.0 - 0.25 * ((ys - MY) / MR)
        streifen = 1 - 0.8 * ((np.sin((ys - MY) / MR * 22) > 0.6) & (ys > MY + MR * 0.15))
        fl = disk * ton * streifen
    else:
        mare = 0.85 + 0.15 * np.sin(xs * 0.045 + 0.7) * np.sin(ys * 0.06)
        n = S.mond_tex[:y1 - y0, :x1 - x0]
        mare = 0.86 - 0.14 * np.clip(n, 0, 2) + 0.04 * np.clip(-n, 0, 2)
        fl = disk * mare * (1 - 0.30 * dd ** 3) * 0.78
    wl = cv2.resize(wolke, (W, H), interpolation=cv2.INTER_LINEAR)[y0:y1, x0:x1]
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - disk[..., None]) + (fl * (0.95 + 0.15 * pulse) * (1 - 0.5 * wl))[..., None] * S.pal["mond"]

    # Glitzer auf dem Wasser
    S.glitzer_k = S.glitzer_regler
    img += _glitzer(S, t, pulse)[..., None] * S.pal["mond"][None, None]

    # Blätter (wiegen im Takt)
    for spr, anker, x, y, w0, amp, ph, sp in S.blaetter:
        wieg = amp * S.blaetter_k * (math.sin(TAU * B / 4.0 + ph) * 0.6 + math.sin(TAU * WIND_CYC * t + ph * 1.7) * 0.4)
        anim.place(img, spr, [(x, y, 1.0, -(w0 + wieg), 1.0)], anchor=anker)

    # Glühwürmchen
    d = anim.dust(t, S.dust, DRIFT_CYC, pulse, amount=2.4)
    img += d[..., None] * S.pal["glueh"][None, None] * 0.9
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 2) % LOOP), ("Zwischen den Schlägen", (fb(49) + 6) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
