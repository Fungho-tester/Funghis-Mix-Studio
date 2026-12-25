# -*- coding: utf-8 -*-
"""
Silvesternacht – Skyline (Silhouette mit Fenstern) und Sternenhimmel.
`anim` wird von look.py vor dem Laden eingesetzt.
"""
import math

import cv2
import numpy as np

W, H = 1920, 1080


def skyline(pal, seed, horizon):
    """RGBA-Streifen der Stadt (y0..horizon) + Liste der Positionsleuchten."""
    rng = np.random.default_rng(seed * 37 + 11)
    y_top = horizon - 330
    hh = horizon - y_top
    m = np.zeros((hh, W), np.uint8)
    win = np.zeros((hh, W), np.float32)
    lights = []
    x = -20
    while x < W + 20:
        bw = rng.uniform(40, 120)
        near_center = abs(x - W / 2) < 320
        bh = rng.uniform(26, 90) if near_center else rng.uniform(40, 150)
        if rng.random() < 0.10 and not near_center:
            bh = rng.uniform(170, 220)
        top = hh - bh
        cv2.rectangle(m, (int(x), int(top)), (int(x + bw), hh), 255, -1)
        if rng.random() < 0.3:     # Dachaufbau
            cv2.rectangle(m, (int(x + bw * 0.3), int(top - 14)), (int(x + bw * 0.6), int(top)), 255, -1)
        for wy in np.arange(top + 10, hh - 6, 12):
            for wx in np.arange(x + 6, x + bw - 6, 10):
                if rng.random() < 0.16:
                    win[int(wy):int(wy) + 4, int(wx):int(wx) + 3] = rng.uniform(0.2, 0.75)
        if bh > 165:
            lights.append((x + bw / 2, y_top + top - 4))
        x += bw + rng.uniform(-8, 6)
    # Fernsehturm-artige Nadel als Wahrzeichen (rechts)
    tx = int(W * 0.74)
    cv2.rectangle(m, (tx - 6, 70), (tx + 6, hh), 255, -1)
    cv2.circle(m, (tx, 125), 22, 255, -1)
    cv2.line(m, (tx, 22), (tx, 70), 255, 3)
    lights.append((tx, y_top + 24))
    # Kuppel links
    kx = int(W * 0.22)
    cv2.ellipse(m, (kx, hh - 110), (62, 52), 0, 180, 360, 255, -1)
    cv2.rectangle(m, (kx - 62, hh - 110), (kx + 62, hh), 255, -1)
    cv2.line(m, (kx, hh - 162), (kx, hh - 196), 255, 3)
    lights.append((kx, y_top + hh - 196))
    mf = cv2.GaussianBlur(m.astype(np.float32) / 255.0, (0, 0), 0.7)
    sil = np.asarray(pal["city"], np.float32)
    rim = np.clip(mf - np.roll(mf, 2, 0), 0, 1)       # feine Lichtkante oben
    col = sil[None, None] * (0.85 + 0.3 * np.linspace(0, 1, hh)[:, None, None])
    wc = np.asarray(pal["window"], np.float32)
    col = col + win[..., None] * mf[..., None] * wc[None, None] * 0.9 + rim[..., None] * np.asarray(pal["b"], np.float32) * 0.25
    rgba = np.concatenate([col * mf[..., None], mf[..., None]], -1).astype(np.float32)
    return rgba, y_top, lights


def stars(seed, n=320, horizon=830):
    rng = np.random.default_rng(seed * 41 + 2)
    x = rng.uniform(0, W, n)
    y = rng.uniform(0, horizon - 120, n) ** 1.0
    y = (rng.uniform(0, 1, n) ** 1.4) * (horizon - 140)
    b = rng.uniform(0.15, 1.0, n) ** 2
    tw = rng.integers(2, 12, n)
    ph = rng.uniform(0, 1, n)
    return np.stack([x, y, b, tw, ph], 1).astype(np.float32)
