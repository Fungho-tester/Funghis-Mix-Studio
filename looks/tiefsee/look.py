# -*- coding: utf-8 -*-
"""
Look „Tiefsee“ für Mix-Studio
=============================
Eine große, durchscheinende Qualle schwimmt im Takt: Auf jedem Schlag zieht
sich ihre Glocke zusammen und schiebt sie ein Stück nach oben, danach sinkt
sie sanft zurück (ein Schwimmstoß pro Schlag, ganze Schläge pro Loop ->
nahtlos). Ihre Tentakel und Mundarme wehen hinterher. Von oben fallen
Lichtstrahlen mit flimmernden Kaustiken, in der Tiefe treiben kleinere
Quallen, Plankton schwebt, Luftblasen steigen auf.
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
PFX = "look_tiefsee_"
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
qualle = _load("qualle")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Tiefsee"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

SWAY_CYC = max(1, round(NB / 8))
RAY_CYC = anim.cycles(LOOP, 24)
CAU_CYC = anim.cycles(LOOP, 8)
DRIFT_CYC = anim.cycles(LOOP, 48)
BUB_CYC = anim.cycles(LOOP, 12)
SHEEN_CYC = anim.cycles(LOOP, 24)

PALETTES = {
    "Mitternachtsblau": dict(bg=(0.003, 0.010, 0.024), a=(0.35, 0.90, 1.00), b=(1.00, 0.55, 0.75), sea=(0.08, 0.32, 0.52),
                             bell=(0.75, 0.90, 1.00), text=(0.92, 0.98, 1.00)),
    "Biolumineszenz": dict(bg=(0.002, 0.012, 0.018), a=(0.25, 1.00, 0.88), b=(0.62, 0.42, 1.00), sea=(0.05, 0.30, 0.40),
                           bell=(0.70, 1.00, 0.95), text=(0.90, 1.00, 0.98)),
    "Koralle": dict(bg=(0.006, 0.012, 0.020), a=(1.00, 0.62, 0.45), b=(0.30, 0.85, 0.85), sea=(0.10, 0.28, 0.38),
                    bell=(1.00, 0.86, 0.78), text=(1.00, 0.96, 0.92)),
    "Abyss": dict(bg=(0.008, 0.004, 0.022), a=(1.00, 0.42, 0.85), b=(0.38, 0.52, 1.00), sea=(0.12, 0.10, 0.34),
                  bell=(0.95, 0.82, 1.00), text=(0.98, 0.94, 1.00)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Mitternachtsblau"},
    {"key": "SEED", "label": "Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "STRAHLEN", "label": "Lichtstrahlen", "min": 0, "max": 100, "default": 60},
    {"key": "PLANKTON", "label": "Plankton", "min": 0, "max": 100, "default": 60},
    {"key": "BLASEN", "label": "Luftblasen", "min": 0, "max": 100, "default": 50},
    {"key": "QUALLEN", "label": "Quallen im Hintergrund", "min": 0, "max": 100, "default": 50},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

JX, JY = 960, 540          # Ruhelage: Mitte des Schirmrands
N_TENT = 16


def _assets(pal_name, seed, pal):
    path = os.path.join(anim.cache_dir(HERE, seed), "assets_%s_v%d.npz" % (pal_name, CACHE_VERSION))
    z = anim.load_npz(path)
    if z is not None:
        return z
    rgba, emit, anchor, rim = qualle.bell(pal, seed)
    small_rgba, small_emit, s_anchor, s_rim = qualle.bell(pal, seed + 1, bw=200, bh=150, k=1.0)
    small = small_rgba.copy()
    small[..., :3] += small_emit * 0.8
    data = dict(rgba=rgba, emit=emit, anchor=np.array(anchor, np.float32), rim=rim, small=small,
                s_anchor=np.array(s_anchor, np.float32))
    anim.save_npz(path, **data)
    return data


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items()}
    for key in ("GLOW", "STRAHLEN", "PLANKTON", "BLASEN", "QUALLEN", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    z = _assets(pal_name, seed, pal)
    S.rgba, S.emit, S.anchor, S.rim = z["rgba"], z["emit"], tuple(z["anchor"]), z["rim"]
    S.small = anim.Sprite(z["small"])
    S.xn, S.yn = anim.lowres_grid()
    rng = np.random.default_rng(seed * 7919 + 5)
    S.ph = rng.uniform(0, TAU, 24)
    idx = np.linspace(0, len(S.rim) - 1, N_TENT).round().astype(int)
    S.tent_idx = idx
    S.tent = anim.table(seed * 31 + 1, N_TENT, 6)
    S.arms = anim.table(seed * 31 + 2, 4, 6)
    S.bubbles = anim.table(seed * 31 + 3, 40, 8)
    S.far = anim.table(seed * 31 + 4, 6, 8)
    S.dust = anim.table(seed * 31 + 5, 420, 8)
    S.orbs = anim.table(seed * 31 + 6, 20, 8)
    S.clear = anim.clear_mask([(0.5, 0.58, 0.16, 0.30, 0.6)])
    yy = S.yn
    S.grad = (S.pal["bg"][None, None] + S.pal["sea"][None, None] * (0.48 * (1 - yy) ** 2.0)[..., None]).astype(np.float32)
    S.text = anim.build_text(FONTS, dict(title="Raleway-Light.ttf", sub="Raleway-LightItalic.ttf", foot="Raleway-Medium.ttf"),
                             dict(top=pal["text"], bot=tuple(0.6 * t + 0.4 * a for t, a in zip(pal["text"], pal["a"])),
                                  glow=pal["a"], sub=pal["text"], foot=pal["text"]),
                             "Tiefsee", "Ein Mix aus der Stille unter Wasser",
                             title_size=88, title_track=0.42, sub_size=38, sub_track=0.06, foot_size=32, foot_track=0.32)
    S.vign = anim.vignette(0.66)
    S.lut = anim.make_lut()
    return S


# ----------------------------------------------------------- Bewegung Qualle
def _swim(S, f):
    """Kontraktion c (0..1), Position und Neigung der Hauptqualle für Bild f."""
    B = f * NB / LOOP
    bp = B - math.floor(B)
    t = f / LOOP
    c = (1 - math.exp(-bp * 22)) * math.exp(-bp * 3.2) * (0.35 + 0.65 * S.puls)
    lift = 26 * (0.3 + 0.7 * S.puls)
    dy = -lift * (1 - math.exp(-bp * 6)) / (1 - math.exp(-6)) + lift * bp     # pro Schlag hoch und zurück
    y = JY + dy + 14 * math.sin(TAU * (SWAY_CYC * t + S.ph[0]))
    x = JX + 22 * math.sin(TAU * (max(1, SWAY_CYC // 2) * t + S.ph[1]))
    tilt = 3.5 * math.sin(TAU * (SWAY_CYC * t + S.ph[2]))
    return c, x, y, tilt, B


def _bell_matrix(S, c, x, y, tilt):
    sx, sy = 1.0 - 0.11 * c, 1.0 + 0.07 * c
    a = math.radians(tilt)
    ca, sa = math.cos(a), math.sin(a)
    M = np.array([[sx * ca, -sy * sa, 0], [sx * sa, sy * ca, 0]], np.float32)
    M[:, 2] = np.array([x, y], np.float32) - M[:, :2] @ np.array(S.anchor, np.float32)
    return M


def _tentacles(light, S, f):
    c, x, y, tilt, B = _swim(S, f)
    M = _bell_matrix(S, c, x, y, tilt)
    rim = S.rim[S.tent_idx]
    pts0 = rim @ M[:, :2].T + M[:, 2]
    col = np.clip(0.55 * S.pal["a"] + 0.45 * S.pal["bell"], 0, 1) * 255
    s = np.linspace(0, 1, 44, dtype=np.float32)
    for i in range(N_TENT):
        P = S.tent[i]
        L = 300 + 260 * P[0]
        bx, by = pts0[i]
        phase = TAU * (s * (1.2 + 0.6 * P[1]) - 0.5 * B) + P[2] * TAU
        amp = (6 + 34 * s ** 1.3) * (0.7 + 0.6 * P[3])
        xs = bx + amp * np.sin(phase) + (bx - x) * s * 0.25
        ys = by + s * L * (0.94 + 0.10 * c) - 10 * c * s
        pts = (np.stack([xs, ys], 1) * 16).astype(np.int32)
        for kk in range(4):
            a0, a1 = kk * 11, min(43, kk * 11 + 12)
            k = (1 - kk / 4) ** 1.6 * (0.55 + 0.25 * P[4])
            cv2.polylines(light, [pts[a0:a1 + 1].reshape(-1, 1, 2)], False,
                          tuple(float(v) * k for v in col), 1, cv2.LINE_AA, 4)
    # Mundarme: breite, gekräuselte Bänder aus der Mitte
    colb = np.clip(0.5 * S.pal["b"] + 0.5 * S.pal["bell"], 0, 1) * 255
    s2 = np.linspace(0, 1, 60, dtype=np.float32)
    for j in range(4):
        P = S.arms[j]
        bx = x + (j - 1.5) * 26
        by = y - 6
        L = 330 + 120 * P[0]
        ph = TAU * (s2 * (0.8 + 0.3 * P[1]) - 0.5 * B) + P[2] * TAU
        cx_ = bx + (18 + 26 * s2) * np.sin(ph) + (j - 1.5) * 18 * s2
        cy_ = by + s2 * L
        for off, thick, k in ((0, 7, 0.20), (-5, 1, 0.55), (5, 1, 0.55)):
            wig = 3.0 * np.sin(s2 * 70 + j) * (off != 0)
            pts = (np.stack([cx_ + off + wig, cy_], 1) * 16).astype(np.int32)
            for kk in range(3):
                a0, a1 = kk * 20, min(59, kk * 20 + 21)
                kf = k * (1 - kk / 3) ** 1.4
                cv2.polylines(light, [pts[a0:a1 + 1].reshape(-1, 1, 2)], False,
                              tuple(float(v) * kf for v in colb), thick, cv2.LINE_AA, 4)


def _water(S, t, pulse):
    """Tiefenverlauf, Lichtstrahlen von oben, Kaustiken (480x270)."""
    T = TAU * t
    x, y, ph = S.xn, S.yn, S.ph
    rays = np.zeros_like(x)
    for k in range(7):
        x0 = 0.12 + 0.76 * (k + 0.5) / 7 + 0.03 * math.sin(RAY_CYC * T + ph[3 + k])
        slope = (x0 - 0.5) * 0.55
        xc = x0 + slope * y
        w = 0.018 + 0.02 * (0.5 + 0.5 * math.sin(RAY_CYC * T * (1 + k % 2) + ph[10 + k]))
        rays += np.exp(-((x - xc) / w) ** 2) * (0.45 + 0.55 * (0.5 + 0.5 * math.sin(2 * RAY_CYC * T + ph[k])))
    rays *= (1 - y) ** 1.6 * S.strahlen * 0.17 * (1 - 0.5 * S.clear)
    u = x * 9.0
    v = y * 9.0
    w1 = np.sin(u + 1.3 * np.sin(v * 0.8 + CAU_CYC * T) + CAU_CYC * T)
    w2 = np.sin(0.7 * u - v + 1.1 * np.sin(u * 0.6 - CAU_CYC * T) - CAU_CYC * T + 1.7)
    w3 = np.sin(-0.4 * u + 1.2 * v + CAU_CYC * T * 2 + 3.1)
    cau = np.exp(-np.abs(w1 + w2 + w3) * 3.2) * np.exp(-y / 0.26) * S.strahlen * 0.40
    img = S.grad + rays[..., None] * (0.6 * S.pal["a"] + 0.4)[None, None] * 0.8 + cau[..., None] * S.pal["a"][None, None]
    glow = np.exp(-(((x - 0.5) / 0.16) ** 2 + ((y - 0.52) / 0.22) ** 2)) * (0.05 + 0.07 * pulse)
    img += glow[..., None] * S.pal["a"][None, None]
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)


def _far_jellies(S, t, B):
    n = int(round(6 * S.quallen))
    if n == 0:
        return None
    far = np.zeros((H // 2, W // 2, 4), np.float32)
    for i in range(n):
        P = S.far[i]
        cyc = 1
        y = (1 - ((t * cyc + P[0]) % 1.0)) * (H + 400) - 200
        x = (0.08 + 0.84 * P[1]) * W + 50 * math.sin(TAU * (t * (1 + int(P[2] * 2)) + P[3]))
        if abs(x - JX) < 300:
            x += 380 * (1 if x >= JX else -1)
        bp = (B * 0.5 + P[4]) % 1.0
        c = (1 - math.exp(-bp * 22)) * math.exp(-bp * 3.2)
        sc = (0.35 + 0.35 * P[5]) * (1 + 0.06 * c)
        op = 0.55 * (1 - 0.7 * anim.zone(x, y))
        anim.place(far, S.small, [(x / 2, y / 2, sc / 2, 8 * math.sin(TAU * (t * 2 + P[6])), op)])
    far = cv2.GaussianBlur(far, (0, 0), 1.6)
    return cv2.resize(far, (W, H), interpolation=cv2.INTER_LINEAR)


def _bubbles(light, S, t):
    n = int(round(40 * S.blasen))
    col = np.clip(0.5 * S.pal["a"] + 0.5, 0, 1) * 255
    for i in range(n):
        P = S.bubbles[i]
        cyc = BUB_CYC * (1 + int(P[0] * 2))
        y = (1 - ((t * cyc + P[1]) % 1.0)) * (H + 80) - 40
        x = (0.04 + 0.92 * P[2]) * W + 10 * math.sin(TAU * (t * cyc * 3 + P[3]))
        if abs(x - JX) < 220 and 300 < y < 900:
            continue
        r = 2.5 + 7 * P[4] ** 2
        k = 0.45 * (1 - anim.zone(x, y)) * (0.5 + 0.5 * P[5])
        if k < 0.02:
            continue
        c = tuple(float(v) * k for v in col)
        cv2.circle(light, (int(x * 16), int(y * 16)), int(r * 16), c, 1, cv2.LINE_AA, 4)
        cv2.circle(light, (int((x - r * 0.35) * 16), int((y - r * 0.35) * 16)), int(max(1.0, r * 0.25) * 16),
                   tuple(v * 1.6 for v in c), -1, cv2.LINE_AA, 4)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    c, x, y, tilt, B = _swim(S, f)
    pulse = c

    img = _water(S, t, pulse)
    far = _far_jellies(S, t, B)
    if far is not None:
        img *= (1 - far[..., 3:4])
        img += far[..., :3]
    pl = anim.dust(t, S.dust, DRIFT_CYC, 0.2, fall=True, amount=1.4 * (0.3 + S.plankton))
    img += pl[..., None] * (0.55 * S.pal["bell"] + 0.45 * S.pal["a"])[None, None]
    img += anim.orbs(t, S.orbs, DRIFT_CYC, 0.20)[..., None] * (0.6 * S.pal["a"] + 0.4 * S.pal["b"])[None, None]

    # Tentakel mit Bewegungsunschärfe (3 Zeitpunkte)
    light = np.zeros((H, W, 3), np.float32)
    for sft in (-0.3, 0.0, 0.3):
        lt = np.zeros((H, W, 3), np.uint8)
        _tentacles(lt, S, f + sft)
        light += lt
    img += light * (1.0 / (3 * 255.0))

    # Glocke (Subframes für den Schwimmstoß)
    for k, sft in enumerate((-0.25, 0.25)):
        cc, xx, yy, tl, _ = _swim(S, f + sft)
        spr = S.rgba * 0.5
        spr[..., :3] += S.emit * (0.5 * (0.55 + 1.1 * cc))
        anim.place_affine(img, spr, _bell_matrix(S, cc, xx, yy, tl))

    bl = np.zeros((H, W, 3), np.uint8)
    _bubbles(bl, S, t)
    img += bl.astype(np.float32) * (1.0 / 255.0)
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Schwimmstoß", (fb(32) + 3) % LOOP), ("Gleiten", (fb(48) + 8) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
