# -*- coding: utf-8 -*-
"""
Rillenglanz – Schallplatte (statischer Teil + drehendes Label), Tonarm.
`anim` wird von look.py vor dem Laden eingesetzt.
"""
import math
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


def disc(R, pal, seed, light_ang=-0.75):
    """
    Platte ohne Label (rotationssymmetrisch -> muss nicht gedreht werden).
    Liefert rgba (2R+40)² und sheen (additiver Rillenglanz, im Takt verstärkbar).
    """
    rng = np.random.default_rng(seed)
    size = 2 * R + 40
    c = size / 2
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) + 0.5
    dx, dy = xx - c, yy - c
    r = np.hypot(dx, dy)
    th = np.arctan2(dy, dx)
    # Rillen: feine Ringe + Spurpausen
    rings = rng.normal(0, 1, 4000).astype(np.float32)
    ridx = np.clip((r * 6).astype(np.int32), 0, 3999)
    groove = 0.55 + 0.25 * np.sin(r * 2.6) + 0.12 * rings[ridx]
    gaps = np.ones_like(r)
    for g in np.linspace(0.42, 0.93, 6)[1:-1] + rng.uniform(-0.02, 0.02, 4):
        gaps *= 1 - 0.75 * np.exp(-((r / R - g) / 0.006) ** 2)
    lead = (r / R > 0.955)
    vin = (r <= R).astype(np.float32)
    vin = np.clip(R + 0.5 - r, 0, 1)
    label_r = R * 0.35
    vin *= np.clip(r - (label_r - 2), 0, 1)
    base = np.asarray(pal["vinyl"], np.float32)
    col = base[None, None] * (0.75 + 0.35 * groove * gaps)[..., None]
    col *= np.where(lead, 0.8, 1.0)[..., None]
    # Anisotroper Glanz: zwei gegenüberliegende Keile (Licht von oben links)
    d1 = np.angle(np.exp(1j * (th - light_ang)))
    d2 = np.angle(np.exp(1j * (th - light_ang - math.pi)))
    lobe = np.exp(-(d1 / 0.30) ** 2) + np.exp(-(d2 / 0.30) ** 2)
    lobe2 = np.exp(-(np.angle(np.exp(1j * (th - light_ang - math.pi / 2))) / 0.35) ** 2) + \
        np.exp(-(np.angle(np.exp(1j * (th - light_ang + math.pi / 2))) / 0.35) ** 2)
    spec = (0.55 + 0.45 * groove * gaps) * vin * (r > label_r + 6)
    sheen = (np.asarray(pal["shine"], np.float32)[None, None] * (lobe * spec * 0.62)[..., None]
             + np.asarray(pal["b"], np.float32)[None, None] * (lobe2 * spec * 0.12)[..., None])
    rgba = np.concatenate([col * vin[..., None], vin[..., None]], -1).astype(np.float32)
    # Plattenteller-Rand (Metallring)
    ring = np.clip(1 - np.abs(r - (R + 12)) / 5.0, 0, 1)
    rim_shade = 0.55 + 0.45 * np.cos(th - light_ang) ** 2
    rimc = np.asarray(pal["metal"], np.float32)[None, None] * (0.45 * rim_shade)[..., None]
    ring_l = np.concatenate([rimc * ring[..., None], ring[..., None]], -1)
    rgba = ring_l * (1 - rgba[..., 3:4]) + rgba
    return rgba.astype(np.float32), sheen.astype(np.float32)


