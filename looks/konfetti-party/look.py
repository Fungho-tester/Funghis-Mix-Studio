# -*- coding: utf-8 -*-
"""
Look „Konfetti-Party“ für Funghis Mix-Studio
============================================
Party-Stimmung: Auf jedem Taktanfang schießen zwei Konfetti-Kanonen aus den
unteren Ecken bunte Papierschnipsel in die Luft, die flatternd und sich
drehend herabsegeln (Luftwiderstand, Schwerkraft, Taumeln). Dazu steigen
Luftballons auf, weiche Lichtkreise schweben im Hintergrund und von oben
rieselt ständig ein wenig Konfetti. Alles in ganzen Zyklen bzw. ganzen
Takten pro Loop, also nahtlos.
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
PFX = "look_konfetti_party_"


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

NAME = "Konfetti-Party"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

BALLON_CYC = anim.cycles(LOOP, 16)
RIESEL_CYC = anim.cycles(LOOP, 12)
BOKEH_CYC = anim.cycles(LOOP, 40)
SHEEN_CYC = anim.cycles(LOOP, 18)
TAKT_SEK = 4 * 60.0 / BPM


def _c(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


PALETTES = {
    "Geburtstag": dict(bg=("#1b0a2e", "#3a1250", "#6b1f5e"), konfetti=("#ff4fa3", "#ffd23f", "#3ee0e0", "#9b6bff", "#ff8a3d", "#7cf06b"),
                       bokeh=("#ff7ac2", "#ffd76b", "#6be3ff"), text="#fff4fb", glow="#ff6fb8"),
    "Gold & Silber": dict(bg=("#05070f", "#0f1428", "#1e1a30"), konfetti=("#f5c542", "#e8e8ee", "#c9a227", "#b9bcc8", "#fff1b8", "#d4af37"),
                          bokeh=("#ffd77a", "#ffffff", "#c9b37a"), text="#fff7e0", glow="#f5c542"),
    "Regenbogen": dict(bg=("#0a0a1f", "#141436", "#22204a"), konfetti=("#ff3b3b", "#ff9f1c", "#ffe23b", "#3bdb5a", "#3b9bff", "#a64bff"),
                       bokeh=("#ff6b6b", "#6bff9e", "#6bb5ff"), text="#ffffff", glow="#ffd23f"),
    "Pastell": dict(bg=("#2a2340", "#4a3a66", "#7a5a86"), konfetti=("#ffb3c7", "#b8f0d8", "#ffe7a3", "#c9b8ff", "#a8e0ff", "#ffcba8"),
                    bokeh=("#ffd1e0", "#d1fff0", "#e0d1ff"), text="#fffafc", glow="#ffb3d1"),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Geburtstag"},
    {"key": "SEED", "label": "Konfetti-Wurf", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 40},
    {"key": "KONFETTI", "label": "Konfetti-Menge", "min": 0, "max": 100, "default": 65},
    {"key": "BALLONS", "label": "Luftballons", "min": 0, "max": 10, "default": 6},
    {"key": "LICHTER", "label": "Lichtkreise", "min": 0, "max": 100, "default": 60},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 55},
]

N_SCHUSS = 150          # Schnipsel pro Kanone und Takt
LEBEN = 3.0             # Lebensdauer in Takten


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.bg = [_c(c) for c in pal["bg"]]
    S.kc = np.stack([_c(c) for c in pal["konfetti"]])
    S.bk = [_c(c) for c in pal["bokeh"]]
    S.tc, S.gc = _c(pal["text"]), _c(pal["glow"])
    for key in ("GLOW", "KONFETTI", "LICHTER", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    S.n_ballons = int(anim.regler(REGLER, "BALLONS"))
    yy, xx = np.mgrid[0:270, 0:480].astype(np.float32)
    u, v = xx / 480, yy / 270
    g = v[..., None]
    S.grund = S.bg[0] * (1 - g) + S.bg[1] * g
    S.spot = np.exp(-(((u - 0.5) * 1.78) ** 2 / 0.25 + (v - 0.55) ** 2 / 0.20))
    S.zone = anim.zone_map()
    # Tabellen: Schuss je Takt (über alle Takte des Loops), Riesel-Konfetti, Ballons, Lichtkreise
    rng = np.random.default_rng(seed * 31 + 9)
    S.schuss = rng.random((BARS, 2, N_SCHUSS, 7)).astype(np.float32)
    S.riesel = anim.table(seed * 31 + 3, 70, 6)
    S.ballons = anim.table(seed * 31 + 4, 10, 6)
    S.bokeh = anim.table(seed * 31 + 5, 26, 6)
    S.ballon_sprites = []
    for i in range(10):
        S.ballon_sprites.append(anim.Sprite(_ballon(S.kc[(i * 2) % len(S.kc)])))
    tc, gc = tuple(float(x) for x in S.tc), tuple(float(x) for x in S.gc)
    S.text = anim.build_text(FONTS, dict(title="LilitaOne-Regular.ttf", sub="Nunito-LightItalic.ttf", foot="Nunito-Bold.ttf"),
                             dict(top=tc, bot=tuple(0.5 * a + 0.5 * b for a, b in zip(tc, gc)), glow=gc, sub=tc, foot=tc),
                             "Konfetti-Party", "Ein Mix zum Feiern",
                             title_size=104, title_track=0.06, sub_size=42, sub_track=0.04, foot_size=28, foot_track=0.30,
                             title_glow=0.6)
    S.vign = anim.vignette(0.50)
    S.lut = anim.make_lut()
    return S


def _ballon(col):
    """Luftballon (RGBA, vormultipliziert), Knoten unten, Glanzlicht."""
    w, h = 120, 160
    cv = anim.Canvas(w, h, 1.0)
    m, d = cv.mask()
    d.ellipse(cv.box(10, 6, 110, 130), fill=255)
    d.polygon(cv.pts([(52, 126), (68, 126), (60, 138)]), fill=255)
    mask = cv.done(m)
    xx, yy = cv.coords()
    u, v = (xx - 60) / 50, (yy - 68) / 62
    nz = np.sqrt(np.clip(1 - u * u - v * v, 0, 1))
    lam = np.clip(-0.4 * u - 0.5 * v + 0.75 * nz, 0, 1)
    rgb = col[None, None] * (0.35 + 0.75 * lam[..., None])
    glanz = np.exp(-(((u + 0.38) / 0.16) ** 2 + ((v + 0.45) / 0.22) ** 2)) * 0.75
    rgb = rgb + glanz[..., None]
    return np.concatenate([rgb * mask[..., None] * 0.95, mask[..., None] * 0.95], -1).astype(np.float32)


def _schnipsel(img, x, y, w, h, ang, col):
    c, s = math.cos(ang), math.sin(ang)
    pts = np.array([[x + c * w - s * h, y + s * w + c * h], [x - c * w - s * h, y - s * w + c * h],
                    [x - c * w + s * h, y - s * w - c * h], [x + c * w + s * h, y + s * w - c * h]], np.float32)
    cv2.fillConvexPoly(img, (pts * 4).astype(np.int32), col.tolist(), cv2.LINE_8, 2)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    small = S.grund + (S.bg[2] * 0.7 + S.gc * 0.3)[None, None] * (S.spot * (0.35 + 0.15 * pulse))[..., None]
    img = cv2.resize(small.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)

    # weiche Lichtkreise (Bokeh)
    if S.lichter > 0:
        lay = np.zeros((H // 4, W // 4, 3), np.float32)
        for i, (x, y, r, k, p, c) in enumerate(S.bokeh):
            px = (x + 0.04 * math.sin(TAU * (BOKEH_CYC * t * (1 + int(k * 2)) + p))) * W / 4
            py = (0.15 + y * 0.7 + 0.03 * math.cos(TAU * (BOKEH_CYC * t + p))) * H / 4
            rad = 6 + r * 16
            hell = 0.10 + 0.12 * (math.sin(TAU * (t * (2 + int(k * 5)) + p)) * 0.5 + 0.5) + 0.10 * pulse
            cv2.circle(lay, (int(px * 4), int(py * 4)), int(rad * 4), (S.bk[i % 3] * hell).tolist(), -1, cv2.LINE_AA, 2)
        lay = cv2.GaussianBlur(lay, (0, 0), 1.6)
        img += cv2.resize(lay, (W, H), interpolation=cv2.INTER_LINEAR) * S.lichter

    # Luftballons steigen
    for i in range(S.n_ballons):
        x0, sp, ph, wob, gr, _ = S.ballons[i]
        k = 1 + int(sp * 2)
        p = (BALLON_CYC * t * k + ph) % 1.0
        y = H + 200 - p * (H + 420)
        seite = x0 < 0.5
        x = (60 + x0 * 2 * 420) if seite else (W - 60 - (x0 - 0.5) * 2 * 420)
        x += 30 * math.sin(TAU * (p * 3 + wob))
        sc = 0.8 + 0.5 * gr
        spr = S.ballon_sprites[i]
        # Schnur
        pts = [(x + 6 * math.sin(TAU * (p * 6 + j * 0.15 + wob)), y + 62 * sc + j * 14) for j in range(10)]
        cv2.polylines(img, [np.array(pts, np.int32)], False, (0.8, 0.8, 0.85), 1, cv2.LINE_AA)
        anim.place(img, spr, [(x, y, sc, 6 * math.sin(TAU * p * 2), 1.0)])
    # stetig rieselndes Konfetti
    for x, y, k, p, c, s in S.riesel:
        py = ((RIESEL_CYC * t * (1 + int(k * 2)) + p) % 1.0) * (H + 40) - 20
        px = x * W + 26 * math.sin(TAU * (RIESEL_CYC * t * 3 + p) + py * 0.01)
        ang = TAU * (RIESEL_CYC * t * (2 + int(s * 4)) + c)
        col = S.kc[int(c * len(S.kc)) % len(S.kc)] * (0.55 + 0.45 * abs(math.cos(ang * 1.3)))
        _schnipsel(img, px, py, 7, 4 * abs(math.cos(ang)) + 1, ang * 0.5, col * (0.7 * S.konfetti + 0.3))

    # Kanonenschüsse: ein Schuss pro Takt, Schnipsel leben 3 Takte
    if S.konfetti > 0:
        takt = bi // 4
        n = int(N_SCHUSS * S.konfetti)
        for k in range(int(LEBEN) + 1):
            tb = takt - k
            tau = (B / 4.0 - tb) * TAKT_SEK                 # Sekunden seit dem Schuss
            if tau < 0 or tau > LEBEN * TAKT_SEK:
                continue
            tab = S.schuss[tb % BARS]
            for seite in (0, 1):
                d = tab[seite, :n]
                ang = np.radians(34 + d[:, 0] * 30)
                v0 = 1000 + d[:, 1] * 900
                vx, vy = np.cos(ang) * v0 * (1 if seite == 0 else -1), -np.sin(ang) * v0
                kd = 1.0 + d[:, 2] * 0.7                           # Luftwiderstand
                g = 520 + d[:, 3] * 260
                e = (1 - np.exp(-kd * tau)) / kd
                x = (0 if seite == 0 else W) + vx * e + 40 * np.sin(TAU * (tau * (0.6 + d[:, 4]) + d[:, 5]))
                y = H + 20 + (vy + g / kd) * e - g * tau / kd
                spin = TAU * (tau * (1.0 + 2.0 * d[:, 4]) + d[:, 6])
                verblassen = min(1.0, (LEBEN * TAKT_SEK - tau) / (0.6 * TAKT_SEK))
                for j in range(n):
                    if -20 < x[j] < W + 20 and -20 < y[j] < H + 20:
                        col = S.kc[int(d[j, 6] * 97) % len(S.kc)]
                        hell = (0.5 + 0.5 * abs(math.cos(spin[j]))) * verblassen
                        _schnipsel(img, x[j], y[j], 8 + 4 * d[j, 5], 5 * abs(math.cos(spin[j] * 1.3)) + 1, spin[j] * 0.4,
                                   col * hell)
    img *= (1.0 - 0.35 * S.zone)[..., None]
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.tc)


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Konfetti-Schuss", (fb(32) + 8) % LOOP), ("Konfetti fällt", (fb(34) + 6) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
