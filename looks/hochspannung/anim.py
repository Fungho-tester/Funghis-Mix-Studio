# -*- coding: utf-8 -*-
"""
Hochspannung – Animations- und Compositing-Helfer (Basis aus „Ätherwellen“).

Konventionen:
- Ebenen mit Alpha sind float32 (h, w, 4), vormultipliziert.
- Das Bild selbst ist float32 (h, w, 3) linear-ish 0..1, wird am Ende per LUT
  (mit weicher Schulter) nach uint8 gebracht.
- Alles Zeitabhängige bekommt die Loop-Phase t = f / LOOP (0..1) und läuft in
  ganzen Zyklen -> nahtloser Loop.
"""
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

TAU = 2.0 * math.pi
W, H = 1920, 1080


# ------------------------------------------------------------- kleine Helfer
def smoothstep(a, b, x):
    x = np.clip((x - a) / (b - a), 0.0, 1.0)
    return x * x * (3 - 2 * x)


def sstep(a, b, x):  # skalar
    x = min(1.0, max(0.0, (x - a) / (b - a)))
    return x * x * (3 - 2 * x)


def table(seed, n, cols):
    """Reproduzierbare Zufallstabelle (n Zeilen) – Parameter pro Objekt."""
    return np.random.default_rng(seed).random((n, cols))


