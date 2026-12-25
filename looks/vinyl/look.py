# -*- coding: utf-8 -*-
"""„Vinyl“ – Fließfeld-Loop mit einer glänzenden Schallplatte, die im Takt pulsiert.

Platte dreht sich gleichmäßig, Kick auf jedem Schlag, Druckwelle auf der 1 (kleiner auf der 3),
Spektrum-Ring springt im Takt, aufsteigender Glitzerstaub, funkelnde Sterne, edle Schrift.
"""
import math
import os
import sys

import cv2
import numpy as np
import opensimplex
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim  # noqa: E402

# ---------------------------------------------------------------- Einstellungen
BPM = float(os.environ.get("BPM", 128))
BARS = int(os.environ.get("BARS", 29))
LOOP = int(round(BARS * 4 * 60 / BPM * 30))
TITLE = os.environ.get("TITLE", "LATE NIGHT SESSION").strip()
SUB = os.environ.get("SUB", "a journey in sound").strip()
DATE = os.environ.get("DATE", "").strip()
ARTIST = os.environ.get("ARTIST", "dj funghi").strip()
SEED = int(os.environ.get("SEED", 2024))
LINES = int(os.environ.get("LINES", 620))
GLOW = float(os.environ.get("GLOW", 50)) / 50.0
PULS = float(os.environ.get("PULS", 50)) / 50.0
RING = float(os.environ.get("RING", 60)) / 60.0
STAUB = int(os.environ.get("STAUB", 60))
PALETTE = os.environ.get("PALETTE", "Mitternacht")

NAME = "Vinyl"
BEAT_SYNC = True
PALETTEN = {
    #               Fäden 1          Fäden 2          Akzent/Gold      Ringe           dunkel        Mitte         Etikett
    "Mitternacht": ((120, 150, 255), (180, 120, 255), (255, 200, 120), (60, 60, 150), (5, 6, 16), (14, 16, 38), (240, 176, 84)),
    "Lila-Gold":   ((182, 142, 236), (236, 112, 196), (240, 194, 122), (124, 72, 178), (12, 7, 19), (28, 14, 40), (236, 112, 196)),
    "Ozean":       ((110, 190, 230), (150, 120, 240), (240, 200, 130), (40, 90, 150), (5, 10, 20), (12, 24, 42), (90, 200, 220)),
    "Glut":        ((240, 140, 90), (230, 70, 90), (250, 200, 110), (130, 40, 50), (14, 6, 6), (34, 12, 10), (230, 70, 60)),
    "Mycel":       ((196, 149, 78), (84, 145, 138), (176, 96, 58), (148, 80, 100), (10, 12, 11), (19, 24, 21), (200, 150, 80)),
    "Neon":        ((60, 230, 200), (255, 60, 170), (250, 240, 120), (40, 80, 120), (4, 6, 10), (10, 18, 26), (255, 60, 170)),
}
REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTEN), "default": "Mitternacht"},
    {"key": "SEED", "label": "Fadenmuster", "min": 1, "max": 9999, "default": 2024, "wuerfel": True},
    {"key": "LINES", "label": "Anzahl Fäden", "min": 200, "max": 1200, "default": 620},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 50},
    {"key": "PULS", "label": "Kick-Stärke", "min": 0, "max": 100, "default": 50},
    {"key": "RING", "label": "Spektrum-Ring", "min": 0, "max": 100, "default": 60},
    {"key": "STAUB", "label": "Glitzerstaub", "min": 0, "max": 150, "default": 60},
]

