# -*- coding: utf-8 -*-
"""
Mandala – Schichten aus goldener Geometrie (je Schicht n-zählig symmetrisch).
`anim` wird von look.py vor dem Laden eingesetzt.
"""
import math

import cv2
import numpy as np

TAU = 2 * math.pi


def _petal(cx, cy, a, r0, r1, half, n=24):
    """Spitzes Blütenblatt von Radius r0 bis r1, Breite half (Bogenmaß)."""
    left, right = [], []
    for u in np.linspace(0, 1, n):
        w = half * math.sin(math.pi * u) ** 0.8
        r = r0 + (r1 - r0) * u
        left.append((cx + math.cos(a - w) * r, cy + math.sin(a - w) * r))
        right.append((cx + math.cos(a + w) * r, cy + math.sin(a + w) * r))
    return left + right[::-1]


def _circle(d, cv, cx, cy, r, w=1.6, fill=None):
    if fill is not None:
        d.ellipse(cv.box(cx - r, cy - r, cx + r, cy + r), fill=fill)
    else:
        d.ellipse(cv.box(cx - r, cy - r, cx + r, cy + r), outline=255, width=cv.r(w))


def _finish(cv, line, fill, pal, seed, fill_k=0.55):
    A = anim
    X, Y = cv.coords()
    c = cv.W / 2
    rr = np.hypot(X - c, Y - c) / c
    gold = np.asarray(pal["gold"], np.float32)
    shine = np.asarray(pal["shine"], np.float32)
    acc = np.asarray(pal["accent"], np.float32)
    metal = gold[None, None] * (0.70 + 0.30 * np.sin(X * 0.02 - Y * 0.015))[..., None] + \
        shine[None, None] * (0.25 * np.clip(np.sin((X + Y) * 0.01), 0, 1) ** 6)[..., None]
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    A.over(out, A.layer(fill * fill_k, acc[None, None] * (0.55 + 0.45 * (1 - rr))[..., None]))
    A.over(out, A.layer(line, metal))
    emit = gold[None, None] * (line * 0.18)[..., None] + acc[None, None] * (fill * 0.20)[..., None]
    return out.astype(np.float32), emit.astype(np.float32)


