# -*- coding: utf-8 -*-
"""
Look „Kassette“ für Funghis Mix-Studio
======================================
Das gute alte Mixtape: Eine Kassette schwebt in der Mitte, die Spulen drehen
sich im Takt (ganze Zahnteilungen pro Loop -> nahtlos), das Etikett ist von
Hand beschriftet (DJ-Name und BPM). Links und rechts tanzen LED-Pegelanzeigen
im Sechzehntel-Raster, dahinter schlängelt sich „Bandsalat“ als leuchtende
Bänder durchs Bild. Auf jedem Schlag hüpft die Kassette ein kleines Stück.
"""
import importlib.util
import math
import os
import sys
import types

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
PFX = "look_kassette_"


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
from PIL import ImageFont  # noqa: E402

TAU, W, H = anim.TAU, anim.W, anim.H

NAME = "Kassette"
BEAT_SYNC = True
BPM, BARS, OFFSET, NB, LOOP = anim.timing()   # OFFSET in Frames: Aufrufer nutzt render(f + OFFSET)

BAND_CYC = anim.cycles(LOOP, 10)
DRIFT_CYC = anim.cycles(LOOP, 40)
SHEEN_CYC = anim.cycles(LOOP, 18)

PALETTES = {
    "Retro-Pink": dict(bg=(0.022, 0.010, 0.032), body=(0.10, 0.08, 0.12), label=(0.95, 0.90, 0.80),
                       band=((1.00, 0.25, 0.60), (1.00, 0.55, 0.30)), ink=(0.12, 0.10, 0.28),
                       baender=((1.00, 0.25, 0.65), (0.25, 0.80, 1.00), (0.70, 0.40, 1.00)),
                       led=((0.20, 1.00, 0.55), (1.00, 0.85, 0.20), (1.00, 0.22, 0.35)),
                       text=(1.00, 0.93, 0.97), glow=(1.00, 0.35, 0.70)),
    "Chrom": dict(bg=(0.008, 0.014, 0.030), body=(0.34, 0.36, 0.40), label=(0.92, 0.94, 0.96),
                  band=((0.20, 0.50, 1.00), (0.30, 0.85, 1.00)), ink=(0.08, 0.12, 0.30),
                  baender=((0.30, 0.70, 1.00), (0.85, 0.90, 1.00), (0.40, 0.40, 1.00)),
                  led=((0.30, 0.90, 1.00), (0.80, 0.95, 1.00), (1.00, 0.40, 0.50)),
                  text=(0.94, 0.97, 1.00), glow=(0.40, 0.70, 1.00)),
    "Gold": dict(bg=(0.024, 0.016, 0.008), body=(0.06, 0.05, 0.05), label=(0.10, 0.08, 0.06),
                 band=((0.95, 0.70, 0.25), (0.75, 0.45, 0.15)), ink=(0.98, 0.82, 0.45),
                 baender=((1.00, 0.72, 0.25), (1.00, 0.50, 0.20), (0.95, 0.88, 0.60)),
                 led=((1.00, 0.80, 0.30), (1.00, 0.60, 0.20), (1.00, 0.30, 0.15)),
                 text=(1.00, 0.93, 0.78), glow=(1.00, 0.70, 0.30)),
    "Mint": dict(bg=(0.010, 0.022, 0.024), body=(0.46, 0.52, 0.50), label=(0.98, 0.97, 0.93),
                 band=((0.25, 0.85, 0.70), (1.00, 0.45, 0.40)), ink=(0.10, 0.25, 0.28),
                 baender=((0.30, 1.00, 0.80), (1.00, 0.50, 0.45), (1.00, 0.85, 0.40)),
                 led=((0.30, 1.00, 0.75), (1.00, 0.85, 0.35), (1.00, 0.40, 0.40)),
                 text=(0.95, 1.00, 0.98), glow=(0.35, 1.00, 0.80)),
}

REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTES), "default": "Retro-Pink"},
    {"key": "SEED", "label": "Pegel-Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 50},
    {"key": "PEGEL", "label": "LED-Pegel", "min": 0, "max": 100, "default": 75},
    {"key": "BAENDER", "label": "Bandsalat", "min": 0, "max": 100, "default": 60},
    {"key": "HUEPFEN", "label": "Kassette hüpft", "min": 0, "max": 100, "default": 50},
    {"key": "PULS", "label": "Beat-Puls", "min": 0, "max": 100, "default": 60},
]

KW, KH = 840, 530                     # Kassette (Nennmaß)
KX, KY = 960, 628                     # Mitte
HUBS = [(265, 238), (575, 238)]       # Spulen relativ zur Kassette
FENSTER = (170, 172, 670, 304)        # Sichtfenster
VU_X = [(250, 300), (1620, 1670)]     # LED-Säulen (je 2 Kanäle)
VU_Y0, VU_Y1, VU_SEG = 430, 860, 18


def setup():
    pal_name = anim.regler(REGLER, "PALETTE")
    pal = PALETTES[pal_name]
    seed = anim.regler(REGLER, "SEED")
    S = types.SimpleNamespace(seed=seed)
    S.pal = {k: np.asarray(v, np.float32) for k, v in pal.items() if k not in ("band", "baender", "led")}
    S.bandc = [np.asarray(c, np.float32) for c in pal["band"]]
    S.baender_c = [np.asarray(c, np.float32) for c in pal["baender"]]
    S.led = [np.asarray(c, np.float32) for c in pal["led"]]
    for key in ("GLOW", "BAENDER", "HUEPFEN", "PULS"):
        setattr(S, key.lower(), anim.regler(REGLER, key) / 100.0)
    S.pegel_k = anim.regler(REGLER, "PEGEL") / 100.0
    S.koerper, S.fenster_m = _koerper(S)
    S.hub = _hub(S)
    S.wickel = [_wickel(S, 128), _wickel(S, 78)]
    S.pegel = anim.table(seed * 31 + 5, NB * 4, 4)
    # weicher Schlagschatten der Kassette
    pad = 70
    sm = np.zeros((KH + 2 * pad, KW + 2 * pad), np.float32)
    box = np.zeros_like(sm)
    cv2.rectangle(box, (pad, pad), (pad + KW, pad + KH), 1.0, -1)
    R = cv2.getRotationMatrix2D((pad + KW / 2, pad + KH / 2), 3.0, 1.0)
    sm = cv2.GaussianBlur(cv2.warpAffine(box, R, box.shape[::-1]), (0, 0), 18) * 0.55
    S.schatten = sm
    S.schatten_x0 = KX - KW // 2 - pad + 14
    S.schatten_y0 = KY - KH // 2 - pad + 26
    S.dust = anim.table(seed * 31 + 1, 140, 8)
    S.orbs = anim.table(seed * 31 + 2, 24, 8)
    xn, yn = anim.lowres_grid()
    S.xn, S.yn = xn, yn
    S.clear = anim.clear_mask([])
    S.zone = anim.zone_map()
    S.text = anim.build_text(FONTS, dict(title="Bungee-Regular.ttf", sub="Montserrat-Light.ttf", foot="Montserrat-Medium.ttf"),
                             dict(top=pal["text"], bot=tuple(0.5 * a + 0.5 * b for a, b in zip(pal["text"], pal["glow"])),
                                  glow=pal["glow"], sub=pal["text"], foot=pal["text"]),
                             "Kassette", "Ein Mix wie früher auf Band",
                             title_size=80, title_track=0.16, sub_size=36, sub_track=0.12, foot_size=28, foot_track=0.30)
    S.vign = anim.vignette(0.58)
    S.lut = anim.make_lut()
    return S


