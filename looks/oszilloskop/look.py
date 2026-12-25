# -*- coding: utf-8 -*-
"""
Look „Oszilloskop“ für Funghis Mix-Studio
=========================================
Ein Röhren-Oszilloskop im X-Y-Betrieb: Eine leuchtende Lissajous-Figur dreht
sich scheinbar dreidimensional (Phasenlauf in ganzen Zyklen pro Loop) und
wechselt mit jedem Takt ihr Frequenzverhältnis, weich überblendet. Darunter
läuft eine Wellenform mit dem Kick auf jedem Schlag. Nachleuchten des
Phosphors, Raster, Messwerte am Rand und ein sanft gewölbter Bildschirm.
"""
import importlib.util
import math
import os
import sys
import types

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
PFX = "look_oszilloskop_"


def _load(name):
    modname = PFX + name
    if modname in sys.modules:
        return sys.modules[modname]
    spec = importlib.util.spec_from_file_location(modname, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[modname] = mod
    spec.loader.exec_module(mod)
    return mod


anim = _load("anim")
TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Oszilloskop"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

PHASE_CYC = anim.cycles(LOOP, 6)       # Drehung der Figur
SHEEN_CYC = anim.cycles(LOOP, 20)
VERHAELTNISSE = [(1, 2), (3, 2), (3, 4), (5, 4), (2, 3), (5, 6), (1, 3), (4, 5)]
MX, MY = 960, 590

PALETTES = {
    "Phosphor": dict(strahl=(0.35, 1.0, 0.45), kern=(0.85, 1.0, 0.85), schirm=(0.010, 0.030, 0.016), raster=(0.10, 0.32, 0.16),
                     text=(0.80, 1.0, 0.82), glow=(0.35, 1.0, 0.45)),
    "Bernstein": dict(strahl=(1.0, 0.62, 0.12), kern=(1.0, 0.92, 0.70), schirm=(0.030, 0.016, 0.004), raster=(0.32, 0.18, 0.05),
                      text=(1.0, 0.85, 0.60), glow=(1.0, 0.6, 0.15)),
    "Eisblau": dict(strahl=(0.25, 0.75, 1.0), kern=(0.85, 0.97, 1.0), schirm=(0.006, 0.016, 0.034), raster=(0.08, 0.20, 0.36),
                    text=(0.80, 0.94, 1.0), glow=(0.3, 0.75, 1.0)),
    "Synthwave": dict(strahl=(1.0, 0.25, 0.75), kern=(1.0, 0.85, 0.97), schirm=(0.025, 0.006, 0.035), raster=(0.25, 0.08, 0.32),
                      text=(1.0, 0.85, 0.96), glow=(1.0, 0.3, 0.8)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Phosphor"},
    {"key": "SEED", "label": "Figuren-Reihenfolge", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 45},
    {"key": "NACHLEUCHTEN", "label": "Nachleuchten", "min": 0, "max": 100, "default": 60},
    {"key": "WELLE", "label": "Wellenform unten", "min": 0, "max": 100, "default": 70},
    {"key": "RASTER", "label": "Raster", "min": 0, "max": 100, "default": 50},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

RW, RH = 960, 540


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items()}
    for key in ("GLOW", "NACHLEUCHTEN", "WELLE", "RASTER", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    rng = np.random.default_rng(seed * 31 + 3)
    S.folge = [VERHAELTNISSE[i] for i in rng.permutation(len(VERHAELTNISSE))]

    # Bildschirm: Glas, Raster mit Teilstrichen, Wölbung
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = (xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)
    schirm = S.pal["schirm"][None, None] * (1.4 - 0.6 * (u * u + v * v))[..., None]
    raster = np.zeros((H, W), np.float32)
    div = 108
    for gx in range(int(MX % div), W, div):
        raster[:, gx] = 0.5
    for gy in range(int(MY % div), H, div):
        raster[gy, :] = 0.5
    for gx in range(int(MX % (div / 5)), W, int(div / 5)):
        raster[MY - 5:MY + 6, gx] = 0.7
    for gy in range(int(MY % (div / 5)), H, int(div / 5)):
        raster[gy, MX - 5:MX + 6] = 0.7
    raster = cv2.GaussianBlur(raster, (0, 0), 0.7) * 1.4
    S.grund = (schirm + raster[..., None] * S.pal["raster"][None, None] * S.raster).astype(np.float32)
    # Messwerte am oberen Rand
    lab = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(lab)
    f = ImageFont.truetype(os.path.join(FONTS, "ShareTechMono-Regular.ttf"), 26)
    d.text((56, 52), "CH1  2.00 V/div", font=f, fill=200)
    d.text((56, 86), "CH2  2.00 V/div   X-Y", font=f, fill=150)
    d.text((W - 56, 52), "%.2f BPM" % BPM, font=f, fill=200, anchor="ra")
    d.text((W - 56, 86), "TRIG  AUTO", font=f, fill=150, anchor="ra")
    S.mess = np.asarray(lab, np.float32) / 255.0
    S.zone = anim.zone_map()
    S.theta = np.linspace(0, TAU, 900, dtype=np.float32)
    tc, gc = tuple(float(v) for v in pal["text"]), tuple(float(v) for v in pal["glow"])
    S.text = anim.build_text(FONTS, dict(title="Michroma-Regular.ttf", sub="ShareTechMono-Regular.ttf", foot="ShareTechMono-Regular.ttf"),
                             dict(top=tc, bot=tc, glow=gc, sub=tc, foot=tc),
                             "Oszilloskop", "Ein Mix in X-Y",
                             title_size=76, title_track=0.22, sub_size=38, sub_track=0.10, foot_size=28, foot_track=0.20,
                             title_glow=0.6)
    S.vign = anim.vignette(0.70)
    S.lut = anim.make_lut()
    return S


def _figur(a, b, delta, amp_x, amp_y, theta):
    x = MX / 2 + amp_x * np.sin(a * theta + delta)
    y = MY / 2 + amp_y * np.sin(b * theta)
    return np.stack([x, y], -1)


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    takt = bi // 4
    jetzt = S.folge[takt % len(S.folge)]
    vorher = S.folge[((takt - 1) % BARS) % len(S.folge)]   # über die Loop-Naht hinweg stimmig
    im_takt = (B / 4.0) % 1.0
    mix = min(1.0, im_takt / 0.25)                       # erste Viertel des Takts: weiche Überblendung
    mix = mix * mix * (3 - 2 * mix)

    lay = np.zeros((RH, RW), np.float32)
    kern = np.zeros((RH, RW), np.float32)
    amp = 1.0 + 0.10 * pulse
    spuren = 1 + int(round(6 * S.nachleuchten))
    for k in range(spuren):
        dt = k * 0.012
        delta = TAU * PHASE_CYC * (t - dt / PHASE_CYC / 4)
        hell = (1.0 - k / (spuren + 0.5)) ** 2
        for (a, b), w in ((vorher, 1 - mix), (jetzt, mix)):
            if w < 0.02:
                continue
            pts = _figur(a, b, delta, 240 * amp, 150 * amp, S.theta)
            c = np.zeros((RH, RW), np.uint8)
            cv2.polylines(c, [(pts * 16).astype(np.int32)], True, 255, 2 if k == 0 else 1, cv2.LINE_AA, 4)
            lay += c.astype(np.float32) / 255.0 * hell * w
            if k == 0:
                cv2.polylines(c, [(pts * 16).astype(np.int32)], True, 255, 1, cv2.LINE_AA, 4)
                kern += c.astype(np.float32) / 255.0 * w

    # Wellenform: Kick auf jedem Schlag, läuft von rechts nach links
    if S.welle > 0:
        xs = np.arange(0, RW, 2, dtype=np.float32)
        tb = B - (RW - xs) / RW * 2.0                          # zwei Schläge Bildbreite
        ph = tb - np.floor(tb)
        kick = np.exp(-ph * 7.0) * np.sin(TAU * ph * (6 - 4 * ph))
        hat = 0.18 * np.exp(-((ph * 2) % 1.0) * 18) * np.sin(TAU * xs * 0.9)
        ys = 492 - 40 * (kick + hat) * (0.6 + 0.4 * pulse)
        c = np.zeros((RH, RW), np.uint8)
        cv2.polylines(c, [(np.stack([xs, ys], -1) * 16).astype(np.int32)], False, 255, 1, cv2.LINE_AA, 4)
        lay += c.astype(np.float32) / 255.0 * 0.8 * S.welle

    glow = cv2.GaussianBlur(lay, (0, 0), 3.0)
    lay = cv2.resize(lay * 1.1 + glow * 1.4, (W, H), interpolation=cv2.INTER_LINEAR)
    kern = cv2.resize(cv2.GaussianBlur(kern, (0, 0), 0.6), (W, H), interpolation=cv2.INTER_LINEAR)
    img = S.grund.copy()
    img += lay[..., None] * S.pal["strahl"][None, None] * (0.85 + 0.35 * pulse)
    img += kern[..., None] * S.pal["kern"][None, None] * 0.55
    img += S.mess[..., None] * S.pal["text"][None, None] * 0.55
    img *= (1.0 - 0.35 * S.zone)[..., None]
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 1) % LOOP), ("Überblendung", (fb(48) + 5) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
