# -*- coding: utf-8 -*-
"""
Ätherwellen – gezeichnete Sprites (Röhrenradios und Noten).

Alles wird prozedural mit Pillow gezeichnet (3-fach überabgetastet und
heruntergerechnet = saubere Kanten). Rückgabe immer als float32-Array
(h, w, 4) mit vormultipliziertem Alpha (rgb * a, a).
"""
import math

import numpy as np
from PIL import Image, ImageDraw

try:
    import opensimplex
except ImportError:  # Fallback, falls opensimplex fehlt
    opensimplex = None

SS = 3  # Überabtastung beim Zeichnen


# ---------------------------------------------------------------- Grundlagen
class Canvas:
    """Zeichenfläche in Nenn-Koordinaten (w x h), skaliert mit k."""

    def __init__(self, w, h, k):
        self.k = k
        self.W = int(round(w * k))
        self.H = int(round(h * k))

    def mask(self):
        img = Image.new("L", (self.W * SS, self.H * SS), 0)
        return img, ImageDraw.Draw(img)

    def p(self, x, y):
        s = self.k * SS
        return (x * s, y * s)

    def pts(self, lst):
        return [self.p(x, y) for x, y in lst]

    def box(self, x0, y0, x1, y1):
        return [*self.p(x0, y0), *self.p(x1, y1)]

    def r(self, v):
        return max(1, int(round(v * self.k * SS)))

    def done(self, img):
        return np.asarray(img.resize((self.W, self.H), Image.LANCZOS), np.float32) / 255.0

    def coords(self):
        yy, xx = np.mgrid[0:self.H, 0:self.W].astype(np.float32)
        return (xx + 0.5) / self.k, (yy + 0.5) / self.k


def layer(mask, rgb):
    rgb = np.asarray(rgb, np.float32)
    if rgb.ndim == 1:
        rgb = np.broadcast_to(rgb, mask.shape + (3,))
    m = mask[..., None]
    return np.concatenate([rgb * m, m], -1).astype(np.float32)


def over(dst, src):
    dst *= (1.0 - src[..., 3:4])
    dst += src
    return dst


def closed_line(d, pts, width):
    d.line(list(pts) + [pts[0], pts[1]], fill=255, width=width, joint="curve")


def pointed_arch(cx, yb, hw, d, n=40):
    """Spitzbogen von links unten nach rechts unten (d=0 -> Rundbogen)."""
    R = hw + d
    th_apex = math.acos(-d / R) if d > 0 else math.pi / 2
    pts = []
    for th in np.linspace(math.pi, th_apex, n):
        pts.append((cx + d + R * math.cos(th), yb - R * math.sin(th)))
    for th in np.linspace(math.pi - th_apex, 0, n)[1:]:
        pts.append((cx - d + R * math.cos(th), yb - R * math.sin(th)))
    return pts


def ellipse_pts(cx, cy, rx, ry, ang_deg, n=48):
    a = math.radians(ang_deg)
    ca, sa = math.cos(a), math.sin(a)
    out = []
    for t in np.linspace(0, 2 * math.pi, n, endpoint=False):
        x, y = rx * math.cos(t), ry * math.sin(t)
        out.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    return out


def bezier(p0, p1, p2, p3, n=24):
    out = []
    for t in np.linspace(0, 1, n):
        u = 1 - t
        out.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                    u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def smooth_noise(h, w, sx, sy, seed):
    """Glattes Rauschen (h, w); sx/sy = Strukturgröße in Pixeln."""
    gh, gw = max(2, int(h / sy) + 2), max(2, int(w / sx) + 2)
    if opensimplex is not None and gh * gw <= 60000:
        opensimplex.seed(int(seed))
        g = opensimplex.noise2array(np.arange(gw, dtype=np.float64) * 0.7,
                                    np.arange(gh, dtype=np.float64) * 0.7).astype(np.float32)
    else:
        g = np.random.default_rng(seed).standard_normal((gh, gw)).astype(np.float32) * 0.5
    import cv2
    return cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)


