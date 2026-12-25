# -*- coding: utf-8 -*-
"""
Gemeinsame Basis der dj-funghi-Looks für Mix-Studio (Compositing, Takt, Text, Cache).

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
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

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


# ======================================================================
#   Gemeinsame Bausteine für alle Looks
# ======================================================================
def num(key, default):
    try:
        return float(os.environ.get(key, default))
    except (TypeError, ValueError):
        return float(default)


def timing():
    """BPM, BARS, OFFSET (Frames), NB (Schläge/Loop), LOOP (Frames)."""
    bpm = num("BPM", 145.0) or 145.0
    bars = max(1, int(round(num("BARS", 29))))
    offset = int(round(num("OFFSET", 0)))
    nb = bars * 4
    loop = int(round(bars * 4 * 60 / bpm * 30))
    return bpm, bars, offset, nb, loop


def cycles(loop, period_sec):
    """Ganze Zyklen pro Loop, möglichst nah an der Wunsch-Periode (Sekunden)."""
    return max(1, int(round(loop / 30.0 / period_sec)))


def regler(REGLER, key):
    for r in REGLER:
        if r["key"] == key:
            if "choices" in r:
                v = os.environ.get(key, r["default"])
                return v if v in r["choices"] else r["default"]
            v = num(key, r["default"])
            return int(min(r["max"], max(r["min"], round(v))))
    raise KeyError(key)


def beat(f, nb, loop, puls=1.0, decay=4.5, accent_every=4, weak=0.62):
    """Beat-Position B, Schlagindex, Phase im Schlag und Puls-Hüllkurve."""
    B = f * nb / loop
    bi = math.floor(B)
    bp = B - bi
    acc = 1.0 if bi % accent_every == 0 else weak
    env = (1 - math.exp(-bp * 30)) * math.exp(-bp * decay) * acc
    return B, bi, bp, env * puls


def zone(x, y):
    """1 = Titel- bzw. Fußzeilenbereich (dort bleibt es ruhig)."""
    fx = math.exp(-((x - W / 2) / 720.0) ** 6)
    t = fx * (1.0 - sstep(250, 370, y))
    side = max(1.0 - sstep(380, 520, x), sstep(W - 520, W - 380, x))
    return max(t, side * sstep(890, 960, y))


def zone_map(w=W, h=H):
    sx, sy = W / w, H / h
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xx *= sx
    yy *= sy
    fx = np.exp(-((xx - W / 2) / 720.0) ** 6)
    t = fx * (1.0 - smoothstep(250, 370, yy))
    side = np.maximum(1.0 - smoothstep(380, 520, xx), smoothstep(W - 520, W - 380, xx))
    return np.maximum(t, side * smoothstep(890, 960, yy)).astype(np.float32)


def clear_mask(ellipses, w=480, h=270):
    """Freiräum-Maske in Niedrigauflösung. ellipses: [(cx, cy, rx, ry, stärke)] in 0..1."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = xx / w, yy / h
    base = [np.exp(-(((u - 0.5) / 0.32) ** 2 + ((v - 0.15) / 0.12) ** 2)),
            np.exp(-(((u - 0.09) / 0.10) ** 2 + ((v - 0.94) / 0.06) ** 2)) * 0.7,
            np.exp(-(((u - 0.91) / 0.10) ** 2 + ((v - 0.94) / 0.06) ** 2)) * 0.7]
    for cx, cy, rx, ry, k in ellipses:
        base.append(np.exp(-(((u - cx) / rx) ** 2 + ((v - cy) / ry) ** 2)) * k)
    return np.maximum.reduce(base).astype(np.float32)


