# -*- coding: utf-8 -*-
"""
Hochspannung – gezeichnete Teile: der große Chip (Hauptmotiv) und kleine
SMD-Bauteile, die durchs Bild schweben. Alles prozedural mit Pillow,
3-fach überabgetastet. Rückgabe float32 (h, w, 4), vormultipliziertes Alpha.
"""
import math
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SS = 3
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


class Canvas:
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

    def box(self, x0, y0, x1, y1):
        return [*self.p(x0, y0), *self.p(x1, y1)]

    def r(self, v):
        return max(1, int(round(v * self.k * SS)))

    def done(self, img):
        return np.asarray(img.resize((self.W, self.H), Image.LANCZOS), np.float32) / 255.0

    def coords(self):
        yy, xx = np.mgrid[0:self.H, 0:self.W].astype(np.float32)
        return (xx + 0.5) / self.k, (yy + 0.5) / self.k

    def font(self, name, size):
        return ImageFont.truetype(os.path.join(FONTS, name), max(4, int(round(size * self.k * SS))))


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


def noise(h, w, sx, sy, seed):
    gh, gw = max(2, int(h / max(sy, 1)) + 2), max(2, int(w / max(sx, 1)) + 2)
    g = np.random.default_rng(seed).standard_normal((gh, gw)).astype(np.float32)
    return cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)


def metal(cv, base, seed, brushed=True, top=0.35):
    """Gebürstetes Metall / Lötzinn mit Verlauf."""
    X, Y = cv.coords()
    base = np.asarray(base, np.float32)
    n = noise(cv.H, cv.W, 40 * cv.k if brushed else 8 * cv.k, 1.2 * cv.k if brushed else 8 * cv.k, seed)
    hh = cv.H / cv.k
    shade = 0.75 + top * (1 - Y / hh) + (0.06 if brushed else 0.025) * n + 0.10 * np.sin(X * 0.06 + Y * 0.04)
    return base[None, None] * shade[..., None]


def plastic(cv, base, seed):
    """Dunkle Pressmasse mit feiner Körnung."""
    base = np.asarray(base, np.float32)
    n = noise(cv.H, cv.W, 1.5 * cv.k, 1.5 * cv.k, seed)
    return base[None, None] * (1.0 + 0.10 * n)[..., None]


def sheen(cv, mask, strength, angle=0.75, pos=0.32, width=0.10):
    X, Y = cv.coords()
    w, h = cv.W / cv.k, cv.H / cv.k
    u = (X / w) * math.cos(angle) + (Y / h) * math.sin(angle)
    return np.exp(-((u - pos) / width) ** 2) * mask * strength


def tracked_text(d, cv, x, y, text, font, track, fill=255, anchor="mm"):
    """Gesperrter Text, zentriert um (x, y) in Nennkoordinaten."""
    widths = [font.getlength(c) for c in text]
    total = sum(widths) + track * cv.k * SS * (len(text) - 1)
    px, py = cv.p(x, y)
    cx = px - total / 2
    for c, wd in zip(text, widths):
        d.text((cx, py), c, font=font, fill=fill, anchor="lm")
        cx += wd + track * cv.k * SS


# ---------------------------------------------------------------- Hauptchip
def chip_name():
    """Gravur auf dem Chip: DJ-Name ohne „dj“, in Großbuchstaben (dj funghi -> FUNGHI)."""
    import re
    name = re.sub(r"^(dj|DJ|Dj)\s+", "", os.environ.get("ARTIST", "dj funghi").strip()).upper()[:10]
    return name or "LIVE MIX"


