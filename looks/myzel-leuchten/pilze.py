# -*- coding: utf-8 -*-
"""
Myzel-Leuchten – gezeichnete Pilze, Waldkulisse und Myzel-Netz.
`anim` wird von look.py vor dem Laden eingesetzt (gemeinsame Basis).
"""
import math

import cv2
import numpy as np

W, H = 1920, 1080


def mushroom(pal, seed, cap_w, cap_h, stem_h, lean=0.0, k=1.0):
    """
    Leuchtender Pilz. Liefert dict(rgba, emit, pivot, cap) – Koordinaten in Sprite-Pixeln.
    pivot = Stielfuß (Drehpunkt), cap = Mitte der Hutunterseite.
    """
    A = anim
    rng = np.random.default_rng(seed)
    wn = cap_w * 1.12 + abs(lean) * stem_h + 30
    hn = cap_h * 1.25 + stem_h + 24
    cv = A.Canvas(wn, hn, k)
    X, Y = cv.coords()
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    bx = wn / 2 - lean * stem_h * 0.5
    by = hn - 10
    tx, ty = bx + lean * stem_h, by - stem_h
    rim_y = ty + cap_h * 0.10
    a, b = cap_w / 2, cap_h
    cx = tx
    sw_b, sw_t = cap_w * 0.17, cap_w * 0.11

    # Stiel (leicht gebogen, verjüngt)
    left, right = [], []
    for i in range(25):
        u = i / 24
        x = bx + (tx - bx) * (u ** 1.6)
        y = by - stem_h * u
        w = sw_b + (sw_t - sw_b) * u
        w *= 1.0 + 0.25 * math.exp(-((u - 0.03) / 0.06) ** 2)   # verdickter Fuß
        left.append((x - w / 2, y))
        right.append((x + w / 2, y))
    m, d = cv.mask()
    d.polygon(cv.pts(left + right[::-1]), fill=255)
    stem = cv.done(m)
    stem_col = np.asarray(pal["stem"], np.float32)
    vy = np.clip((by - Y) / stem_h, 0, 1)
    side = 1.0 - 0.45 * np.clip(np.abs(X - (bx + (tx - bx) * vy ** 1.6)) / (sw_b * 0.6), 0, 1) ** 2
    shade = (0.22 + 0.40 * vy) * side
    A.over(out, A.layer(stem, stem_col[None, None] * shade[..., None]))
    emit = np.zeros((cv.H, cv.W, 3), np.float32)
    emit += np.asarray(pal["a"], np.float32)[None, None] * (stem * (0.10 + np.clip(vy - 0.2, 0, 1) ** 1.3 * 0.85) * side)[..., None]

    # Manschette (Ring am Stiel)
    m, d = cv.mask()
    ry = ty + stem_h * 0.16
    rx = tx - (tx - bx) * 0.16
    d.ellipse(cv.box(rx - sw_t * 0.85, ry - 5, rx + sw_t * 0.85, ry + 7), fill=255)
    A.over(out, A.layer(cv.done(m) * 0.85, stem_col * 0.75))

    # Hut: Kuppel + Unterseite
    top = []
    for th in np.linspace(math.pi, 0, 60):
        top.append((cx + a * math.cos(th), rim_y - b * math.sin(th) ** 0.8))
    under = []
    for th in np.linspace(0, math.pi, 40):
        under.append((cx + a * 0.97 * math.cos(th), rim_y + 0.16 * b * math.sin(th)))
    m, d = cv.mask()
    d.polygon(cv.pts(top + under), fill=255)
    cap = cv.done(m)
    m, d = cv.mask()
    d.polygon(cv.pts([(cx - a * 0.97, rim_y)] + under[::-1][1:-1] + [(cx + a * 0.97, rim_y)]), fill=255)
    gill_band = cv.done(m)
    capc = np.asarray(pal["cap"], np.float32)
    rel = np.clip((Y - (rim_y - b)) / b, 0, 1)           # 0 oben, 1 am Rand
    radial = np.clip(np.abs(X - cx) / a, 0, 1)
    tex = 1.0 + 0.12 * A.noise(cv.H, cv.W, 6 * k, 6 * k, seed + 3)
    A.over(out, A.layer(cap, capc[None, None] * ((0.8 + 0.5 * (1 - rel)) * tex)[..., None]))
    # Lamellen
    m, d = cv.mask()
    for i in range(46):
        th = math.pi * (i + 0.5) / 46
        x1 = cx + a * 0.95 * math.cos(th)
        y1 = rim_y + 0.15 * b * math.sin(th)
        d.line([cv.p(cx + (x1 - cx) * 0.18, rim_y + 0.17 * b), cv.p(x1, y1 - 1)], fill=255, width=cv.r(1.2))
    gills = cv.done(m) * gill_band
    A_ = np.asarray(pal["a"], np.float32)
    B_ = np.asarray(pal["b"], np.float32)
    C_ = np.asarray(pal["c"], np.float32)
    emit += A_[None, None] * (gill_band * (0.55 + 0.6 * gills))[..., None]
    # leuchtender Hutrand (Biolumineszenz) + innerer Schein
    rimglow = cap * (rel ** 3.0) * (0.55 + 0.45 * radial)
    inner = cap * np.exp(-(((X - cx) / (a * 0.7)) ** 2 + ((Y - (rim_y - b * 0.35)) / (b * 0.6)) ** 2)) * 0.30
    mixc = np.clip(radial[..., None], 0, 1)
    emit += (A_ * 0.65 + B_ * 0.35)[None, None] * (rimglow * 0.85)[..., None]
    emit += (B_[None, None] * (1 - mixc) + A_[None, None] * mixc) * inner[..., None]
    # Tupfen
    m, d = cv.mask()
    for _ in range(int(4 + cap_w / 40)):
        u = rng.uniform(-0.8, 0.8)
        hv = rng.uniform(0.25, 0.85)
        x = cx + a * u
        y = rim_y - b * (1 - abs(u) ** 2) ** 0.5 * hv
        r = rng.uniform(0.016, 0.032) * cap_w
        d.ellipse(cv.box(x - r, y - r * 0.7, x + r, y + r * 0.7), fill=255)
    spots = cv.done(m) * cap
    emit += C_[None, None] * (spots * 0.9)[..., None]
    out[..., :3] *= (1 - spots[..., None] * 0.5)
    # Glanzlicht oben links
    hl = np.exp(-(((X - (cx - a * 0.38)) / (a * 0.22)) ** 2 + ((Y - (rim_y - b * 0.72)) / (b * 0.12)) ** 2)) * cap
    out[..., :3] += hl[..., None] * 0.35 * np.asarray(pal["c"], np.float32) * 0.5 + hl[..., None] * 0.15
    return {"rgba": out, "emit": emit.astype(np.float32),
            "pivot": (bx * k, by * k), "cap": (cx * k, (rim_y + 0.1 * b) * k)}


