# -*- coding: utf-8 -*-
"""
Lavalampe – Lampe (Sockel, Glas, Kappe) und Wachs als Metaballs.
`anim` wird von look.py vor dem Laden eingesetzt.
"""
import math

import cv2
import numpy as np

TAU = 2 * math.pi


class Lamp:
    """
    Eine Lavalampe in Maßstab k. Nennmaße: Breite 320, Höhe 680
    (Kappe 0..92, Glas 92..520, Sockel 520..660). Mitte x = 160.
    """

    def __init__(self, pal, seed, k=1.0, liquid=None, wax=None, wax_hi=None):
        self.k = k
        self.w, self.h = int(320 * k), int(680 * k)
        self.cx = self.w / 2
        self.g0, self.g1 = 92 * k, 520 * k
        self.liquid = np.asarray(liquid if liquid is not None else pal["liquid"], np.float32)
        self.wax = np.asarray(wax if wax is not None else pal["wax"], np.float32)
        self.wax_hi = np.asarray(wax_hi if wax_hi is not None else pal["wax_hi"], np.float32)
        metal = np.asarray(pal["metal"], np.float32)
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32) + 0.5
        self.X, self.Y = xx, yy
        hw = self._glass_half(yy)
        inside = np.clip(hw - np.abs(xx - self.cx) + 0.5, 0, 1) * ((yy > self.g0) & (yy < self.g1))
        self.inner = np.clip(hw - 5 * k - np.abs(xx - self.cx) + 0.5, 0, 1) * ((yy > self.g0 + 6 * k) & (yy < self.g1 - 2 * k))
        self.glass = inside
        # Metallteile: Kappe (Kegelstumpf) und Sockel (Taille + Fuß)
        cap = self._trap(yy, xx, 0, self.g0 + 2 * k, 28 * k, 64 * k)
        base_top = self._trap(yy, xx, self.g1 - 2 * k, 575 * k, 116 * k, 78 * k)
        base_low = self._trap(yy, xx, 575 * k, 660 * k, 78 * k, 152 * k)
        metal_m = np.clip(cap + base_top + base_low, 0, 1)
        u = (xx - self.cx) / (152 * k)
        stripes = 0.55 + 0.45 * np.cos(np.clip(u, -1.2, 1.2) * 2.6 + 0.6) ** 2
        mcol = metal[None, None] * (0.14 + 0.62 * stripes ** 3)[..., None]
        self.metal = np.concatenate([mcol * metal_m[..., None], metal_m[..., None]], -1).astype(np.float32)
        # Glanzlichter auf dem Glas
        hwv = np.maximum(hw, 1)
        rel = (xx - self.cx) / hwv
        spec = (np.exp(-((rel + 0.62) / 0.07) ** 2) * 0.55 + np.exp(-((rel - 0.70) / 0.05) ** 2) * 0.25) * inside
        self.spec = spec.astype(np.float32)
        self.edge = np.clip(inside - self.inner, 0, 1).astype(np.float32)
        # Wachs-Bahnen
        rng = np.random.default_rng(seed)
        self.blobs = []
        for i in range(8):
            self.blobs.append(dict(r=rng.uniform(20, 46) * k, cyc=int(rng.integers(1, 3)), ph=rng.uniform(0, 1),
                                   sx=rng.uniform(-0.55, 0.55), sw=rng.uniform(8, 26) * k, sc=int(rng.integers(1, 4)),
                                   sp=rng.uniform(0, 1)))
        # Rechenraster nur im Glas (Bounding Box)
        self.bx0, self.bx1 = int(self.cx - 118 * k), int(self.cx + 118 * k)
        self.by0, self.by1 = int(self.g0), int(self.g1)

    def _glass_half(self, y):
        u = np.clip((y - self.g0) / (self.g1 - self.g0), 0, 1)
        return (58 + 54 * u ** 1.15) * self.k

    def _trap(self, yy, xx, y0, y1, w0, w1):
        u = np.clip((yy - y0) / max(1.0, y1 - y0), 0, 1)
        hw = w0 + (w1 - w0) * u
        return np.clip(hw - np.abs(xx - self.cx) + 0.5, 0, 1) * np.clip(yy - y0 + 0.5, 0, 1) * np.clip(y1 - yy + 0.5, 0, 1)

    def wax_field(self, t, pulse):
        X = self.X[self.by0:self.by1, self.bx0:self.bx1]
        Y = self.Y[self.by0:self.by1, self.bx0:self.bx1]
        top, bot = self.g0 + 10 * self.k, self.g1 - 8 * self.k
        f = np.exp(-(bot - Y) / (20 * self.k)) * 1.6 + np.exp(-(Y - top) / (9 * self.k)) * 1.2
        for b in self.blobs:
            u = 0.5 - 0.5 * math.cos(TAU * (b["cyc"] * t + b["ph"]))
            y = bot - 20 * self.k - u * (bot - top - 70 * self.k)
            hw = float(self._glass_half(np.array(y)))
            x = self.cx + b["sx"] * hw * 0.65 + b["sw"] * math.sin(TAU * (b["sc"] * t + b["sp"]))
            r = b["r"] * (1 + 0.07 * pulse) * (0.75 + 0.25 * math.sin(math.pi * u) + 0.25)
            f += 2.0 * np.exp(-((X - x) ** 2 + ((Y - y) * 0.80) ** 2) / (r * r))   # kompakte Metaballs
        return f

    def render(self, t, pulse, light=1.0):
        """RGBA (vormultipliziert, mit Emission) der ganzen Lampe."""
        k = self.k
        out = np.zeros((self.h, self.w, 4), np.float32)
        Y = self.Y
        hfac = np.clip((Y - self.g0) / (self.g1 - self.g0), 0, 1)
        # Flüssigkeit: von unten beleuchtet
        lum = (0.14 + 0.46 * hfac ** 2.0) * light
        liq = self.liquid[None, None] * lum[..., None]
        a = self.glass * 0.92
        out[..., :3] = liq * a[..., None]
        out[..., 3] = a
        # Wachs
        f = self.wax_field(t, pulse)
        m = np.clip((f - 0.92) / 0.16, 0, 1)
        core = np.clip((f - 1.1) / 0.9, 0, 1)
        hy = hfac[self.by0:self.by1, self.bx0:self.bx1]
        wc = self.wax[None, None] * (0.50 + 0.45 * hy[..., None]) * (0.80 + 0.40 * light) \
            + self.wax_hi[None, None] * (core * (0.08 + 0.22 * hy))[..., None] * light
        rim = np.clip(m * (1 - np.clip((f - 0.92) / 0.5, 0, 1)), 0, 1)
        wc += self.wax_hi[None, None] * (rim * 0.18)[..., None]
        inner = self.inner[self.by0:self.by1, self.bx0:self.bx1]
        mm = (m * inner)[..., None]
        reg = out[self.by0:self.by1, self.bx0:self.bx1]
        reg[..., :3] = reg[..., :3] * (1 - mm) + wc * mm
        # Glas: Kanten und Glanz
        out[..., :3] += (self.edge * 0.18 + self.spec * 0.5)[..., None] * 0.9
        # Metall drüber
        out = self.metal + out * (1 - self.metal[..., 3:4])
        return out