def chip(k, pal, seed, label2="145 BPM", pins=12):
    """
    QFP-Chip, Nennmaß 400 x 400 (Gehäuse 300 x 300, Pins 34 lang).
    Liefert rgba + Emissionsebenen (Kern, Rahmen, Pins) + Pin-Spitzen.
    """
    N = 400.0
    cv = Canvas(N, N, k)
    X, Y = cv.coords()
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    c = N / 2
    half = 150.0
    pin_len = 34.0
    pitch = 21.0
    pw = 8.5
    gold = np.asarray(pal["pin"], np.float32)
    body_col = np.asarray(pal["body"], np.float32)
    A = np.asarray(pal["a"], np.float32)
    B = np.asarray(pal["b"], np.float32)

    # Pins (4 Seiten)
    m, d = cv.mask()
    m2, d2 = cv.mask()
    tips = []
    for side in range(4):
        for j in range(pins):
            u = (j - (pins - 1) / 2) * pitch
            if side == 0:   # rechts
                x0, x1, y0, y1 = c + half - 4, c + half + pin_len, c + u - pw / 2, c + u + pw / 2
                tips.append((c + half + pin_len, c + u, 0))
                d2.rectangle(cv.box(x1 - 9, y0, x1, y1), fill=255)
            elif side == 1:  # unten
                x0, x1, y0, y1 = c + u - pw / 2, c + u + pw / 2, c + half - 4, c + half + pin_len
                tips.append((c + u, c + half + pin_len, 1))
                d2.rectangle(cv.box(x0, y1 - 9, x1, y1), fill=255)
            elif side == 2:  # links
                x0, x1, y0, y1 = c - half - pin_len, c - half + 4, c + u - pw / 2, c + u + pw / 2
                tips.append((c - half - pin_len, c + u, 2))
                d2.rectangle(cv.box(x0, y0, x0 + 9, y1), fill=255)
            else:            # oben
                x0, x1, y0, y1 = c + u - pw / 2, c + u + pw / 2, c - half - pin_len, c - half + 4
                tips.append((c + u, c - half - pin_len, 3))
                d2.rectangle(cv.box(x0, y0, x1, y0 + 9), fill=255)
            d.rounded_rectangle(cv.box(x0, y0, x1, y1), radius=cv.r(1.5), fill=255)
    pins_m = cv.done(m)
    tips_m = cv.done(m2)
    over(out, layer(pins_m, metal(cv, gold, seed + 1, brushed=False, top=0.30)))

    # Gehäuse
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(c - half, c - half, c + half, c + half), radius=cv.r(16), fill=255)
    body = cv.done(m)
    over(out, layer(body, plastic(cv, body_col, seed + 2)))
    # Fase: helle Innenkante, dunkler Rand
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(c - half + 9, c - half + 9, c + half - 9, c + half - 9),
                        radius=cv.r(10), outline=255, width=cv.r(1.6))
    over(out, layer(cv.done(m) * 0.55, body_col * 4.0 + 0.05))
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(c - half, c - half, c + half, c + half), radius=cv.r(16),
                        outline=255, width=cv.r(2.2))
    over(out, layer(cv.done(m) * 0.9, gold * 0.55))

    # Glasfenster mit leuchtendem Die
    wh = 72.0
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(c - wh, c - wh - 14, c + wh, c + wh - 14), radius=cv.r(6), fill=255)
    win = cv.done(m)
    over(out, layer(win, body_col * 0.4))
    # Mikrostruktur auf dem Die
    m, d = cv.mask()
    step = 9
    for i in range(-7, 8):
        v = i * step
        d.line([cv.p(c - wh + 6, c - 14 + v), cv.p(c + wh - 6, c - 14 + v)], fill=110, width=cv.r(0.8))
        d.line([cv.p(c + v, c - wh - 8), cv.p(c + v, c + wh - 20)], fill=110, width=cv.r(0.8))
    rng = np.random.default_rng(seed + 5)
    for _ in range(26):
        x0 = c + rng.uniform(-wh + 10, wh - 30)
        y0 = c - 14 + rng.uniform(-wh + 10, wh - 20)
        if rng.random() < 0.5:
            d.rectangle(cv.box(x0, y0, x0 + rng.uniform(10, 30), y0 + rng.uniform(4, 12)), fill=255)
        else:
            d.line([cv.p(x0, y0), cv.p(x0 + rng.uniform(12, 40), y0)], fill=255, width=cv.r(1.6))
    micro = cv.done(m) * win
    rr = np.hypot(X - c, Y - (c - 14)) / wh
    grad = np.clip((X - (c - wh)) / (2 * wh), 0, 1)[..., None]
    col = A[None, None] * (1 - grad) + B[None, None] * grad
    core = (0.35 + 0.9 * np.clip(1 - rr, 0, 1) ** 1.5) * win
    emit_core = col * (core * (0.55 + 0.45 * micro))[..., None] + \
        (np.asarray(pal["white"], np.float32)[None, None] * (np.clip(1 - rr * 1.6, 0, 1) ** 2 * win * 0.8)[..., None])
    # Metallrahmen und Neon-Ring ums Fenster
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(c - wh - 3, c - wh - 17, c + wh + 3, c + wh - 11), radius=cv.r(8),
                        outline=255, width=cv.r(3))
    over(out, layer(cv.done(m), metal(cv, gold, seed + 3, top=0.4)))
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(c - wh - 12, c - wh - 26, c + wh + 12, c + wh - 2), radius=cv.r(12),
                        outline=255, width=cv.r(1.6))
    ring_m = cv.done(m)
    emit_ring = A[None, None] * ring_m[..., None]

    # Beschriftung (eingraviert)
    m, d = cv.mask()
    tracked_text(d, cv, c, c + 92, chip_name(), cv.font("Michroma-Regular.ttf", 15 if len(chip_name()) <= 7 else 11), 4.0)
    tracked_text(d, cv, c, c + 116, label2, cv.font("Rajdhani-SemiBold.ttf", 15), 3.0)
    d.ellipse(cv.box(c - half + 18, c - half + 18, c - half + 32, c - half + 32), outline=255, width=cv.r(1.4))
    txt = cv.done(m)
    over(out, layer(txt * 0.75, gold * 0.75))

    # Lackglanz
    out[..., :3] += (sheen(cv, body * (1 - win), 0.10, pos=0.30, width=0.07)[..., None]
                     * np.asarray(pal["white"], np.float32))
    out[..., :3] += (sheen(cv, win, 0.22, pos=0.36, width=0.05)[..., None]
                     * np.asarray(pal["white"], np.float32))

    emit_pins = np.asarray(pal["a"], np.float32)[None, None] * (tips_m * 0.9 + pins_m * 0.25)[..., None]
    return {
        "rgba": out, "emit_core": emit_core.astype(np.float32), "emit_ring": emit_ring.astype(np.float32),
        "emit_pins": emit_pins.astype(np.float32),
        "tips": [(x * k, y * k, s) for x, y, s in tips],
        "half": half * k, "pin_len": pin_len * k, "pitch": pitch * k, "size": cv.W,
    }


