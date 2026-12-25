# -*- coding: utf-8 -*-
"""
Fliegenpilz-Zeichner für die Pilz-Looks (Funghis Mix-Studio).

pilz(k, farben, seed) -> dict mit
  rgba   vormultipliziertes float32-Bild (h, w, 4), Nenngröße 400 x 440 mal k
  tupfen Maske der weißen Tupfen (für Leuchten im Takt)
  hut    Maske des Huts (für Randlicht / UV-Leuchten)
  kontur Maske des Umrisses, leicht weich (für Glow/Schatten)
  fuss   (x, y) Fußpunkt in Sprite-Pixeln (Drehpunkt zum Hüpfen)
Gezeichnet wird 3-fach überabgetastet mit Pillow, schattiert mit numpy.
Der Pilz ist statisch; bewegt wird er beim Einsetzen (Stauchen, Wippen).
"""
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

NW, NH = 400, 440           # Nenngröße
SS = 3                      # Überabtastung

STANDARD = dict(
    rot=(0.80, 0.06, 0.04), rot_hell=(1.00, 0.30, 0.16), rot_dunkel=(0.30, 0.01, 0.02),
    tupfen=(1.00, 0.97, 0.90), stiel=(0.96, 0.92, 0.84), stiel_dunkel=(0.55, 0.47, 0.40),
    lamellen=(0.90, 0.82, 0.70), licht=(1.0, 0.95, 0.85),
)


def _maske(w, h, zeichne):
    img = Image.new("L", (w * SS, h * SS), 0)
    zeichne(ImageDraw.Draw(img), SS)
    return img


def _fertig(img, w, h, blur=0.0):
    if blur > 0:
        img = img.filter(ImageFilter.GaussianBlur(blur * SS))
    return np.asarray(img.resize((w, h), Image.LANCZOS), np.float32) / 255.0


