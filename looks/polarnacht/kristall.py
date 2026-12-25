# -*- coding: utf-8 -*-
"""
Polarnacht – Eiskristall (6-zählig, pro Seed eigene Verästelung) und Bergkette.
`anim` wird von look.py vor dem Laden eingesetzt.
"""
import math

import cv2
import numpy as np

W, H = 1920, 1080


def _taper(d, cv, p0, p1, w0, w1, fill=255):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy) + 1e-6
    nx, ny = -dy / L, dx / L
    pts = [(p0[0] + nx * w0 / 2, p0[1] + ny * w0 / 2), (p1[0] + nx * w1 / 2, p1[1] + ny * w1 / 2),
           (p1[0] - nx * w1 / 2, p1[1] - ny * w1 / 2), (p0[0] - nx * w0 / 2, p0[1] - ny * w0 / 2)]
    d.polygon(cv.pts(pts), fill=fill)


def _hexagon(c, r, rot=0.0):
    return [(c[0] + r * math.cos(rot + k * math.pi / 3), c[1] + r * math.sin(rot + k * math.pi / 3)) for k in range(6)]


def crystal(pal, seed, R=240):
    """Liefert dict(rgba, emit, tips) – tips: Spitzen relativ zur Mitte (Pixel)."""
    A = anim
    rng = np.random.default_rng(seed)
    size = 2 * R + 60
    cv = A.Canvas(size, size, 1.0)
    c = (size / 2, size / 2)
    # Bauplan eines Arms (für alle 6 gleich -> echte Schneeflocke)
    branches = []
    for r in np.sort(rng.uniform(0.28, 0.86, rng.integers(3, 5))):
        L = (0.12 + 0.34 * rng.random()) * R * (1.15 - r)
        sub = rng.random() < 0.6
        branches.append((r, L, sub, rng.uniform(0.3, 0.7)))
    plate = rng.uniform(0.13, 0.20)
    tip_plate = rng.random() < 0.6
    m, d = cv.mask()
    m2, d2 = cv.mask()        # feine Facettenlinien
    tips = []
    for k in range(6):
        th = -math.pi / 2 + k * math.pi / 3
        ux, uy = math.cos(th), math.sin(th)
        p_end = (c[0] + ux * R, c[1] + uy * R)
        _taper(d, cv, c, p_end, 15, 3.5)
        d2.line([cv.p(*c), cv.p(c[0] + ux * R * 0.97, c[1] + uy * R * 0.97)], fill=255, width=cv.r(1.2))
        tips.append((ux * R, uy * R))
        for r, L, sub, sp in branches:
            base = (c[0] + ux * R * r, c[1] + uy * R * r)
            for sgn in (-1, 1):
                a2 = th + sgn * math.pi / 3
                end = (base[0] + math.cos(a2) * L, base[1] + math.sin(a2) * L)
                _taper(d, cv, base, end, 7.5 * (1.1 - r), 2.0)
                d2.line([cv.p(*base), cv.p(*end)], fill=200, width=cv.r(0.9))
                if sub:
                    sb = (base[0] + math.cos(a2) * L * sp, base[1] + math.sin(a2) * L * sp)
                    a3 = a2 + sgn * (-math.pi / 3)
                    e2 = (sb[0] + math.cos(a3) * L * 0.38, sb[1] + math.sin(a3) * L * 0.38)
                    _taper(d, cv, sb, e2, 3.5, 1.2)
        if tip_plate:
            d.polygon(cv.pts(_hexagon(p_end, R * 0.06, th)), fill=255)
            d2.polygon(cv.pts(_hexagon(p_end, R * 0.035, th)), outline=255)
    d.polygon(cv.pts(_hexagon(c, R * plate, -math.pi / 2)), fill=255)
    d2.polygon(cv.pts(_hexagon(c, R * plate * 0.62, -math.pi / 2)), outline=255, width=cv.r(1.4))
    d2.polygon(cv.pts(_hexagon(c, R * plate * 0.30, 0)), outline=255, width=cv.r(1.0))
    mask = cv.done(m)
    facets = cv.done(m2) * mask
    m8 = (mask * 255).astype(np.uint8)
    edge = np.clip(mask - cv2.erode(mask, np.ones((3, 3), np.uint8)), 0, 1)
    ice = np.asarray(pal["ice"], np.float32)
    X, Y = cv.coords()
    rr = np.hypot(X - c[0], Y - c[1]) / R
    col = ice[None, None] * (0.55 + 0.35 * (1 - rr) + 0.25 * facets)[..., None]
    alpha = mask * 0.88
    rgba = np.concatenate([col * alpha[..., None], alpha[..., None]], -1).astype(np.float32)
    Aa = np.asarray(pal["a"], np.float32)
    Bb = np.asarray(pal["b"], np.float32)
    mixc = np.clip(rr, 0, 1)[..., None]
    glowcol = Aa[None, None] * (1 - mixc) + Bb[None, None] * mixc
    emit = glowcol * (mask * (0.22 + 0.45 * np.clip(1 - rr * 1.2, 0, 1)) + edge * 0.9 + facets * 0.6)[..., None]
    # Prisma: Ränder leicht farbig auseinandergezogen
    e = edge + facets * 0.5
    prism = np.zeros_like(emit)
    # radial (nicht seitlich) versetzt -> bleibt bei 60°-Drehung identisch
    grow = cv2.getRotationMatrix2D((size / 2, size / 2), 0, 1.012)
    shrink = cv2.getRotationMatrix2D((size / 2, size / 2), 0, 0.988)
    prism[..., 0] = cv2.warpAffine(e, grow, (cv.W, cv.H)) * 0.35
    prism[..., 2] = cv2.warpAffine(e, shrink, (cv.W, cv.H)) * 0.35
    prism[..., 1] = e * 0.15
    emit += prism
    return dict(rgba=rgba, emit=emit.astype(np.float32), tips=np.array(tips, np.float32),
                branch=np.array([[b[0], b[1]] for b in branches], np.float32))


