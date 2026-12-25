# -*- coding: utf-8 -*-
"""
Look „Rillenglanz“ für Mix-Studio
=================================
Eine schwarze Vinylplatte dreht sich mit gut 33 Umdrehungen pro Minute (ganze
Umdrehungen pro Loop -> nahtlos). Der Lichtreflex auf den Rillen steht still,
während Label, Staub und Kratzer darunter rotieren – genau wie in echt. Ein
Tonarm liegt auf. Um die Platte pumpt ein runder Equalizer im Takt, dahinter
wabert Clubrauch, zwei Lichtkegel schwenken langsam durch den Raum.
"""
import importlib.util
import math
import os
import sys
import types
import zlib

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
PFX = "look_rillenglanz_"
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
vinyl = _load("vinyl")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Rillenglanz"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

ROT_CYC = max(1, int(round(LOOP / 30.0 * (100.0 / 3.0) / 60.0)))   # ≈ 33⅓ U/min, ganze Umdrehungen
SMOKE_CYC = anim.cycles(LOOP, 48)
SPOT_CYC = anim.cycles(LOOP, 16)
DRIFT_CYC = anim.cycles(LOOP, 48)
SHEEN_CYC = anim.cycles(LOOP, 24)

PALETTES = {
    "Club-Rot": dict(bg=(0.016, 0.008, 0.010), a=(1.00, 0.24, 0.30), b=(1.00, 0.62, 0.24), vinyl=(0.040, 0.036, 0.040),
                     shine=(1.00, 0.90, 0.86), metal=(0.72, 0.70, 0.72), label=(0.62, 0.06, 0.10),
                     ink=(1.00, 0.88, 0.74), text=(1.00, 0.93, 0.88)),
    "Schwarz-Gold": dict(bg=(0.012, 0.010, 0.008), a=(1.00, 0.74, 0.34), b=(0.95, 0.88, 0.76), vinyl=(0.038, 0.036, 0.034),
                         shine=(1.00, 0.93, 0.80), metal=(0.80, 0.74, 0.62), label=(0.78, 0.58, 0.24),
                         ink=(0.10, 0.07, 0.04), text=(1.00, 0.95, 0.85)),
    "Neon-Blau": dict(bg=(0.006, 0.010, 0.024), a=(0.25, 0.62, 1.00), b=(0.80, 0.36, 1.00), vinyl=(0.034, 0.036, 0.046),
                      shine=(0.85, 0.92, 1.00), metal=(0.70, 0.74, 0.82), label=(0.12, 0.24, 0.66),
                      ink=(0.90, 0.95, 1.00), text=(0.92, 0.96, 1.00)),
    "Smaragd-Lounge": dict(bg=(0.006, 0.016, 0.012), a=(0.20, 0.90, 0.60), b=(0.95, 0.80, 0.40), vinyl=(0.034, 0.040, 0.038),
                           shine=(0.90, 1.00, 0.95), metal=(0.78, 0.76, 0.66), label=(0.05, 0.34, 0.23),
                           ink=(0.98, 0.88, 0.60), text=(0.95, 1.00, 0.94)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Club-Rot"},
    {"key": "SEED", "label": "Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "RAUCH", "label": "Clubrauch", "min": 0, "max": 100, "default": 60},
    {"key": "SPOTS", "label": "Lichtkegel", "min": 0, "max": 100, "default": 55},
    {"key": "EQ", "label": "Equalizer", "min": 0, "max": 100, "default": 70},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

CX, CY, R = 960, 640, 265
N_BARS = 132
ARM_PIVOT = (CX + R + 95, CY - R + 40)
ARM_NEEDLE = (CX + int(0.86 * R * math.cos(math.radians(-18))), CY + int(0.86 * R * math.sin(math.radians(-18))))


def _assets(pal_name, seed, pal):
    artist_id = zlib.crc32(os.environ.get("ARTIST", "dj funghi").strip()[:22].encode("utf-8"))
    path = os.path.join(anim.cache_dir(HERE, seed), "assets_%s_%d_%08x_v%d.npz" % (pal_name, int(round(BPM)), artist_id,
                                                                                   CACHE_VERSION))
    z = anim.load_npz(path)
    if z is not None:
        return z
    d, sh = vinyl.disc(R, pal, seed)
    lab = vinyl.label(R, pal, seed, "%d BPM" % int(round(BPM)))
    arm, ax, ay = vinyl.tonearm(pal, seed, ARM_PIVOT, ARM_NEEDLE)
    data = dict(disc=d, sheen=sh, label=lab, arm=arm, arm_pos=np.array([ay, ax], np.int32))
    anim.save_npz(path, **data)
    return data


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items()}
    for key in ("GLOW", "RAUCH", "SPOTS", "EQ", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    z = _assets(pal_name, seed, pal)
    S.disc = anim.sprite1(z["disc"])
    S.sheen = z["sheen"]
    S.label = anim.sprite1(z["label"])
    S.arm, S.arm_pos = z["arm"], tuple(int(v) for v in z["arm_pos"])
    S.xn, S.yn = anim.lowres_grid()
    rng = np.random.default_rng(seed * 7919 + 3)
    S.ph = rng.uniform(0, TAU, 16).astype(np.float32)
    S.clear = anim.clear_mask([(0.5, CY / H, 0.20, 0.34, 0.75)])
    # Equalizer-Spektren pro Schlag (symmetrisch, Bass unten betont)
    raw = anim.table(seed * 31 + 1, NB, N_BARS // 2)
    k = np.exp(-np.linspace(-2, 2, 7) ** 2)
    k /= k.sum()
    sm = np.array([np.convolve(np.pad(r, 3, mode="wrap"), k, mode="valid") for r in raw])
    j = np.arange(N_BARS // 2)
    shape = 0.35 + 0.65 * np.exp(-j / 18.0)
    half = np.clip((sm - 0.25) * 1.6, 0.05, 1.0) * shape[None]
    S.spec = np.concatenate([half, half[:, ::-1]], 1).astype(np.float32)
    S.idle = anim.table(seed * 31 + 2, N_BARS, 2)
    ang = np.linspace(0, TAU, N_BARS, endpoint=False) + TAU / N_BARS / 2
    S.bar_dir = np.stack([np.sin(ang), np.cos(ang)], 1).astype(np.float32)     # 0 = unten
    up = (1 - np.cos(ang)) / 2
    S.bar_col = (S.pal["a"][None] * (1 - up[:, None]) + S.pal["b"][None] * up[:, None]).astype(np.float32)
    S.bar_zone = np.array([1 - anim.zone(CX + (R + 120) * dx, CY + (R + 120) * dy) for dx, dy in S.bar_dir])
    S.text = anim.build_text(FONTS, dict(title="PlayfairDisplay-SemiBold.ttf", sub="PlayfairDisplay-Italic.ttf",
                                         foot="Montserrat-Medium.ttf"),
                             dict(top=pal["text"], bot=tuple(0.65 * t + 0.35 * a for t, a in zip(pal["text"], pal["b"])),
                                  glow=pal["a"], sub=pal["text"], foot=pal["text"]),
                             "Rillenglanz", "Ein Mix in schwarzem Gold",
                             title_size=78, title_track=0.24, sub_size=40, sub_track=0.04, foot_size=30, foot_track=0.32)
    S.vign = anim.vignette(0.62)
    S.lut = anim.make_lut()
    S.dust = anim.table(seed * 31 + 3, 380, 8)
    S.orbs = anim.table(seed * 31 + 4, 18, 8)
    return S


def _air(S, t, pulse):
    """Clubrauch (verzerrte Sinusfelder) + zwei schwenkende Lichtkegel, 480x270."""
    T = TAU * t
    x, y, ph = S.xn * 1.78, S.yn, S.ph
    c1, c2 = SMOKE_CYC, 2 * SMOKE_CYC
    wx = 0.5 * np.sin(2.3 * y + 1.1 * x + c1 * T + ph[0]) + 0.3 * np.sin(3.1 * x - 2.2 * y - c2 * T + ph[1])
    wy = 0.5 * np.sin(1.9 * x - 2.6 * y - c1 * T + ph[2]) + 0.3 * np.sin(2.8 * y + 2.0 * x + c2 * T + ph[3])
    u, v = x + 0.35 * wx, y + 0.35 * wy
    s1 = (0.5 + 0.5 * np.sin(3.0 * u + 1.2 * v + c1 * T + ph[4])) ** 3
    s2 = (0.5 + 0.5 * np.sin(2.4 * v - 1.7 * u - c1 * T + ph[5])) ** 3
    smoke = S.rauch * (1 - 0.6 * S.clear)
    img = (s1[..., None] * S.pal["a"][None, None] * 0.20 + s2[..., None] * S.pal["b"][None, None] * 0.12) * smoke[..., None]
    beams = np.zeros_like(x)
    for k, (ox, base, col) in enumerate(((0.18, 0.95, "a"), (0.82, math.pi - 0.95, "b"))):
        oxp, oyp = ox * 1.78, -0.15
        aim = base + (0.28 if k == 0 else -0.28) * math.sin(SPOT_CYC * T + ph[6 + k])
        ang = np.arctan2(y - oyp, x - oxp)
        dist = np.hypot(x - oxp, y - oyp)
        cone = np.exp(-((ang - aim) / (0.07 + 0.04 * dist)) ** 2) * np.exp(-dist * 0.6)
        cone *= (0.7 + 0.3 * s1 + 0.3 * s2)
        img += cone[..., None] * S.pal[col][None, None] * (0.30 * S.spots)
        beams += cone
    halo = np.exp(-((np.hypot((S.xn - CX / W) * 1.78, S.yn - CY / H) - (R + 20) / H) / 0.05) ** 2)
    img += halo[..., None] * S.pal["a"][None, None] * (0.05 + 0.09 * pulse)
    img += S.pal["bg"][None, None]
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC), beams


def _eq(light, S, B, bi, bp, t):
    if S.eq <= 0:
        return
    bm = bi % NB
    e = math.exp(-bp * 2.6)
    cur = S.spec[bm] * (0.25 + 0.75 * e)
    prev = S.spec[(bm - 1) % NB] * 0.25 * math.exp(-(bp + 1) * 2.6)
    idle = 0.06 * (0.5 + 0.5 * np.sin(TAU * ((1 + (S.idle[:, 0] * 4).astype(int)) * t + S.idle[:, 1])))
    h = 4 + 95 * S.eq * np.maximum(cur, prev) + 30 * idle
    r0 = R + 30
    for i in range(N_BARS):
        dx, dy = S.bar_dir[i]
        hz = h[i] * S.bar_zone[i]
        x0, y0 = CX + r0 * dx, CY + r0 * dy
        x1, y1 = CX + (r0 + hz) * dx, CY + (r0 + hz) * dy
        col = tuple(float(c) for c in np.clip(S.bar_col[i] * (0.55 + 0.6 * e), 0, 1) * 255)
        cv2.line(light, (int(x0 * 16), int(y0 * 16)), (int(x1 * 16), int(y1 * 16)), col, 4, cv2.LINE_AA, 4)
        cv2.circle(light, (int((x1 + 7 * dx) * 16), int((y1 + 7 * dy) * 16)), 2 * 16,
                   tuple(min(255.0, c * 1.3) for c in col), -1, cv2.LINE_AA, 4)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    img, beams = _air(S, t, pulse)
    light = np.zeros((H, W, 3), np.uint8)
    _eq(light, S, B, bi, bp, t)
    img += light.astype(np.float32) * (1.0 / 255.0)

    # Platte (statisch) + Rillenglanz + drehendes Label mit Bewegungsunschärfe
    anim.place(img, S.disc, [(CX, CY, 1.0, 0.0, 1.0)])
    hs = S.sheen.shape[0] // 2
    img[CY - hs:CY + hs, CX - hs:CX + hs] += S.sheen * (0.85 + 0.9 * pulse)
    rot = lambda fx: (CX, CY, 1.0, -360.0 * ROT_CYC * (fx / LOOP), 1.0)
    anim.place(img, S.label, [rot(f + (i / 3 - 0.5) * 0.7) for i in range(4)])
    y0, x0 = S.arm_pos
    a = S.arm
    reg = img[y0:y0 + a.shape[0], x0:x0 + a.shape[1]]
    a = a[:reg.shape[0], :reg.shape[1]]
    reg *= (1 - a[..., 3:4])
    reg += a[..., :3]

    d = anim.dust(t, S.dust, DRIFT_CYC, pulse, amount=1.6)
    bfull = cv2.resize(beams, (W, H), interpolation=cv2.INTER_LINEAR)
    img += (d * (0.25 + 4.0 * bfull * S.spots))[..., None] * (0.6 * S.pal["shine"] + 0.4 * S.pal["b"])[None, None]
    img += anim.orbs(t, S.orbs, DRIFT_CYC, 0.18)[..., None] * (0.5 * S.pal["a"] + 0.5 * S.pal["b"])[None, None]
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 2) % LOOP), ("Abklingen", (fb(48) + 7) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