def build_text(fonts_dir, fonts, cols, title_def, sub_def, ornament="line",
               title_size=80, title_track=0.22, upper=True, sub_size=40, sub_track=0.08,
               foot_size=34, foot_track=0.30, title_y=62, title_glow=0.4, max_w=1560):
    """
    Text-Ebene: Titel oben (gesperrt), Zierlinie, Untertitel,
    ARTIST (Default „dj funghi“, leer = nichts) unten links, Datum unten rechts (Ränder 46 px).
    fonts: dict(title=, sub=, foot=) Dateinamen; cols: dict(top, bot, glow, sub, foot)
    """
    title = os.environ.get("TITLE", title_def).strip()
    sub = os.environ.get("SUB", sub_def).strip()
    date = os.environ.get("DATE", "").strip()
    tl = TextLayer()
    y = title_y
    if title:
        size = title_size
        while True:
            font = ImageFont.truetype(os.path.join(fonts_dir, fonts["title"]), size)
            tr = title_track if size >= title_size * 0.7 else title_track * 0.6
            m = tracked_mask(title.upper() if upper else title, font, size * tr)
            if m.shape[1] <= max_w or size <= 30:
                break
            size -= 2
        tl.title = tl.add(m, (W - m.shape[1]) / 2, y, cols["top"], cols["bot"], 0.97,
                          glow=title_glow, glow_col=cols["glow"])
        y += m.shape[0]
    if ornament == "circuit":
        tl.ornament_circuit(W / 2, y + 30, 190, cols["glow"], 0.8)
        y += 58
    elif ornament == "line":
        tl.ornament(W / 2, y + 26, 170, cols["glow"], 0.75)
        y += 52
    else:
        y += 24
    if sub:
        font = ImageFont.truetype(os.path.join(fonts_dir, fonts["sub"]), sub_size)
        m = tracked_mask(sub, font, sub_size * sub_track)
        tl.add(m, (W - m.shape[1]) / 2, y, cols["sub"], cols["sub"], 0.86, glow=0.2, glow_col=cols["glow"])
    foot = ImageFont.truetype(os.path.join(fonts_dir, fonts["foot"]), foot_size)
    artist = os.environ.get("ARTIST", "dj funghi").strip()
    if artist:
        m = tracked_mask(artist, foot, foot_size * foot_track)
        tl.add(m, 46, H - 46 - m.shape[0], cols["foot"], cols["bot"], 0.9, glow=0.22, glow_col=cols["glow"])
    if date:
        m = tracked_mask(date, foot, foot_size * foot_track * 0.75)
        tl.add(m, W - 46 - m.shape[1], H - 46 - m.shape[0], cols["foot"], cols["bot"], 0.9,
               glow=0.22, glow_col=cols["glow"])
    return tl


def dust(t, D, drift_cyc, pulse=0.0, fall=False, amount=2.0):
    """Feine Staub-/Funkenpartikel (Tabelle D: n x 8). Gibt (H, W)-Ebene zurück."""
    cxs = np.where(D[:, 2] < 0.5, 0, np.where(D[:, 2] < 0.75, 1, -1)).astype(np.float32)
    cys = (D[:, 3] < 0.6).astype(np.float32) * (-1.0 if fall else 1.0)
    k1 = 1 + (D[:, 5] * 3).astype(np.int32)
    x = (D[:, 0] * W + t * W * cxs * drift_cyc + 26 * np.sin(TAU * (t * k1 + D[:, 6]))) % W
    y = (D[:, 1] * H - t * H * cys * drift_cyc + 26 * np.cos(TAU * (t * k1 + D[:, 7]))) % H
    tw = 3 + (D[:, 4] * 11).astype(np.int32)
    tv = 0.5 + 0.5 * np.sin(TAU * (t * tw + D[:, 6] * 3.1))
    b = (0.25 + 0.75 * D[:, 4] ** 3) * tv ** 2 * (0.7 + 0.8 * pulse)
    canvas = np.zeros((H, W), np.float32)
    np.add.at(canvas, (y.astype(np.int32) % H, x.astype(np.int32) % W), b * amount)
    return cv2.GaussianBlur(canvas, (0, 0), 0.85)