W, H, SUBS, FONT_DIR, CREAM = anim.W, anim.H, anim.SUBS, anim.FONT_DIR, anim.CREAM
_p = PALETTEN.get(PALETTE, PALETTEN["Mitternacht"])
LINE1, LINE2, GOLD, VIOLET, G_DARK, G_MID, LABEL = (np.array(c, np.float32) for c in _p)
anim.OCHRE, anim.TEAL, anim.PLUM, anim.RUST = LINE1, LINE2, VIOLET, GOLD
anim.GROUND_DARK, anim.GROUND_MID = G_DARK, G_MID
anim.OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache", f"seed_{SEED}")
os.makedirs(anim.OUT_DIR, exist_ok=True)
opensimplex.seed(SEED)
anim.N_LINES = LINES
_r = np.random.default_rng(SEED)
anim.START_X = _r.uniform(0, W, LINES).astype(np.float32)
anim.START_Y = _r.uniform(0, H, LINES).astype(np.float32)
anim.THICK = _r.random(LINES) < 0.15
N_BG = anim.N
BG_CYC = max(1, round(LOOP / N_BG))
BG_SCALE = N_BG * BG_CYC / LOOP

# ---------------------------------------------------------------- Platte: Lage
R = 200                       # Radius der Platte in px
CX, CY = W // 2, 713
HALF = min(R + 175, H - CY)   # Ausschnitt um die Platte
CW = CH = 2 * HALF
CX0, CY0 = CX - HALF, CY - HALF
REVS = max(1, round(0.3 * LOOP / 30))          # ~0,3 Umdrehungen/s, ganze Umdrehungen pro Loop


def blend(img, mask, color, strength=1.0):
    return img + (np.asarray(color, np.float32) - img) * (mask[..., None] * strength)


