# -*- coding: utf-8 -*-
"""
Goldene Zwanziger – Art-déco-Fächer, Bogenrahmen, Fächer-Muster, Champagnerschale.
`anim` wird von look.py vor dem Laden eingesetzt.
"""
import math

import cv2
import numpy as np

W, H = 1920, 1080


def gold_grad(h, w, pal, k=1.0):
    gold = np.asarray(pal["gold"], np.float32)
    cream = np.asarray(pal["cream"], np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    s = 0.5 + 0.5 * np.sin(xx * 0.012 + yy * 0.02)
    v = 0.55 + 0.45 * s
    return (gold[None, None] * v[..., None] + cream[None, None] * (0.25 * s ** 4)[..., None]) * k


def fan(pal, R, n_rays, long=True):
    """Halber Strahlenfächer (oben), Mittelpunkt unten-mitte des Sprites."""
    size_w, size_h = 2 * R + 20, R + 20
    cx, cy = size_w / 2, size_h - 6
    m = np.zeros((size_h * 3, size_w * 3), np.uint8)
    hl = np.zeros_like(m)
    for i in range(n_rays):
        a = math.pi + math.pi * (i + 0.5) / n_rays
        if (i % 2 == 0) != long:
            continue
        L = R * (1.0 if long else 0.72)
        half = math.pi / n_rays * 0.36
        p0 = (cx + math.cos(a) * R * 0.30, cy + math.sin(a) * R * 0.30)
        p1 = (cx + math.cos(a - half) * L, cy + math.sin(a - half) * L)
        p2 = (cx + math.cos(a + half) * L, cy + math.sin(a + half) * L)
        tip = (cx + math.cos(a) * (L + R * 0.05), cy + math.sin(a) * (L + R * 0.05))
        poly = np.array([p0, p1, tip, p2], np.float32) * 3
        cv2.fillPoly(m, [poly.astype(np.int32)], 255, cv2.LINE_AA)
        q0 = (np.array(p0) * 3).astype(int)
        q1 = (np.array(tip) * 3).astype(int)
        cv2.line(hl, tuple(q0), tuple(q1), 255, 3, cv2.LINE_AA)
    mask = cv2.resize(m, (size_w, size_h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    hlm = cv2.resize(hl, (size_w, size_h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    yy, xx = np.mgrid[0:size_h, 0:size_w].astype(np.float32)
    rr = np.hypot(xx - cx, yy - cy) / R
    col = gold_grad(size_h, size_w, pal) * (0.30 + 0.42 * rr)[..., None]
    col += np.asarray(pal["cream"], np.float32)[None, None] * (hlm * 0.32)[..., None]
    a = mask * (0.92 if long else 0.85)
    rgba = np.concatenate([col * a[..., None], a[..., None]], -1).astype(np.float32)
    return rgba, (cx, cy)


def medallion(pal, R):
    """Dunkle Halbscheibe mit goldenen Ringbögen hinter dem Fächer (RGBA, wie fan)."""
    size_w, size_h = 2 * R + 20, R + 20
    cx, cy = size_w / 2, size_h - 6
    yy, xx = np.mgrid[0:size_h, 0:size_w].astype(np.float32)
    rr = np.hypot(xx - cx, yy - cy)
    disc = np.clip(R * 1.02 - rr, 0, 1) * (yy <= cy)
    acc = np.asarray(pal["accent"], np.float32)
    col = acc[None, None] * (0.10 + 0.25 * (1 - rr / R))[..., None]
    arcs = np.zeros_like(rr)
    for f in (0.30, 0.55, 0.80, 1.0):
        arcs = np.maximum(arcs, np.clip(1.2 - np.abs(rr - R * f), 0, 1))
    arcs *= (yy <= cy)
    col = col * disc[..., None] + gold_grad(size_h, size_w, pal, 0.9) * arcs[..., None]
    a = np.clip(disc * 0.9 + arcs, 0, 1)
    return np.concatenate([col * 1.0, a[..., None]], -1).astype(np.float32)


def frame_lines(pal, cx, cy, R, base_y):
    """Stufen-Bogenrahmen (Doppellinie) + Schlussstein als additive Linienebene (H, W)."""
    m = np.zeros((H, W), np.uint8)
    for off, th in ((0, 2), (14, 1)):
        r = R + off
        cv2.ellipse(m, (int(cx * 16), int(cy * 16)), (int(r * 16), int(r * 16)), 0, 180, 360, 255, th, cv2.LINE_AA, 4)
        for sgn in (-1, 1):
            x = cx + sgn * r
            cv2.line(m, (int(x * 16), int(cy * 16)), (int(x * 16), int(base_y * 16)), 255, th, cv2.LINE_AA, 4)
            # Stufen außen
            for k in range(3):
                y0 = base_y - 40 - k * 46
                x1 = x + sgn * (22 + k * 0)
                cv2.line(m, (int(x * 16), int(y0 * 16)), (int(x1 * 16), int(y0 * 16)), 200, 1, cv2.LINE_AA, 4)
    ky = cy - R - 7
    pts = np.array([(cx, ky - 16), (cx + 12, ky), (cx, ky + 16), (cx - 12, ky)], np.float32) * 16
    cv2.fillPoly(m, [pts.astype(np.int32)], 255, cv2.LINE_AA, 4)
    # Sockelstufen
    for k, (w, y) in enumerate(((R + 60, base_y), (R + 30, base_y - 14), (R, base_y - 28))):
        cv2.line(m, (int((cx - w) * 16), int(y * 16)), (int((cx + w) * 16), int(y * 16)), 255, 2 if k == 0 else 1, cv2.LINE_AA, 4)
    return m.astype(np.float32) / 255.0


def pattern(seed):
    """Art-déco-Fächerschuppen über das ganze Bild (Linienmaske H x W)."""
    m = np.zeros((H, W), np.uint8)
    tw, th = 120, 60
    for row in range(-1, H // th + 2):
        off = (row % 2) * tw / 2
        for col in range(-1, W // tw + 2):
            cx = col * tw + off
            cy = row * th
            for k, r in enumerate((58, 42, 26)):
                cv2.ellipse(m, (int(cx * 16), int(cy * 16)), (int(r * 16), int(r * 16)), 0, 180, 360,
                            255 if k == 0 else 150, 1, cv2.LINE_AA, 4)
            cv2.line(m, (int(cx * 16), int((cy - 58) * 16)), (int(cx * 16), int(cy * 16)), 90, 1, cv2.LINE_AA, 4)
    return m.astype(np.float32) / 255.0


def coupe(pal, seed):
    """Champagnerschale: rgba, emit, Flüssigkeitsmaske, Ankerpunkte (Sprite-Pixel)."""
    A = anim
    wn, hn = 420, 360
    cv = A.Canvas(wn, hn, 1.0)
    X, Y = cv.coords()
    cx = wn / 2
    rim_y, rx, ry = 40, 175, 22
    bottom_y = rim_y + 100
    liq_y = rim_y + 22
    foot_y = hn - 24
    glass = np.asarray(pal["glass"], np.float32)
    champ = np.asarray(pal["champ"], np.float32)

    def bowl_pts(top_y, scale=1.0):
        pts = []
        for u in np.linspace(-1, 1, 60):
            x = cx + u * rx * scale
            y = top_y + (bottom_y - top_y) * (1 - (1 - u * u) ** 0.5) * 0 + (bottom_y - rim_y) * (u * u) * 0
            pts.append((x, y))
        return pts

    # Schale: oben Ellipse, unten flache Kurve
    upper = [(cx + rx * math.cos(t), rim_y + ry * math.sin(t)) for t in np.linspace(math.pi, 0, 40)]
    lower = [(cx + rx * math.cos(t), rim_y + (bottom_y - rim_y) * math.sin(t) ** 1.4) for t in np.linspace(0, math.pi, 50)]
    m, d = cv.mask()
    d.polygon(cv.pts(upper + lower), fill=255)
    bowl = cv.done(m)
    # Flüssigkeit
    lx = rx * 0.90
    liq_top = [(cx + lx * math.cos(t), liq_y + ry * 0.85 * math.sin(t)) for t in np.linspace(math.pi, 0, 40)]
    m, d = cv.mask()
    d.polygon(cv.pts(liq_top + lower[3:-3]), fill=255)
    liquid = cv.done(m) * bowl
    m, d = cv.mask()
    d.ellipse(cv.box(cx - lx, liq_y - ry * 0.85, cx + lx, liq_y + ry * 0.85), fill=255)
    surface = cv.done(m) * liquid
    # Stiel + Fuß
    m, d = cv.mask()
    d.polygon(cv.pts([(cx - 14, bottom_y - 6), (cx + 14, bottom_y - 6), (cx + 5, bottom_y + 24),
                      (cx + 4, foot_y - 16), (cx + 16, foot_y - 2), (cx - 16, foot_y - 2), (cx - 4, foot_y - 16),
                      (cx - 5, bottom_y + 24)]), fill=255)
    d.ellipse(cv.box(cx - 95, foot_y - 12, cx + 95, foot_y + 12), fill=255)
    stem = cv.done(m)
    # Kanten (Glas wirkt über seine Ränder)
    m, d = cv.mask()
    d.line(cv.pts(upper + lower + [upper[0]]), fill=255, width=cv.r(2.2), joint="curve")
    d.ellipse(cv.box(cx - rx, rim_y - ry, cx + rx, rim_y + ry), outline=255, width=cv.r(2.0))
    d.ellipse(cv.box(cx - 95, foot_y - 12, cx + 95, foot_y + 12), outline=255, width=cv.r(1.6))
    d.line(cv.pts([(cx - 5, bottom_y + 24), (cx - 4, foot_y - 16)]), fill=200, width=cv.r(1.4))
    d.line(cv.pts([(cx + 5, bottom_y + 24), (cx + 4, foot_y - 16)]), fill=200, width=cv.r(1.4))
    edges = cv.done(m)
    alpha = np.clip(bowl * 0.10 + stem * 0.18 + liquid * 0.55 + edges * 0.9, 0, 1)
    vy = np.clip((Y - liq_y) / (bottom_y - liq_y), 0, 1)
    col = glass[None, None] * (bowl * 0.10 + stem * 0.18 + edges * 0.9)[..., None]
    col += champ[None, None] * (liquid * (0.26 + 0.22 * (1 - vy)))[..., None]
    rgba = np.concatenate([col, alpha[..., None]], -1).astype(np.float32)
    # Glanzlichter
    spec = np.exp(-((X - (cx - rx * 0.55)) / 7) ** 2) * np.exp(-((Y - (rim_y + 45)) / 26) ** 2) * bowl
    spec += np.exp(-((X - (cx - 7)) / 2.5) ** 2) * ((Y > bottom_y + 20) & (Y < foot_y - 20)) * stem * 0.6
    rgba[..., :3] += spec[..., None] * 0.6
    emit = champ[None, None] * (liquid * 0.10 + surface * 0.22)[..., None]
    emit += np.asarray(pal["cream"], np.float32)[None, None] * (edges * 0.25)[..., None]
    return dict(rgba=rgba, emit=emit.astype(np.float32), liquid=liquid.astype(np.float32),
                anchor=(cx, foot_y), liq_y=liq_y, bottom_y=bottom_y, lx=lx, rim=(cx, rim_y, rx))