def wood(cv, cx, hw, pal, seed):
    """Dunkles, lackiertes Holz mit Maserung und Zylinder-Schattierung."""
    X, Y = cv.coords()
    base = np.asarray(pal["wood"], np.float32)
    grain = smooth_noise(cv.H, cv.W, 3.0 * cv.k, 60.0 * cv.k, seed)
    fine = smooth_noise(cv.H, cv.W, 1.2 * cv.k, 25.0 * cv.k, seed + 11)
    g = 0.86 + 0.16 * np.tanh(grain * 2.2) + 0.06 * fine
    cyl = 0.62 + 0.48 * np.cos(np.clip((X - cx) / max(hw, 1), -1.4, 1.4) * 1.05)
    vert = 1.0 - 0.18 * (Y / (cv.H / cv.k))
    return base[None, None, :] * (g * cyl * vert)[..., None]


def gold_col(cv, pal, top_boost=0.35):
    X, Y = cv.coords()
    hh = cv.H / cv.k
    gold = np.asarray(pal["gold"], np.float32)
    shade = 0.78 + top_boost * (1.0 - Y / hh) + 0.10 * np.sin(X * 0.09 + Y * 0.05)
    return gold[None, None, :] * shade[..., None]


def specular(cv, mask, x_center, width, strength, y0=0.0, y1=None):
    X, Y = cv.coords()
    y1 = y1 if y1 is not None else cv.H / cv.k
    vy = np.clip((Y - y0) / max(y1 - y0, 1), 0, 1)
    fall = np.clip(np.sin(vy * math.pi), 0, 1) ** 0.7
    s = np.exp(-((X - x_center) / width) ** 2) * fall * mask * strength
    return s