# ------------------------------------------------------------ kleine Bauteile
def _soic(k, pal, seed, pins=4, w=130, h=74, label="FG08"):
    cv = Canvas(w + 20, h + 50, k)
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    x0, y0, x1, y1 = 10, 25, 10 + w, 25 + h
    m, d = cv.mask()
    pitch = w / (pins + 0.5)
    for j in range(pins):
        px = x0 + pitch * (j + 0.75)
        d.rounded_rectangle(cv.box(px - 6, y0 - 20, px + 6, y0 + 2), radius=cv.r(2), fill=255)
        d.rounded_rectangle(cv.box(px - 6, y1 - 2, px + 6, y1 + 20), radius=cv.r(2), fill=255)
    over(out, layer(cv.done(m), metal(cv, pal["tin"], seed, brushed=False)))
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(x0, y0, x1, y1), radius=cv.r(6), fill=255)
    body = cv.done(m)
    over(out, layer(body, plastic(cv, pal["body"], seed + 1) * 1.3))
    m, d = cv.mask()
    d.ellipse(cv.box(x0 + 9, y0 + 9, x0 + 19, y0 + 19), outline=255, width=cv.r(1.2))
    tracked_text(d, cv, (x0 + x1) / 2, (y0 + y1) / 2 + 2, label, cv.font("Rajdhani-SemiBold.ttf", 20), 3)
    over(out, layer(cv.done(m) * 0.7, np.asarray(pal["tin"], np.float32) * 0.8))
    out[..., :3] += sheen(cv, body, 0.12, pos=0.35)[..., None] * np.asarray(pal["white"], np.float32)
    return out


def _qfp_small(k, pal, seed):
    cv = Canvas(150, 150, k)
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    c, hb = 75, 46
    m, d = cv.mask()
    for j in range(7):
        u = (j - 3) * 11
        d.rectangle(cv.box(c + hb - 2, c + u - 3.5, c + hb + 18, c + u + 3.5), fill=255)
        d.rectangle(cv.box(c - hb - 18, c + u - 3.5, c - hb + 2, c + u + 3.5), fill=255)
        d.rectangle(cv.box(c + u - 3.5, c + hb - 2, c + u + 3.5, c + hb + 18), fill=255)
        d.rectangle(cv.box(c + u - 3.5, c - hb - 18, c + u + 3.5, c - hb + 2), fill=255)
    over(out, layer(cv.done(m), metal(cv, pal["pin"], seed, brushed=False)))
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(c - hb, c - hb, c + hb, c + hb), radius=cv.r(6), fill=255)
    body = cv.done(m)
    over(out, layer(body, plastic(cv, pal["body"], seed + 1) * 1.3))
    m, d = cv.mask()
    d.ellipse(cv.box(c - hb + 8, c - hb + 8, c - hb + 17, c - hb + 17), outline=255, width=cv.r(1.2))
    tracked_text(d, cv, c, c - 6, "DJF", cv.font("Michroma-Regular.ttf", 14), 2)
    tracked_text(d, cv, c, c + 16, "2026", cv.font("Rajdhani-SemiBold.ttf", 13), 2)
    over(out, layer(cv.done(m) * 0.7, np.asarray(pal["pin"], np.float32) * 0.7))
    out[..., :3] += sheen(cv, body, 0.12, pos=0.35)[..., None] * np.asarray(pal["white"], np.float32)
    return out


