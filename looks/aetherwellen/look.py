# -*- coding: utf-8 -*-
"""
Look „Ätherwellen“ für Mix-Studio
=================================
Ein altes Kathedralen-Röhrenradio spielt im Takt: Der Lautsprecher glüht auf,
Schallringe laufen hinaus, und auf jedem Schlag (und manchem Achtel) fliegen
goldene Noten aus dem Stoff. Dahinter treiben alte Radios durch den Äther,
Notenlinien wehen wie Seidenbänder, und ein ruhiges Farbenspiel aus zwei bis
drei Tönen fließt im Hintergrund.

Schnittstelle: NAME, BEAT_SYNC, LOOP, REGLER, setup(), render(f, state),
preview_frames(). Einstellungen nur über os.environ.
"""
import importlib.util
import math
import os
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
    modname = "look_aetherwellen_" + name
    if modname in sys.modules:
        return sys.modules[modname]
    spec = importlib.util.spec_from_file_location(modname, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[modname] = mod
    spec.loader.exec_module(mod)
    return mod


anim = _load("anim")
sprites = _load("sprites")
TAU = anim.TAU
W, H = anim.W, anim.H


def _num(key, default):
    try:
        return float(os.environ.get(key, default))
    except (TypeError, ValueError):
        return float(default)


# ------------------------------------------------------------- Schnittstelle
NAME = "Ätherwellen"
BEAT_SYNC = True

BPM = _num("BPM", 145.0) or 145.0
BARS = max(1, int(round(_num("BARS", 29))))
# OFFSET in Frames: Frame-Verschiebung aufs Beat-Raster. render(f) selbst
# wendet sie NICHT an (Taktschlag 1 liegt auf Frame 0);
# Mix-Studio bzw. der Aufrufer verschiebt mit render(f + OFFSET).
OFFSET = int(round(_num("OFFSET", 0)))
NB = BARS * 4                          # Schläge pro Loop (ganzzahlig -> nahtlos)
LOOP = int(round(BARS * 4 * 60 / BPM * 30))
LOOP_SEC = LOOP / 30.0


def _cyc(period_sec):
    """Ganze Zyklen pro Loop, möglichst nah an der gewünschten Periode."""
    return max(1, int(round(LOOP_SEC / period_sec)))


BG_CYC = _cyc(48)       # Farbschleier
STAFF_CYC = _cyc(24)    # Notenlinien-Bänder
DRIFT_CYC = _cyc(48)    # aufsteigende Hintergrundnoten
SWAY_CYC = max(1, int(round(NB / 8)))  # Radio wiegt sich ca. alle 2 Takte
SHEEN_CYC = _cyc(24)    # Glanz über dem Titel
NEEDLE_CYC = 1          # Skalenzeiger sucht einmal pro Loop den Sender

PALETTES = {
    "Bernstein": dict(bg=(0.016, 0.012, 0.022), a=(1.00, 0.60, 0.24), b=(0.06, 0.40, 0.46), c=(0.55, 0.18, 0.34),
                      gold=(1.00, 0.80, 0.46), cream=(1.00, 0.94, 0.82), wood=(0.20, 0.10, 0.05),
                      light=(1.00, 0.64, 0.28), dial=(1.00, 0.78, 0.40)),
    "Mitternacht": dict(bg=(0.008, 0.014, 0.032), a=(0.30, 0.60, 1.00), b=(0.48, 0.26, 0.90), c=(0.10, 0.70, 0.80),
                        gold=(0.92, 0.85, 0.68), cream=(0.94, 0.97, 1.00), wood=(0.10, 0.08, 0.12),
                        light=(0.55, 0.78, 1.00), dial=(0.80, 0.92, 1.00)),
    "Bordeaux": dict(bg=(0.024, 0.008, 0.014), a=(0.95, 0.34, 0.40), b=(0.42, 0.07, 0.28), c=(0.95, 0.68, 0.48),
                     gold=(1.00, 0.82, 0.62), cream=(1.00, 0.92, 0.88), wood=(0.18, 0.05, 0.06),
                     light=(1.00, 0.55, 0.45), dial=(1.00, 0.80, 0.62)),
    "Smaragd": dict(bg=(0.006, 0.020, 0.016), a=(0.16, 0.82, 0.56), b=(0.04, 0.32, 0.44), c=(0.95, 0.74, 0.34),
                    gold=(0.98, 0.84, 0.50), cream=(0.94, 1.00, 0.92), wood=(0.07, 0.11, 0.08),
                    light=(0.55, 1.00, 0.72), dial=(0.95, 0.90, 0.55)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Bernstein"},
    {"key": "SEED", "label": "Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 55},
    {"key": "SCHLEIER", "label": "Farbenspiel", "min": 0, "max": 100, "default": 60},
    {"key": "NOTEN", "label": "Noten", "min": 0, "max": 100, "default": 60},
    {"key": "RADIOS", "label": "Flug-Radios", "min": 0, "max": 100, "default": 50},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

# Bühne
RADIO_K = 1.10              # Größe des Hauptradios
RADIO_X, RADIO_FLOOR = 960, 878
NOTE_LIFE = 9.0             # Lebensdauer der Beat-Noten in Schlägen


def _regler(key):
    for r in REGLER:
        if r["key"] == key:
            if "choices" in r:
                v = os.environ.get(key, r["default"])
                return v if v in r["choices"] else r["default"]
            v = _num(key, r["default"])
            return int(min(r["max"], max(r["min"], round(v))))
    raise KeyError(key)


# --------------------------------------------------------------- Sprites/Cache
def _sprite_set(pal_name, seed):
    folder = os.path.join(CACHE, "seed_%d" % seed)          # nach Seed getrennt
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "sprites_%s_v%d.npz" % (pal_name, CACHE_VERSION))
    if os.path.exists(path):
        try:
            z = np.load(path)
            n_r = int(z["n_radios"]); n_n = int(z["n_notes"])
            return {
                "main": z["main"], "emit_g": z["emit_g"], "emit_d": z["emit_d"],
                "meta": z["meta"],
                "radios": [z["r%d" % i] for i in range(n_r)],
                "notes": [z["n%d" % i] for i in range(n_n)],
            }
        except Exception:
            pass  # kaputt/halb geschrieben -> neu bauen
    pal = PALETTES[pal_name]
    c = sprites.cathedral(RADIO_K, pal, seed)
    radios = sprites.flying_radios(pal, seed)
    notes = sprites.notes(pal)
    meta = np.array([*c["speaker"], *c["dial"], c["bottom"]], np.float32)
    data = {"main": c["rgba"], "emit_g": c["emit_g"], "emit_d": c["emit_d"], "meta": meta,
            "n_radios": len(radios), "n_notes": len(notes)}
    data.update({"r%d" % i: r for i, r in enumerate(radios)})
    data.update({"n%d" % i: n for i, n in enumerate(notes)})
    tmp = path + ".%d.tmp.npz" % os.getpid()
    np.savez(tmp, **data)
    os.replace(tmp, path)   # atomar – parallele Prozesse stören sich nicht
    return {"main": c["rgba"], "emit_g": c["emit_g"], "emit_d": c["emit_d"], "meta": meta,
            "radios": radios, "notes": notes}


# ------------------------------------------------------------------- Text
def _text_layer(pal):
    title = os.environ.get("TITLE", "Ätherwellen").strip()
    sub = os.environ.get("SUB", "Ein Mix aus dem Äther").strip()
    date = os.environ.get("DATE", "").strip()
    cream, gold = pal["cream"], pal["gold"]
    tl = anim.TextLayer()

    y = 62
    if title:
        size = 96
        while True:
            font = ImageFont.truetype(os.path.join(FONTS, "Cinzel-SemiBold.ttf"), size)
            track = 0.22 if size >= 60 else 0.14
            m = anim.tracked_mask(title.upper(), font, size * track)
            if m.shape[1] <= 1560 or size <= 34:
                break
            size -= 2
        tl.title = tl.add(m, (W - m.shape[1]) / 2, y, cream, gold, 0.97, glow=0.40, glow_col=gold)
        y += m.shape[0]
    tl.ornament(W / 2, y + 26, 165, gold, 0.75)
    y += 52
    if sub:
        font = ImageFont.truetype(os.path.join(FONTS, "CormorantGaramond-MediumItalic.ttf"), 42)
        m = anim.tracked_mask(sub, font, 2.5)
        tl.add(m, (W - m.shape[1]) / 2, y, cream, cream, 0.82, glow=0.18, glow_col=gold)

    foot = ImageFont.truetype(os.path.join(FONTS, "CormorantGaramond-SemiBold.ttf"), 36)
    artist = os.environ.get("ARTIST", "dj funghi").strip()
    if artist:
        m = anim.tracked_mask(artist, foot, 36 * 0.30)  # Ränder 46 px
        tl.add(m, 46, H - 46 - m.shape[0], cream, gold, 0.88, glow=0.20, glow_col=gold)
    if date:
        m = anim.tracked_mask(date, foot, 36 * 0.22)
        tl.add(m, W - 46 - m.shape[1], H - 46 - m.shape[0], cream, gold, 0.88, glow=0.20, glow_col=gold)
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
    S.veil = _regler("SCHLEIER") / 100.0
    S.notes_amt = _regler("NOTEN") / 100.0
    S.radios_amt = _regler("RADIOS") / 100.0
    S.puls = _regler("PULS") / 100.0
    S.beat0 = 0.0   # Taktschlag 1 auf Frame 0 (OFFSET verschiebt der Aufrufer, s. o.)

    sp = _sprite_set(pal_name, seed)
    S.main = sp["main"]
    S.emit_g, S.emit_d = sp["emit_g"], sp["emit_d"]
    spk_x, spk_y, dcx, dcy, drad, bottom = [float(v) for v in sp["meta"]]
    S.anchor = (S.main.shape[1] / 2.0, bottom)
    top = RADIO_FLOOR - bottom
    S.left = RADIO_X - S.main.shape[1] / 2.0
    S.speaker = (S.left + spk_x, top + spk_y)
    S.dial = (dcx, dcy, drad)
    S.radios = [anim.Sprite(r) for r in sp["radios"]]
    S.notes = [anim.Sprite(n) for n in sp["notes"]]

    # Freiräumen hinter Titel, Radio und Fußzeile (in 480x270)
    yy, xx = np.mgrid[0:270, 0:480].astype(np.float32)
    u, v = xx / 480.0, yy / 270.0
    clear = np.maximum.reduce([
        np.exp(-(((u - 0.5) / 0.30) ** 2 + ((v - 0.14) / 0.11) ** 2)),
        np.exp(-(((u - 0.5) / 0.16) ** 2 + ((v - 0.57) / 0.30) ** 2)) * 0.85,
        np.exp(-(((u - 0.09) / 0.10) ** 2 + ((v - 0.93) / 0.06) ** 2)) * 0.7,
        np.exp(-(((u - 0.91) / 0.10) ** 2 + ((v - 0.93) / 0.06) ** 2)) * 0.7,
    ])
    S.veils = anim.Veils(pal, seed, BG_CYC, 0.35 + 1.3 * S.veil, clear,
                         (RADIO_X / W, (RADIO_FLOOR + 6) / H))

    S.text = _text_layer(pal)
    S.vign = anim.vignette(0.62)
    S.lut = anim.make_lut()

    # Zufallstabellen (fest pro Seed -> jedes Bild unabhängig berechenbar)
    S.slots = anim.table(seed * 31 + 1, NB * 2, 12)        # Beat-Noten
    S.amb = anim.table(seed * 31 + 2, 48, 12)               # treibende Noten
    S.rad = anim.table(seed * 31 + 3, 12, 12)               # Flug-Radios
    S.dust = anim.table(seed * 31 + 4, 320, 8)              # Staub/Funken
    S.orbs = anim.table(seed * 31 + 5, 22, 8)               # Bokeh
    S.staff = anim.table(seed * 31 + 6, 2, 12)              # Notenlinien
    xs = np.linspace(-60, W + 60, 121, dtype=np.float32)
    S.staff_x = xs
    S.staff_fade = (anim.smoothstep(0, 0.22, xs / W) * anim.smoothstep(0, 0.22, 1 - xs / W)).astype(np.float32)
    S.n_amb = int(round(4 + 26 * S.notes_amt))
    S.n_rad = int(round(10 * S.radios_amt))
    return S


# ------------------------------------------------------------- Bewegungen
def _title_fade(x, y, floor=0.0):
    """Blendet Objekte vor dem Titelbereich weich aus (Titel bleibt frei)."""
    fx = math.exp(-((x - W / 2) / 720.0) ** 6)
    v = 1.0 - fx * (1.0 - anim.sstep(250, 380, y))
    # Fußzeile (ARTIST links, Datum rechts)
    side = max(1.0 - anim.sstep(380, 520, x), anim.sstep(W - 520, W - 380, x))
    v *= 1.0 - side * anim.sstep(890, 960, y)
    return floor + (1.0 - floor) * v


def _beat(f, S):
    return f * NB / LOOP - S.beat0


def _beat_note_pose(S, j, birth, fx):
    P = S.slots[j]
    age = _beat(fx, S) - birth
    side = -1.0 if P[1] < 0.5 else 1.0
    tau = 1.1 + 0.9 * P[4]
    D = 330 + 520 * P[3]
    dist = D * (1 - math.exp(-age / tau)) + 24 * age
    e = math.radians(6 + 52 * P[2]) + (P[5] - 0.5) * 0.12 * age
    x = S.speaker[0] + (P[11] - 0.5) * 130 + side * dist * math.cos(e)
    y = S.speaker[1] + (P[6] - 0.5) * 60 - dist * math.sin(e) - 7 * age
    y += 10 * math.sin(TAU * age / 3.5 + P[6] * TAU)
    sc = (0.36 + 0.26 * P[7]) * (0.22 + 0.78 * (1 - math.exp(-age / 0.45)))
    ang = (P[8] - 0.5) * 40 + 14 * math.sin(TAU * age / 4 + P[9] * TAU) - side * 2.5 * age
    op = anim.sstep(0, 0.22, age) * (1 - anim.sstep(0.55 * NOTE_LIFE, NOTE_LIFE, age))
    op *= _title_fade(x, y)
    return (x, y, sc, ang, op)


def _beat_notes(img, f, S):
    if S.notes_amt <= 0:
        return
    B = _beat(f, S)
    bi = math.floor(B)
    p_on = min(1.0, 0.20 + 0.95 * S.notes_amt)
    p_off = 0.55 * S.notes_amt
    bpf = NB / LOOP
    items = []
    for bb in range(bi - int(NOTE_LIFE) - 1, bi + 1):
        for half in (0, 1):
            birth = bb + 0.5 * half
            age = B - birth
            if not (0 <= age < NOTE_LIFE):
                continue
            j = (bb % NB) * 2 + half
            P = S.slots[j]
            if P[0] >= (p_on if half == 0 else p_off):
                continue
            tau = 1.1 + 0.9 * P[4]
            D = 330 + 520 * P[3]
            speed = (D / tau * math.exp(-age / tau) + 24) * bpf
            items.append((age, j, birth, speed))
    # ältere (weiter weg) zuerst, frische Noten liegen oben
    for age, j, birth, speed in sorted(items, key=lambda it: -it[0]):
        spr = S.notes[int(S.slots[j][10] * len(S.notes)) % len(S.notes)]
        poses = anim.subposes(lambda fx: _beat_note_pose(S, j, birth, fx), f, speed)
        anim.place(img, spr, poses)


def _radio_pose(S, i, t):
    R = S.rad[i]
    z = R[1]
    is_far = (i % 3) != 2
    direction = 1.0 if R[2] < 0.5 else -1.0
    nc = _cyc(48 if is_far else 24)
    margin = 260
    u = (t * nc + R[3]) % 1.0
    x = -margin + u * (W + 2 * margin) if direction > 0 else W + margin - u * (W + 2 * margin)
    band = R[6] < 0.5
    y = (180 + 230 * R[4]) if band else (650 + 280 * R[4])
    bc = 2 + int(R[5] * 3)
    y += 38 * math.sin(TAU * (t * bc + R[9]))
    spin = (-1, 0, 0, 1)[int(R[7] * 4) % 4]
    wc = 2 + int(R[8] * 4)
    ang = spin * 360.0 * (t * nc) + (R[10] - 0.5) * 40 + 11 * math.sin(TAU * (t * wc + R[11]))
    if is_far:
        scale, op = 0.48 + 0.30 * z, 0.80
        op *= _title_fade(x, y, 0.35)
    else:
        scale, op = 0.78 + 0.30 * z, 0.95
        op *= _title_fade(x, y, 0.0)
    speed_pf = (W + 2 * margin) * nc / LOOP
    return is_far, x, y, scale, ang, op, speed_pf


def _lines(f, t, S, B, pulse):
    """Notenlinien-Bänder (Gold) und Schallringe (Licht) in eine uint8-Ebene."""
    canvas = np.zeros((H, W, 3), np.uint8)
    gold = S.pal["gold"]
    light = S.pal["light"]
    xs = S.staff_x
    for s in range(2):
        P = S.staff[s]
        y0 = 335 + 470 * s + (P[0] - 0.5) * 40
        d = 1.0 if P[1] < 0.5 else -1.0
        lam1, lam2, lam3 = 1700 + 900 * P[2], 650 + 400 * P[3], 900 + 700 * P[4]
        A1, A2 = 60 + 50 * P[5], 18 + 14 * P[6]
        yc = (y0 + A1 * np.sin(TAU * (xs / lam1 + d * STAFF_CYC * t) + P[7] * TAU)
              + A2 * np.sin(TAU * (xs / lam2 - STAFF_CYC * t) + P[8] * TAU))
        gap = 10.5 * (0.30 + 0.70 * np.abs(np.cos(TAU * (xs / lam3 + d * STAFF_CYC * t) + P[9] * TAU)))
        bright = 0.42 + 0.18 * np.abs(np.cos(TAU * (xs / lam3 + d * STAFF_CYC * t) + P[9] * TAU))
        for k in range(-2, 3):
            ys = yc + k * gap
            pts = np.stack([xs, ys], 1) * 16.0
            pts = pts.astype(np.int32)
            for n in range(len(xs) - 1):
                a = S.staff_fade[n] * bright[n] * (1.0 if k else 1.15)
                if a < 0.01:
                    continue
                col = tuple(float(c) for c in (np.clip(gold * a, 0, 1) * 255))
                cv2.line(canvas, tuple(pts[n]), tuple(pts[n + 1]), col, 1, cv2.LINE_AA, 4)
    # Schallringe pro Schlag
    bi = math.floor(B)
    cx, cy = S.speaker
    for bb in range(bi - 3, bi + 1):
        age = B - bb
        if not (0 <= age < 3.2):
            continue
        acc = 1.0 if bb % 4 == 0 else 0.55
        r = 175 + 360 * (age ** 0.8)
        a = (1 - age / 3.2) ** 2 * acc * (0.55 + 0.6 * S.puls)
        col = tuple(float(c) for c in (np.clip(light * a, 0, 1) * 255))
        cv2.ellipse(canvas, (int(cx * 16), int(cy * 16)), (int(r * 16), int(r * 0.90 * 16)),
                    0, 0, 360, col, 2, cv2.LINE_AA, 4)
        if age > 0.25:
            r2 = r - 26
            col2 = tuple(c * 0.45 for c in col)
            cv2.ellipse(canvas, (int(cx * 16), int(cy * 16)), (int(r2 * 16), int(r2 * 0.90 * 16)),
                        0, 0, 360, col2, 1, cv2.LINE_AA, 4)
    return canvas


def _dust(t, S, pulse):
    D = S.dust
    n = len(D)
    cxs = np.where(D[:, 2] < 0.5, 0, np.where(D[:, 2] < 0.75, 1, -1)).astype(np.float32)
    cys = (D[:, 3] < 0.6).astype(np.float32)
    k1 = 1 + (D[:, 5] * 3).astype(np.int32)
    x = (D[:, 0] * W + t * W * cxs * DRIFT_CYC + 28 * np.sin(TAU * (t * k1 + D[:, 6]))) % W
    y = (D[:, 1] * H - t * H * cys * DRIFT_CYC + 28 * np.cos(TAU * (t * k1 + D[:, 7]))) % H
    tw = 3 + (D[:, 4] * 11).astype(np.int32)
    twinkle = 0.5 + 0.5 * np.sin(TAU * (t * tw + D[:, 6] * 3.1))
    b = (0.25 + 0.75 * D[:, 4] ** 3) * twinkle ** 2 * (0.7 + 0.8 * pulse)
    canvas = np.zeros((H, W), np.float32)
    np.add.at(canvas, (y.astype(np.int32) % H, x.astype(np.int32) % W), b * 2.2)
    canvas = cv2.GaussianBlur(canvas, (0, 0), 0.85)
    # weiche Bokeh-Kugeln
    O = S.orbs
    ox = (O[:, 0] * 480 + 20 * np.sin(TAU * (t * (1 + (O[:, 2] * 2).astype(np.int32)) + O[:, 3]))) % 480
    oy = (O[:, 1] * 270 - t * 270 * DRIFT_CYC * (O[:, 4] < 0.5) + 14 * np.cos(TAU * (t + O[:, 5]))) % 270
    ob = (0.4 + 0.6 * O[:, 6]) * (0.6 + 0.4 * np.sin(TAU * (t * (2 + (O[:, 7] * 3).astype(np.int32)) + O[:, 5])))
    small = np.zeros((270, 480), np.float32)
    np.add.at(small, (oy.astype(np.int32) % 270, ox.astype(np.int32) % 480), ob * 1.0)
    small = cv2.GaussianBlur(small, (0, 0), 2.6) * 9.0
    canvas += cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR) * 0.35
    return canvas


def _main_radio(img, t, S, pulse):
    spr = S.main.copy()
    ig = 0.62 + 0.75 * pulse + 0.04 * math.sin(TAU * 23 * t)
    idl = 0.92 + 0.06 * math.sin(TAU * 37 * t) + 0.25 * pulse
    spr[..., :3] += S.emit_g * ig + S.emit_d * idl
    # Skalenzeiger sucht langsam den Sender
    dcx, dcy, drad = S.dial
    a = math.radians(196 + 148 * (0.5 - 0.5 * math.cos(TAU * NEEDLE_CYC * t)))
    p0 = (int(dcx * 16), int(dcy * 16))
    p1 = (int((dcx + drad * math.cos(a)) * 16), int((dcy + drad * math.sin(a)) * 16))
    nc = S.pal["wood"] * 0.4
    cv2.line(spr, p0, p1, (float(nc[0]), float(nc[1]), float(nc[2]), 1.0), 3, cv2.LINE_AA, 4)
    sprite = anim.Sprite.__new__(anim.Sprite)
    sprite.levels = [spr]
    s = 1.0 + 0.030 * pulse
    ang = 0.9 * math.sin(TAU * SWAY_CYC * t)
    anim.place(img, sprite, [(RADIO_X, RADIO_FLOOR, s, ang, 1.0)], anchor=S.anchor)


# ------------------------------------------------------------------ render
def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B = _beat(f, S)
    bi = math.floor(B)
    bp = B - bi
    accent = 1.0 if bi % 4 == 0 else 0.65
    env = (1 - math.exp(-bp * 28)) * math.exp(-bp * 4.2) * accent
    pulse = env * S.puls

    img = S.veils(t, pulse)

    # Ferne Ebene (halbe Auflösung, unscharf = Tiefe)
    far = np.zeros((H // 2, W // 2, 4), np.float32)
    for i in sorted(range(S.n_rad), key=lambda i: S.rad[i][1]):
        if (i % 3) != 2:
            is_far, x, y, sc, ang, op, _ = _radio_pose(S, i, t)
            spr = S.radios[int(S.rad[i][0] * len(S.radios)) % len(S.radios)]
            anim.place(far, spr, [(x / 2, y / 2, sc / 2, ang, op)])
    for i in range(S.n_amb):
        if S.amb[i][0] < 0.6:
            _one_ambient(far, None, t, S, i)
    far = cv2.GaussianBlur(far, (0, 0), 1.0)
    far = cv2.resize(far, (W, H), interpolation=cv2.INTER_LINEAR)
    img *= (1.0 - far[..., 3:4])
    img += far[..., :3]

    # Staub, Notenlinien, Schallringe
    dust = _dust(t, S, pulse)
    lines = _lines(f, t, S, B, pulse)
    img += lines.astype(np.float32) * (1.0 / 255.0)
    img += dust[..., None] * (0.55 * S.pal["cream"] + 0.45 * S.pal["gold"])[None, None, :]

    # nahe Flug-Radios (hinter dem Hauptradio)
    for i in sorted(range(S.n_rad), key=lambda i: S.rad[i][1]):
        if (i % 3) == 2:
            _, _, _, _, _, _, spd = _radio_pose(S, i, t)
            spr = S.radios[int(S.rad[i][0] * len(S.radios)) % len(S.radios)]

            def pose(fx, i=i):
                _, xx, yy, s, a, o, _ = _radio_pose(S, i, fx / LOOP)
                return (xx, yy, s, a, o)
            anim.place(img, spr, anim.subposes(pose, f, spd, shutter=0.8))
    for i in range(S.n_amb):
        if S.amb[i][0] >= 0.6:
            _one_ambient(None, img, t, S, i)

    _main_radio(img, t, S, pulse)
    _beat_notes(img, f, S)

    # Glow
    if S.glow > 0:
        small = cv2.resize(img, (480, 270), interpolation=cv2.INTER_AREA)
        img += anim.bloom(small, 0.25 + 1.5 * S.glow)

    # Text mit Glanzlauf
    ph = (t * SHEEN_CYC) % 1.0
    sheen = None
    if ph < 0.14 and S.text.title is not None:
        y0, x0, rgba = S.text.patches[S.text.title]
        pos = x0 - 250 + (ph / 0.14) * (rgba.shape[1] + 500)
        sheen = (0.55 * math.sin(math.pi * ph / 0.14), pos, S.pal["cream"])
    S.text.composite(img, t, sheen)

    img *= S.vign
    return np.ascontiguousarray(anim.finish(img, S.lut, fm, 0.013, S.seed))


def _one_ambient(far, img, t, S, i):
    A = S.amb[i]
    z = A[0]
    is_far = z < 0.6
    rc = DRIFT_CYC * (1 if is_far else 2)
    sc1 = 1 + int(A[4] * 3)
    sc2 = 1 + int(A[7] * 3)
    y = (1 - ((t * rc + A[1]) % 1.0)) * (H + 320) - 160
    x = A[2] * W + 70 * math.sin(TAU * (t * sc1 + A[3]))
    if is_far:
        scale = 0.16 + 0.22 * z
        op = 0.40 + 0.35 * z
    else:
        scale = 0.30 + 0.18 * z
        op = 0.55 + 0.25 * z
        op *= 1 - 0.65 * math.exp(-((x - RADIO_X) / 280.0) ** 2)
        op *= _title_fade(x, y)
    op *= anim.sstep(-80, 300, y) * (1 - anim.sstep(H - 120, H + 120, y))
    if not is_far:
        op *= _title_fade(x, y) if abs(x - RADIO_X) > 500 else 1.0
    else:
        op *= _title_fade(x, y, 0.25)
    if op <= 0.003:
        return
    ang = (A[5] - 0.5) * 50 + 18 * math.sin(TAU * (t * sc2 + A[6]))
    spr = S.notes[int(A[8] * len(S.notes)) % len(S.notes)]
    if is_far:
        anim.place(far, spr, [(x / 2, y / 2, scale / 2, ang, op)])
    else:
        anim.place(img, spr, [(x, y, scale, ang, op)])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [
        ("Taktschlag", (fb(32) + 2) % LOOP),
        ("Zwischen den Schlägen", (fb(49) + 7) % LOOP),
        ("Mitte", LOOP // 2),
        ("Spät", (3 * LOOP) // 4),
    ]
