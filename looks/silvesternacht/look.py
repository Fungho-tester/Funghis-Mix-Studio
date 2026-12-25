# -*- coding: utf-8 -*-
"""
Look „Silvesternacht“ für Mix-Studio
====================================
Feuerwerk im Takt über einer nächtlichen Skyline am Wasser: Auf jeder
Takt-Eins steigt eine Rakete und zerplatzt zur großen Gold-Chrysantheme,
auf den anderen Schlägen blühen kleinere Bursts (Chrysantheme, Palme, Ring,
Pfingstrose, Glitzer) in den Farben der Palette. Funken ziehen Spuren (Bewegungsunschärfe),
Rauch verweht, der Himmel leuchtet kurz auf, und das Wasser spiegelt alles
mit leichtem Wellengang. Sterne funkeln, Positionsleuchten blinken.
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
PFX = "look_silvester_"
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
stadt = _load("stadt")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Silvesternacht"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

WAVE_CYC = anim.cycles(LOOP, 6)
DRIFT_CYC = anim.cycles(LOOP, 48)
SHEEN_CYC = anim.cycles(LOOP, 24)

PALETTES = {
    "Champagner": dict(bg=(0.006, 0.008, 0.020), horizon=(0.10, 0.06, 0.12), a=(1.00, 0.80, 0.45), b=(1.00, 0.55, 0.62),
                       burst=[(1.00, 0.80, 0.42), (1.00, 0.56, 0.62), (1.00, 0.95, 0.85), (0.95, 0.70, 0.35)],
                       city=(0.020, 0.020, 0.032), window=(1.00, 0.80, 0.50), water=(0.02, 0.03, 0.06),
                       text=(1.00, 0.96, 0.88)),
    "Royal": dict(bg=(0.004, 0.008, 0.026), horizon=(0.06, 0.06, 0.16), a=(1.00, 0.80, 0.42), b=(0.45, 0.55, 1.00),
                  burst=[(1.00, 0.80, 0.42), (0.40, 0.55, 1.00), (0.75, 0.45, 1.00), (0.95, 0.95, 1.00)],
                  city=(0.018, 0.020, 0.036), window=(1.00, 0.84, 0.55), water=(0.02, 0.03, 0.07),
                  text=(0.98, 0.96, 1.00)),
    "Bunt": dict(bg=(0.006, 0.008, 0.020), horizon=(0.08, 0.05, 0.12), a=(1.00, 0.78, 0.40), b=(0.40, 0.80, 1.00),
                 burst=[(1.00, 0.30, 0.35), (0.35, 1.00, 0.55), (0.40, 0.65, 1.00), (1.00, 0.80, 0.40), (0.85, 0.45, 1.00)],
                 city=(0.020, 0.020, 0.030), window=(1.00, 0.82, 0.52), water=(0.02, 0.03, 0.06),
                 text=(1.00, 0.97, 0.92)),
    "Silber": dict(bg=(0.006, 0.010, 0.020), horizon=(0.06, 0.08, 0.12), a=(0.90, 0.95, 1.00), b=(0.55, 0.78, 1.00),
                   burst=[(0.92, 0.96, 1.00), (0.55, 0.80, 1.00), (0.78, 0.66, 1.00), (0.80, 0.95, 1.00)],
                   city=(0.018, 0.022, 0.030), window=(0.90, 0.92, 1.00), water=(0.02, 0.03, 0.05),
                   text=(0.95, 0.97, 1.00)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Champagner"},
    {"key": "SEED", "label": "Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "DICHTE", "label": "Feuerwerk-Dichte", "min": 0, "max": 100, "default": 60},
    {"key": "GROESSE", "label": "Größe der Bursts", "min": 0, "max": 100, "default": 60},
    {"key": "RAUCH", "label": "Rauch", "min": 0, "max": 100, "default": 50},
    {"key": "STERNE", "label": "Sterne", "min": 0, "max": 100, "default": 60},
    {"key": "PULS", "label": "Himmelsblitz", "min": 0, "max": 100, "default": 60},
]

HORIZON = 832
N_BIG, N_MED = 240, 130
LIFE = 3.0          # Schläge
RISE = 1.0          # Raketenflug in Schlägen


def _assets(pal_name, seed, pal):
    path = os.path.join(anim.cache_dir(HERE, seed), "city_%s_v%d.npz" % (pal_name, CACHE_VERSION))
    z = anim.load_npz(path)
    if z is not None:
        return z
    rgba, y_top, lights = stadt.skyline(pal, seed, HORIZON)
    data = dict(city=rgba, y_top=np.array(y_top, np.int32), lights=np.array(lights, np.float32))
    anim.save_npz(path, **data)
    return data


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items() if k != "burst"}
    S.bcols = [np.asarray(c, np.float32) for c in pal["burst"]]
    for key in ("GLOW", "DICHTE", "GROESSE", "RAUCH", "STERNE", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    z = _assets(pal_name, seed, pal)
    S.city, S.city_y, S.lights = z["city"], int(z["y_top"]), z["lights"]
    S.stars = stadt.stars(seed)
    S.zone = anim.zone_map()
    S.xn, S.yn = anim.lowres_grid()
    hy = HORIZON / H
    S.sky = (S.pal["bg"][None, None] + S.pal["horizon"][None, None] *
             (np.exp(-((S.yn - hy) / 0.14) ** 2) * 1.2 + np.exp(-((S.yn - hy) / 0.45) ** 2) * 0.5)[..., None]
             + S.pal["b"][None, None] * (0.025 * np.exp(-((S.yn - hy) / 0.08) ** 2))[..., None]).astype(np.float32)
    # Feuerwerksplan: pro Schlag ein Datensatz
    S.plan = anim.table(seed * 31 + 1, NB, 16)
    S.dirs = []
    rng = np.random.default_rng(seed * 31 + 2)
    for i in range(NB):
        v = rng.normal(0, 1, (N_BIG, 3))
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        S.dirs.append((v[:, :2].astype(np.float32), rng.uniform(0.85, 1.15, N_BIG).astype(np.float32),
                       rng.uniform(0, 1, N_BIG).astype(np.float32)))
    S.text = anim.build_text(FONTS, dict(title="Italiana-Regular.ttf", sub="Montserrat-Light.ttf", foot="Montserrat-Medium.ttf"),
                             dict(top=pal["text"], bot=tuple(0.6 * t + 0.4 * a for t, a in zip(pal["text"], pal["a"])),
                                  glow=pal["a"], sub=pal["text"], foot=pal["text"]),
                             "Silvesternacht", "Der Mix zum Jahreswechsel",
                             title_size=92, title_track=0.20, sub_size=36, sub_track=0.16, foot_size=30, foot_track=0.32)
    S.vign = anim.vignette(0.55)
    S.lut = anim.make_lut()
    return S


# ------------------------------------------------------------- Feuerwerk
def _bursts(S, bb):
    """Alle Bursts, die auf Schlag bb zünden (0, 1 oder 2)."""
    bm = bb % NB
    P = S.plan[bm]
    big = bb % 4 == 0
    out = []
    if S.dichte <= 0.02:
        return out
    if big:
        cx = 600 + 720 * P[1]
        cy = 380 + 100 * P[2]
        kind = 0 if P[3] < 0.7 else 3
        radius = (260 + 150 * S.groesse) * (0.9 + 0.2 * P[4])
        col = S.bcols[0] if P[5] < 0.6 else S.bcols[int(P[5] * len(S.bcols)) % len(S.bcols)]
        out.append(dict(cx=cx, cy=cy, kind=kind, radius=radius, n=N_BIG, col=col, big=True, bm=bm,
                        lx=cx + (P[6] - 0.5) * 90))
    elif P[0] < 0.25 + 0.75 * S.dichte:
        cx = 220 + 1480 * P[1]
        if abs(cx - 960) < 200:
            cx += 420 * (1 if cx >= 960 else -1)
        out.append(dict(cx=cx, cy=340 + 250 * P[2], kind=int(P[3] * 4) % 4,
                        radius=(140 + 100 * S.groesse) * (0.8 + 0.4 * P[4]), n=N_MED,
                        col=S.bcols[int(P[5] * len(S.bcols)) % len(S.bcols)], big=False, bm=bm,
                        lx=cx + (P[6] - 0.5) * 90))
    if P[7] < 0.55 * S.dichte:
        cx = 240 + 1440 * P[8]
        if abs(cx - 960) < 220:
            cx += 460 * (1 if cx >= 960 else -1)
        out.append(dict(cx=cx, cy=360 + 230 * P[9], kind=int(P[10] * 4) % 4,
                        radius=(120 + 90 * S.groesse) * (0.8 + 0.4 * P[11]), n=N_MED,
                        col=S.bcols[int(P[12] * len(S.bcols)) % len(S.bcols)], big=False,
                        bm=(bm + NB // 2) % NB, lx=cx + (P[13] - 0.5) * 90))
    return out


def _particles(S, info, a):
    """Positionen der Funken eines Bursts im Alter a (Schläge)."""
    d, spd, rnd = S.dirs[info["bm"]]
    n = info["n"]
    d, spd, rnd = d[:n], spd[:n], rnd[:n]
    kd = 2.2
    R = info["radius"]
    reach = R * kd * spd * (1 - np.exp(-a * kd)) / kd
    g = 70.0 if info["kind"] != 1 else 120.0
    x = info["cx"] + d[:, 0] * reach
    y = info["cy"] + d[:, 1] * reach + g * a * a
    return x, y


def _draw_burst(canvas, S, info, a):
    if a < 0:
        return 0.0
    life = LIFE * (1.25 if info["kind"] == 1 else 1.0)
    if a > life:
        return 0.0
    x1, y1 = _particles(S, info, a)
    trail = {1: 0.36, 2: 0.06}.get(info["kind"], 0.20)       # 1 Palme, 2 Pfingstrose
    x0, y0 = _particles(S, info, max(0.0, a - trail))
    fade = (1 - a / life) ** 1.1
    hot = math.exp(-a * 7)
    _, _, rnd = S.dirs[info["bm"]]
    rnd = rnd[:info["n"]]
    tw = np.ones_like(rnd)
    if info["kind"] == 3 and a > 0.8:    # Glitzer: Funkeln am Ende
        tw = (np.sin(rnd * 97 + a * 40) > 0.2).astype(np.float32) * 1.4
    zf = 1 - 0.88 * S.zone[np.clip(y1, 0, H - 1).astype(int), np.clip(x1, 0, W - 1).astype(int)]
    inten = fade * tw * zf * (1.5 if info["big"] else 1.3)
    col = info["col"] * (1 - hot) + np.array([1.0, 0.97, 0.9], np.float32) * hot
    thick = 2
    segs = np.stack([np.stack([x0, y0], 1), np.stack([x1, y1], 1)], 1) * 16
    buckets = np.clip((inten * 4).astype(int), 0, 4)
    for bk in range(1, 5):
        sel = buckets >= bk if bk == 4 else buckets == bk
        if not np.any(sel):
            continue
        c = tuple(float(v) for v in np.clip(col * (0.35 + 0.65 * bk / 4) * 1.2, 0, 1) * 255)
        cv2.polylines(canvas, [s.astype(np.int32).reshape(-1, 1, 2) for s in segs[sel]], False, c, thick, cv2.LINE_AA, 4)
    return fade * hot


def _rocket(canvas, S, info, a):
    """Steigende Rakete (a in -RISE..0)."""
    u = (a + RISE) / RISE
    if not (0 <= u < 1):
        return

    def pos(uu):
        e = 1 - (1 - uu) ** 2
        return (info["lx"] + (info["cx"] - info["lx"]) * e, HORIZON - 40 + (info["cy"] - HORIZON + 40) * e)
    col = tuple(float(v) for v in np.clip(info["col"] * 0.6 + 0.4, 0, 1) * 255)
    for k in range(8):
        uu = max(0.0, u - k * 0.02)
        x, y = pos(uu)
        r = (2.4 - k * 0.25)
        if r <= 0.3:
            break
        c = tuple(v * (1 - k / 8) ** 1.5 for v in col)
        cv2.circle(canvas, (int(x * 16), int(y * 16)), int(r * 16), c, -1, cv2.LINE_AA, 4)


def _fireworks(S, B):
    canvas = np.zeros((H, W, 3), np.uint8)
    glows = []
    bi = math.floor(B)
    for bb in range(bi - int(LIFE * 1.25) - 1, bi + 2):
        for info in _bursts(S, bb):
            a = B - bb
            if a < 0:
                _rocket(canvas, S, info, a)
            else:
                h = _draw_burst(canvas, S, info, a)
                glows.append((info, a, h))
    return canvas, glows


def _sky(S, t, B, glows):
    img = S.sky.copy()
    x, y = S.xn, S.yn
    for info, a, hot in glows:
        cx, cy = info["cx"] / W, info["cy"] / H
        r = info["radius"] / H
        d2 = ((x - cx) * 1.78) ** 2 + (y - cy) ** 2
        flash = math.exp(-a * 3.0) * (0.26 if info["big"] else 0.12) * S.puls
        img += (np.exp(-d2 / (2 * (r * 1.6) ** 2)) * flash)[..., None] * info["col"][None, None]
        if S.rauch > 0 and a > 0.3:
            smr = r * (0.7 + 0.35 * a)
            sm = np.exp(-d2 / (2 * smr ** 2)) * S.rauch * 0.05 * math.exp(-a * 0.35) * min(1, (a - 0.3) * 2)
            img += sm[..., None] * (0.5 * info["col"] + 0.25)[None, None]
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)


def _stars(S, t):
    st = S.stars
    n = int(len(st) * S.sterne)
    if n == 0:
        return None
    st = st[:n]
    tw = 0.55 + 0.45 * np.sin(TAU * (st[:, 3] * t + st[:, 4]))
    canvas = np.zeros((H, W), np.float32)
    np.add.at(canvas, (st[:, 1].astype(int), st[:, 0].astype(int)), st[:, 2] * tw * 2.4)
    return cv2.GaussianBlur(canvas, (0, 0), 0.8)


def _reflect(img, t):
    """Wasserspiegelung unterhalb des Horizonts mit Wellengang."""
    hgt = H - HORIZON
    yy, xx = np.mgrid[0:hgt, 0:W].astype(np.float32)
    depth = yy / hgt
    T = TAU * t * WAVE_CYC
    mx = xx + (3 + 9 * depth) * np.sin(yy * 0.22 + T + xx * 0.004) + 4 * depth * np.sin(xx * 0.013 - T * 2)
    my = HORIZON - 1 - yy * 1.15 - (1.5 + 4 * depth) * np.sin(yy * 0.37 - T * 3)
    ref = cv2.remap(img, mx, np.clip(my, 0, HORIZON - 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    k = (0.55 * (1 - depth) ** 0.7 + 0.12)[..., None]
    return ref * k


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B = f * NB / LOOP

    canvas = np.zeros((H, W, 3), np.float32)
    glows_all = None
    for sft in (-0.25, 0.25):                           # zwei Zeitpunkte = Bewegungsunschärfe
        c, gl = _fireworks(S, (f + sft) * NB / LOOP)
        canvas += c
        if glows_all is None:
            glows_all = gl
    img = _sky(S, t, B, glows_all)
    st = _stars(S, t)
    if st is not None:
        img += st[..., None] * (0.7 + 0.3 * S.pal["b"])[None, None]
    img += canvas * (1.0 / (2 * 255.0))

    # Skyline + blinkende Positionsleuchten
    c = S.city
    y0 = S.city_y
    reg = img[y0:y0 + c.shape[0]]
    reg *= (1 - c[..., 3:4])
    reg += c[..., :3]
    for i, (lx, ly) in enumerate(S.lights):
        on = (math.sin(TAU * (t * (8 + i % 5) + i * 0.37)) > 0.6)
        if on:
            cv2.circle(img, (int(lx * 16), int(ly * 16)), 3 * 16, (1.4, 0.15, 0.1), -1, cv2.LINE_AA, 4)

    # Wasser
    w = img[HORIZON:]
    w[:] = S.pal["water"][None, None] + _reflect(img[:HORIZON], t)
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Große Chrysantheme", (fb(32) + 6) % LOOP), ("Blüte voll offen", (fb(48) + 16) % LOOP),
            ("Funkenregen", (fb(65) + 20) % LOOP), ("Rakete steigt", (fb(79) + 4) % LOOP)]