# ------------------------------------------------------------------ Kassette zeichnen
def _koerper(S):
    """Gehäuse mit Etikett, Fenster-Ausschnitt (halbtransparent), Schrauben. RGBA (KH, KW)."""
    cv = anim.Canvas(KW, KH, 1.0)
    xx, yy = cv.coords()
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(0, 0, KW, KH), radius=cv.r(28), fill=255)
    body = cv.done(m)
    # Plastik: leichter Verlauf + Kantenlicht
    base = S.pal["body"]
    shade = 0.85 + 0.35 * (1 - yy / KH) + 0.10 * np.sin(xx / KW * math.pi)
    rgb = base[None, None] * shade[..., None]
    kante = np.clip(body - cv2.GaussianBlur(body, (0, 0), 2.5), 0, 1)
    rgb += (0.35 + 0.65 * base)[None, None] * kante[..., None] * 0.55
    # Etikett
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(36, 30, KW - 36, 340), radius=cv.r(16), fill=255)
    lab = cv.done(m)
    lab_rgb = S.pal["label"][None, None] * (0.95 + 0.05 * np.sin(yy * 0.9))[..., None]
    # Farbband mit Verlauf über das Etikett (hinter dem Fenster)
    m, d = cv.mask()
    d.rectangle(cv.box(36, 150, KW - 36, 326), fill=255)
    band = cv.done(m) * lab
    g = np.clip((xx - 36) / (KW - 72), 0, 1)[..., None]
    band_rgb = S.bandc[0] * (1 - g) + S.bandc[1] * g
    # feine Streifen oben im Band
    streifen = ((yy > 156) & (yy < 162)) | ((yy > 168) & (yy < 171))
    lab_rgb = np.where(band[..., None] > 0.5, band_rgb * (0.9 + 0.1 * streifen[..., None]), lab_rgb)
    # Schreiblinien
    linie = np.zeros_like(lab)
    for y in (96, 132):
        linie += np.exp(-((yy - y) / 0.8) ** 2) * ((xx > 120) & (xx < KW - 70))
    lab_rgb = lab_rgb * (1 - 0.25 * linie[..., None])
    rgb = rgb * (1 - lab[..., None]) + lab_rgb * 0.58 * lab[..., None]     # Etikett nicht überstrahlen
    # Handschrift: DJ-Name, Seite A, BPM
    artist = os.environ.get("ARTIST", "dj funghi").strip() or "Mixtape"
    tm, td = cv.mask()
    f1 = ImageFont.truetype(os.path.join(FONTS, "Caveat-Bold.ttf"), int(52 * 3))
    f2 = ImageFont.truetype(os.path.join(FONTS, "Caveat-Bold.ttf"), int(34 * 3))
    td.text(cv.p(130, 92), artist[:26], font=f1, fill=255, anchor="ls")
    td.text(cv.p(KW - 80, 128), "%d BPM" % int(round(BPM)), font=f2, fill=255, anchor="rs")
    td.text(cv.p(130, 128), "Mixtape · Side A", font=f2, fill=220, anchor="ls")
    schrift = cv.done(tm) * lab
    rgb = rgb * (1 - schrift[..., None]) + S.pal["ink"] * schrift[..., None]
    # „A“ im Kreis
    am, ad = cv.mask()
    ad.ellipse(cv.box(58, 52, 104, 98), outline=255, width=cv.r(3))
    fa = ImageFont.truetype(os.path.join(FONTS, "Bungee-Regular.ttf"), int(26 * 3))
    ad.text(cv.p(81, 76), "A", font=fa, fill=255, anchor="mm")
    a_m = cv.done(am) * lab
    rgb = rgb * (1 - a_m[..., None]) + S.pal["ink"] * a_m[..., None]
    # Fenster (Ausschnitt mit dunklem Rand)
    fx0, fy0, fx1, fy1 = FENSTER
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(fx0, fy0, fx1, fy1), radius=cv.r(18), fill=255)
    for hx, hy in HUBS:
        d.ellipse(cv.box(hx - 52, hy - 52, hx + 52, hy + 52), fill=255)
    fenster = cv.done(m)
    m, d = cv.mask()
    d.rounded_rectangle(cv.box(fx0 - 6, fy0 - 6, fx1 + 6, fy1 + 6), radius=cv.r(22), fill=255)
    for hx, hy in HUBS:
        d.ellipse(cv.box(hx - 58, hy - 58, hx + 58, hy + 58), fill=255)
    rahmen = np.clip(cv.done(m) - fenster, 0, 1)
    rgb = rgb * (1 - rahmen[..., None]) + (S.pal["body"] * 0.55 + 0.03)[None, None] * rahmen[..., None]
    # Unterteil (Trapez) mit Löchern
    m, d = cv.mask()
    d.polygon(cv.pts([(150, KH), (200, 392), (KW - 200, 392), (KW - 150, KH)]), fill=255)
    unten = cv.done(m)
    rgb = rgb * (1 - unten[..., None] * 0.35) + (S.pal["body"] * 1.25 + 0.03)[None, None] * unten[..., None] * 0.35
    kante_u = np.clip(unten - cv2.GaussianBlur(unten, (0, 0), 1.5), 0, 1)
    rgb += kante_u[..., None] * 0.18
    m, d = cv.mask()
    for x in (260, 330, KW - 330, KW - 260):
        d.ellipse(cv.box(x - 13, 452 - 13, x + 13, 452 + 13), fill=255)
    for x in (390, KW - 410):
        d.rectangle(cv.box(x, 438, x + 20, 466), fill=255)
    loch = cv.done(m)
    # Schrauben
    m, d = cv.mask()
    for x, y in ((40, 40), (KW - 40, 40), (40, KH - 40), (KW - 40, KH - 40), (KW / 2, KH - 34)):
        d.ellipse(cv.box(x - 11, y - 11, x + 11, y + 11), fill=255)
    schraube = cv.done(m)
    m, d = cv.mask()
    for x, y in ((40, 40), (KW - 40, 40), (40, KH - 40), (KW - 40, KH - 40), (KW / 2, KH - 34)):
        d.line(cv.pts([(x - 7, y - 7), (x + 7, y + 7)]), fill=255, width=cv.r(2.4))
        d.line(cv.pts([(x - 7, y + 7), (x + 7, y - 7)]), fill=255, width=cv.r(2.4))
    kreuz = cv.done(m)
    metall = 0.55 + 0.35 * np.clip(1 - (xx % 60) / 60, 0, 1)
    rgb = rgb * (1 - schraube[..., None]) + (metall[..., None] * np.array([0.75, 0.74, 0.72], np.float32)) * schraube[..., None]
    rgb *= (1 - 0.6 * kreuz[..., None])
    alpha = body * (1 - fenster * 0.80) * (1 - loch)
    rgb = rgb * (1 - fenster[..., None]) + (S.pal["body"] * 0.4)[None, None] * fenster[..., None]
    rgba = np.concatenate([rgb * alpha[..., None], alpha[..., None]], -1).astype(np.float32)
    # Glasreflex im Fenster (schräger Streifen)
    refl = np.exp(-(((xx - yy * 0.6) - 300) / 40) ** 2) * fenster * 0.22
    rgba[..., :3] += refl[..., None]
    return rgba, fenster