def layers(pal, seed, R):
    """Liefert Liste von (rgba, emit, n_sym) – innen nach außen – plus statische Hilfskreise."""
    A = anim
    rng = np.random.default_rng(seed)
    size = 2 * R + 40
    c = size / 2
    out = []

    # L0 Kern: 8 Blätter + Juwel
    cv = A.Canvas(size, size)
    ml, dl = cv.mask()
    mf, df = cv.mask()
    n = 8
    for k in range(n):
        a = k * TAU / n
        p = _petal(c, c, a, 14, R * 0.19, 0.30)
        df.polygon(cv.pts(p), fill=255)
        dl.line(cv.pts(p + [p[0]]), fill=255, width=cv.r(2.0))
    _circle(df, cv, c, c, R * 0.05, fill=255)
    _circle(dl, cv, c, c, R * 0.05, 2.0)
    _circle(dl, cv, c, c, R * 0.21, 2.2)
    out.append(_finish(cv, cv.done(ml), cv.done(mf), pal, seed, 0.8) + (n,))

    # L1: 12 Spitzblätter (Doppellinie) + Punkte
    cv = A.Canvas(size, size)
    ml, dl = cv.mask()
    mf, df = cv.mask()
    n = 12
    for k in range(n):
        a = k * TAU / n
        p = _petal(c, c, a, R * 0.22, R * 0.41, 0.17)
        dl.line(cv.pts(p + [p[0]]), fill=255, width=cv.r(2.0))
        p2 = _petal(c, c, a, R * 0.25, R * 0.35, 0.10)
        df.polygon(cv.pts(p2), fill=255)
        b = a + TAU / n / 2
        x, y = c + math.cos(b) * R * 0.31, c + math.sin(b) * R * 0.31
        _circle(df, cv, x, y, 4.5, fill=255)
        _circle(dl, cv, x, y, 7.5, 1.6)
    _circle(dl, cv, c, c, R * 0.42, 2.0)
    out.append(_finish(cv, cv.done(ml), cv.done(mf), pal, seed) + (n,))

    # L2: 16 Lotusbögen (gefüllt) mit Spitzenperlen
    cv = A.Canvas(size, size)
    ml, dl = cv.mask()
    mf, df = cv.mask()
    n = 16
    for k in range(n):
        a = k * TAU / n
        p = _petal(c, c, a, R * 0.43, R * 0.645, 0.125)
        df.polygon(cv.pts(p), fill=255)
        dl.line(cv.pts(p + [p[0]]), fill=255, width=cv.r(2.2))
        inner = _petal(c, c, a, R * 0.47, R * 0.59, 0.06)
        dl.line(cv.pts(inner + [inner[0]]), fill=255, width=cv.r(1.4))
        x, y = c + math.cos(a) * R * 0.655, c + math.sin(a) * R * 0.655
        _circle(df, cv, x, y, 5, fill=255)
    _circle(dl, cv, c, c, R * 0.44, 1.6)
    out.append(_finish(cv, cv.done(ml), cv.done(mf), pal, seed, 0.5) + (n,))

    # L3: Zackenband + 24 Strahlen
    cv = A.Canvas(size, size)
    ml, dl = cv.mask()
    mf, df = cv.mask()
    n = 24
    r0, r1 = R * 0.69, R * 0.79
    zz = []
    for k in range(n * 2 + 1):
        a = k * TAU / (n * 2)
        r = r1 if k % 2 == 0 else r0
        zz.append((c + math.cos(a) * r, c + math.sin(a) * r))
    dl.line(cv.pts(zz), fill=255, width=cv.r(2.0), joint="curve")
    for k in range(n):
        a = k * TAU / n
        tri = [(c + math.cos(a) * r1, c + math.sin(a) * r1),
               (c + math.cos(a - TAU / n / 2) * r0, c + math.sin(a - TAU / n / 2) * r0),
               (c + math.cos(a + TAU / n / 2) * r0, c + math.sin(a + TAU / n / 2) * r0)]
        if k % 2 == 0:
            df.polygon(cv.pts(tri), fill=255)
        b = a + TAU / n / 2
        dl.line([cv.p(c + math.cos(b) * R * 0.80, c + math.sin(b) * R * 0.80),
                 cv.p(c + math.cos(b) * R * 0.86, c + math.sin(b) * R * 0.86)], fill=255, width=cv.r(1.6))
    _circle(dl, cv, c, c, r0 - 4, 1.6)
    _circle(dl, cv, c, c, r1 + 4, 1.6)
    out.append(_finish(cv, cv.done(ml), cv.done(mf), pal, seed, 0.45) + (n,))

    # L4: 32 Tropfen + 64 Perlen
    cv = A.Canvas(size, size)
    ml, dl = cv.mask()
    mf, df = cv.mask()
    n = 32
    for k in range(n):
        a = k * TAU / n
        p = _petal(c, c, a, R * 0.885, R * 1.0, 0.042)
        dl.line(cv.pts(p + [p[0]]), fill=255, width=cv.r(1.8))
        if k % 2 == 0:
            df.polygon(cv.pts(p), fill=255)
    for k in range(64):
        a = (k + 0.5) * TAU / 64
        x, y = c + math.cos(a) * R * 0.875, c + math.sin(a) * R * 0.875
        _circle(df, cv, x, y, 2.6, fill=255)
    _circle(dl, cv, c, c, R * 0.87, 1.4)
    out.append(_finish(cv, cv.done(ml), cv.done(mf), pal, seed, 0.6) + (n,))
    return out


def flower_of_life(size, r, pal):
    """Feines Blume-des-Lebens-Muster für den Hintergrund (Maske 0..1)."""
    m = np.zeros((size[1], size[0]), np.uint8)
    cx, cy = size[0] / 2, size[1] / 2
    dx, dy = r, r * math.sqrt(3) / 2
    rows = int(size[1] / dy) + 4
    cols = int(size[0] / dx) + 4
    for j in range(-rows // 2, rows // 2 + 1):
        for i in range(-cols // 2, cols // 2 + 1):
            x = cx + i * dx + (j % 2) * dx / 2
            y = cy + j * dy
            cv2.circle(m, (int(x * 16), int(y * 16)), int(r * 16), 255, 1, cv2.LINE_AA, 4)
    return m.astype(np.float32) / 255.0
