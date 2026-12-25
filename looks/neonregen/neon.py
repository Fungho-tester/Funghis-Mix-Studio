# -*- coding: utf-8 -*-
"""
Neonregen – Neonröhren (Kopfhörer + Schriftzug), Stadt-Bokeh, Tropfen auf der Scheibe.
`anim` wird von look.py vor dem Laden eingesetzt.
"""
import math
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080


def tube(mask, col, core=(1.0, 1.0, 1.0)):
    """Aus einer Strichmaske eine Neonröhre machen: Farbe, heller Kern, Glow (alles additiv)."""
    m8 = (mask > 0.5).astype(np.uint8)
    dist = cv2.distanceTransform(m8, cv2.DIST_L2, 3)
    mx = max(1.0, float(dist.max()))
    centre = np.clip(dist / mx, 0, 1) ** 1.2
    col = np.asarray(col, np.float32)
    core = np.asarray(core, np.float32)
    rgb = col[None, None] * mask[..., None] * 0.9 + (core * 0.6 + col * 0.4)[None, None] * (centre * mask)[..., None] * 0.9
    g1 = cv2.GaussianBlur(mask, (0, 0), 4)
    small = cv2.resize(mask, (mask.shape[1] // 4, mask.shape[0] // 4), interpolation=cv2.INTER_AREA)
    g2 = cv2.resize(cv2.GaussianBlur(small, (0, 0), 6), (mask.shape[1], mask.shape[0]), interpolation=cv2.INTER_LINEAR)
    glow = col[None, None] * (g1 * 0.9 + g2 * 1.6)[..., None]
    return rgb.astype(np.float32), glow.astype(np.float32)


def sign_masks(box, text, font_path):
    """Masken (Patchgröße) für Bügel, Hörmuscheln, Lautsprecherringe (3 Stück) und Schriftzug."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    S = 3
    cx, cy = w / 2, 270
    R = 215

    def new():
        img = Image.new("L", (w * S, h * S), 0)
        return img, ImageDraw.Draw(img)

    def done(img):
        return np.asarray(img.resize((w, h), Image.LANCZOS), np.float32) / 255.0

    band, d = new()
    d.arc([(cx - R) * S, (cy - R) * S, (cx + R) * S, (cy + R) * S], 192, 348, fill=255, width=9 * S)
    d.arc([(cx - R + 22) * S, (cy - R + 22) * S, (cx + R - 22) * S, (cy + R - 22) * S], 200, 340, fill=255, width=4 * S)
    cups, d2 = new()
    rings = [new() for _ in range(3)]
    for sgn in (-1, 1):
        ex = cx + sgn * (R - 4)
        ey = cy + 60
        # Verbindung Bügel -> Muschel
        a = math.radians(192 if sgn < 0 else 348)
        bx, by = cx + R * math.cos(a), cy + R * math.sin(a)
        d.line([(bx * S, by * S), (ex * S, (ey - 70) * S)], fill=255, width=9 * S)
        d2.rounded_rectangle([(ex - 44) * S, (ey - 78) * S, (ex + 44) * S, (ey + 78) * S], radius=40 * S, outline=255, width=8 * S)
        for k, (img, dr) in enumerate(rings):
            r = 12 + 11 * k
            dr.ellipse([(ex - r) * S, (ey - r * 1.35) * S, (ex + r) * S, (ey + r * 1.35) * S], outline=255, width=4 * S)
    txt, d3 = new()
    font = ImageFont.truetype(font_path, 168 * S)
    d3.text((cx * S, 452 * S), text, font=font, fill=255, anchor="mm", stroke_width=int(1.6 * S), stroke_fill=255)
    return done(band), done(cups), [done(r[0]) for r in rings], done(txt)


def bokeh(pal, seed):
    """Unscharfe Stadtlichter (statisch) + Grundverlauf."""
    rng = np.random.default_rng(seed * 83 + 1)
    img = np.zeros((H // 2, W // 2, 3), np.float32)
    yy = np.arange(H // 2, dtype=np.float32)[:, None, None] / (H // 2)
    img += np.asarray(pal["bg"], np.float32)[None, None] * (0.6 + 0.8 * yy) + np.asarray(pal["haze"], np.float32)[None, None] * (np.exp(-((yy - 0.62) / 0.25) ** 2) * 0.25)
    cols = [pal["a"], pal["b"], pal["warm"], pal["warm"], (1.0, 1.0, 1.0)]
    for _ in range(130):
        x = rng.uniform(0, W // 2)
        y = (rng.uniform(0.18, 1.0) ** 0.7) * H // 2
        r = rng.uniform(4, 22) * (0.5 + y / (H // 2))
        c = np.asarray(cols[rng.integers(0, len(cols))], np.float32) * rng.uniform(0.08, 0.32)
        layer = np.zeros((H // 2, W // 2), np.float32)
        cv2.circle(layer, (int(x * 16), int(y * 16)), int(r * 16), 1.0, -1, cv2.LINE_AA, 4)
        edge = layer - cv2.erode(layer, np.ones((3, 3), np.uint8))
        img += (layer * 0.55 + edge * 0.6)[..., None] * c[None, None]
    img = cv2.GaussianBlur(img, (0, 0), 2.0)
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32)


def droplets(seed, n=420):
    """Stehende Tropfen auf der Scheibe: (rgb additiv, Abdunklung) in voller Größe."""
    rng = np.random.default_rng(seed * 89 + 5)
    hl = np.zeros((H, W), np.float32)
    dk = np.zeros((H, W), np.float32)
    for _ in range(n):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        r = rng.uniform(1.5, 6.5) * (1 if rng.random() < 0.85 else 1.8)
        cv2.circle(dk, (int(x * 16), int(y * 16)), int(r * 16), 1.0, -1, cv2.LINE_AA, 4)
        cv2.ellipse(hl, (int(x * 16), int((y + r * 0.35) * 16)), (int(r * 0.75 * 16), int(r * 0.45 * 16)), 0, 0, 180, 1.0, 1, cv2.LINE_AA, 4)
        cv2.circle(hl, (int((x - r * 0.3) * 16), int((y - r * 0.35) * 16)), int(max(0.8, r * 0.18) * 16), 1.0, -1, cv2.LINE_AA, 4)
    return hl, dk
