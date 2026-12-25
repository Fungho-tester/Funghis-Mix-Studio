# -*- coding: utf-8 -*-
"""
Orbit – Gasriese (Bändertextur + Kugelprojektion), Ringe (vorne/hinten), Monde.
`anim` wird von look.py vor dem Laden eingesetzt.
"""
import math

import cv2
import numpy as np

TAU = 2 * math.pi


def texture(pal, seed, w=512, h=256):
    """Bändertextur, in Längsrichtung kachelbar."""
    rng = np.random.default_rng(seed)
    u = np.linspace(0, 1, w, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
    turb = np.zeros((h, w), np.float32)
    for k in range(6):
        fu = int(rng.integers(1, 6))
        fv = rng.uniform(2, 9)
        turb += np.sin(TAU * fu * u + fv * v * 3 + rng.uniform(0, TAU)) * (0.5 ** k)
    bands = 0.5 + 0.30 * np.sin(v * rng.uniform(11, 15) + 0.35 * turb) + 0.16 * np.sin(v * rng.uniform(27, 33) + 0.6 * turb)
    bands = np.clip(bands, 0, 1)
    p1 = np.asarray(pal["p1"], np.float32)
    p2 = np.asarray(pal["p2"], np.float32)
    p3 = np.asarray(pal["p3"], np.float32)
    col = p1[None, None] * (1 - bands[..., None]) + p2[None, None] * bands[..., None]
    fine = 0.92 + 0.08 * np.sin(v * 90 + turb * 2)
    col *= fine[..., None]
    # Sturmauge
    su, sv = rng.uniform(0, 1), rng.uniform(-0.45, -0.2)
    du = np.minimum(np.abs(u - su), 1 - np.abs(u - su))
    spot = np.exp(-((du / 0.06) ** 2 + ((v - sv) / 0.07) ** 2))
    col = col * (1 - spot[..., None] * 0.8) + p3[None, None] * (spot[..., None] * 0.8)
    return col.astype(np.float32)


class Planet:
    def __init__(self, R, tilt_deg, light=(-0.6, -0.45, 0.66)):
        self.R = R
        n = 2 * R + 4
        yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
        x = (xx - n / 2 + 0.5) / R
        y = (yy - n / 2 + 0.5) / R
        r2 = x * x + y * y
        self.alpha = np.clip((1 - np.sqrt(r2)) * R + 0.5, 0, 1).astype(np.float32)
        z = np.sqrt(np.clip(1 - r2, 0, 1))
        a = math.radians(tilt_deg)
        xr = x * math.cos(a) + y * math.sin(a)
        yr = -x * math.sin(a) + y * math.cos(a)
        lat = np.arcsin(np.clip(yr, -1, 1))
        lon = np.arctan2(xr, z)
        self.mx = ((lon / TAU + 0.5)).astype(np.float32)
        self.my = ((lat / math.pi + 0.5)).astype(np.float32)
        L = np.array(light, np.float32)
        L /= np.linalg.norm(L)
        lam = np.clip(x * L[0] + y * L[1] + z * L[2], 0, 1)
        self.shade = (0.06 + 0.94 * lam ** 0.9).astype(np.float32)
        self.rim = (np.exp(-z / 0.18) * (self.alpha > 0)).astype(np.float32)
        self.n = n

    def render(self, tex, rot, rim_col, rim_k):
        h, w = tex.shape[:2]
        mx = ((self.mx + rot) % 1.0) * w
        my = self.my * (h - 1)
        col = cv2.remap(tex, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        col = col * self.shade[..., None] + self.rim[..., None] * np.asarray(rim_col, np.float32)[None, None] * rim_k
        return np.concatenate([col * self.alpha[..., None], self.alpha[..., None]], -1)


def rings(pal, seed, R, tilt_deg, flat, r_in=1.38, r_out=2.35):
    """Ringe als zwei RGBA-Hälften (hinten/vorne) + Winkelkarte, Ausschnitt um die Mitte."""
    rng = np.random.default_rng(seed + 3)
    hw = int(R * r_out + 6)
    hh = int(R * r_out * max(flat, math.sin(math.radians(abs(tilt_deg))) + flat) + 10)
    hh = max(hh, int(hw * 0.55))
    yy, xx = np.mgrid[-hh:hh, -hw:hw].astype(np.float32) + 0.5
    a = math.radians(tilt_deg)
    xr = xx * math.cos(a) + yy * math.sin(a)
    yr = -xx * math.sin(a) + yy * math.cos(a)
    rho = np.sqrt(xr ** 2 + (yr / flat) ** 2) / R
    th = np.arctan2(yr / flat, xr)
    prof = np.zeros_like(rho)
    radii = np.linspace(r_in, r_out, 400)
    vals = 0.72 + 0.28 * np.sin(radii * 60 + rng.uniform(0, TAU)) * np.sin(radii * 17 + rng.uniform(0, TAU))
    vals *= np.clip((radii - r_in) / 0.06, 0, 1) * np.clip((r_out - radii) / 0.05, 0, 1)
    gap = r_in + (r_out - r_in) * 0.62
    vals *= 1 - 0.9 * np.exp(-((radii - gap) / 0.025) ** 2)
    prof = np.interp(rho, radii, vals, left=0, right=0).astype(np.float32)
    aa = np.clip(np.minimum((rho - r_in) * R, (r_out - rho) * R) + 0.5, 0, 1)
    alpha = np.clip(prof, 0, 1) * aa * 0.92
    c1 = np.asarray(pal["ring1"], np.float32)
    c2 = np.asarray(pal["ring2"], np.float32)
    m = np.clip((rho - r_in) / (r_out - r_in), 0, 1)[..., None]
    col = c1[None, None] * (1 - m) + c2[None, None] * m
    lit = 0.80 + 0.20 * np.cos(th + 2.3)
    rgba = np.concatenate([col * (alpha * lit)[..., None], alpha[..., None]], -1).astype(np.float32)
    back = (yr < 0).astype(np.float32)[..., None]
    return rgba * back, rgba * (1 - back), th.astype(np.float32), hw, hh


def moon(pal, seed, r, col):
    rng = np.random.default_rng(seed)
    n = int(2 * r + 6)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    x = (xx - n / 2 + 0.5) / r
    y = (yy - n / 2 + 0.5) / r
    r2 = x * x + y * y
    alpha = np.clip((1 - np.sqrt(r2)) * r + 0.5, 0, 1)
    z = np.sqrt(np.clip(1 - r2, 0, 1))
    L = np.array([-0.6, -0.45, 0.66], np.float32)
    L /= np.linalg.norm(L)
    lam = np.clip(x * L[0] + y * L[1] + z * L[2], 0, 1)
    tex = np.ones_like(x)
    for _ in range(9):
        cx, cy, cr = rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7), rng.uniform(0.08, 0.25)
        dd = np.hypot(x - cx, y - cy) / cr
        tex -= 0.18 * np.exp(-dd ** 4) - 0.08 * np.exp(-((dd - 1) / 0.25) ** 2)
    c = np.asarray(col, np.float32)[None, None] * (tex * (0.05 + 0.95 * lam))[..., None]
    return np.concatenate([c * alpha[..., None], alpha[..., None]], -1).astype(np.float32)