def pilz(k=1.0, farben=None, seed=7, tupfen_n=17):
    F = dict(STANDARD)
    if farben:
        F.update(farben)
    F = {key: np.asarray(v, np.float32) for key, v in F.items()}
    w, h = int(round(NW * k)), int(round(NH * k))
    s = k                                   # Nenn -> Pixel
    cx = 200 * s
    rand_y = 205 * s                        # Unterkante Hut
    rx, ry = 190 * s, 146 * s               # Hut-Halbellipse
    rng = np.random.default_rng(seed)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xx += 0.5
    yy += 0.5

    # ---------------------------------------------------------------- Stiel
    def stiel_form(d, q):
        top, bot = 200 * s, 412 * s
        wt, wb = 34 * s, 46 * s
        d.polygon([((cx - wt) * q, top * q), ((cx + wt) * q, top * q), ((cx + wb) * q, (bot - 20 * s) * q),
                   ((cx - wb) * q, (bot - 20 * s) * q)], fill=255)
        d.ellipse([(cx - 64 * s) * q, (bot - 52 * s) * q, (cx + 64 * s) * q, (bot + 4 * s) * q], fill=255)
    m_stiel = _fertig(_maske(w, h, stiel_form), w, h)
    halb = 34 * s + 12 * s * np.clip((yy - 200 * s) / (192 * s), 0, 1)
    b = np.clip((yy - 345 * s) / (40 * s), 0, 1)
    halb = halb + 20 * s * b * b * (3 - 2 * b)
    u = np.clip((xx - cx) / halb, -1, 1)
    zyl = np.sqrt(np.clip(1 - u * u, 0, 1))
    hell = np.clip(0.22 + 0.95 * np.clip(-0.5 * u + 0.86 * zyl, 0, 1) + 0.12 * np.clip(u, 0, 1) ** 4, 0, 1.1)
    # Faserstruktur senkrecht
    faser = cv2.GaussianBlur(rng.standard_normal((h, max(2, w // 3))).astype(np.float32), (0, 0), 1.2)
    faser = cv2.resize(faser, (w, h), interpolation=cv2.INTER_CUBIC)
    faser = cv2.GaussianBlur(faser, (1, 0), sigmaX=0.5, sigmaY=6 * s)
    hell = hell * (1 + 0.06 * faser)
    # Schatten unter dem Hut
    schatten = np.clip((yy - rand_y) / (60 * s), 0, 1)
    hell *= 0.45 + 0.55 * schatten ** 0.7
    stiel_rgb = F["stiel_dunkel"] + (F["stiel"] - F["stiel_dunkel"]) * np.clip(hell, 0, 1.2)[..., None]

    # Ring (Manschette) unter dem Hut
    def ring_form(d, q):
        pts = [((cx - 35 * s) * q, 226 * s * q), ((cx + 35 * s) * q, 226 * s * q)]
        for i in range(25):                    # gewellter Saum
            a = i / 24.0
            x = cx + 56 * s - a * 112 * s
            y = 262 * s + 5 * s * math.sin(a * math.pi * 7) + 6 * s * math.sin(a * math.pi)
            pts.append((x * q, y * q))
        d.polygon(pts, fill=255)
    m_ring = _fertig(_maske(w, h, ring_form), w, h) * m_stiel.clip(0, 1)
    m_ring = np.maximum(m_ring, _fertig(_maske(w, h, ring_form), w, h) * 0.98)
    u2 = np.clip((xx - cx) / (58 * s), -1, 1)
    zyl2 = np.sqrt(np.clip(1 - u2 * u2, 0, 1))
    ring_hell = np.clip(0.5 + 0.6 * zyl2 - 0.25 * u2, 0, 1.2) * (1.0 - 0.35 * np.clip((yy - 240 * s) / (28 * s), 0, 1))
    ring_rgb = F["stiel_dunkel"] + (F["stiel"] * 1.02 - F["stiel_dunkel"]) * ring_hell[..., None]

    # ---------------------------------------------------------------- Lamellen (Unterseite)
    def unter_form(d, q):
        d.ellipse([(cx - 176 * s) * q, (rand_y - 26 * s) * q, (cx + 176 * s) * q, (rand_y + 24 * s) * q], fill=255)
    m_unter = _fertig(_maske(w, h, unter_form), w, h)
    ang = np.arctan2((yy - rand_y) * 6.0, xx - cx)
    lam = 0.5 + 0.5 * np.cos(ang * 70)
    unter_hell = (0.55 + 0.25 * lam) * (0.6 + 0.4 * np.clip(1 - np.abs(xx - cx) / (180 * s), 0, 1))
    unter_rgb = F["lamellen"] * unter_hell[..., None]

    # ---------------------------------------------------------------- Hut
    def hut_form(d, q):
        d.pieslice([(cx - rx) * q, (rand_y - ry) * q, (cx + rx) * q, (rand_y + ry) * q], 180, 360, fill=255)
        d.ellipse([(cx - rx) * q, (rand_y - 22 * s) * q, (cx + rx) * q, (rand_y + 14 * s) * q], fill=255)
    m_hut = _fertig(_maske(w, h, hut_form), w, h)
    hu = (xx - cx) / rx
    hv = np.clip((rand_y - yy) / ry, -0.2, 1.0)
    nz = np.sqrt(np.clip(1 - hu * hu - hv * hv, 0, 1))
    L = np.array([-0.45, 0.62, 0.64], np.float32)
    diff = np.clip(hu * L[0] + hv * L[1] + nz * L[2], 0, 1)
    spec = np.clip(hu * -0.35 + hv * 0.55 + nz * 0.76, 0, 1) ** 28
    fleck = cv2.GaussianBlur(rng.standard_normal((h // 6 + 2, w // 6 + 2)).astype(np.float32), (0, 0), 1.5)
    fleck = cv2.resize(fleck, (w, h), interpolation=cv2.INTER_CUBIC)
    t = np.clip(0.15 + 0.95 * diff + 0.08 * fleck, 0, 1.2)[..., None]
    hut_rgb = np.where(t < 0.55, F["rot_dunkel"] + (F["rot"] - F["rot_dunkel"]) * (t / 0.55),
                       F["rot"] + (F["rot_hell"] - F["rot"]) * ((t - 0.55) / 0.65))
    rand = np.clip(1 - nz * 3.0, 0, 1)[..., None]
    hut_rgb = hut_rgb * (1 - 0.35 * rand) + F["rot_hell"] * 0.12 * rand
    hut_rgb += F["licht"] * spec[..., None] * 0.55

    # ---------------------------------------------------------------- Tupfen
    m_tupfen_img = Image.new("L", (w * SS, h * SS), 0)
    d = ImageDraw.Draw(m_tupfen_img)
    punkte = []
    versuche = 0
    while len(punkte) < tupfen_n and versuche < 4000:
        versuche += 1
        a = rng.uniform(-0.92, 0.92)
        b = rng.uniform(0.10, 0.93)
        if a * a + b * b > 0.86:
            continue
        if any((a - p) ** 2 + (b - q) ** 2 < 0.052 for p, q, _ in punkte):
            continue
        punkte.append((a, b, rng.uniform(0.75, 1.25)))
    for a, b, gr in punkte:
        nzp = math.sqrt(max(0.05, 1 - a * a - b * b))
        r = 17 * s * gr
        sx = r * math.sqrt(max(0.18, 1 - a * a))
        sy = r * (0.45 + 0.55 * nzp) * 0.9
        px, py = cx + a * rx, rand_y - b * ry
        rot = math.degrees(math.atan2(-b, a)) if abs(a) > 0.2 else 0.0
        # leicht unregelmäßige Form: Polygon mit gestörtem Radius
        pts = []
        for i in range(18):
            th = 2 * math.pi * i / 18
            f = 1 + 0.12 * math.sin(3 * th + gr * 7) + 0.06 * math.sin(5 * th + a * 9)
            ex, ey = math.cos(th) * sx * f, math.sin(th) * sy * f
            cr, sr = math.cos(math.radians(rot * 0.3)), math.sin(math.radians(rot * 0.3))
            pts.append(((px + ex * cr - ey * sr) * SS, (py + ex * sr + ey * cr) * SS))
        d.polygon(pts, fill=255)
    m_tupfen = _fertig(m_tupfen_img, w, h) * m_hut
    # Tupfen leicht erhaben: hell oben, Schatten unten
    tupf_sh = np.clip(_fertig(m_tupfen_img.filter(ImageFilter.GaussianBlur(2.5 * SS * k)), w, h), 0, 1)
    tupf_sh = np.roll(tupf_sh, int(round(3 * k)), axis=0) * m_hut
    tupf_rgb = F["tupfen"] * np.clip(0.62 + 0.45 * diff, 0, 1.1)[..., None]
    tupf_rgb += F["licht"] * spec[..., None] * 0.25

    # ---------------------------------------------------------------- zusammensetzen (hinten -> vorn)
    rgba = np.zeros((h, w, 4), np.float32)

    def leg(rgb, m):
        m = np.clip(m, 0, 1)[..., None]
        rgba[..., :3] = rgba[..., :3] * (1 - m) + rgb * m
        rgba[..., 3:] = rgba[..., 3:] * (1 - m) + m

    leg(stiel_rgb, m_stiel)
    leg(ring_rgb, m_ring)
    leg(unter_rgb, m_unter * (1 - np.clip((rand_y - 8 * s - yy) / (6 * s), 0, 1)))
    leg(hut_rgb * (1 - 0.45 * tupf_sh[..., None]), m_hut)
    leg(tupf_rgb, m_tupfen)
    # vormultiplizieren
    rgba[..., :3] *= rgba[..., 3:]

    kontur = cv2.GaussianBlur(rgba[..., 3], (0, 0), 1.0)
    return dict(rgba=rgba, tupfen=m_tupfen.astype(np.float32), hut=m_hut.astype(np.float32),
                kontur=kontur.astype(np.float32), fuss=(cx, 410 * s))