def mountains(pal, seed, horizon):
    """Zwei Bergketten als RGBA-Streifen (y0..horizon)."""
    rng = np.random.default_rng(seed * 53 + 9)
    top = horizon - 330
    hh = horizon - top
    out = np.zeros((hh, W, 4), np.float32)

    def ridge(base, amp, rough):
        n = 129
        y = np.zeros(n)
        step, sc = 64, amp
        y[0], y[-1] = rng.uniform(-1, 1) * amp, rng.uniform(-1, 1) * amp
        while step >= 1:
            for i in range(step, n - 1, step * 2):
                y[i] = (y[i - step] + y[i + step]) / 2 + rng.uniform(-1, 1) * sc
            step //= 2
            sc *= rough
        xs = np.linspace(-20, W + 20, n)
        return np.interp(np.arange(W), xs, base - np.abs(y))

    for layer_i, (base, amp, tone, snowk) in enumerate(((hh - 110, 190, 0.55, 0.95), (hh - 18, 120, 0.25, 0.75))):
        ry = ridge(base, amp, 0.52)
        yy = np.arange(hh)[:, None].astype(np.float32)
        m = np.clip(yy - ry[None, :] + 0.5, 0, 1)
        dist = np.clip(yy - ry[None, :], 0, None)
        snow = np.exp(-dist / (22 + 14 * layer_i)) * snowk
        slope = cv2.GaussianBlur(np.gradient(ry).astype(np.float32)[None, :], (0, 0), 6)[0]
        lit = np.clip(-slope * 0.9 + 0.5, 0, 1)[None, :]
        rock = np.asarray(pal["rock"], np.float32) * (0.6 + 0.6 * tone)
        ice = np.asarray(pal["ice"], np.float32)
        col = rock[None, None] * (1 - snow[..., None]) + (0.8 * ice + 0.2 * np.asarray(pal["a"], np.float32))[None, None] * (snow * (0.10 + 0.42 * lit))[..., None] * (0.45 + 0.55 * tone)
        rim = np.exp(-dist / 2.0) * m * 0.5
        col += np.asarray(pal["a"], np.float32)[None, None] * (rim * 0.25)[..., None]
        fog = np.exp(-(hh - yy) / 60.0) * (0.35 if layer_i == 0 else 0.15)
        col = col * (1 - fog[..., None]) + np.asarray(pal["fog"], np.float32)[None, None] * fog[..., None]
        lay = np.concatenate([col * m[..., None], m[..., None]], -1)
        out = lay + out * (1 - lay[..., 3:4])
    return out.astype(np.float32), top