# ------------------------------------------------------- Hauptmotiv: Kathedrale
def cathedral(k, pal, seed):
    """Kathedralen-Röhrenradio (Nennmaß 400 x 500)."""
    cv = Canvas(400, 500, k)
    X, Y = cv.coords()
    cx = 200.0
    out = np.zeros((cv.H, cv.W, 4), np.float32)

    def body_poly(inset):
        hw = 180 - inset
        return pointed_arch(cx, 248, hw, 62) + [(cx + hw, 466 - inset), (cx - hw, 466 - inset)]

    woodc = wood(cv, cx, 180, pal, seed)
    goldc = gold_col(cv, pal)

    # Sockel
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(6, 458, 394, 494), radius=cv.r(9), fill=255)
    plinth = cv.done(m)
    over(out, layer(plinth, woodc * 0.75))
    m, d = cv.mask()
    d.line([cv.p(14, 466), cv.p(386, 466)], fill=255, width=cv.r(2))
    over(out, layer(cv.done(m) * plinth, goldc * 0.9))

    # Korpus
    m, d = cv.mask()
    d.polygon(cv.pts(body_poly(0)), fill=255)
    body = cv.done(m)
    over(out, layer(body, woodc))

    # Lautsprecher-Stoff (Spitzbogen)
    gpoly = pointed_arch(cx, 252, 124, 42) + [(cx + 124, 304), (cx - 124, 304)]
    m, d = cv.mask()
    d.polygon(cv.pts(gpoly), fill=255)
    grille = cv.done(m)
    over(out, layer(grille, np.asarray(pal["wood"], np.float32) * 0.22))

    # Art-Deco-Sonnenstrahlen als Holzgitter
    m, d = cv.mask()
    fx, fy = cx, 338
    for ang in range(196, 345, 16):
        a = math.radians(ang)
        d.line([cv.p(fx, fy), cv.p(fx + 320 * math.cos(a), fy + 320 * math.sin(a))],
               fill=255, width=cv.r(6.5))
    d.line([cv.p(cx, 338), cv.p(cx, 60)], fill=255, width=cv.r(7))
    d.ellipse(cv.box(cx - 34, 304 - 34, cx + 34, 304 + 34), fill=255)
    fret = cv.done(m) * grille
    over(out, layer(fret, woodc * 1.35))
    # feine Goldkante am Gitter
    m, d = cv.mask()
    for ang in range(196, 345, 16):
        a = math.radians(ang)
        d.line([cv.p(fx + 40 * math.cos(a), fy + 40 * math.sin(a)),
                cv.p(fx + 320 * math.cos(a), fy + 320 * math.sin(a))], fill=255, width=cv.r(1.0))
    over(out, layer(cv.done(m) * grille * 0.35, goldc))

    opening = grille * (1.0 - fret)
    rr = np.hypot((X - cx) / 125.0, (Y - 215.0) / 120.0)
    weave = 0.86 + 0.14 * np.sin(X * 2.3) * np.sin(Y * 2.3)
    emit_g = np.asarray(pal["light"], np.float32)[None, None, :] * \
        (np.clip(1.25 - 0.75 * rr, 0, 1.2) * weave * opening)[..., None]

    # Rahmen um den Lautsprecher
    m, d = cv.mask()
    closed_line(d, cv.pts(gpoly), cv.r(3.2))
    over(out, layer(cv.done(m), goldc))

    # Goldene Zierlinien am Korpus
    for inset, wid, op in ((1.5, 2.6, 1.0), (10, 1.6, 0.85), (17, 0.9, 0.6)):
        m, d = cv.mask()
        closed_line(d, cv.pts(body_poly(inset)), cv.r(wid))
        over(out, layer(cv.done(m) * op, goldc))

    # Skala (Halbmond)
    dcx, dcy, drad = cx, 402.0, 64.0
    m, d = cv.mask()
    d.pieslice(cv.box(dcx - drad, dcy - drad, dcx + drad, dcy + drad), 180, 360, fill=255)
    dial = cv.done(m)
    m, d = cv.mask()
    for i, ang in enumerate(range(188, 353, 8)):
        a = math.radians(ang)
        r0 = 44 if i % 3 == 0 else 50
        d.line([cv.p(dcx + r0 * math.cos(a), dcy + r0 * math.sin(a)),
                cv.p(dcx + 58 * math.cos(a), dcy + 58 * math.sin(a))], fill=255, width=cv.r(1.3))
    d.arc(cv.box(dcx - 40, dcy - 40, dcx + 40, dcy + 40), 185, 355, fill=255, width=cv.r(1))
    ticks = cv.done(m)
    over(out, layer(dial, np.asarray(pal["wood"], np.float32) * 0.3))
    rd = np.hypot(X - dcx, Y - dcy) / drad
    emit_d = np.asarray(pal["dial"], np.float32)[None, None, :] * \
        ((0.55 + 0.5 * np.clip(1 - rd, 0, 1)) * dial * (1 - 0.85 * ticks))[..., None]
    m, d = cv.mask()
    d.arc(cv.box(dcx - drad - 5, dcy - drad - 5, dcx + drad + 5, dcy + drad + 5), 180, 360,
          fill=255, width=cv.r(3))
    d.line([cv.p(dcx - drad - 7, dcy + 1), cv.p(dcx + drad + 7, dcy + 1)], fill=255, width=cv.r(3))
    over(out, layer(cv.done(m), goldc))

    # Knöpfe
    for kx, kr in ((122, 15), (200, 18), (278, 15)):
        ky = 438
        m, d = cv.mask()
        d.ellipse(cv.box(kx - kr, ky - kr, kx + kr, ky + kr), fill=255)
        knob = cv.done(m)
        kshade = 0.6 + 0.6 * np.clip(1 - np.hypot(X - kx + kr * 0.35, Y - ky + kr * 0.35) / (kr * 1.3), 0, 1)
        over(out, layer(knob, np.asarray(pal["wood"], np.float32) * 1.4 * kshade[..., None]))
        m, d = cv.mask()
        d.ellipse(cv.box(kx - kr, ky - kr, kx + kr, ky + kr), outline=255, width=cv.r(2.2))
        d.ellipse(cv.box(kx - kr * 0.45, ky - kr * 0.45, kx + kr * 0.45, ky + kr * 0.45), outline=255, width=cv.r(1))
        over(out, layer(cv.done(m), goldc))

    # Lackglanz
    spec = specular(cv, body, cx - 118, 13, 0.20, 20, 460) + specular(cv, body, cx + 140, 6, 0.08, 60, 440)
    out[..., :3] += spec[..., None] * np.asarray(pal["cream"], np.float32)

    return {
        "rgba": out.astype(np.float32),
        "emit_g": emit_g.astype(np.float32),
        "emit_d": emit_d.astype(np.float32),
        "speaker": (cx * k, 215 * k),
        "dial": (dcx * k, dcy * k, 54 * k),
        "bottom": 494 * k,
    }


