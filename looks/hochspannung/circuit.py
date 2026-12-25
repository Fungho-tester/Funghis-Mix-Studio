# -*- coding: utf-8 -*-
"""
Hochspannung – Platine, Leiterbahnen, Lichtimpulse, Blitzbögen, Funken.

Die Leiterbahnen laufen von den Pin-Spitzen des Chips nach außen (Fan-out mit
45°-Knicks, wie bei echten Platinen) und enden in Durchkontaktierungen (Vias).
Dazu kommt ein feines Hintergrund-Netz. Alles hängt nur vom Seed ab.
"""
import math

import cv2
import numpy as np

W, H = 1920, 1080
DIRS = {0: (1, 0), 1: (0, 1), 2: (-1, 0), 3: (0, -1)}   # rechts, unten, links, oben


def _resample(pts, step=5.0):
    pts = np.asarray(pts, np.float32)
    seg = np.diff(pts, axis=0)
    ln = np.hypot(seg[:, 0], seg[:, 1])
    cum = np.concatenate([[0], np.cumsum(ln)])
    total = float(cum[-1])
    n = max(2, int(total / step) + 1)
    s = np.linspace(0, total, n)
    x = np.interp(s, cum, pts[:, 0])
    y = np.interp(s, cum, pts[:, 1])
    return np.stack([x, y], 1).astype(np.float32), total


def chip_traces(tips, center, pitch, pins, seed, top_limit=300.0):
    """Eine Leiterbahn pro Pin. tips: [(x, y, seite)] in Bildkoordinaten."""
    rng = np.random.default_rng(seed * 101 + 7)
    out = []
    per_side = {}
    for x, y, s in tips:
        per_side.setdefault(s, []).append((x, y))
    for side, lst in per_side.items():
        nx, ny = DIRS[side]
        tx, ty = -ny, nx                       # Tangente
        for j, (x, y) in enumerate(lst):
            u = j - (pins - 1) / 2
            # nach außen auffächern (weg von der Seitenmitte)
            sg = math.copysign(1.0, (x - center[0]) * tx + (y - center[1]) * ty)
            if side == 3:
                # oben: kurzer Bus – erst hoch, dann im rechten Winkel zur Seite (Titel bleibt frei)
                a = 12 + (pins / 2 - abs(u)) * 13.0
                p0 = (x, y)
                p1 = (x, y - a)
                L = rng.uniform(140, 520)
                p2 = (x + tx * sg * L, y - a)
                pts = [p0, p1, p2]
                res, total = _resample(pts)
                end = pts[-1]
                on = (-20 < end[0] < W + 20) and (-20 < end[1] < H + 20)
                out.append({"pts": np.asarray(pts, np.float32), "path": res, "len": total,
                            "end": end, "on": on, "side": side})
                continue
            a = 14 + (pins / 2 - abs(u)) * pitch * 1.15
            d = abs(u) * pitch * 1.55
            p0 = (x, y)
            p1 = (x + nx * a, y + ny * a)
            p2 = (p1[0] + nx * d + tx * sg * d, p1[1] + ny * d + ty * sg * d)
            L3 = rng.uniform(40, 380)
            if side == 3:
                L3 = rng.uniform(10, 70)
            p3 = (p2[0] + nx * L3, p2[1] + ny * L3)
            pts = [p0, p1, p2, p3]
            if rng.random() < 0.55:
                e = pitch * 2.55 * 0.5          # halber Bahnabstand -> keine Kreuzungen
                sg2 = sg
                p4 = (p3[0] + nx * e + tx * sg2 * e, p3[1] + ny * e + ty * sg2 * e)
                L5 = rng.uniform(30, 260) if side != 3 else rng.uniform(5, 40)
                p5 = (p4[0] + nx * L5, p4[1] + ny * L5)
                pts += [p4, p5]
            res, total = _resample(pts)
            end = pts[-1]
            on = (-20 < end[0] < W + 20) and (-20 < end[1] < H + 20)
            out.append({"pts": np.asarray(pts, np.float32), "path": res, "len": total,
                        "end": end, "on": on, "side": side})
    return out


def bg_traces(seed, center, avoid_r=290, n=80, grid=24):
    """Feines, zufälliges Hintergrund-Netz (Manhattan + 45°)."""
    rng = np.random.default_rng(seed * 131 + 3)
    angs = [0, 45, 90, 135, 180, 225, 270, 315]
    lines, vias, pads = [], [], []
    for _ in range(n):
        x = round(rng.uniform(0, W) / grid) * grid
        y = round(rng.uniform(0, H) / grid) * grid
        if math.hypot(x - center[0], y - center[1]) < avoid_r:
            continue
        ai = rng.integers(0, 8)
        pts = [(x, y)]
        for _s in range(rng.integers(2, 6)):
            a = math.radians(angs[ai])
            L = rng.uniform(40, 260)
            nxp, nyp = pts[-1][0] + math.cos(a) * L, pts[-1][1] + math.sin(a) * L
            if math.hypot(nxp - center[0], nyp - center[1]) < avoid_r:
                break
            pts.append((nxp, nyp))
            ai = (ai + rng.choice([-1, 1])) % 8
        if len(pts) > 1:
            lines.append(np.asarray(pts, np.float32))
            vias.append(pts[0])
            vias.append(pts[-1])
    for _ in range(26):    # SMD-Lötpads-Paare
        x, y = rng.uniform(40, W - 40), rng.uniform(40, H - 40)
        if math.hypot(x - center[0], y - center[1]) < avoid_r + 40:
            continue
        pads.append((x, y, rng.random() < 0.5))
    return lines, vias, pads


