# -*- coding: utf-8 -*-
"""
Look „Hochspannung“ für Mix-Studio
==================================
Ein edler QFP-Chip schwebt über einer Platine. Auf jedem Schlag glüht sein
Kern auf, Lichtimpulse rasen über die Leiterbahnen nach außen und lassen die
Vias aufblitzen, Blitzbögen springen von den Chip-Ecken zu den Kontakten und
schlagen Funken. Dahinter: weiche farbige Lichtwellen, schwebende Bauteile
(SMD-Chips, Widerstände, Elkos, LEDs), feiner Staub.

Schnittstelle: NAME, BEAT_SYNC, LOOP, REGLER, setup(), render(f, state),
preview_frames(). Einstellungen nur über os.environ.
"""
import importlib.util
import math
import os
import re
import sys
import types

import cv2
import numpy as np
from PIL import ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
CACHE = os.path.join(HERE, "cache")
CACHE_VERSION = 3


def _load(name):
    """Hilfsmodule unter eindeutigem Namen laden (kein Konflikt mit anim.py anderer Looks)."""
    modname = "look_hochspannung_" + name
    if modname in sys.modules:
        return sys.modules[modname]
    spec = importlib.util.spec_from_file_location(modname, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[modname] = mod
    spec.loader.exec_module(mod)
    return mod


anim = _load("anim")
parts = _load("parts")
circuit = _load("circuit")
TAU = anim.TAU
W, H = anim.W, anim.H


def _num(key, default):
    try:
        return float(os.environ.get(key, default))
    except (TypeError, ValueError):
        return float(default)


# ------------------------------------------------------------- Schnittstelle
NAME = "Hochspannung"
BEAT_SYNC = True

BPM = _num("BPM", 145.0) or 145.0
BARS = max(1, int(round(_num("BARS", 29))))
# OFFSET in Frames: Frame-Verschiebung aufs Beat-Raster. render(f) selbst
# wendet sie NICHT an (Taktschlag 1 liegt auf Frame 0); der Aufrufer verschiebt
# mit render(f + OFFSET).
OFFSET = int(round(_num("OFFSET", 0)))
NB = BARS * 4
LOOP = int(round(BARS * 4 * 60 / BPM * 30))
LOOP_SEC = LOOP / 30.0


def _cyc(period_sec):
    return max(1, int(round(LOOP_SEC / period_sec)))


BG_CYC = _cyc(48)        # Farbwellen
DRIFT_CYC = _cyc(48)     # Staub, Bauteile
SHEEN_CYC = _cyc(24)     # Glanzlauf über dem Titel

PALETTES = {
    "Neon-Nacht": dict(bg=(0.007, 0.010, 0.026), a=(0.22, 0.82, 1.00), b=(0.58, 0.36, 1.00), c=(1.00, 0.42, 0.74),
                       pin=(0.95, 0.78, 0.48), body=(0.045, 0.050, 0.066), tin=(0.78, 0.80, 0.84),
                       cer=(0.62, 0.52, 0.38), white=(0.92, 0.97, 1.00), copper=(0.80, 0.56, 0.34),
                       bolt=(0.80, 0.94, 1.00)),
    "Kupfer-Türkis": dict(bg=(0.008, 0.016, 0.020), a=(0.18, 0.90, 0.80), b=(0.18, 0.44, 0.95), c=(1.00, 0.60, 0.30),
                          pin=(0.98, 0.74, 0.44), body=(0.040, 0.052, 0.056), tin=(0.80, 0.80, 0.80),
                          cer=(0.64, 0.52, 0.36), white=(0.92, 1.00, 0.98), copper=(0.95, 0.58, 0.30),
                          bolt=(0.80, 1.00, 0.96)),
    "Plasma": dict(bg=(0.016, 0.007, 0.024), a=(1.00, 0.36, 0.76), b=(0.50, 0.32, 1.00), c=(1.00, 0.66, 0.30),
                   pin=(0.96, 0.78, 0.52), body=(0.055, 0.045, 0.065), tin=(0.80, 0.78, 0.84),
                   cer=(0.62, 0.50, 0.40), white=(1.00, 0.94, 0.98), copper=(0.86, 0.54, 0.46),
                   bolt=(1.00, 0.86, 0.96)),
    "Polarlicht": dict(bg=(0.005, 0.015, 0.018), a=(0.30, 1.00, 0.64), b=(0.20, 0.62, 1.00), c=(0.66, 0.42, 1.00),
                       pin=(0.94, 0.82, 0.52), body=(0.040, 0.055, 0.055), tin=(0.80, 0.82, 0.82),
                       cer=(0.60, 0.54, 0.40), white=(0.92, 1.00, 0.96), copper=(0.78, 0.62, 0.38),
                       bolt=(0.86, 1.00, 0.94)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Neon-Nacht"},
    {"key": "SEED", "label": "Platinen-Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "WELLEN", "label": "Farbwellen", "min": 0, "max": 100, "default": 60},
    {"key": "BLITZE", "label": "Blitze", "min": 0, "max": 100, "default": 60},
    {"key": "IMPULSE", "label": "Leiterbahn-Impulse", "min": 0, "max": 100, "default": 60},
    {"key": "TEILE", "label": "Schwebende Bauteile", "min": 0, "max": 100, "default": 50},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

CHIP_K = 0.95
CHIP_X, CHIP_Y = 960, 612
PULSE_SPEED = 720.0     # px pro Schlag
BOLT_LIFE = 0.55        # Schläge
SPARK_LIFE = 1.1


def _regler(key):
    for r in REGLER:
        if r["key"] == key:
            if "choices" in r:
                v = os.environ.get(key, r["default"])
                return v if v in r["choices"] else r["default"]
            v = _num(key, r["default"])
            return int(min(r["max"], max(r["min"], round(v))))
    raise KeyError(key)


def _zone(x, y):
    """1 = Titel- oder Fußzeilenbereich (dort bleibt es ruhig)."""
    fx = math.exp(-((x - W / 2) / 720.0) ** 6)
    t = fx * (1.0 - anim.sstep(250, 370, y))
    side = max(1.0 - anim.sstep(380, 520, x), anim.sstep(W - 520, W - 380, x))
    f = side * anim.sstep(890, 960, y)
    return max(t, f)


def _zone_map():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    fx = np.exp(-((xx - W / 2) / 720.0) ** 6)
    t = fx * (1.0 - anim.smoothstep(250, 370, yy))
    side = np.maximum(1.0 - anim.smoothstep(380, 520, xx), anim.smoothstep(W - 520, W - 380, xx))
    f = side * anim.smoothstep(890, 960, yy)
    edge = anim.smoothstep(0, 90, xx) * anim.smoothstep(0, 90, W - xx) * anim.smoothstep(0, 70, yy) * anim.smoothstep(0, 70, H - yy)
    return np.maximum(t, f).astype(np.float32), edge.astype(np.float32)


# ------------------------------------------------------------------ Cache
def _assets(pal_name, seed):
    folder = os.path.join(CACHE, "seed_%d" % seed)
    os.makedirs(folder, exist_ok=True)
    label = "%d BPM" % int(round(BPM))
    path = os.path.join(folder, "assets_%s_%s_%s_v%d.npz" % (pal_name, label.replace(" ", ""),
                                                          re.sub(r"\W", "", parts.chip_name()), CACHE_VERSION))
    pal = PALETTES[pal_name]
    if os.path.exists(path):
        try:
            z = np.load(path)
            n_c = int(z["n_comp"])
            return {k: z[k] for k in ("chip", "emit_core", "emit_ring", "emit_pins", "tips", "meta", "board")} | \
                {"comps": [z["c%d" % i] for i in range(n_c)]}
        except Exception:
            pass
    ch = parts.chip(CHIP_K, pal, seed, label2=label)
    comps = parts.components(pal, seed)
    left = CHIP_X - ch["size"] / 2.0
    top = CHIP_Y - ch["size"] / 2.0
    tips = np.array([(x + left, y + top, s) for x, y, s in ch["tips"]], np.float32)
    traces = circuit.chip_traces([tuple(t) for t in tips], (CHIP_X, CHIP_Y), ch["pitch"], 12, seed)
    bg = circuit.bg_traces(seed, (CHIP_X, CHIP_Y))
    zone, edge = _zone_map()
    fade = (1.0 - 0.88 * zone) * edge
    board = circuit.board_image(traces, bg, pal, fade).astype(np.float16)
    meta = np.array([ch["half"], ch["pin_len"], ch["pitch"], ch["size"]], np.float32)
    data = {"chip": ch["rgba"], "emit_core": ch["emit_core"], "emit_ring": ch["emit_ring"],
            "emit_pins": ch["emit_pins"], "tips": tips, "meta": meta, "board": board, "n_comp": len(comps)}
    data.update({"c%d" % i: c for i, c in enumerate(comps)})
    tmp = path + ".%d.tmp.npz" % os.getpid()
    np.savez(tmp, **data)
    os.replace(tmp, path)
    data["comps"] = comps
    return data


# ------------------------------------------------------------------- Text
def _text_layer(pal):
    title = os.environ.get("TITLE", "Hochspannung").strip()
    sub = os.environ.get("SUB", "Ein Mix unter Strom").strip()
    date = os.environ.get("DATE", "").strip()
    white, a = pal["white"], pal["a"]
    tint = tuple(0.55 * w + 0.45 * c for w, c in zip(white, a))
    tl = anim.TextLayer()
    y = 64
    if title:
        size = 70
        while True:
            font = ImageFont.truetype(os.path.join(FONTS, "Michroma-Regular.ttf"), size)
            track = 0.26 if size >= 52 else 0.14
            m = anim.tracked_mask(title.upper(), font, size * track)
            if m.shape[1] <= 1560 or size <= 30:
                break
            size -= 2
        tl.title = tl.add(m, (W - m.shape[1]) / 2, y, white, tint, 0.97, glow=0.45, glow_col=a)
        y += m.shape[0]
    tl.ornament_circuit(W / 2, y + 30, 190, tint, 0.8)
    y += 58
    if sub:
        font = ImageFont.truetype(os.path.join(FONTS, "Rajdhani-Medium.ttf"), 40)
        m = anim.tracked_mask(sub, font, 40 * 0.16)
        tl.add(m, (W - m.shape[1]) / 2, y, white, white, 0.85, glow=0.2, glow_col=a)
    foot = ImageFont.truetype(os.path.join(FONTS, "Rajdhani-SemiBold.ttf"), 36)
    artist = os.environ.get("ARTIST", "dj funghi").strip()
    if artist:
        m = anim.tracked_mask(artist, foot, 36 * 0.32)
        tl.add(m, 46, H - 46 - m.shape[0], white, tint, 0.9, glow=0.25, glow_col=a)
    if date:
        m = anim.tracked_mask(date, foot, 36 * 0.24)
        tl.add(m, W - 46 - m.shape[1], H - 46 - m.shape[0], white, tint, 0.9, glow=0.25, glow_col=a)
    return tl


# ------------------------------------------------------------------- setup
def setup():
    pal_name = _regler("PALETTE")
    pal = PALETTES[pal_name]
    seed = _regler("SEED")
    S = types.SimpleNamespace()
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items()}
    S.seed = seed
    S.glow = _regler("GLOW") / 100.0
    S.waves_amt = _regler("WELLEN") / 100.0
    S.bolts_amt = _regler("BLITZE") / 100.0
    S.imp_amt = _regler("IMPULSE") / 100.0
    S.parts_amt = _regler("TEILE") / 100.0
    S.puls = _regler("PULS") / 100.0

    A = _assets(pal_name, seed)
    S.chip = A["chip"]
    S.emit_core, S.emit_ring, S.emit_pins = A["emit_core"], A["emit_ring"], A["emit_pins"]
    S.board = A["board"].astype(np.float32)
    S.comps = [anim.Sprite(c) for c in A["comps"]]
    half = float(A["meta"][0])
    S.half = half
    tips = [tuple(t) for t in A["tips"]]
    S.traces = circuit.chip_traces(tips, (CHIP_X, CHIP_Y), float(A["meta"][2]), 12, seed)
    S.targets = [i for i, tr in enumerate(S.traces)
                 if tr["on"] and _zone(*tr["end"]) < 0.2 and 330 < tr["end"][1] < H - 60
                 and 60 < tr["end"][0] < W - 60
                 and 230 < math.hypot(tr["end"][0] - CHIP_X, tr["end"][1] - CHIP_Y) < 820]
    if not S.targets:
        S.targets = [i for i, tr in enumerate(S.traces) if tr["on"]] or [0]
    c = half * 0.93
    S.corners = [(CHIP_X - c, CHIP_Y - c), (CHIP_X + c, CHIP_Y - c), (CHIP_X + c, CHIP_Y + c), (CHIP_X - c, CHIP_Y + c)]

    yy, xx = np.mgrid[0:270, 0:480].astype(np.float32)
    u, v = xx / 480.0, yy / 270.0
    clear = np.maximum.reduce([
        np.exp(-(((u - 0.5) / 0.32) ** 2 + ((v - 0.15) / 0.12) ** 2)),
        np.exp(-(((u - 0.5) / 0.13) ** 2 + ((v - CHIP_Y / H) / 0.24) ** 2)) * 0.8,
        np.exp(-(((u - 0.09) / 0.10) ** 2 + ((v - 0.94) / 0.06) ** 2)) * 0.7,
        np.exp(-(((u - 0.91) / 0.10) ** 2 + ((v - 0.94) / 0.06) ** 2)) * 0.7,
    ])
    S.waves = anim.Waves(pal, seed, BG_CYC, 0.20 + 1.05 * S.waves_amt, clear, (CHIP_X / W, CHIP_Y / H))
    S.crest_x = np.linspace(-20, W + 20, 97, dtype=np.float32)
    S.crest_fade = (anim.smoothstep(0, 0.18, S.crest_x / W) * anim.smoothstep(0, 0.18, 1 - S.crest_x / W)).astype(np.float32)

    S.text = _text_layer(pal)
    S.vign = anim.vignette(0.6)
    S.lut = anim.make_lut()

    nt = len(S.traces)
    S.pt = anim.table(seed * 31 + 1, NB, nt)          # welche Bahn pulst auf welchem Schlag
    S.bt = anim.table(seed * 31 + 2, NB, 16)          # Blitze pro Schlag
    S.st = anim.table(seed * 31 + 3, NB * 4, 48)      # Funken
    S.ct = anim.table(seed * 31 + 4, 14, 12)          # Bauteile
    S.dust = anim.table(seed * 31 + 5, 300, 8)
    S.orbs = anim.table(seed * 31 + 6, 22, 8)
    S.n_parts = int(round(12 * S.parts_amt))
    return S


# ------------------------------------------------------------- Bewegungen
def _beat(f):
    return f * NB / LOOP


def _comp_pose(S, i, t):
    R = S.ct[i]
    is_far = (i % 3) != 2
    direction = 1.0 if R[2] < 0.5 else -1.0
    nc = _cyc(44 if is_far else 22)
    margin = 160
    u = (t * nc + R[3]) % 1.0
    x = -margin + u * (W + 2 * margin) if direction > 0 else W + margin - u * (W + 2 * margin)
    y = (190 + 200 * R[4]) if R[6] < 0.5 else (700 + 230 * R[4])
    bc = 2 + int(R[5] * 3)
    y += 34 * math.sin(TAU * (t * bc + R[9]))
    spin = (-1, 0, 1, 1)[int(R[7] * 4) % 4]
    wc = 2 + int(R[8] * 4)
    ang = spin * 360.0 * (t * nc) + (R[10] - 0.5) * 60 + 12 * math.sin(TAU * (t * wc + R[11]))
    dchip = math.hypot(x - CHIP_X, y - CHIP_Y)
    if is_far:
        sc, op = 0.45 + 0.35 * R[1], 0.75
        op *= (1.0 - 0.65 * _zone(x, y)) * (0.35 + 0.65 * anim.sstep(240, 380, dchip))
    else:
        sc, op = 0.85 + 0.35 * R[1], 0.95
        op *= (1.0 - _zone(x, y)) * anim.sstep(330, 460, dchip)
    spd = (W + 2 * margin) * nc / LOOP
    return is_far, x, y, sc, ang, op, spd


def _comp_sprite(S, i):
    return S.comps[int(S.ct[i][0] * len(S.comps)) % len(S.comps)]


def _crests(light, S, t, pulse):
    ys = S.waves.ys(t, S.crest_x / W)
    for k, (q, yk) in enumerate(zip(S.waves.p, ys)):
        if k % 2:
            continue
        col = S.waves.color(q, t, S.crest_x / W)
        pts = np.stack([S.crest_x, yk * H], 1)
        P = (pts * 16).astype(np.int32)
        amp = (0.22 + 0.20 * pulse) * S.waves_amt * 1.3
        for n in range(0, len(P) - 1):
            a = amp * S.crest_fade[n]
            if a < 0.01:
                continue
            c = tuple(float(v) for v in np.clip(col[n] * a, 0, 1) * 255)
            cv2.line(light, tuple(P[n]), tuple(P[n + 1]), c, 1, cv2.LINE_AA, 4)


def _pulses(light, S, B):
    if S.imp_amt <= 0:
        return
    bi = math.floor(B)
    dens = S.imp_amt * 1.35
    col = np.clip(0.65 * S.pal["a"] + 0.35 * S.pal["white"], 0, 1) * 255
    for bb in range(bi - 3, bi + 1):
        age = B - bb
        if age < 0:
            continue
        bm = bb % NB
        p = dens * (0.60 if bb % 4 == 0 else 0.16)
        row = S.pt[bm]
        for i in np.nonzero(row < p)[0]:
            tr = S.traces[i]
            head = age * PULSE_SPEED
            if head < tr["len"] + 110:
                circuit.trail(light, tr["path"], min(head, tr["len"]), 110 - max(0, head - tr["len"]), col, 2)
            if tr["on"] and _zone(*tr["end"]) < 0.3:
                a2 = age - tr["len"] / PULSE_SPEED
                if 0 <= a2 < 1.2:
                    k = math.exp(-a2 * 4.0)
                    ex, ey = tr["end"]
                    c = tuple(float(v) * k for v in col)
                    cv2.circle(light, (int(ex * 16), int(ey * 16)), int((7 + 10 * a2) * 16), c, 2, cv2.LINE_AA, 4)
                    cv2.circle(light, (int(ex * 16), int(ey * 16)), int(4 * 16), c, -1, cv2.LINE_AA, 4)


def _bolt_list(S, B):
    """Alle gerade sichtbaren Blitze: (bb, k, age, start, ziel)."""
    out = []
    if S.bolts_amt <= 0:
        return out
    bi = math.floor(B)
    a = S.bolts_amt
    for bb in range(bi - 2, bi + 1):
        age = B - bb
        if age < 0 or age > SPARK_LIFE:
            continue
        bm = bb % NB
        T = S.bt[bm]
        n = int(T[0] < 0.25 + 0.7 * a) + (2 if (bb % 4 == 0 and a > 0.15) else 0) + int(T[1] < 0.35 * a)
        for k in range(min(n, 4)):
            ti = S.targets[int(T[2 + k] * len(S.targets)) % len(S.targets)]
            ex, ey = S.traces[ti]["end"]
            ci = min(range(4), key=lambda c: math.hypot(S.corners[c][0] - ex, S.corners[c][1] - ey))
            sx, sy = S.corners[ci]
            out.append((bb, k, age, (sx, sy), (ex, ey)))
    return out


def _bolts(img, S, bolts, f):
    canvas = None
    fpb = LOOP / NB
    for bb, k, age, p0, p1 in bolts:
        if age >= BOLT_LIFE:
            continue
        q = int(age * fpb / 2)                         # neue Form alle 2 Bilder
        rng = np.random.default_rng((S.seed, bb % NB, k, q))
        inten = math.exp(-age * 5.0) * (1.0 if (q + k) % 3 else 0.5)
        if canvas is None:
            canvas = np.zeros((H, W), np.uint8)
        for pts, wgt in circuit.bolt_tree(p0, p1, rng, branches=2 if bb % 4 == 0 else 1):
            circuit.draw_polyline(canvas, pts, int(255 * min(1, inten * wgt * 1.2)), 2 if wgt > 0.9 else 1)
    if canvas is None:
        return 0.0
    c = canvas.astype(np.float32) * (1.0 / 255.0)
    small = cv2.resize(c, (960, 540), interpolation=cv2.INTER_AREA)
    g1 = cv2.GaussianBlur(small, (0, 0), 3.0)
    g2 = cv2.GaussianBlur(cv2.resize(small, (240, 135), interpolation=cv2.INTER_AREA), (0, 0), 4.0)
    g = cv2.resize(g1, (W, H), interpolation=cv2.INTER_LINEAR)
    g2 = cv2.resize(g2, (W, H), interpolation=cv2.INTER_LINEAR)
    img += c[..., None] * (S.pal["bolt"] * 1.3)[None, None]
    img += g[..., None] * (S.pal["a"] * 1.6)[None, None]
    img += g2[..., None] * (S.pal["b"] * 2.2 * (0.4 + S.glow))[None, None]
    return float(c.max())


def _sparks(light, S, bolts):
    gold = np.clip(0.5 * S.pal["pin"] + 0.5 * S.pal["white"], 0, 1) * 255
    for bb, k, age, p0, p1 in bolts:
        P = S.st[(bb % NB) * 4 + k]
        for s in range(12):
            ang = P[s] * TAU
            v = 260 + 520 * P[12 + s]
            life = 0.45 + 0.65 * P[24 + s]
            if age >= life:
                continue

            def pos(a):
                d = v * (1 - math.exp(-a * 3.2)) / 3.2
                return (p1[0] + math.cos(ang) * d, p1[1] + math.sin(ang) * d + 420 * a * a)
            x1, y1 = pos(age)
            x0, y0 = pos(max(0.0, age - 0.07))
            kk = (1 - age / life) ** 2
            c = tuple(float(x) * kk for x in gold)
            cv2.line(light, (int(x0 * 16), int(y0 * 16)), (int(x1 * 16), int(y1 * 16)), c, 2, cv2.LINE_AA, 4)


def _dust(t, S, pulse):
    D = S.dust
    cxs = np.where(D[:, 2] < 0.5, 0, np.where(D[:, 2] < 0.75, 1, -1)).astype(np.float32)
    cys = (D[:, 3] < 0.6).astype(np.float32)
    k1 = 1 + (D[:, 5] * 3).astype(np.int32)
    x = (D[:, 0] * W + t * W * cxs * DRIFT_CYC + 26 * np.sin(TAU * (t * k1 + D[:, 6]))) % W
    y = (D[:, 1] * H - t * H * cys * DRIFT_CYC + 26 * np.cos(TAU * (t * k1 + D[:, 7]))) % H
    tw = 3 + (D[:, 4] * 11).astype(np.int32)
    tw_v = 0.5 + 0.5 * np.sin(TAU * (t * tw + D[:, 6] * 3.1))
    b = (0.25 + 0.75 * D[:, 4] ** 3) * tw_v ** 2 * (0.7 + 0.8 * pulse)
    canvas = np.zeros((H, W), np.float32)
    np.add.at(canvas, (y.astype(np.int32) % H, x.astype(np.int32) % W), b * 2.0)
    canvas = cv2.GaussianBlur(canvas, (0, 0), 0.85)
    O = S.orbs
    ox = (O[:, 0] * 480 + 20 * np.sin(TAU * (t * (1 + (O[:, 2] * 2).astype(np.int32)) + O[:, 3]))) % 480
    oy = (O[:, 1] * 270 - t * 270 * DRIFT_CYC * (O[:, 4] < 0.5) + 14 * np.cos(TAU * (t + O[:, 5]))) % 270
    ob = (0.4 + 0.6 * O[:, 6]) * (0.6 + 0.4 * np.sin(TAU * (t * (2 + (O[:, 7] * 3).astype(np.int32)) + O[:, 5])))
    small = np.zeros((270, 480), np.float32)
    np.add.at(small, (oy.astype(np.int32) % 270, ox.astype(np.int32) % 480), ob)
    small = cv2.GaussianBlur(small, (0, 0), 2.6) * 9.0
    return canvas, cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR) * 0.30


def _chip(img, S, t, pulse):
    spr = S.chip.copy()
    ic = 0.70 + 0.95 * pulse + 0.05 * math.sin(TAU * 31 * t)
    ir = 0.45 + 1.10 * pulse
    ip = 0.12 + 1.30 * pulse
    spr[..., :3] += S.emit_core * ic + S.emit_ring * ir + S.emit_pins * ip
    sprite = anim.Sprite.__new__(anim.Sprite)
    sprite.levels = [spr]
    anim.place(img, sprite, [(CHIP_X, CHIP_Y, 1.0 + 0.012 * pulse, 0.0, 1.0)])


# ------------------------------------------------------------------ render
def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B = _beat(f)
    bi = math.floor(B)
    bp = B - bi
    accent = 1.0 if bi % 4 == 0 else 0.62
    env = (1 - math.exp(-bp * 30)) * math.exp(-bp * 4.5) * accent
    pulse = env * S.puls

    img = S.waves(t, pulse)

    # ferne Bauteile (halbe Auflösung, unscharf)
    if S.n_parts:
        far = np.zeros((H // 2, W // 2, 4), np.float32)
        for i in sorted(range(S.n_parts), key=lambda i: S.ct[i][1]):
            is_far, x, y, sc, ang, op, _ = _comp_pose(S, i, t)
            if is_far and op > 0.003:
                anim.place(far, _comp_sprite(S, i), [(x / 2, y / 2, sc / 2, ang, op)])
        far = cv2.GaussianBlur(far, (0, 0), 1.1)
        far = cv2.resize(far, (W, H), interpolation=cv2.INTER_LINEAR)
        img *= (1.0 - far[..., 3:4])
        img += far[..., :3]

    # Platine + Lichtebene (Wellenkämme, Impulse, Funken)
    img += S.board * (1.0 + 0.25 * pulse)
    bolts = _bolt_list(S, B)
    light = np.zeros((H, W, 3), np.uint8)
    _crests(light, S, t, pulse)
    _pulses(light, S, B)
    _sparks(light, S, bolts)
    img += light.astype(np.float32) * (1.0 / 255.0)
    dust, orbs = _dust(t, S, pulse)
    img += dust[..., None] * (0.6 * S.pal["white"] + 0.4 * S.pal["a"])[None, None]
    img += orbs[..., None] * (0.5 * S.pal["a"] + 0.5 * S.pal["b"])[None, None]

    # nahe Bauteile
    for i in range(S.n_parts):
        if (i % 3) == 2:
            _, _, _, _, _, op, spd = _comp_pose(S, i, t)
            if op <= 0.003:
                continue

            def pose(fx, i=i):
                _, xx, yy, s, a, o, _ = _comp_pose(S, i, fx / LOOP)
                return (xx, yy, s, a, o)
            anim.place(img, _comp_sprite(S, i), anim.subposes(pose, f, spd, shutter=0.8))

    _chip(img, S, t, pulse)
    flash = _bolts(img, S, bolts, f)
    if bolts and bi % 4 == 0 and bp < 0.3:
        img += (0.018 * (1 - bp / 0.3) * S.bolts_amt) * S.pal["a"][None, None]

    if S.glow > 0:
        small = cv2.resize(img, (480, 270), interpolation=cv2.INTER_AREA)
        img += anim.bloom(small, 0.25 + 1.4 * S.glow)

    ph = (t * SHEEN_CYC) % 1.0
    sheen = None
    if ph < 0.14 and S.text.title is not None:
        y0, x0, rgba = S.text.patches[S.text.title]
        pos = x0 - 250 + (ph / 0.14) * (rgba.shape[1] + 500)
        sheen = (0.55 * math.sin(math.pi * ph / 0.14), pos, S.pal["white"])
    S.text.composite(img, t, sheen)

    img *= S.vign
    return np.ascontiguousarray(anim.finish(img, S.lut, fm, 0.013, S.seed))


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [
        ("Taktschlag mit Blitzen", (fb(32) + 2) % LOOP),
        ("Impulse unterwegs", (fb(48) + 6) % LOOP),
        ("Zwischen den Schlägen", (fb(61) + 9) % LOOP),
        ("Spät", (3 * LOOP) // 4),
    ]