# ----------------------------------------------------------- Flug-Radios
def _bake(res, gi=0.85, di=0.95):
    rgba = res["rgba"].copy()
    rgba[..., :3] += res["emit_g"] * gi + res["emit_d"] * di
    return rgba


def tableradio(k, pal, seed):
    """Breites Tischradio mit rundem Lautsprecher und Skalenfenster (300 x 200)."""
    cv = Canvas(300, 205, k)
    X, Y = cv.coords()
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    woodc = wood(cv, 150, 140, pal, seed)
    goldc = gold_col(cv, pal)
    for fx in (40, 245):
        m, d = cv.mask()
        d.rounded_rectangle(cv.box(fx, 180, fx + 18, 200), radius=cv.r(3), fill=255)
        over(out, layer(cv.done(m), woodc * 0.6))
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(8, 18, 292, 186), radius=cv.r(30), fill=255)
    body = cv.done(m)
    over(out, layer(body, woodc))
    for inset, wid, op in ((2, 2.4, 1.0), (10, 1.2, 0.7)):
        m, d = cv.mask()
        d.rounded_rectangle(cv.box(8 + inset, 18 + inset, 292 - inset, 186 - inset),
                            radius=cv.r(30 - inset), outline=255, width=cv.r(wid))
        over(out, layer(cv.done(m) * op, goldc))
    # runder Lautsprecher
    sx, sy, sr = 92.0, 102.0, 58.0
    m, d = cv.mask()
    d.ellipse(cv.box(sx - sr, sy - sr, sx + sr, sy + sr), fill=255)
    spk = cv.done(m)
    over(out, layer(spk, np.asarray(pal["wood"], np.float32) * 0.25))
    m, d = cv.mask()
    for rr in (18, 34, 48):
        d.ellipse(cv.box(sx - rr, sy - rr, sx + rr, sy + rr), outline=255, width=cv.r(5))
    d.line([cv.p(sx - sr, sy), cv.p(sx + sr, sy)], fill=255, width=cv.r(5))
    d.line([cv.p(sx, sy - sr), cv.p(sx, sy + sr)], fill=255, width=cv.r(5))
    fret = cv.done(m) * spk
    over(out, layer(fret, woodc * 1.3))
    rr_ = np.hypot(X - sx, Y - sy) / sr
    emit_g = np.asarray(pal["light"], np.float32)[None, None, :] * \
        (np.clip(1.2 - 0.8 * rr_, 0, 1) * spk * (1 - fret))[..., None]
    m, d = cv.mask()
    d.ellipse(cv.box(sx - sr, sy - sr, sx + sr, sy + sr), outline=255, width=cv.r(2.5))
    over(out, layer(cv.done(m), goldc))
    # Skalenfenster
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(168, 50, 272, 104), radius=cv.r(6), fill=255)
    dial = cv.done(m)
    m, d = cv.mask()
    for i, x in enumerate(np.linspace(176, 264, 12)):
        d.line([cv.p(x, 58 if i % 3 == 0 else 64), cv.p(x, 72)], fill=255, width=cv.r(1.2))
    d.line([cv.p(222, 54), cv.p(214, 100)], fill=255, width=cv.r(2))
    ticks = cv.done(m)
    emit_d = np.asarray(pal["dial"], np.float32)[None, None, :] * (dial * (1 - 0.85 * ticks) * 0.85)[..., None]
    over(out, layer(dial, np.asarray(pal["wood"], np.float32) * 0.3))
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(166, 48, 274, 106), radius=cv.r(7), outline=255, width=cv.r(2.4))
    over(out, layer(cv.done(m), goldc))
    for kx in (190, 250):
        m, d = cv.mask()
        d.ellipse(cv.box(kx - 15, 140 - 15, kx + 15, 140 + 15), fill=255)
        over(out, layer(cv.done(m), np.asarray(pal["wood"], np.float32) * 1.6))
        m, d = cv.mask()
        d.ellipse(cv.box(kx - 15, 140 - 15, kx + 15, 140 + 15), outline=255, width=cv.r(2.2))
        over(out, layer(cv.done(m), goldc))
    out[..., :3] += (specular(cv, body, 60, 10, 0.16, 18, 186)[..., None] *
                     np.asarray(pal["cream"], np.float32))
    return _bake({"rgba": out, "emit_g": emit_g, "emit_d": emit_d})