def label(R, pal, seed, bpm_text):
    """Drehendes Label + Staubkörnchen/Kratzer auf der Platte (RGBA, Größe wie disc)."""
    A = anim
    rng = np.random.default_rng(seed + 7)
    size = 2 * R + 40
    cv = A.Canvas(size, size, 1.0)
    c = size / 2
    lr = R * 0.35
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    X, Y = cv.coords()
    m, d = cv.mask()
    d.ellipse(cv.box(c - lr, c - lr, c + lr, c + lr), fill=255)
    lab = cv.done(m)
    lc = np.asarray(pal["label"], np.float32)
    rr = np.hypot(X - c, Y - c) / lr
    shade = 0.80 + 0.25 * (1 - rr) + 0.05 * A.noise(cv.H, cv.W, 4, 4, seed)
    A.over(out, A.layer(lab, lc[None, None] * shade[..., None]))
    # Ringe, Spindelloch, Schrift
    m, d = cv.mask()
    for rad, wd in ((lr - 7, 1.6), (lr * 0.36, 1.2)):
        d.ellipse(cv.box(c - rad, c - rad, c + rad, c + rad), outline=255, width=cv.r(wd))
    S = A.SS

    def text(s, y, font, size_, track):
        f = ImageFont.truetype(os.path.join(FONTS, font), int(size_ * S))
        widths = [f.getlength(ch) for ch in s]
        tot = sum(widths) + track * S * (len(s) - 1)
        x = c * S - tot / 2
        for ch, wd in zip(s, widths):
            d.text((x, y * S), ch, font=f, fill=255, anchor="ls")
            x += wd + track * S

    artist = os.environ.get("ARTIST", "dj funghi").strip()[:22]   # Name aufs Etikett (leer = keiner)
    if artist:
        text(artist, c - lr * 0.42, "PlayfairDisplay-Italic.ttf", 25 if len(artist) <= 10 else max(13, 250 // len(artist)), 1.0)
    text("SIDE A", c + lr * 0.58, "Montserrat-Medium.ttf", 10, 3.0)
    text(bpm_text, c + lr * 0.80, "Montserrat-Medium.ttf", 9, 2.5)
    ink = cv.done(m) * lab
    A.over(out, A.layer(ink * 0.85, pal["ink"]))
    m, d = cv.mask()
    d.ellipse(cv.box(c - 4.5, c - 4.5, c + 4.5, c + 4.5), fill=255)
    hole = cv.done(m)
    out *= (1 - hole[..., None])
    # Staub & feine Kratzer (geben der Drehung Halt fürs Auge)
    m, d = cv.mask()
    for _ in range(60):
        a = rng.uniform(0, 2 * math.pi)
        rad = rng.uniform(lr + 12, R - 6)
        x, y = c + rad * math.cos(a), c + rad * math.sin(a)
        s = rng.uniform(0.6, 1.6)
        d.ellipse(cv.box(x - s, y - s, x + s, y + s), fill=int(rng.uniform(120, 255)))
    for _ in range(7):
        a0 = rng.uniform(0, 360)
        rad = rng.uniform(lr + 30, R - 20)
        d.arc(cv.box(c - rad, c - rad, c + rad, c + rad), a0, a0 + rng.uniform(8, 30), fill=140, width=1)
    specks = cv.done(m)
    A.over(out, A.layer(specks * 0.55, np.asarray(pal["shine"], np.float32) * 0.6))
    # Glanz auf dem Label (dreht mit)
    hl = np.exp(-(((X - c + lr * 0.35) / (lr * 0.35)) ** 2 + ((Y - c + lr * 0.45) / (lr * 0.18)) ** 2)) * lab
    out[..., :3] += hl[..., None] * 0.10
    return out.astype(np.float32)


def tonearm(pal, seed, pivot, needle):
    """Tonarm als RGBA in voller Bildgröße-Ausschnitt: (rgba, x0, y0)."""
    A = anim
    px, py = pivot
    nx, ny = needle
    x0, y0 = int(min(px, nx) - 120), int(min(py, ny) - 120)
    x1, y1 = int(max(px, nx) + 120), int(max(py, ny) + 120)
    cv = A.Canvas(x1 - x0, y1 - y0, 1.0)
    out = np.zeros((cv.H, cv.W, 4), np.float32)
    P = (px - x0, py - y0)
    N = (nx - x0, ny - y0)
    met = np.asarray(pal["metal"], np.float32) * 0.62
    # Sockel
    m, d = cv.mask()
    d.ellipse(cv.box(P[0] - 52, P[1] - 52, P[0] + 52, P[1] + 52), fill=255)
    X, Y = cv.coords()
    sh = 0.45 + 0.6 * np.clip(1 - np.hypot(X - P[0] + 18, Y - P[1] + 18) / 70, 0, 1)
    A.over(out, A.layer(cv.done(m), met[None, None] * 0.35 * sh[..., None]))
    m, d = cv.mask()
    d.ellipse(cv.box(P[0] - 52, P[1] - 52, P[0] + 52, P[1] + 52), outline=255, width=cv.r(2.5))
    d.ellipse(cv.box(P[0] - 30, P[1] - 30, P[0] + 30, P[1] + 30), outline=255, width=cv.r(2))
    A.over(out, A.layer(cv.done(m), met * 0.9))
    # Gegengewicht
    ang = math.atan2(N[1] - P[1], N[0] - P[0])
    bx, by = P[0] - 70 * math.cos(ang), P[1] - 70 * math.sin(ang)
    m, d = cv.mask()
    d.line([cv.p(P[0], P[1]), cv.p(bx, by)], fill=255, width=cv.r(10))
    d.ellipse(cv.box(bx - 24, by - 24, bx + 24, by + 24), fill=255)
    cw = cv.done(m)
    A.over(out, A.layer(cw, met[None, None] * (0.5 + 0.5 * sh[..., None])))
    # Arm (leicht gebogen) + Headshell
    kx, ky = (P[0] + N[0]) / 2 + 40 * math.sin(ang), (P[1] + N[1]) / 2 - 40 * math.cos(ang)
    pts = []
    for i in range(30):
        u = i / 29
        pts.append(((1 - u) ** 2 * P[0] + 2 * (1 - u) * u * kx + u * u * (N[0] - 40 * math.cos(ang)),
                    (1 - u) ** 2 * P[1] + 2 * (1 - u) * u * ky + u * u * (N[1] - 40 * math.sin(ang))))
    m, d = cv.mask()
    d.line(cv.pts(pts), fill=255, width=cv.r(9), joint="curve")
    armm = cv.done(m)
    Xa, Ya = cv.coords()
    tube = met[None, None] * (0.55 + 0.35 * np.sin(Xa * 0.02 + Ya * 0.03))[..., None]
    A.over(out, A.layer(armm, tube))
    m, d = cv.mask()
    d.line(cv.pts(pts), fill=255, width=cv.r(2.5), joint="curve")
    A.over(out, A.layer(cv.done(m) * 0.55, np.asarray(pal["shine"], np.float32) * 0.8))
    hx, hy = N[0] - 22 * math.cos(ang), N[1] - 22 * math.sin(ang)
    perp = (-math.sin(ang), math.cos(ang))
    hs = [(hx - 26 * math.cos(ang) + 14 * perp[0], hy - 26 * math.sin(ang) + 14 * perp[1]),
          (hx + 20 * math.cos(ang) + 16 * perp[0], hy + 20 * math.sin(ang) + 16 * perp[1]),
          (hx + 20 * math.cos(ang) - 16 * perp[0], hy + 20 * math.sin(ang) - 16 * perp[1]),
          (hx - 26 * math.cos(ang) - 14 * perp[0], hy - 26 * math.sin(ang) - 14 * perp[1])]
    m, d = cv.mask()
    d.polygon(cv.pts(hs), fill=255)
    A.over(out, A.layer(cv.done(m), np.asarray(pal["vinyl"], np.float32) * 2.5))
    m, d = cv.mask()
    d.polygon(cv.pts(hs), outline=255, width=cv.r(1.6))
    d.ellipse(cv.box(P[0] - 8, P[1] - 8, P[0] + 8, P[1] + 8), fill=255)
    A.over(out, A.layer(cv.done(m), met * 1.2))
    # weicher Schatten unter dem Arm
    shadow = cv2.GaussianBlur(out[..., 3], (0, 0), 6)
    shadow = np.roll(np.roll(shadow, 10, 0), 8, 1) * 0.5
    sh_l = np.zeros_like(out)
    sh_l[..., 3] = shadow
    out = out + sh_l * (1 - out[..., 3:4])
    return out.astype(np.float32), x0, y0