def backdrop(pal, seed, ground):
    """Statische Kulisse: Verlauf, Baumstämme im Nebel (3 Tiefen), Moos-Hügel."""
    A = anim
    rng = np.random.default_rng(seed * 17 + 1)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    bg = np.asarray(pal["bg"], np.float32)
    fogc = np.asarray(pal["fog"], np.float32)
    v = yy / H
    img = bg[None, None] * (0.7 + 0.6 * v[..., None]) + fogc[None, None] * (0.10 * np.exp(-((v - 0.62) / 0.22) ** 2))[..., None]
    # Bäume: hinten hell & neblig, vorne dunkel
    for depth, n, wmin, wmax, tone in ((0, 16, 14, 32, 0.55), (1, 11, 26, 52, 0.30), (2, 6, 50, 90, 0.10)):
        m = np.zeros((H, W), np.uint8)
        xs = np.sort(rng.uniform(-60, W + 60, n))
        for x in xs:
            if abs(x - W / 2) < 260 and depth == 2:
                continue
            w0 = rng.uniform(wmin, wmax)
            lean = rng.uniform(-0.03, 0.03)
            pts = np.array([[x - w0 / 2, H + 10], [x + w0 / 2, H + 10],
                            [x + w0 * 0.38 + lean * H, -10], [x - w0 * 0.38 + lean * H, -10]], np.float32)
            cv2.fillPoly(m, [(pts * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
        mf = cv2.GaussianBlur(m.astype(np.float32) / 255.0, (0, 0), 3.0 - depth)
        treecol = bg * 0.5 + fogc * 0.06 * tone
        fade = (0.25 + 0.75 * tone) if depth == 0 else 1.0
        img = img * (1 - mf[..., None] * (0.55 + 0.2 * depth) * fade) + treecol[None, None] * (mf[..., None] * (0.55 + 0.2 * depth) * fade)
    # Hügel
    gx, gy, rx, ry = ground
    mound = np.clip(1 - (((xx - gx) / rx) ** 2 + ((yy - gy) / ry) ** 2), 0, 1)
    mound = np.clip(mound * 6, 0, 1)
    edge = np.clip(1 - np.abs(((xx - gx) / rx) ** 2 + ((yy - gy) / ry) ** 2 - 1) * 8, 0, 1) * (yy < gy)
    moss = np.asarray(pal["moss"], np.float32)
    tex = 0.8 + 0.25 * A.noise(H, W, 5, 4, seed + 9)
    ground_col = moss[None, None] * (tex * (0.55 + 0.45 * (1 - np.clip((yy - (gy - ry)) / (ry * 1.6), 0, 1))))[..., None]
    img = img * (1 - mound[..., None]) + ground_col * mound[..., None]
    img += (np.asarray(pal["a"], np.float32) * 0.06)[None, None] * edge[..., None]
    return img.astype(np.float32)


def network(seed, bases, ground):
    """Myzel-Fäden auf dem Waldboden (zufällige Verzweigungen ab den Pilzfüßen)."""
    rng = np.random.default_rng(seed * 23 + 5)
    gx, gy, rx, ry = ground
    paths = []

    def inside(x, y):
        return ((x - gx) / (rx * 1.02)) ** 2 + ((y - gy) / (ry * 1.1)) ** 2 < 1.0 and y > gy - ry * 0.8

    def grow(x, y, ang, length, depth):
        pts = [(x, y)]
        step = 6.0
        target = 0.0 if math.cos(ang) >= 0 else math.pi
        for _ in range(int(length / step)):
            ang += rng.normal(0, 0.28)
            ang = ang * 0.9 + target * 0.1
            nx, ny = x + math.cos(ang) * step, y + math.sin(ang) * step * 0.5
            if not inside(nx, ny):
                ang = -ang
                nx, ny = x + math.cos(ang) * step, y + math.sin(ang) * step * 0.5
                if not inside(nx, ny):
                    break
            x, y = nx, ny
            pts.append((x, y))
            if depth < 2 and rng.random() < 0.03:
                grow(x, y, ang + rng.choice([-1, 1]) * rng.uniform(0.6, 1.2), length * 0.5, depth + 1)
        if len(pts) > 4:
            p = np.asarray(pts, np.float32)
            seg = np.hypot(*np.diff(p, axis=0).T)
            cum = np.concatenate([[0], np.cumsum(seg)])
            s = np.arange(0, cum[-1], 5.0)
            rp = np.stack([np.interp(s, cum, p[:, 0]), np.interp(s, cum, p[:, 1])], 1).astype(np.float32)
            paths.append(rp)

    for bx, by in bases:
        for j in range(5):
            ang = (0.0 if j % 2 else math.pi) + rng.normal(0, 0.4)
            grow(bx + rng.normal(0, 4), by + 2, ang, rng.uniform(220, 640), 0)
    return paths


def network_image(paths, pal):
    m = np.zeros((H, W), np.uint8)
    for p in paths:
        cv2.polylines(m, [(p * 16).astype(np.int32).reshape(-1, 1, 2)], False, 255, 1, cv2.LINE_AA, 4)
    a = m.astype(np.float32) / 255.0
    g = cv2.GaussianBlur(cv2.resize(a, (960, 540), interpolation=cv2.INTER_AREA), (0, 0), 2.5)
    a = a * 0.30 + cv2.resize(g, (W, H)) * 0.55
    return (a[..., None] * np.asarray(pal["a"], np.float32)[None, None]).astype(np.float32)


def grass(seed, ground, pal):
    """Dunkle Grashalme vorne am Hügel (RGBA, vormultipliziert)."""
    rng = np.random.default_rng(seed * 29 + 3)
    gx, gy, rx, ry = ground
    m = np.zeros((H, W), np.uint8)
    for _ in range(85):
        x = gx + rng.uniform(-rx * 0.85, rx * 0.85)
        top_y = gy - ry * math.sqrt(max(0.0, 1 - ((x - gx) / rx) ** 2))
        base = (x, top_y + rng.uniform(25, 70))
        h = rng.uniform(18, 52)
        bend = rng.uniform(-18, 18)
        pts = []
        for i in range(8):
            u = i / 7
            pts.append((base[0] + bend * u * u, base[1] - h * u))
        w = rng.uniform(2.0, 3.5)
        poly = [(x0 - w * (1 - i / 7), y0) for i, (x0, y0) in enumerate(pts)] + \
               [(x0 + w * (1 - i / 7), y0) for i, (x0, y0) in enumerate(pts)][::-1]
        cv2.fillPoly(m, [(np.asarray(poly) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    a = m.astype(np.float32) / 255.0 * 0.92
    col = np.asarray(pal["moss"], np.float32) * 0.45
    return np.concatenate([a[..., None] * col[None, None], a[..., None]], -1).astype(np.float32)