def portable(k, pal, seed):
    """Kofferradio mit Tragegriff und Teleskopantenne (290 x 240)."""
    cv = Canvas(290, 240, k)
    X, Y = cv.coords()
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    woodc = wood(cv, 130, 120, pal, seed)
    goldc = gold_col(cv, pal)
    # Antenne
    m, d = cv.mask()
    d.line([cv.p(222, 60), cv.p(276, 8)], fill=255, width=cv.r(2.2))
    d.ellipse(cv.box(271, 3, 281, 13), fill=255)
    over(out, layer(cv.done(m), goldc))
    # Griff
    m, d = cv.mask()
    d.arc(cv.box(58, 12, 202, 118), 190, 350, fill=255, width=cv.r(9))
    over(out, layer(cv.done(m), woodc * 0.7))
    m, d = cv.mask()
    d.arc(cv.box(58, 12, 202, 118), 192, 348, fill=255, width=cv.r(1.4))
    over(out, layer(cv.done(m) * 0.8, goldc))
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(12, 56, 248, 228), radius=cv.r(24), fill=255)
    body = cv.done(m)
    over(out, layer(body, woodc))
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(14, 58, 246, 226), radius=cv.r(22), outline=255, width=cv.r(2.4))
    over(out, layer(cv.done(m), goldc))
    # Lamellen-Lautsprecher
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(32, 80, 158, 206), radius=cv.r(10), fill=255)
    spk = cv.done(m)
    over(out, layer(spk, np.asarray(pal["wood"], np.float32) * 0.25))
    m, d = cv.mask()
    for y in np.arange(88, 206, 11):
        d.line([cv.p(30, y), cv.p(160, y)], fill=255, width=cv.r(5))
    fret = cv.done(m) * spk
    over(out, layer(fret, woodc * 1.3))
    rr_ = np.hypot((X - 95) / 70, (Y - 143) / 70)
    emit_g = np.asarray(pal["light"], np.float32)[None, None, :] * \
        (np.clip(1.2 - 0.8 * rr_, 0, 1) * spk * (1 - fret))[..., None]
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(31, 79, 159, 207), radius=cv.r(10), outline=255, width=cv.r(2))
    over(out, layer(cv.done(m), goldc))
    # runde Skala + Knopf
    dx, dy, dr = 205.0, 120.0, 30.0
    m, d = cv.mask()
    d.ellipse(cv.box(dx - dr, dy - dr, dx + dr, dy + dr), fill=255)
    dial = cv.done(m)
    m, d = cv.mask()
    for ang in range(0, 360, 24):
        a = math.radians(ang)
        d.line([cv.p(dx + 20 * math.cos(a), dy + 20 * math.sin(a)),
                cv.p(dx + 27 * math.cos(a), dy + 27 * math.sin(a))], fill=255, width=cv.r(1.2))
    d.line([cv.p(dx, dy), cv.p(dx + 22 * math.cos(-1.0), dy + 22 * math.sin(-1.0))], fill=255, width=cv.r(2))
    ticks = cv.done(m)
    over(out, layer(dial, np.asarray(pal["wood"], np.float32) * 0.3))
    emit_d = np.asarray(pal["dial"], np.float32)[None, None, :] * (dial * (1 - 0.85 * ticks) * 0.85)[..., None]
    m, d = cv.mask()
    d.ellipse(cv.box(dx - dr - 3, dy - dr - 3, dx + dr + 3, dy + dr + 3), outline=255, width=cv.r(2.6))
    d.ellipse(cv.box(dx - 12, 185 - 12, dx + 12, 185 + 12), outline=255, width=cv.r(2.2))
    over(out, layer(cv.done(m), goldc))
    out[..., :3] += (specular(cv, body, 40, 8, 0.15, 56, 228)[..., None] *
                     np.asarray(pal["cream"], np.float32))
    return _bake({"rgba": out, "emit_g": emit_g, "emit_d": emit_d})


