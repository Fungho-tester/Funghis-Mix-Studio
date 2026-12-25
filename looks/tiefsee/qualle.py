# -*- coding: utf-8 -*-
"""
Tiefsee – gezeichnete Quallenglocke (durchscheinend, mit Leuchtpunkten).
`anim` wird von look.py vor dem Laden eingesetzt.
"""
import math

import cv2
import numpy as np


def bell(pal, seed, bw=360, bh=250, k=1.0):
    """
    Glocke als (rgba, emit). Nennmaß (bw+40) x (bh*1.2+40).
    Mitte der Unterkante (Schirmrand) bei (W/2, rim_y) – wird als Ankerpunkt zurückgegeben.
    """
    A = anim
    rng = np.random.default_rng(seed)
    wn, hn = bw + 40, bh * 1.2 + 40
    cv = A.Canvas(wn, hn, k)
    X, Y = cv.coords()
    cx = wn / 2
    rim_y = 20 + bh
    a, b = bw / 2, bh
    top = []
    for th in np.linspace(math.pi, 0, 80):
        top.append((cx + a * math.cos(th), rim_y - b * math.sin(th) ** 0.72))
    bottom = []
    for i, x in enumerate(np.linspace(cx + a, cx - a, 25)):
        u = (x - cx) / a
        y = rim_y + 5 * (0.5 - 0.5 * math.cos(i * math.pi)) - 10 * (1 - u * u)
        bottom.append((x, y))
    m, d = cv.mask()
    d.polygon(cv.pts(top + bottom), fill=255)
    mask = cv.done(m)
    m8 = (mask * 255).astype(np.uint8)
    dist = cv2.distanceTransform((m8 > 127).astype(np.uint8), cv2.DIST_L2, 5) / k
    fres = np.exp(-dist / 9.0)                      # Fresnel: Rand dichter/heller
    body = np.asarray(pal["bell"], np.float32)
    alpha = mask * np.clip(0.07 + 0.62 * fres, 0, 0.85)
    vy = np.clip((Y - (rim_y - b)) / b, 0, 1)
    col = body[None, None] * (0.55 + 0.45 * (1 - vy))[..., None]
    out = np.concatenate([col * alpha[..., None], alpha[..., None]], -1)
    A_ = np.asarray(pal["a"], np.float32)
    B_ = np.asarray(pal["b"], np.float32)
    emit = A_[None, None] * (mask * (0.03 + 0.65 * fres))[..., None]
    # Radialkanäle
    m, d = cv.mask()
    for i in range(9):
        u = -0.85 + 1.7 * i / 8
        pts = []
        for s in np.linspace(0.0, 1.0, 20):
            yy_ = rim_y - b * (1 - s) * 0.92
            half = a * (1 - (1 - s) ** 2.4) ** 0.5 if s < 1 else a
            pts.append((cx + u * half * 0.95, yy_))
        d.line(cv.pts(pts), fill=255, width=cv.r(1.1), joint="curve")
    canals = cv.done(m, blur=0.8) * mask
    emit += A_[None, None] * (canals * 0.30)[..., None]
    # Gonaden (vier leuchtende Bögen)
    m, d = cv.mask()
    for dx, dy in ((-0.30, 0.50), (0.30, 0.50), (-0.12, 0.66), (0.12, 0.66)):
        x = cx + a * dx
        y = rim_y - b * dy
        d.ellipse(cv.box(x - 30, y - 18, x + 30, y + 18), outline=255, width=cv.r(5))
    gon = cv.done(m, blur=6.0) * mask
    emit += B_[None, None] * (gon * 0.55)[..., None]
    # Leuchtpunkte am Schirmrand
    m, d = cv.mask()
    for x, y in bottom[1:-1]:
        d.ellipse(cv.box(x - 2.6, y - 6, x + 2.6, y - 0.8), fill=255)
    dots = cv.done(m)
    emit += (A_ * 0.5 + 0.5)[None, None] * (dots * 1.2)[..., None]
    # inneres Leuchten
    inner = np.exp(-(((X - cx) / (a * 0.55)) ** 2 + ((Y - (rim_y - b * 0.45)) / (b * 0.45)) ** 2)) * mask
    emit += (0.5 * A_ + 0.5 * B_)[None, None] * (inner * 0.35)[..., None]
    # Glanzlicht
    hl = np.exp(-(((X - (cx - a * 0.40)) / (a * 0.16)) ** 2 + ((Y - (rim_y - b * 0.72)) / (b * 0.10)) ** 2)) * mask
    out[..., :3] += hl[..., None] * 0.45
    rim_pts = np.array([(x * k, y * k) for x, y in bottom[1:-1]], np.float32)
    return out.astype(np.float32), emit.astype(np.float32), (cx * k, rim_y * k), rim_pts