# ------------------------------------------------------------ Sprite + Blit
class Sprite:
    """Sprite mit Mip-Stufen, damit starkes Verkleinern nicht flimmert."""

    def __init__(self, rgba):
        self.levels = [np.ascontiguousarray(rgba, np.float32)]
        cur = self.levels[0]
        while min(cur.shape[:2]) > 24:
            cur = cv2.resize(cur, (max(1, cur.shape[1] // 2), max(1, cur.shape[0] // 2)),
                             interpolation=cv2.INTER_AREA)
            self.levels.append(cur)

    def pick(self, scale):
        lvl = 0
        while lvl + 1 < len(self.levels) and scale < 0.55:
            scale *= 2.0
            lvl += 1
        return self.levels[lvl], scale, 2 ** lvl


def place(acc, spr, poses, anchor=None):
    """
    Setzt ein Sprite mit Bewegungsunschärfe (Subframes) per „over“ ein.
    acc:   (H, W, 3) Bild ohne Alpha  oder  (H, W, 4) vormultiplizierte Ebene
    spr:   Sprite
    poses: Liste von (cx, cy, scale, winkel_grad, deckkraft) – wird gemittelt
    anchor: Drehpunkt im Sprite (Pixel der Stufe 0); Standard = Mitte
    """
    Hh, Ww = acc.shape[:2]
    s_mean = sum(p[2] for p in poses) / len(poses)
    img, _, div = spr.pick(s_mean)
    h, w = img.shape[:2]
    ax, ay = (w / 2.0, h / 2.0) if anchor is None else (anchor[0] / div, anchor[1] / div)
    rad = math.hypot(max(ax, w - ax), max(ay, h - ay))
    xs0, xs1, ys0, ys1 = [], [], [], []
    for cx, cy, s, ang, op in poses:
        r = rad * s * div + 2
        xs0.append(cx - r); xs1.append(cx + r); ys0.append(cy - r); ys1.append(cy + r)
    x0, x1 = max(0, int(math.floor(min(xs0)))), min(Ww, int(math.ceil(max(xs1))))
    y0, y1 = max(0, int(math.floor(min(ys0)))), min(Hh, int(math.ceil(max(ys1))))
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    pw, ph = x1 - x0, y1 - y0
    patch = None
    n = len(poses)
    for cx, cy, s, ang, op in poses:
        if op <= 0.002:
            continue
        sc = s * div
        M = cv2.getRotationMatrix2D((ax, ay), ang, sc)
        M[0, 2] += cx - ax - x0
        M[1, 2] += cy - ay - y0
        wpd = cv2.warpAffine(img, M, (pw, ph), flags=cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        if patch is None:
            patch = wpd * (op / n)
        else:
            patch += wpd * (op / n)
    if patch is None:
        return
    reg = acc[y0:y1, x0:x1]
    reg *= (1.0 - patch[..., 3:4])
    reg += patch[..., :acc.shape[2]]


def subposes(fn, f, speed_px, shutter=0.75, max_sub=7):
    """Ruft fn(f') für Subframes auf; Anzahl abhängig von der Geschwindigkeit."""
    n = int(min(max_sub, max(1, math.ceil(speed_px * shutter / 2.5))))
    if n == 1:
        return [fn(f)]
    return [fn(f + (i / (n - 1) - 0.5) * shutter) for i in range(n)]


# ---------------------------------------------------------- farbige Wellen
class Waves:
    """
    Farbige Lichtwellen: mehrere übereinanderliegende Wellenvorhänge mit
    leuchtendem Kamm und weich auslaufender Fläche darunter. Gerechnet in
    480x270, hochskaliert. Zeitfaktoren = ganze Zyklen pro Loop.
    """

    def __init__(self, pal, seed, cyc, strength, clear, halo_pos, n=6, w=480, h=270):
        self.w, self.h, self.n = w, h, n
        rng = np.random.default_rng(seed * 7919 + 29)
        self.xn = (np.arange(w, dtype=np.float32) + 0.5) / w
        self.Y = ((np.arange(h, dtype=np.float32) + 0.5) / h)[:, None]
        base = np.linspace(0.30, 0.86, n) + rng.uniform(-0.04, 0.04, n)
        self.p = []
        A = np.asarray(pal["a"], np.float32)
        B = np.asarray(pal["b"], np.float32)
        C = np.asarray(pal["c"], np.float32)
        for k in range(n):
            mix = k / max(1, n - 1)
            self.p.append(dict(
                y0=float(base[k]),
                a1=rng.uniform(0.045, 0.095), k1=rng.uniform(0.55, 1.3), c1=int(rng.choice([1, 2])) * cyc * int(rng.choice([-1, 1])),
                f1=rng.uniform(0, TAU),
                a2=rng.uniform(0.012, 0.03), k2=rng.uniform(1.8, 3.2), c2=int(rng.choice([2, 3])) * cyc * int(rng.choice([-1, 1])),
                f2=rng.uniform(0, TAU),
                depth=rng.uniform(0.08, 0.20), mix=mix, cm=int(rng.choice([1, 2])) * cyc,
                cph=rng.uniform(0, TAU), accent=(k == n // 2),
                bright=rng.uniform(0.7, 1.0),
            ))
        self.A, self.B, self.C = A, B, C
        self.base = np.asarray(pal["bg"], np.float32)
        self.k = strength
        self.clear = clear.astype(np.float32)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        hx, hy = halo_pos
        self.halo = np.exp(-(((xx - hx * w) / (w * 0.17)) ** 2 + ((yy - hy * h) / (h * 0.30)) ** 2)).astype(np.float32)
        vg = 0.55 + 0.45 * smoothstep(0.0, 0.55, self.Y)          # oben etwas dunkler
        self.vgrad = np.broadcast_to(vg, (h, w)).astype(np.float32)

    def ys(self, t, xn):
        T = TAU * t
        out = []
        for q in self.p:
            out.append(q["y0"] + q["a1"] * np.sin(TAU * q["k1"] * xn + q["c1"] * T + q["f1"])
                       + q["a2"] * np.sin(TAU * q["k2"] * xn + q["c2"] * T + q["f2"]))
        return out

    def color(self, q, t, xn):
        m = np.clip(q["mix"] + 0.38 * np.sin(TAU * 0.8 * xn + q["cm"] * TAU * t + q["cph"]), 0, 1)[:, None]
        col = self.A[None] * (1 - m) + self.B[None] * m
        if q["accent"]:
            col = col * 0.6 + self.C[None] * 0.4
        return col

    def __call__(self, t, pulse=0.0):
        img = np.zeros((self.h, self.w, 3), np.float32)
        for q, yk in zip(self.p, self.ys(t, self.xn)):
            d = self.Y - yk[None, :]
            crest = np.exp(-(d / 0.011) ** 2)
            body = np.where(d > 0, np.exp(-d / q["depth"]), np.exp(d / 0.025))
            inten = (0.34 + 0.20 * pulse) * crest + 0.105 * body
            img += inten[..., None] * self.color(q, t, self.xn)[None] * q["bright"]
        img *= (self.k * self.vgrad * (1.0 - 0.65 * self.clear))[..., None]
        img += self.base[None, None]
        img += ((0.07 + 0.06 * pulse) * self.halo)[..., None] * self.A[None, None]
        return cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)


# ------------------------------------------------------------------- Effekte
def bloom(src_small, strength):
    """src_small: (270, 480, 3). Gibt Glow in voller Auflösung zurück."""
    lum = src_small.max(axis=2, keepdims=True)
    knee = np.clip((lum - 0.22) / 0.5, 0, 1)
    b = src_small * knee
    g1 = cv2.GaussianBlur(b, (0, 0), 2.2)
    s2 = cv2.resize(b, (120, 68), interpolation=cv2.INTER_AREA)
    g2 = cv2.GaussianBlur(s2, (0, 0), 3.0)
    g = 0.55 * g1 + 0.9 * cv2.resize(g2, (480, 270), interpolation=cv2.INTER_LINEAR)
    return cv2.resize(g * strength, (W, H), interpolation=cv2.INTER_LINEAR)


def vignette(strength=0.6):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.hypot((xx - W / 2) / (W * 0.62), (yy - H / 2) / (H * 0.70))
    v = 1.0 - strength * smoothstep(0.45, 1.25, r)
    return v[..., None].astype(np.float32)


def make_lut():
    """float 0..4 (in 1/1024) -> uint8 mit weicher Schulter über 0.8."""
    x = np.arange(4096, dtype=np.float32) / 1024.0
    y = np.where(x < 0.8, x, 0.8 + 0.2 * (1 - np.exp(-(x - 0.8) / 0.2)))
    return np.clip(y * 255 + 0.5, 0, 255).astype(np.uint8)


def finish(img, lut, f, grain_amt, seed):
    rng = np.random.default_rng((seed * 1000003 + f) & 0x7FFFFFFF)
    g = rng.standard_normal((H // 2, W // 2), dtype=np.float32)
    g = cv2.resize(g, (W, H), interpolation=cv2.INTER_NEAREST) * 0.55 + \
        rng.standard_normal((H, W), dtype=np.float32) * 0.45
    img += (g * grain_amt)[..., None]
    idx = np.clip(img * 1024.0, 0, 4095).astype(np.uint16)
    return lut[idx]


# ---------------------------------------------------------------------- Text
def tracked_mask(text, font, tracking):
    asc, desc = font.getmetrics()
    widths = [font.getlength(c) for c in text]
    total = sum(widths) + tracking * max(0, len(text) - 1)
    pad = 24
    img = Image.new("L", (int(math.ceil(total)) + 2 * pad, asc + desc + 2 * pad), 0)
    d = ImageDraw.Draw(img)
    x = pad
    for c, wd in zip(text, widths):
        d.text((x, pad), c, font=font, fill=255)
        x += wd + tracking
    bb = img.getbbox()
    if bb is None:
        return np.zeros((1, 1), np.float32)
    img = img.crop(bb)
    return np.asarray(img, np.float32) / 255.0


class TextLayer:
    """Statische Textebene als Liste von Patches (y0, x0, rgba) + Titel-Schimmer."""

    def __init__(self):
        self.patches = []
        self.title = None  # (y0, x0, mask)

    def add(self, mask, x0, y0, col_top, col_bot, alpha=1.0, glow=0.0, glow_col=None):
        h, w = mask.shape
        pad = 30
        M = np.zeros((h + 2 * pad, w + 2 * pad), np.float32)
        M[pad:pad + h, pad:pad + w] = mask
        # weicher Schatten (versetzt, leicht unscharf)
        sh = np.zeros_like(M)
        sh[pad + 3:pad + 3 + h, pad + 2:pad + 2 + w] = mask
        sh = cv2.GaussianBlur(sh, (0, 0), 2.0) * 0.40 * alpha
        v = np.linspace(0, 1, h + 2 * pad, dtype=np.float32)[:, None, None]
        col = np.asarray(col_top, np.float32) * (1 - v) + np.asarray(col_bot, np.float32) * v
        rgba = np.zeros((h + 2 * pad, w + 2 * pad, 4), np.float32)
        rgba[..., :3] = col * M[..., None] * alpha
        rgba[..., 3] = M * alpha + sh * (1.0 - M * alpha)
        if glow > 0:
            gl = cv2.GaussianBlur(M, (0, 0), 9) * glow
            gc = np.asarray(glow_col if glow_col is not None else col_bot, np.float32)
            rgba[..., :3] += gl[..., None] * gc   # additiver Schein, Alpha bleibt
        X0, Y0 = int(round(x0)) - pad, int(round(y0)) - pad
        self.patches.append([Y0, X0, rgba])
        return len(self.patches) - 1

    def ornament(self, cx, cy, half, col, alpha=0.8):
        s = 3
        w, h = int(half * 2 + 40), 30
        img = Image.new("L", (w * s, h * s), 0)
        d = ImageDraw.Draw(img)
        mx, my = w * s / 2, h * s / 2
        d.line([(20 * s, my), (mx - 16 * s, my)], fill=255, width=s)
        d.line([(mx + 16 * s, my), (w * s - 20 * s, my)], fill=255, width=s)
        r = 6 * s
        d.polygon([(mx, my - r), (mx + r, my), (mx, my + r), (mx - r, my)], fill=255)
        d.ellipse([20 * s - 2 * s, my - 2 * s, 20 * s + 2 * s, my + 2 * s], fill=255)
        d.ellipse([w * s - 22 * s, my - 2 * s, w * s - 18 * s, my + 2 * s], fill=255)
        m = np.asarray(img.resize((w, h), Image.LANCZOS), np.float32) / 255.0
        # Linie läuft zu den Enden hin aus
        fade = np.clip(1.0 - np.abs(np.linspace(-1, 1, w, dtype=np.float32)) ** 3, 0, 1)
        m *= fade[None, :]
        self.add(m, cx - w / 2, cy - h / 2, col, col, alpha)

    def ornament_circuit(self, cx, cy, half, col, alpha=0.85):
        """Zierlinie im Platinen-Stil: Bahnen mit Vias und Mini-Chip in der Mitte."""
        s = 3
        w, h = int(half * 2 + 40), 34
        img = Image.new("L", (w * s, h * s), 0)
        d = ImageDraw.Draw(img)
        mx, my = w * s / 2, h * s / 2
        cw = 13 * s
        d.line([(24 * s, my), (mx - cw - 8 * s, my)], fill=255, width=s)
        d.line([(mx + cw + 8 * s, my), (w * s - 24 * s, my)], fill=255, width=s)
        for x in (20 * s, w * s - 20 * s):
            d.ellipse([x - 4 * s, my - 4 * s, x + 4 * s, my + 4 * s], outline=255, width=s)
        d.rectangle([mx - cw + 2 * s, my - 8 * s, mx + cw - 2 * s, my + 8 * s], outline=255, width=s)
        for i in range(-2, 3):
            x = mx + i * 4.5 * s
            d.line([(x, my - 12 * s), (x, my - 8 * s)], fill=255, width=s)
            d.line([(x, my + 8 * s), (x, my + 12 * s)], fill=255, width=s)
        d.line([(mx - cw - 8 * s, my), (mx - cw + 2 * s, my)], fill=255, width=s)
        d.line([(mx + cw - 2 * s, my), (mx + cw + 8 * s, my)], fill=255, width=s)
        m = np.asarray(img.resize((w, h), Image.LANCZOS), np.float32) / 255.0
        fade = np.clip(1.0 - np.abs(np.linspace(-1, 1, w, dtype=np.float32)) ** 4, 0, 1)
        m *= fade[None, :]
        self.add(m, cx - w / 2, cy - h / 2, col, col, alpha, glow=0.25, glow_col=col)

    def composite(self, img, t=0.0, sheen=None):
        for i, (y0, x0, rgba) in enumerate(self.patches):
            h, w = rgba.shape[:2]
            ya, xa = max(0, y0), max(0, x0)
            yb, xb = min(H, y0 + h), min(W, x0 + w)
            if yb <= ya or xb <= xa:
                continue
            p = rgba[ya - y0:yb - y0, xa - x0:xb - x0]
            reg = img[ya:yb, xa:xb]
            reg *= (1.0 - p[..., 3:4])
            reg += p[..., :3]
            if sheen is not None and i == self.title and sheen[0] > 0:
                amt, pos, col = sheen
                xs = np.arange(xa, xb, dtype=np.float32)[None, :]
                ys = np.arange(ya, yb, dtype=np.float32)[:, None]
                band = np.exp(-(((xs + 0.35 * (ys - ya)) - pos) / 55.0) ** 2)
                reg += (band * p[..., 3] * amt)[..., None] * np.asarray(col, np.float32)