def tombstone(k, pal, seed):
    """Hochformatiges „Grabstein“-Radio mit Rundbogen (220 x 290)."""
    cv = Canvas(220, 290, k)
    X, Y = cv.coords()
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    woodc = wood(cv, 110, 100, pal, seed)
    goldc = gold_col(cv, pal)

    def bpoly(inset):
        hw = 100 - inset
        return pointed_arch(110, 112, hw, 0) + [(110 + hw, 276 - inset), (110 - hw, 276 - inset)]

    m, d = cv.mask()
    d.polygon(cv.pts(bpoly(0)), fill=255)
    body = cv.done(m)
    over(out, layer(body, woodc))
    for inset, wid, op in ((1.5, 2.4, 1.0), (9, 1.2, 0.7)):
        m, d = cv.mask()
        closed_line(d, cv.pts(bpoly(inset)), cv.r(wid))
        over(out, layer(cv.done(m) * op, goldc))
    gpoly = pointed_arch(110, 100, 62, 0) + [(172, 176), (48, 176)]
    m, d = cv.mask()
    d.polygon(cv.pts(gpoly), fill=255)
    spk = cv.done(m)
    over(out, layer(spk, np.asarray(pal["wood"], np.float32) * 0.25))
    m, d = cv.mask()
    for x in (76, 110, 144):
        d.line([cv.p(x, 30), cv.p(x, 180)], fill=255, width=cv.r(7))
    d.line([cv.p(40, 132), cv.p(180, 132)], fill=255, width=cv.r(5))
    fret = cv.done(m) * spk
    over(out, layer(fret, woodc * 1.3))
    rr_ = np.hypot((X - 110) / 62, (Y - 110) / 70)
    emit_g = np.asarray(pal["light"], np.float32)[None, None, :] * \
        (np.clip(1.2 - 0.8 * rr_, 0, 1) * spk * (1 - fret))[..., None]
    m, d = cv.mask()
    closed_line(d, cv.pts(gpoly), cv.r(2.4))
    over(out, layer(cv.done(m), goldc))
    dx, dy, dr = 110.0, 212.0, 24.0
    m, d = cv.mask()
    d.ellipse(cv.box(dx - dr, dy - dr, dx + dr, dy + dr), fill=255)
    dial = cv.done(m)
    m, d = cv.mask()
    for ang in range(180, 361, 20):
        a = math.radians(ang)
        d.line([cv.p(dx + 15 * math.cos(a), dy + 15 * math.sin(a)),
                cv.p(dx + 21 * math.cos(a), dy + 21 * math.sin(a))], fill=255, width=cv.r(1.1))
    d.line([cv.p(dx, dy), cv.p(dx - 10, dy - 16)], fill=255, width=cv.r(1.8))
    ticks = cv.done(m)
    over(out, layer(dial, np.asarray(pal["wood"], np.float32) * 0.3))
    emit_d = np.asarray(pal["dial"], np.float32)[None, None, :] * (dial * (1 - 0.85 * ticks) * 0.85)[..., None]
    m, d = cv.mask()
    d.ellipse(cv.box(dx - dr - 3, dy - dr - 3, dx + dr + 3, dy + dr + 3), outline=255, width=cv.r(2.4))
    for kx in (58, 162):
        d.ellipse(cv.box(kx - 10, 248 - 10, kx + 10, 248 + 10), outline=255, width=cv.r(2))
    over(out, layer(cv.done(m), goldc))
    out[..., :3] += (specular(cv, body, 42, 8, 0.16, 10, 276)[..., None] *
                     np.asarray(pal["cream"], np.float32))
    return _bake({"rgba": out, "emit_g": emit_g, "emit_d": emit_d})


