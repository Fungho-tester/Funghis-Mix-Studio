# -*- coding: utf-8 -*-
"""
Retrowelle – Synthwave-Kulisse: Sonne, Berge, Palmen, Bodengitter.
`anim` wird von look.py vor dem Laden eingesetzt.
"""
import math

import cv2
import numpy as np

W, H = 1920, 1080


def sun(pal, R):
    """Sonnenscheibe mit Farbverlauf (RGBA ohne Streifen) + Zeilenkoordinate 0..1."""
    n = 2 * R + 4
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + 0.5
    r = np.hypot(xx - n / 2, yy - n / 2)
    a = np.clip(R - r + 0.5, 0, 1)
    v = np.clip((yy - (n / 2 - R)) / (2 * R), 0, 1)
    top = np.asarray(pal["sun_top"], np.float32)
    bot = np.asarray(pal["sun_bot"], np.float32)
    col = top[None, None] * (1 - v[..., None]) ** 1.2 + bot[None, None] * (1 - (1 - v[..., None]) ** 1.2)
    rgba = np.concatenate([col * a[..., None], a[..., None]], -1).astype(np.float32)
    return rgba, v[:, 0].astype(np.float32)


def mountains(pal, seed, horizon):
    """Zwei Bergketten links/rechts (Mitte bleibt für die Sonne frei) mit Neonkante."""
    rng = np.random.default_rng(seed * 61 + 7)
    top = horizon - 260
    hh = horizon - top
    out = np.zeros((hh, W, 4), np.float32)
    edges = np.zeros((hh, W), np.uint8)
    for layer_i, (amp, tone) in enumerate(((210, 0.7), (130, 1.0))):
        xs = np.linspace(0, W, 40)
        ys = np.zeros_like(xs)
        for i, x in enumerate(xs):
            d = abs(x - W / 2) / (W / 2)
            env = np.clip((d - 0.18) / 0.5, 0, 1) ** 1.2
            ys[i] = hh - env * amp * rng.uniform(0.55, 1.0) - 2
        ys[0] = ys[1]
        ys[-1] = ys[-2]
        pts = np.concatenate([np.stack([xs, ys], 1), [[W, hh], [0, hh]]])
        m = np.zeros((hh, W), np.uint8)
        cv2.fillPoly(m, [(pts * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
        mf = m.astype(np.float32) / 255.0
        col = np.asarray(pal["mount"], np.float32) * (0.6 + 0.4 * tone)
        # Konturlinien im Berg (Wireframe-Anmutung)
        yy = np.arange(hh, dtype=np.float32)[:, None]
        contour = (np.abs(((yy - hh) / 14.0) % 1.0 - 0.5) < 0.05).astype(np.float32) * 0.25
        lay = np.zeros((hh, W, 4), np.float32)
        lay[..., :3] = col[None, None] * mf[..., None] + np.asarray(pal["edge"], np.float32)[None, None] * (contour * mf * tone * 0.6)[..., None]
        lay[..., 3] = mf
        out = lay + out * (1 - lay[..., 3:4])
        cv2.polylines(edges, [(np.stack([xs, ys], 1) * 16).astype(np.int32).reshape(-1, 1, 2)], False,
                      int(255 * tone), 2, cv2.LINE_AA, 4)
    e = edges.astype(np.float32) / 255.0
    out[..., :3] += e[..., None] * np.asarray(pal["edge"], np.float32)[None, None]
    out[..., 3] = np.maximum(out[..., 3], e)
    return out.astype(np.float32), top


def palm(pal, seed, height, lean):
    """Palmen-Silhouette (RGBA), Drehpunkt unten am Stamm."""
    rng = np.random.default_rng(seed)
    wn, hn = int(height * 1.3), int(height * 1.15)
    m = np.zeros((hn * 2, wn * 2), np.uint8)
    S = 2
    bx, by = wn * 0.5 - lean * height * 0.3, hn - 4
    pts_l, pts_r = [], []
    top = None
    for i in range(30):
        u = i / 29
        x = bx + lean * height * (u ** 1.6)
        y = by - height * u
        w = 16 - 9 * u
        pts_l.append((x - w / 2, y))
        pts_r.append((x + w / 2, y))
        top = (x, y)
    poly = np.array(pts_l + pts_r[::-1], np.float32) * S
    cv2.fillPoly(m, [(poly * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    # Wedel
    for k in range(9):
        a0 = -math.pi / 2 + (k - 4) * 0.42 + rng.uniform(-0.1, 0.1)
        L = height * rng.uniform(0.38, 0.52)
        droop = rng.uniform(0.9, 1.4)
        spine = []
        for j in range(24):
            u = j / 23
            ang = a0 + droop * u * u * (1 if math.cos(a0) >= 0 else -1) * 1.2
            if j == 0:
                x, y = top
            else:
                x += math.cos(ang) * L / 23
                y += math.sin(ang) * L / 23 + u * 2.2
            spine.append((x, y, ang))
        sp = np.array([(x, y) for x, y, _ in spine], np.float32) * S
        cv2.polylines(m, [(sp * 16).astype(np.int32).reshape(-1, 1, 2)], False, 255, 5, cv2.LINE_AA, 4)
        for j in range(2, 23):
            x, y, ang = spine[j]
            ll = (1 - j / 23) * 34 + 6
            for sgn in (-1, 1):
                a2 = ang + sgn * 1.1 + 0.5
                q = np.array([(x, y), (x + math.cos(a2) * ll, y + math.sin(a2) * ll)], np.float32) * S
                cv2.polylines(m, [(q * 16).astype(np.int32).reshape(-1, 1, 2)], False, 255, 5, cv2.LINE_AA, 4)
    mf = cv2.resize(m, (wn, hn), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    col = np.asarray(pal["palm"], np.float32)
    rim = np.clip(mf - np.roll(np.roll(mf, 2, 0), -2, 1), 0, 1) * 0.6
    rgb = col[None, None] * mf[..., None] + np.asarray(pal["sun_bot"], np.float32)[None, None] * rim[..., None] * 0.12
    return np.concatenate([rgb, mf[..., None]], -1).astype(np.float32), (bx, by)