def glow_of(mask, sigma, down=4):
    small = cv2.resize(mask, (mask.shape[1] // down, mask.shape[0] // down), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), sigma / down)
    return cv2.resize(small, (mask.shape[1], mask.shape[0]), interpolation=cv2.INTER_LINEAR)


# ---------------------------------------------------------------- Platte: Sprite
def make_record(S=2):
    D = 2 * R * S
    c = D / 2
    yy, xx = np.mgrid[0:D, 0:D].astype(np.float32)
    rr = np.hypot(xx - c + 0.5, yy - c + 0.5) / S               # Abstand in End-Pixeln
    alpha = np.clip((R - rr) * S, 0, 1)

    rille = 0.5 + 0.5 * np.sin(rr * 2 * math.pi / 2.3)
    luecken = np.zeros_like(rr)
    for g in (0.52, 0.66, 0.79, 0.9):                            # Pausen zwischen den Tracks
        luecken = np.maximum(luecken, np.exp(-((rr - g * R) / 2.2) ** 2))
    grau = 13 + 9 * rille * (1 - luecken) + 4 * luecken
    grau = grau + 30 * np.clip((rr - (R - 3)) / 3, 0, 1)        # Rand etwas heller
    col = np.stack([grau, grau, grau * 1.08], -1)

    lr = 0.34 * R                                               # Etikett
    lab = np.clip((lr - rr) * S, 0, 1)
    verlauf = (0.82 + 0.18 * (1 - rr / lr))[..., None]
    col = col * (1 - lab[..., None]) + (LABEL * verlauf) * lab[..., None]
    rand = np.exp(-((rr - lr) / 1.2) ** 2) * 0.7
    col = col * (1 - rand[..., None])
    alpha = alpha * np.clip((rr - 0.028 * R) * S, 0, 1)          # Mittelloch

    # Schrift aufs Etikett (dreht sich mit -> man sieht die Drehung)
    schicht = Image.new("L", (D, D), 0)
    sd = ImageDraw.Draw(schicht)
    f1 = ImageFont.truetype(os.path.join(FONT_DIR, "DMMono-Regular.ttf"), int(0.062 * R * S))
    f2 = ImageFont.truetype(os.path.join(FONT_DIR, "DMMono-Regular.ttf"), int(0.05 * R * S))
    oben = (ARTIST or TITLE or "").upper()[:16]
    if oben:
        sd.text((c, c - 0.16 * R * S), oben, font=f1, fill=255, anchor="mm")
    sd.text((c, c + 0.15 * R * S), "SIDE A  ·  33 RPM", font=f2, fill=255, anchor="mm")
    sd.ellipse([c - 0.05 * R * S, c - 0.05 * R * S, c + 0.05 * R * S, c + 0.05 * R * S], outline=200, width=S)
    t = np.asarray(schicht, np.float32) / 255.0 * lab
    col = col * (1 - t[..., None] * 0.85) + np.array((24, 16, 30), np.float32) * t[..., None] * 0.85

    pre = cv2.resize(col * alpha[..., None], (2 * R, 2 * R), interpolation=cv2.INTER_AREA)
    a = cv2.resize(alpha, (2 * R, 2 * R), interpolation=cv2.INTER_AREA)
    return pre.astype(np.float32), a.astype(np.float32)


REC_PRE, REC_A = make_record()

# Glanz (fest im Raum, die Rillen drehen sich darunter)
_yy, _xx = np.mgrid[0:CH, 0:CW].astype(np.float32)
_dx, _dy = _xx - (CX - CX0), _yy - (CY - CY0)
CROP_R = np.hypot(_dx, _dy)
_th = np.arctan2(_dy, _dx)
SHEEN = (np.abs(np.cos(_th - 0.7)) ** 12 * 0.9 + np.abs(np.cos(_th + 0.85)) ** 40 * 0.5).astype(np.float32)

# ---------------------------------------------------------------- Takt
NB = BARS * 4
N_SPEC = 96
_sr = np.random.default_rng(SEED + 31)
_half = _sr.random((NB, N_SPEC // 2 + 1)) ** 1.6
_half = (_half + np.roll(_half, 1, 1) + np.roll(_half, -1, 1)) / 3       # glätten
_low = np.linspace(1.0, 0.55, N_SPEC // 2 + 1)                          # Bässe (oben) höher
SPEC = np.concatenate([_half, _half[:, -2:0:-1]], 1) * np.concatenate([_low, _low[-2:0:-1]])
WOB = 2 * BARS                                                          # ganze Wackel-Zyklen pro Loop


def takt(t):
    u = t * BARS / LOOP
    b = int(math.floor(u * 4))
    ph = u * 4 - b
    staerke = 1.0 if b % 4 == 0 else 0.72
    return u, b, ph, math.exp(-ph * 5.5) * staerke


# ---------------------------------------------------------------- Sterne + Staub
srng = np.random.default_rng(SEED + 21)
N_STAR = 46
ST_X = srng.uniform(20, W - 20, N_STAR)
ST_Y = srng.uniform(20, H - 20, N_STAR)
ST_CYC = np.maximum(3, np.round(srng.choice([6, 8, 10, 12], N_STAR) * LOOP / 1440)).astype(int)
ST_PH = srng.random(N_STAR)
ST_SIZE = srng.uniform(5, 13, N_STAR)

drng = np.random.default_rng(SEED + 7)
N_DUST = STAUB
DU_CYC = np.maximum(2, np.round(drng.choice([3, 4, 5, 6], N_DUST) * LOOP / 1440)).astype(int)
DU_PH = drng.random(N_DUST)
DU_X = drng.uniform(0.03, 0.97, N_DUST)
DU_SIZE = drng.uniform(1.4, 3.6, N_DUST)
DU_SWAY = drng.uniform(10, 50, N_DUST)


def draw_stars(out, t):
    m = np.zeros((H, W), np.uint8)
    for i in range(N_STAR):
        v = max(0.0, math.sin(2 * math.pi * (t * ST_CYC[i] / LOOP + ST_PH[i]))) ** 3
        if v < 0.03:
            continue
        L = ST_SIZE[i] * (0.5 + 0.5 * v)
        x, y = ST_X[i], ST_Y[i]
        val = int(255 * v)
        cv2.line(m, (int((x - L) * 16), int(y * 16)), (int((x + L) * 16), int(y * 16)), val, 1, cv2.LINE_AA, 4)
        cv2.line(m, (int(x * 16), int((y - L) * 16)), (int(x * 16), int((y + L) * 16)), val, 1, cv2.LINE_AA, 4)
        cv2.circle(m, (int(x * 16), int(y * 16)), int(1.6 * 16), val, -1, cv2.LINE_AA, 4)
    mf = m.astype(np.float32) / 255.0
    out = blend(out, mf, (255, 246, 236), 0.95)
    return out + LINE2 * glow_of(mf, 6, 2)[..., None] * 0.8 * GLOW


def draw_dust(out, t, kick):
    if N_DUST == 0:
        return out
    m = np.zeros((H, W), np.uint8)
    for i in range(N_DUST):
        ph = (t * DU_CYC[i] / LOOP + DU_PH[i]) % 1.0
        y = H + 20 - ph * (H + 60)
        x = DU_X[i] * W + DU_SWAY[i] * math.sin(2 * math.pi * (ph * 2 + DU_PH[i]))
        fade = math.sin(math.pi * ph) ** 0.8 * (0.7 + 0.3 * kick)
        if fade > 0.03:
            cv2.circle(m, (int(x * 16), int(y * 16)), int(DU_SIZE[i] * 16), int(255 * fade), -1, cv2.LINE_AA, 4)
    mf = m.astype(np.float32) / 255.0
    out = blend(out, mf, GOLD * 0.6 + 255 * 0.4, 0.9)
    return out + GOLD * glow_of(mf, 8, 2)[..., None] * 0.9 * GLOW


# ---------------------------------------------------------------- Platte zusammensetzen
def composite_record(crop, t):
    u, b, ph, kick = takt(t)
    s = 1.0 + 0.045 * PULS * kick
    ccx, ccy = CX - CX0, CY - CY0

    # Spektrum-Ring
    if RING > 0.01:
        rm = np.zeros((CH, CW), np.uint8)
        hoehe = SPEC[b % NB]
        r0 = R * s * 1.07
        for i in range(N_SPEC):
            a = 2 * math.pi * i / N_SPEC - math.pi / 2
            wob = 0.5 + 0.5 * math.sin(2 * math.pi * (i * 3 / N_SPEC + t * WOB / LOOP))
            h = R * 0.34 * RING * (0.08 + 0.12 * wob + 0.8 * hoehe[i] * (0.25 + 0.75 * kick))
            h = min(h, HALF - r0 - 12)
            p0 = (int((ccx + math.cos(a) * r0) * 16), int((ccy + math.sin(a) * r0) * 16))
            p1 = (int((ccx + math.cos(a) * (r0 + h)) * 16), int((ccy + math.sin(a) * (r0 + h)) * 16))
            cv2.line(rm, p0, p1, 255, 4, cv2.LINE_AA, 4)
        rmf = rm.astype(np.float32) / 255.0
        farbe = LINE1 * 0.55 + GOLD * 0.45
        crop = blend(crop, rmf, farbe * 0.75 + 255 * 0.25, 0.9)
        crop = crop + farbe * glow_of(rmf, 10, 2)[..., None] * 0.7 * GLOW

    # Druckwellen: groß auf der 1, klein auf der 3
    wm = np.zeros((CH, CW), np.uint8)
    takt_ph = u % 1.0
    for start, amp in ((0.0, 1.0), (0.5, 0.5)):
        q = (takt_ph - start) / 0.45
        if 0 <= q <= 1:
            r = R * (1.08 + 0.7 * q)
            cv2.circle(wm, (int(ccx * 16), int(ccy * 16)), int(r * 16), int(255 * amp * (1 - q) ** 1.6), 3,
                       cv2.LINE_AA, 4)
    if wm.any():
        wmf = wm.astype(np.float32) / 255.0
        crop = blend(crop, wmf, GOLD * 0.5 + 255 * 0.5, 0.85 * min(1.0, PULS))
        crop = crop + GOLD * glow_of(wmf, 8, 2)[..., None] * 0.9 * GLOW * min(1.0, PULS)

    # Platte (gedreht + Kick-Skalierung)
    winkel = -360.0 * REVS * t / LOOP
    M = cv2.getRotationMatrix2D((R, R), winkel, s)
    M[:, 2] += (ccx - R, ccy - R)
    pre = cv2.warpAffine(REC_PRE, M, (CW, CH), flags=cv2.INTER_LINEAR, borderValue=0)
    a = cv2.warpAffine(REC_A, M, (CW, CH), flags=cv2.INTER_LINEAR, borderValue=0)

    halo = glow_of(a, 42, 4)
    crop = crop + LABEL * halo[..., None] * (0.35 + 1.0 * kick * PULS) * GLOW * 0.8
    crop = crop * (1 - a[..., None]) + pre

    # fester Glanz auf den Rillen
    rn = CROP_R / (R * s)
    rillen = np.clip((rn - 0.36) * 30, 0, 1) * np.clip((0.985 - rn) * 30, 0, 1)
    glanz = SHEEN * rillen * a * (0.55 + 0.25 * kick)
    crop = crop + np.array((150, 150, 175), np.float32) * glanz[..., None]
    return crop


# ---------------------------------------------------------------- Schrift
def build_text_overlay():
    ss = 2
    WS, HS = W * ss, H * ss
    layer = Image.new("RGBA", (WS, HS), (0, 0, 0, 0))
    td = ImageDraw.Draw(layer)

    def tracked(text, font, tracking, x0, y, fill, align="c"):
        adv = [font.getlength(c) for c in text]
        total = sum(adv) + tracking * (len(text) - 1)
        x = {"c": x0 - total / 2, "r": x0 - total, "l": x0}[align]
        for c, ad in zip(text, adv):
            td.text((x, y), c, font=font, fill=fill)
            x += ad + tracking
        return total

    def passend(text, datei, groesse, tracking, maxb):
        while groesse > 20:
            f = ImageFont.truetype(f"{FONT_DIR}/{datei}", groesse * ss)
            if sum(f.getlength(c) for c in text) + tracking * ss * (len(text) - 1) <= maxb * ss:
                return f
            groesse -= 6
        return ImageFont.truetype(f"{FONT_DIR}/{datei}", 20 * ss)

    bottom = H * 0.25 * ss
    if TITLE:
        f_main = passend(TITLE, "PoiretOne-Regular.ttf", 140, 24, W * 0.76)
        bb = td.textbbox((0, 0), TITLE, font=f_main)
        y = H * 0.22 * ss - (bb[1] + bb[3]) / 2
        tracked(TITLE, f_main, 24 * ss, WS / 2, y, CREAM + (255,))
        bottom = y + bb[3]
    if SUB:
        f_sub = passend(SUB, "DMMono-Regular.ttf", 32, 4, W * 0.85)
        sbb = td.textbbox((0, 0), SUB, font=f_sub)
        col = tuple(int(GOLD[i] * 0.3 + CREAM[i] * 0.7) for i in range(3))
        tracked(SUB, f_sub, 4 * ss, WS / 2, bottom + 26 * ss - sbb[1], col + (245,))

    f_c = ImageFont.truetype(f"{FONT_DIR}/DMMono-Regular.ttf", 30 * ss)
    ccol = tuple(int(LINE1[i] * 0.2 + CREAM[i] * 0.8) for i in range(3))
    cbb = td.textbbox((0, 0), "dj funghi", font=f_c)
    yc = HS - 46 * ss - cbb[3]
    if ARTIST:
        tracked(ARTIST, f_c, 10 * ss, 46 * ss, yc, ccol + (225,), "l")
    if DATE:
        tracked(DATE, f_c, 6 * ss, WS - 46 * ss, yc, ccol + (225,), "r")

    a = layer.split()[3]
    glow = Image.new("RGBA", (WS, HS), tuple(int(v) for v in LINE2) + (0,))
    glow.putalpha(a.filter(ImageFilter.GaussianBlur(9 * ss)).point(lambda v: min(255, int(v * 0.55 * GLOW))))
    shadow = Image.new("RGBA", (WS, HS), (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", (WS, HS), (4, 3, 10, 0)), (3, 5),
                 a.filter(ImageFilter.GaussianBlur(2 * ss)).point(lambda v: int(v * 0.4)))
    comp = Image.alpha_composite(Image.alpha_composite(glow, shadow), layer)
    arr = np.asarray(comp, np.float32)
    al = arr[..., 3:4] / 255.0
    pre = cv2.resize(arr[..., :3] * al, (W, H), interpolation=cv2.INTER_AREA)
    al = cv2.resize(al, (W, H), interpolation=cv2.INTER_AREA)[..., None]
    return pre, al


# ---------------------------------------------------------------- Bild
def ellipse_clear(cxf, cyf, wpx, hpx, power=1.4):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r2 = ((xx - cxf) / (wpx / 2)) ** 2 + ((yy - cyf) / (hpx / 2)) ** 2
    return np.clip(1 - r2, 0, 1) ** power


def build_clear():
    platte = ellipse_clear(CX, CY, R * 3.4, R * 3.2) * 0.55
    text = ellipse_clear(CX, H * 0.25, W * 0.8, H * 0.34) * 0.6 if (TITLE or SUB) else 0
    return np.maximum(platte, text)[..., None]


def background(f, keys, st, kick):
    dens = None
    for s in range(SUBS):
        px, py, ln = anim.trace(anim.field_at(keys, (f + (s + 0.5) / SUBS - 0.5) * BG_SCALE))
        d = anim.draw_lines(px, py, ln)
        dens = d if dens is None else dens + d
    dens *= 0.60 / SUBS
    small = cv2.GaussianBlur(dens, (0, 0), 2.0)
    big = cv2.GaussianBlur(dens, (0, 0), 10.0)
    atem = math.sin(2 * math.pi * f * BG_SCALE / N_BG)
    sig = np.clip(dens + small * 0.55 + big * 0.32 * (1 + 0.3 * atem), 0, 1) * st["edge"]
    sig *= 1 + 0.05 * atem + 0.10 * kick * PULS
    base = st["base"]
    img = base + (st["color"] - base) * sig[..., None] * 0.97
    img += (LINE2 * 0.55 - G_DARK) * (big[..., None] * (0.17 * GLOW * (1 + 0.3 * atem)))
    img += (VIOLET - img) * (st["ring_a"] * 0.45)
    return img, base


def frame(f, keys, st, clear, txt):
    kick = takt(f)[3]
    img, base = background(f, keys, st, kick)
    out = (img * (1 - clear) + base * clear) * st["vig"] + st["grain"]
    out = draw_stars(out, f)
    out = draw_dust(out, f, kick)
    crop = out[CY0:CY0 + CH, CX0:CX0 + CW].copy()
    acc = np.zeros_like(crop)
    for s in range(SUBS):
        acc += composite_record(crop, f + (s + 0.5) / SUBS - 0.5)
    out[CY0:CY0 + CH, CX0:CX0 + CW] = acc / SUBS
    pre, al = txt
    out = out * (1 - al) + pre
    return np.clip(out, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- Mix-Studio-Schnittstelle
def setup():
    keys = anim.field_keyframes()
    st = anim.build_static()
    return keys, st, build_clear(), build_text_overlay()


def render(f, state):
    return frame(f, *state)


def preview_frames():
    fpb = LOOP / BARS
    picks = {"Kick auf der 1": 0.01, "Druckwelle": 0.12, "zwischen den Schlägen": 0.2, "Kick auf der 3": 0.51}
    return [(name, int(round(pk * fpb)) + int(fpb * 3)) for name, pk in picks.items()]