def _hub(S):
    """Spulenkern mit 6 Zähnen (RGBA, 112 x 112, Mitte = Drehpunkt)."""
    n = 112
    cv = anim.Canvas(n, n, 1.0)
    xx, yy = cv.coords()
    c = n / 2
    m, d = cv.mask()
    d.ellipse(cv.box(c - 40, c - 40, c + 40, c + 40), fill=255)
    ring = cv.done(m)
    m, d = cv.mask()
    d.ellipse(cv.box(c - 22, c - 22, c + 22, c + 22), fill=255)
    loch = cv.done(m)
    m, d = cv.mask()
    for i in range(6):
        a = TAU * i / 6
        x, y = c + 20 * math.cos(a), c + 20 * math.sin(a)
        d.polygon(cv.pts([(x - 4 * math.sin(a), y + 4 * math.cos(a)), (x + 4 * math.sin(a), y - 4 * math.cos(a)),
                          (c + 12 * math.cos(a) + 4 * math.sin(a), c + 12 * math.sin(a) - 4 * math.cos(a)),
                          (c + 12 * math.cos(a) - 4 * math.sin(a), c + 12 * math.sin(a) + 4 * math.cos(a))]), fill=255)
    zahn = cv.done(m)
    mask = np.clip(ring - loch + zahn, 0, 1)
    shade = 0.7 + 0.3 * np.clip(((xx - c) * -0.5 + (yy - c) * -0.6) / 40 + 0.5, 0, 1.3)
    rgb = np.array([0.92, 0.90, 0.86], np.float32)[None, None] * shade[..., None]
    rgb = rgb * (0.85 + 0.15 * zahn[..., None])
    return anim.sprite1(np.concatenate([rgb * mask[..., None], mask[..., None]], -1).astype(np.float32))


