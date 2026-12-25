# -*- coding: utf-8 -*-
"""
Sakura-Nacht – Kirschzweig mit Blüten, Papierlaterne, Blütenblatt, Mond, Hügel mit Torii.
`anim` wird von look.py vor dem Laden eingesetzt.
"""
import math

import cv2
import numpy as np

W, H = 1920, 1080


def _flower(d, cv, x, y, r, rot, fill=255):
    pts = []
    for k in range(5):
        a0 = rot + k * 2 * math.pi / 5
        for s in np.linspace(-0.55, 0.55, 7):
            a = a0 + s
            rr = r * (0.45 + 0.55 * math.cos(s * 1.4)) * (1 - 0.18 * math.exp(-(s / 0.08) ** 2))
            pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
    d.polygon(cv.pts(pts), fill=fill)


def branch(pal, seed, wn=1350, hn=600):
    """Kirschzweig von links. Liefert rgba, emit, Aufhängepunkt der Laterne (Sprite-Px)."""
    A = anim
    rng = np.random.default_rng(seed)
    cv = A.Canvas(wn, hn, 1.0)
    m, d = cv.mask()
    segs = []

    def curve(p0, p1, p2, n, w0, w1, depth, wobble):
        pts = []
        for i in range(n + 1):
            u = i / n
            x = (1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0]
            y = (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1]
            y += wobble * math.sin(u * 9 + depth) * (1 - abs(2 * u - 1))
            pts.append((x, y))
        for i in range(n):
            u = i / n
            segs.append((pts[i], pts[i + 1], w0 + (w1 - w0) * u, depth))
        return pts

    main = curve((-40, hn * 0.86), (wn * 0.42, hn * 0.50), (wn * 0.97, hn * 0.40), 60, 30, 6, 0, 10)
    hook = main[int(len(main) * 0.70)]
    # Seitenäste: überwiegend nach vorn, leicht hoch oder runter
    for i in range(6, len(main) - 4, 5):
        if rng.random() < 0.25:
            continue
        x, y = main[i]
        u = i / len(main)
        up = rng.choice([-1, 1]) * rng.uniform(0.25, 0.75)
        L = rng.uniform(90, 240) * (1.15 - 0.5 * u)
        a = rng.uniform(-0.15, 0.25) + up
        p2 = (x + math.cos(a) * L, y + math.sin(a) * L)
        p1 = (x + math.cos(a - up * 0.5) * L * 0.5, y + math.sin(a - up * 0.5) * L * 0.5)
        sub = curve((x, y), p1, p2, 10, 9 * (1.1 - u), 2, 1, 4)
        if rng.random() < 0.6:
            j = int(len(sub) * rng.uniform(0.4, 0.7))
            xs, ys = sub[j]
            a2 = a + rng.choice([-1, 1]) * rng.uniform(0.5, 0.9)
            L2 = L * rng.uniform(0.3, 0.5)
            curve((xs, ys), (xs + math.cos(a2) * L2 * 0.5, ys + math.sin(a2) * L2 * 0.5),
                  (xs + math.cos(a2) * L2, ys + math.sin(a2) * L2), 6, 3, 1.2, 2, 2)
    for p0, p1, ww, dep in segs:
        d.line([cv.p(*p0), cv.p(*p1)], fill=255, width=cv.r(max(1.5, ww)))
        d.ellipse(cv.box(p1[0] - ww / 2, p1[1] - ww / 2, p1[0] + ww / 2, p1[1] + ww / 2), fill=255)
    bark = cv.done(m)
    X, Y = cv.coords()
    bc = np.asarray(pal["bark"], np.float32)
    rim = np.clip(bark - np.roll(np.roll(bark, 3, 0), -2, 1), 0, 1)
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    A.over(out, A.layer(bark, bc[None, None] * (0.8 + 0.3 * A.noise(cv.H, cv.W, 6, 3, seed))[..., None]))
    out[..., :3] += rim[..., None] * np.asarray(pal["moon"], np.float32)[None, None] * 0.12
    # Blüten entlang der Zweige
    m, d = cv.mask()
    m2, d2 = cv.mask()
    cands = [s for s in segs if s[3] >= 1 or rng.random() < 0.35]
    for p0, p1, ww, dep in cands:
        if rng.random() < 0.30:
            continue
        for _ in range(rng.integers(2, 6)):
            u = rng.random()
            x = p0[0] + (p1[0] - p0[0]) * u + rng.normal(0, 10)
            y = p0[1] + (p1[1] - p0[1]) * u + rng.normal(0, 10)
            r = rng.uniform(6, 13)
            if y < 40:
                continue
            _flower(d, cv, x, y, r, rng.uniform(0, 2 * math.pi))
            d2.ellipse(cv.box(x - r * 0.22, y - r * 0.22, x + r * 0.22, y + r * 0.22), fill=255)
    fl = cv.done(m)
    centers = cv.done(m2) * fl
    pc = np.asarray(pal["petal"], np.float32) * 0.72
    pe = np.asarray(pal["petal_edge"], np.float32)
    shade = A.noise(cv.H, cv.W, 4, 4, seed + 5) * 0.12 + 0.95
    fcol = pc[None, None] * shade[..., None]
    A.over(out, A.layer(fl, fcol))
    out[..., :3] = out[..., :3] * (1 - centers[..., None] * 0.6) + pe[None, None] * (centers * 0.6)[..., None]
    emit = np.asarray(pal["petal"], np.float32)[None, None] * (fl * 0.035)[..., None]
    return out.astype(np.float32), emit.astype(np.float32), hook