def board_image(traces, bg, pal, fade):
    """Statische Platinen-Ebene (additiv, float32 H x W x 3)."""
    lines, vias, pads = bg
    copper = np.asarray(pal["copper"], np.float32)
    m_main = np.zeros((H, W), np.uint8)
    m_bg = np.zeros((H, W), np.uint8)
    for tr in traces:
        p = (tr["pts"] * 16).astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(m_main, [p], False, 255, 3, cv2.LINE_AA, 4)
        if tr["on"]:
            ex, ey = tr["end"]
            cv2.circle(m_main, (int(ex * 16), int(ey * 16)), 7 * 16, 255, 2, cv2.LINE_AA, 4)
    for ln in lines:
        p = (ln * 16).astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(m_bg, [p], False, 255, 2, cv2.LINE_AA, 4)
    for vx, vy in vias:
        cv2.circle(m_bg, (int(vx * 16), int(vy * 16)), 5 * 16, 255, 2, cv2.LINE_AA, 4)
    for x, y, horiz in pads:
        dx, dy = (9, 0) if horiz else (0, 9)
        for sgn in (-1, 1):
            cx, cy = x + sgn * dx, y + sgn * dy
            cv2.rectangle(m_bg, (int((cx - 5) * 16), int((cy - 4) * 16)),
                          (int((cx + 5) * 16), int((cy + 4) * 16)), 255, -1, cv2.LINE_AA, 4)
    a = m_main.astype(np.float32) / 255.0 * 0.30 + m_bg.astype(np.float32) / 255.0 * 0.11
    a *= fade
    # leichter Kupferschimmer (Glow der Bahnen)
    glow = cv2.GaussianBlur(cv2.resize(a, (480, 270), interpolation=cv2.INTER_AREA), (0, 0), 2.0)
    a = a + cv2.resize(glow, (W, H), interpolation=cv2.INTER_LINEAR) * 0.25
    return (a[..., None] * copper[None, None]).astype(np.float32)


# ------------------------------------------------------------------- Blitze
def bolt_path(p0, p1, rng, rough=0.22, iters=7):
    """Mittelpunkt-Verschiebung: gezackter Blitz von p0 nach p1."""
    pts = np.array([p0, p1], np.float32)
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    amp = rough * L
    for _ in range(iters):
        mid = (pts[:-1] + pts[1:]) * 0.5
        seg = pts[1:] - pts[:-1]
        nrm = np.stack([-seg[:, 1], seg[:, 0]], 1)
        nl = np.hypot(nrm[:, 0], nrm[:, 1])[:, None] + 1e-6
        mid += nrm / nl * rng.uniform(-amp, amp, (len(mid), 1)).astype(np.float32)
        new = np.empty((len(pts) + len(mid), 2), np.float32)
        new[0::2] = pts
        new[1::2] = mid
        pts = new
        amp *= 0.55
    return pts


def bolt_tree(p0, p1, rng, branches=2):
    main = bolt_path(p0, p1, rng)
    out = [(main, 1.0)]
    for _ in range(branches):
        i = int(rng.uniform(0.15, 0.7) * len(main))
        a = main[i]
        d = main[min(len(main) - 1, i + 6)] - a
        ang = math.atan2(d[1], d[0]) + rng.uniform(0.35, 0.8) * rng.choice([-1, 1])
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * rng.uniform(0.18, 0.40)
        b = (a[0] + math.cos(ang) * L, a[1] + math.sin(ang) * L)
        out.append((bolt_path(tuple(a), b, rng, rough=0.25, iters=5), 0.55))
    return out


def draw_polyline(canvas, pts, val, thick):
    p = (pts * 16).astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(canvas, [p], False, val, thick, cv2.LINE_AA, 4)


def trail(canvas, path, head_s, length, col, thick=2, pieces=5):
    """Lichtimpuls (Kopf + auslaufender Schweif) auf einer abgetasteten Bahn (5 px)."""
    n = len(path)
    hi = int(min(n - 1, head_s / 5.0))
    lo = int(max(0, (head_s - length) / 5.0))
    if hi - lo < 1:
        return
    edges = np.linspace(lo, hi, pieces + 1).astype(int)
    for k in range(pieces):
        a, b = edges[k], edges[k + 1]
        if b <= a:
            continue
        f = (k + 1) / pieces
        c = tuple(float(v) * f * f for v in col)
        p = (path[a:b + 1] * 16).astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(canvas, [p], False, c, thick, cv2.LINE_AA, 4)
    hx, hy = path[hi]
    cv2.circle(canvas, (int(hx * 16), int(hy * 16)), int(3.2 * 16), tuple(float(v) for v in col), -1, cv2.LINE_AA, 4)