def _wickel(S, r):
    """Aufgewickeltes Band: dunkelbraune Scheibe mit feinen Rillen (statisch, rotationssymmetrisch)."""
    n = 2 * r + 4
    cv = anim.Canvas(n, n, 1.0)
    xx, yy = cv.coords()
    d = np.hypot(xx - n / 2, yy - n / 2)
    m = np.clip(r - d, 0, 1)
    rille = 0.85 + 0.15 * np.sin(d * 1.7) ** 2
    shade = 0.6 + 0.4 * np.clip(1 - d / r, 0, 1) ** 0.3
    rgb = np.array([0.20, 0.11, 0.06], np.float32)[None, None] * (rille * shade)[..., None]
    glanz = np.exp(-(((xx - n / 2) + (yy - n / 2)) / (r * 0.5)) ** 2) * np.exp(-((d - r * 0.75) / (r * 0.18)) ** 2) * 0.12
    rgb += glanz[..., None]
    return np.concatenate([rgb * m[..., None], m[..., None]], -1).astype(np.float32)


# ------------------------------------------------------------------ Hintergrund
def _baender(S, t, pulse):
    """Leuchtende Bänder („Bandsalat“), halbe Auflösung."""
    T = TAU * t
    out = np.zeros((540, 960, 3), np.float32)
    xs = np.arange(-20, 981, 6, dtype=np.float32)
    for i, col in enumerate(S.baender_c):
        c = np.zeros((540, 960), np.uint8)
        y0 = 300 + i * 34
        ph = TAU * (xs / (520 + 90 * i)) - BAND_CYC * T * (1 if i % 2 == 0 else -1) + i * 1.9
        ys = y0 + (52 + 16 * i) * np.sin(ph) + 18 * np.sin(2.0 * ph + T * BAND_CYC)
        pts = np.stack([xs * 16, ys * 16], -1).astype(np.int32)
        cv2.polylines(c, [pts], False, 255, 3, cv2.LINE_AA, 4)
        m = c.astype(np.float32) / 255.0
        glow = cv2.GaussianBlur(m, (0, 0), 5.0)
        out += (m * 0.7 + glow * 1.4)[..., None] * col * (0.45 + 0.35 * pulse)
    return cv2.resize(out, (W, H), interpolation=cv2.INTER_LINEAR) * S.baender


def _vu(img, S, B, pulse):
    """LED-Pegel im Sechzehntel-Raster (Tabelle über alle Sechzehntel des Loops)."""
    st = int(math.floor(B * 4)) % (NB * 4)
    fr = B * 4 - math.floor(B * 4)
    seg_h = (VU_Y1 - VU_Y0) / VU_SEG
    for side, (xa, xb) in enumerate(VU_X):
        for ch, x in enumerate((xa, xb)):
            row = S.pegel[st]
            prev = S.pegel[(st - 1) % (NB * 4)]
            lvl = 0.40 + 0.45 * pulse + 0.35 * row[ch + 2 * side] * math.exp(-fr * 3) + 0.15 * prev[ch] * math.exp(-(fr + 1) * 3)
            lvl = min(1.0, lvl) * (0.4 + 0.6 * S.pegel_k)
            an = int(round(lvl * VU_SEG))
            for sgm in range(VU_SEG):
                y1 = int(VU_Y1 - sgm * seg_h - 2)
                y0 = int(y1 - seg_h + 5)
                q = sgm / (VU_SEG - 1)
                col = S.led[0] if q < 0.6 else (S.led[1] if q < 0.85 else S.led[2])
                hell = 1.0 if sgm < an else 0.07
                img[y0:y1, x - 18:x + 18] = img[y0:y1, x - 18:x + 18] * 0.3 + col * hell * 0.9
                if sgm < an:
                    gy0, gy1 = max(0, y0 - 10), min(H, y1 + 10)
                    img[gy0:gy1, x - 28:x + 28] += col * 0.05