def flying_radios(pal, seed):
    k = 0.62
    return [
        _bake(cathedral(0.52, pal, seed + 101)),
        tableradio(k, pal, seed + 202),
        portable(k, pal, seed + 303),
        tombstone(k, pal, seed + 404),
    ]


# ------------------------------------------------------------------ Noten
def _note_color(cv, mask, pal, tint):
    X, Y = cv.coords()
    hh = cv.H / cv.k
    top = np.asarray(pal["cream"], np.float32)
    bot = np.asarray(pal["gold"], np.float32)
    if tint:
        bot = 0.45 * bot + 0.55 * np.asarray(pal["a"], np.float32)
        top = 0.7 * top + 0.3 * np.asarray(pal["a"], np.float32)
    v = np.clip(Y / hh, 0, 1)[..., None]
    col = top[None, None] * (1 - v) + bot[None, None] * v
    col = col * (0.85 + 0.25 * np.sin(X * 0.05 - Y * 0.03))[..., None]
    return layer(mask, col)


def _head(d, cv, cx, cy, hollow=False):
    d.polygon(cv.pts(ellipse_pts(cx, cy, 25, 17.5, -24)), fill=255)
    if hollow:
        d.polygon(cv.pts(ellipse_pts(cx, cy, 17, 8.0, -38)), fill=0)


def _stem(d, cv, x, y0, y1):
    d.rectangle(cv.box(x - 3.2, y1, x + 3.2, y0), fill=255)


def note_shapes():
    """Liste von Zeichenfunktionen (Nennmaß ~140 x 170)."""
    def quarter(d, cv):
        _head(d, cv, 44, 140)
        _stem(d, cv, 66, 134, 16)

    def half(d, cv):
        _head(d, cv, 44, 140, hollow=True)
        _stem(d, cv, 66, 134, 16)

    def eighth(d, cv):
        _head(d, cv, 44, 140)
        _stem(d, cv, 66, 134, 16)
        outer = bezier((69, 16), (76, 44), (124, 54), (106, 114))
        inner = bezier((106, 114), (114, 74), (86, 66), (69, 52))
        d.polygon(cv.pts(outer + inner), fill=255)

    def beamed(d, cv):
        _head(d, cv, 36, 146)
        _head(d, cv, 108, 128)
        _stem(d, cv, 58, 140, 30)
        _stem(d, cv, 130, 122, 12)
        d.polygon(cv.pts([(55, 26), (133, 8), (133, 26), (55, 44)]), fill=255)

    def sixteenth(d, cv):
        beamed(d, cv)
        d.polygon(cv.pts([(55, 54), (133, 36), (133, 50), (55, 68)]), fill=255)

    return [quarter, eighth, beamed, sixteenth, half, eighth]


def notes(pal, k=1.0):
    out = []
    for tint in (False, True):
        for shp in note_shapes():
            cv = Canvas(150, 172, k)
            m, d = cv.mask()
            shp(d, cv)
            mask = cv.done(m)
            spr = _note_color(cv, mask, pal, tint)
            # Glanzpunkt auf dem Notenkopf
            X, Y = cv.coords()
            hl = np.exp(-(((X - 36) / 9) ** 2 + ((Y - 133) / 5) ** 2)) * mask * 0.55
            spr[..., :3] += hl[..., None] * np.asarray(pal["cream"], np.float32)
            out.append(spr)
    return out