def lantern(pal, wn=200, hn=250):
    """Runde Papierlaterne. rgba, emit (inneres Licht), Aufhängepunkt oben."""
    A = anim
    cv = A.Canvas(wn, hn, 1.0)
    X, Y = cv.coords()
    cx, cy = wn / 2, hn / 2 + 8
    rx, ry = wn * 0.44, hn * 0.36
    m, d = cv.mask()
    d.ellipse(cv.box(cx - rx, cy - ry, cx + rx, cy + ry), fill=255)
    body = cv.done(m)
    m, d = cv.mask()
    for k in range(-6, 7):
        yy = cy + ry * 0.92 * k / 6.5
        half = rx * math.sqrt(max(0.0, 1 - (k / 6.5 * 0.92) ** 2))
        d.line([cv.p(cx - half, yy), cv.p(cx + half, yy)], fill=255, width=cv.r(1.6))
    ribs = cv.done(m) * body
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(cx - rx * 0.45, cy - ry - 16, cx + rx * 0.45, cy - ry + 6), radius=cv.r(3), fill=255)
    d.rounded_rectangle(cv.box(cx - rx * 0.45, cy + ry - 6, cx + rx * 0.45, cy + ry + 16), radius=cv.r(3), fill=255)
    d.line([cv.p(cx, 0), cv.p(cx, cy - ry - 16)], fill=255, width=cv.r(2))
    d.line([cv.p(cx, cy + ry + 16), cv.p(cx, hn - 4)], fill=255, width=cv.r(3))
    caps = cv.done(m)
    paper = np.asarray(pal["paper"], np.float32)
    rr = np.hypot((X - cx) / rx, (Y - cy) / ry)
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    A.over(out, A.layer(body, paper[None, None] * (0.35 + 0.25 * (1 - rr))[..., None]))
    out[..., :3] *= (1 - ribs[..., None] * 0.55)
    A.over(out, A.layer(caps, np.asarray(pal["bark"], np.float32) * 1.2))
    light = np.asarray(pal["glow"], np.float32)
    emit = light[None, None] * (body * (1 - ribs * 0.7) * np.clip(1.15 - rr ** 1.5, 0, 1) * 1.1)[..., None]
    return out.astype(np.float32), emit.astype(np.float32), (cx, 0.0)


def petal(pal, size=22):
    A = anim
    cv = A.Canvas(size, size, 1.0)
    m, d = cv.mask()
    c = size / 2
    pts = []
    for t in np.linspace(0, 2 * math.pi, 40):
        x = math.sin(t) * size * 0.30
        y = -math.cos(t) * size * 0.42
        if y < -size * 0.32:
            x *= 0.6 + 0.4 * abs(math.sin(t * 6))
        pts.append((c + x, c + y))
    d.polygon(cv.pts(pts), fill=255)
    mk = cv.done(m)
    X, Y = cv.coords()
    col = np.asarray(pal["petal"], np.float32)[None, None] * (0.85 + 0.25 * (Y / size))[..., None]
    return A.layer(mk, col)


def backdrop(pal, seed, horizon):
    """Ferne Hügel und ein Torii im Wasser (RGBA-Streifen bis zum Horizont + Torii separat)."""
    rng = np.random.default_rng(seed * 71 + 3)
    top = horizon - 220
    hh = horizon - top
    out = np.zeros((hh, W, 4), np.float32)
    for li, (base, amp, tone) in enumerate(((hh - 60, 120, 0.5), (hh - 6, 70, 1.0))):
        xs = np.linspace(-50, W + 50, 14)
        ys = base - np.abs(np.sin(xs / W * math.pi * rng.uniform(1.5, 2.5) + rng.uniform(0, 6))) * amp * rng.uniform(0.6, 1.0, len(xs))
        xx = np.arange(W)
        ry = np.interp(xx, xs, ys)
        ry = cv2.GaussianBlur(ry.astype(np.float32)[None, :], (0, 0), 30)[0]
        yy = np.arange(hh, dtype=np.float32)[:, None]
        m = np.clip(yy - ry[None, :] + 0.5, 0, 1)
        col = np.asarray(pal["hill"], np.float32) * (0.6 + 0.6 * (1 - tone)) + np.asarray(pal["mist"], np.float32) * 0.15 * (1 - tone)
        lay = np.concatenate([np.broadcast_to(col, (hh, W, 3)) * m[..., None], m[..., None]], -1)
        out = lay + out * (1 - lay[..., 3:4])
    return out.astype(np.float32), top


def torii(pal, w=230, h=210):
    m = np.zeros((h * 2, w * 2), np.uint8)
    S = 2
    def rect(x0, y0, x1, y1):
        cv2.rectangle(m, (int(x0 * S), int(y0 * S)), (int(x1 * S), int(y1 * S)), 255, -1)
    rect(42, 30, 58, h)
    rect(w - 58, 30, w - 42, h)
    rect(20, 62, w - 20, 74)
    pts = np.array([(0, 14), (w / 2, 22), (w, 14), (w - 6, 32), (w / 2, 40), (6, 32)], np.float32) * S
    cv2.fillPoly(m, [pts.astype(np.int32)], 255)
    rect(w / 2 - 6, 36, w / 2 + 6, 64)
    mf = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    col = np.asarray(pal["torii"], np.float32)
    return np.concatenate([col[None, None] * mf[..., None], mf[..., None]], -1).astype(np.float32)