def render(f, state):
    S = state
    fm = int(f) % LOOP
    f = float(fm)
    t = f / LOOP
    B, bi, bp, pulse = anim.beat(f, NB, LOOP, S.puls)

    small = S.pal["bg"][None, None] * (1.2 - 0.5 * S.yn[..., None])
    halo = np.exp(-(((S.xn - 0.5) * 1.78) ** 2 / 0.18 + (S.yn - 0.58) ** 2 / 0.14))
    small += (S.bandc[0] * 0.6 + S.pal["glow"] * 0.4)[None, None] * (halo * (0.06 + 0.05 * pulse))[..., None]
    img = cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC)
    img += anim.orbs(t, S.orbs, DRIFT_CYC, 0.22)[..., None] * S.baender_c[1][None, None]
    if S.baender > 0:
        img += _baender(S, t, pulse) * (1 - 0.6 * S.zone)[..., None]
    if S.pegel_k > 0:
        _vu(img, S, B, pulse)

    # Kassette: schwebt (ein Wippen pro Takt), hüpft auf dem Schlag
    hop = math.sin(math.pi * min(1.0, bp / 0.5)) if bp < 0.5 else 0.0
    dy = 6.0 * math.sin(TAU * B / 4.0) - 10.0 * S.huepfen * hop * (1.0 if bi % 2 == 0 else 0.5)
    rot = -3.0 + 1.2 * math.sin(TAU * B / 4.0 + 1.0)
    sc = 1.0 + 0.012 * pulse * S.huepfen
    c, s = math.cos(math.radians(rot)) * sc, math.sin(math.radians(rot)) * sc
    cx, cy = KX, KY + dy
    M = np.array([[c, -s, cx - (c * KW / 2 - s * KH / 2)], [s, c, cy - (s * KW / 2 + c * KH / 2)]], np.float32)

    # Schatten (vorberechnet, folgt nur der Höhe)
    sy0 = S.schatten_y0 + int(round(dy * 0.6))
    sh = S.schatten
    img[sy0:sy0 + sh.shape[0], S.schatten_x0:S.schatten_x0 + sh.shape[1]] *= (1 - sh)[..., None]

    # Spulen (unter dem Gehäuse, durch das Fenster sichtbar)
    lage = np.zeros((KH, KW, 4), np.float32)
    for (hx, hy), w in zip(HUBS, S.wickel):
        n = w.shape[0]
        y0, x0 = hy - n // 2, hx - n // 2
        ya, xa = max(0, y0), max(0, x0)
        sub = w[ya - y0:, xa - x0:]
        sub = sub[:KH - ya, :KW - xa]
        reg = lage[ya:ya + sub.shape[0], xa:xa + sub.shape[1]]
        reg *= (1 - sub[..., 3:4])
        reg += sub
    # Band zwischen den Spulen (unten im Fenster sichtbar)
    lage[290:296, 190:650] = np.array([0.16, 0.09, 0.05, 1.0], np.float32)
    winkel = [B * 30.0, B * 45.0]                       # Grad pro Schlag -> ganze Zahnteilungen pro Loop
    for (hx, hy), wk in zip(HUBS, winkel):
        anim.place(lage, S.hub, [(hx, hy, 1.0, -wk, 1.0)])
    lage *= S.fenster_m[..., None] * 0.92
    anim.place_affine(img, lage, M)
    anim.place_affine(img, S.koerper, M)

    d = anim.dust(t, S.dust, DRIFT_CYC, pulse, amount=1.0)
    img += d[..., None] * (0.5 * S.baender_c[0] + 0.5 * S.pal["text"])[None, None] * 0.4
    return anim.finish_frame(img, S, t, fm, SHEEN_CYC, S.pal["text"])


def preview_frames():
    fb = lambda beat: int(round(beat * LOOP / NB)) % LOOP
    return [("Taktschlag", (fb(32) + 2) % LOOP), ("Zwischen den Schlägen", (fb(49) + 6) % LOOP),
            ("Mitte", LOOP // 2), ("Spät", (3 * LOOP) // 4)]