def _resistor(k, pal, seed, text="103", body_col=None, mark=True):
    cv = Canvas(140, 70, k)
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(10, 14, 36, 56), radius=cv.r(4), fill=255)
    d.rounded_rectangle(cv.box(104, 14, 130, 56), radius=cv.r(4), fill=255)
    over(out, layer(cv.done(m), metal(cv, pal["tin"], seed, brushed=False, top=0.45)))
    m, d = cv.mask()
    d.rectangle(cv.box(32, 16, 108, 54), fill=255)
    body = cv.done(m)
    bc = body_col if body_col is not None else np.asarray(pal["body"], np.float32) * 1.2
    over(out, layer(body, plastic(cv, bc, seed + 1)))
    if mark:
        m, d = cv.mask()
        tracked_text(d, cv, 70, 36, text, cv.font("Rajdhani-SemiBold.ttf", 22), 2)
        over(out, layer(cv.done(m) * 0.85, pal["white"]))
    out[..., :3] += sheen(cv, body, 0.10, angle=1.4, pos=0.4)[..., None] * np.asarray(pal["white"], np.float32)
    return out


def _elko(k, pal, seed):
    cv = Canvas(90, 170, k)
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    X, Y = cv.coords()
    m, d = cv.mask()
    d.line([cv.p(32, 118), cv.p(32, 166)], fill=255, width=cv.r(3))
    d.line([cv.p(58, 118), cv.p(58, 160)], fill=255, width=cv.r(3))
    over(out, layer(cv.done(m), metal(cv, pal["tin"], seed, brushed=False)))
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(12, 8, 78, 124), radius=cv.r(10), fill=255)
    body = cv.done(m)
    cyl = 0.45 + 0.75 * np.cos(np.clip((X - 45) / 33, -1.3, 1.3) * 1.1)
    col = np.asarray(pal["b"], np.float32) * 0.35 + 0.05
    over(out, layer(body, col[None, None] * cyl[..., None]))
    m, d = cv.mask()
    d.rectangle(cv.box(58, 8, 70, 124), fill=255)
    over(out, layer(cv.done(m) * body * 0.8, np.asarray(pal["tin"], np.float32) * 0.6 * cyl[..., None]))
    m, d = cv.mask()
    for y in (30, 54, 78, 102):
        d.line([cv.p(60, y), cv.p(68, y)], fill=255, width=cv.r(2.5))
    d.line([cv.p(12, 20), cv.p(78, 20)], fill=255, width=cv.r(1.5))
    over(out, layer(cv.done(m) * body, col * 0.6))
    out[..., :3] += (np.exp(-((X - 30) / 6) ** 2) * body * 0.30)[..., None] * np.asarray(pal["white"], np.float32)
    return out


def _led(k, pal, seed):
    cv = Canvas(80, 160, k)
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    X, Y = cv.coords()
    m, d = cv.mask()
    d.line([cv.p(30, 96), cv.p(30, 156)], fill=255, width=cv.r(3))
    d.line([cv.p(50, 96), cv.p(50, 146)], fill=255, width=cv.r(3))
    over(out, layer(cv.done(m), metal(cv, pal["tin"], seed, brushed=False)))
    m, d = cv.mask()
    d.pieslice(cv.box(14, 14, 66, 66), 180, 360, fill=255)
    d.rectangle(cv.box(14, 40, 66, 92), fill=255)
    d.rectangle(cv.box(10, 88, 70, 98), fill=255)
    dome = cv.done(m)
    A = np.asarray(pal["a"], np.float32)
    glow = np.clip(1.15 - np.hypot(X - 40, Y - 48) / 40, 0, 1)
    over(out, layer(dome * 0.85, A * 0.5))
    out[..., :3] += (A[None, None] * (glow * dome * 1.1)[..., None]) + \
        (np.asarray(pal["white"], np.float32)[None, None] * (np.exp(-((X - 28) / 4) ** 2) * dome * 0.35)[..., None])
    return out


def components(pal, seed):
    k = 0.85
    return [
        _soic(k, pal, seed + 10),
        _qfp_small(k, pal, seed + 20),
        _resistor(k, pal, seed + 30, "103"),
        _resistor(k, pal, seed + 40, "", body_col=np.asarray(pal["cer"], np.float32), mark=False),
        _elko(k, pal, seed + 50),
        _led(k, pal, seed + 60),
        _soic(k, pal, seed + 70, pins=3, w=100, h=60, label="145"),
    ]