def orbs(t, O, drift_cyc, amount=0.3):
    """Weiche Bokeh-Kugeln (Tabelle O: n x 8)."""
    ox = (O[:, 0] * 480 + 20 * np.sin(TAU * (t * (1 + (O[:, 2] * 2).astype(np.int32)) + O[:, 3]))) % 480
    oy = (O[:, 1] * 270 - t * 270 * drift_cyc * (O[:, 4] < 0.5) + 14 * np.cos(TAU * (t + O[:, 5]))) % 270
    ob = (0.4 + 0.6 * O[:, 6]) * (0.6 + 0.4 * np.sin(TAU * (t * (2 + (O[:, 7] * 3).astype(np.int32)) + O[:, 5])))
    small = np.zeros((270, 480), np.float32)
    np.add.at(small, (oy.astype(np.int32) % 270, ox.astype(np.int32) % 480), ob)
    small = cv2.GaussianBlur(small, (0, 0), 2.6) * 9.0
    return cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR) * amount


def finish_frame(img, S, t, fm, sheen_cyc, sheen_col, grain=0.013):
    """Glow, Titel-Glanzlauf, Text, Vignette, Körnung -> uint8 RGB."""
    if S.glow > 0:
        small = cv2.resize(img, (480, 270), interpolation=cv2.INTER_AREA)
        img += bloom(small, 0.25 + 1.4 * S.glow)
    ph = (t * sheen_cyc) % 1.0
    sh = None
    if ph < 0.14 and S.text.title is not None:
        y0, x0, rgba = S.text.patches[S.text.title]
        pos = x0 - 250 + (ph / 0.14) * (rgba.shape[1] + 500)
        sh = (0.55 * math.sin(math.pi * ph / 0.14), pos, sheen_col)
    S.text.composite(img, t, sh)
    img *= S.vign
    return np.ascontiguousarray(finish(img, S.lut, fm, grain, S.seed))


def cache_dir(here, seed):
    d = os.path.join(here, "cache", "seed_%d" % seed)
    os.makedirs(d, exist_ok=True)
    return d


def save_npz(path, **data):
    tmp = path + ".%d.tmp.npz" % os.getpid()
    np.savez(tmp, **data)
    os.replace(tmp, path)   # atomar – parallele Prozesse stören sich nicht


def load_npz(path):
    if not os.path.exists(path):
        return None
    try:
        z = np.load(path)
        return {k: z[k] for k in z.files}
    except Exception:
        return None


def sprite1(rgba):
    """Sprite ohne Mip-Stufen (für große, kaum skalierte Motive)."""
    s = Sprite.__new__(Sprite)
    s.levels = [np.ascontiguousarray(rgba, np.float32)]
    return s


def place_affine(acc, rgba, M):
    """Setzt ein RGBA-Bild mit beliebiger 2x3-Matrix ein (z. B. Stauchen/Strecken)."""
    h, w = rgba.shape[:2]
    corners = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], np.float32) @ np.asarray(M, np.float32).T
    x0, y0 = np.floor(corners.min(0)).astype(int) - 2
    x1, y1 = np.ceil(corners.max(0)).astype(int) + 2
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(acc.shape[1], x1), min(acc.shape[0], y1)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    M2 = np.array(M, np.float32).copy()
    M2[0, 2] -= x0
    M2[1, 2] -= y0
    patch = cv2.warpAffine(rgba, M2, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR,
                           borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    reg = acc[y0:y1, x0:x1]
    reg *= (1.0 - patch[..., 3:4])
    reg += patch[..., :acc.shape[2]]


# ------------------------------------------------- Zeichenfläche für Sprites
SS = 3


class Canvas:
    """Pillow-Zeichenfläche in Nennkoordinaten (w x h), Skalierung k, 3-fach überabgetastet."""

    def __init__(self, w, h, k=1.0):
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

    def done(self, img, blur=0.0):
        if blur > 0:
            img = img.filter(ImageFilter.GaussianBlur(blur * self.k * SS))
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


def noise(h, w, sx, sy, seed):
    gh, gw = max(2, int(h / max(sy, 1)) + 2), max(2, int(w / max(sx, 1)) + 2)
    g = np.random.default_rng(seed).standard_normal((gh, gw)).astype(np.float32)
    return cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)


def lowres_grid(w=480, h=270):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return xx / w, yy / h
