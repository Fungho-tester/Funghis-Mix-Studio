# -*- coding: utf-8 -*-
"""DJ Funghi – „Mycel“: ruhiges Fließfeld (wie Hello Neighbors), edle Schrift, 16-s-Loop.
Nicht taktgebunden: der Loop atmet einmal pro Durchlauf."""
import os, sys, math
import numpy as np
import cv2
import opensimplex
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim

NAME = "Mycel"
BEAT_SYNC = False

TITLE = os.environ.get("TITLE", "DJ FUNGHI")
SUB = os.environ.get("SUB", "instant chaos")
DATE = os.environ.get("DATE", "")
ARTIST = os.environ.get("ARTIST", "dj funghi")
SEED = int(os.environ.get("SEED", 1337))
LINES = int(os.environ.get("LINES", 620))
GLOW = float(os.environ.get("GLOW", 50)) / 50.0
TEMPO = int(os.environ.get("TEMPO", 16))          # Sekunden pro Loop
PALETTE = os.environ.get("PALETTE", "Mycel")

PALETTEN = {
    #          Hauptfarbe       Fleck 1          Fleck 2          Ringe            dunkel        Mitte
    "Mycel":     ((196, 149, 78), (84, 145, 138), (176, 96, 58), (148, 80, 100), (10, 12, 11), (19, 24, 21)),
    "Lila-Gold": ((182, 142, 236), (236, 112, 196), (240, 194, 122), (124, 72, 178), (12, 7, 19), (28, 14, 40)),
    "Ozean":     ((110, 190, 230), (150, 120, 240), (240, 200, 130), (40, 90, 150), (5, 10, 20), (12, 24, 42)),
    "Glut":      ((240, 140, 90), (230, 70, 90), (250, 200, 110), (130, 40, 50), (14, 6, 6), (34, 12, 10)),
    "Wald":      ((150, 200, 110), (90, 160, 120), (220, 200, 120), (60, 100, 70), (6, 12, 8), (14, 26, 18)),
    "Eis":       ((200, 225, 245), (130, 180, 230), (240, 240, 255), (70, 100, 150), (6, 9, 16), (16, 22, 34)),
}
REGLER = [
    {"key": "PALETTE", "label": "Farben", "choices": list(PALETTEN), "default": "Mycel"},
    {"key": "SEED", "label": "Fadenmuster", "min": 1, "max": 9999, "default": 1337, "wuerfel": True},
    {"key": "LINES", "label": "Anzahl Fäden", "min": 200, "max": 1200, "default": 620},
    {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 50},
    {"key": "TEMPO", "label": "Loop-Länge (s, kürzer = schneller)", "min": 8, "max": 40, "default": 16},
]

_p = PALETTEN.get(PALETTE, PALETTEN["Mycel"])
anim.OCHRE, anim.TEAL, anim.RUST, anim.PLUM, anim.GROUND_DARK, anim.GROUND_MID = (np.array(c, np.float32) for c in _p)
ACCENT = anim.OCHRE
anim.N = anim.FPS * TEMPO
anim.GLOW_F = GLOW
LOOP = anim.N
anim.OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache", f"seed_{SEED}")
os.makedirs(anim.OUT_DIR, exist_ok=True)
opensimplex.seed(SEED)
anim.N_LINES = LINES
_r = np.random.default_rng(SEED + 100)
anim.START_X = _r.uniform(0, anim.W, LINES).astype(np.float32)
anim.START_Y = _r.uniform(0, anim.H, LINES).astype(np.float32)
anim.THICK = _r.random(LINES) < 0.15
W, H, FONT_DIR, CREAM = anim.W, anim.H, anim.FONT_DIR, anim.CREAM


def text_overlay():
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

    def passend(text, datei, groesse, tracking, maxbreite):
        while groesse > 20:
            f = ImageFont.truetype(f"{FONT_DIR}/{datei}", groesse * ss)
            if sum(f.getlength(c) for c in text) + tracking * ss * (len(text) - 1) <= maxbreite * ss:
                return f
            groesse -= 6
        return ImageFont.truetype(f"{FONT_DIR}/{datei}", 20 * ss)

    sub_col = tuple(int(ACCENT[i] * 0.32 + CREAM[i] * 0.68) for i in range(3))
    bottom = HS / 2
    if TITLE:
        f_main = passend(TITLE, "PoiretOne-Regular.ttf", 150, 16, W * 0.88)
        bb = td.textbbox((0, 0), TITLE, font=f_main)
        y = HS / 2 - (bb[1] + bb[3]) / 2 - 4 * ss
        tracked(TITLE, f_main, 16 * ss, WS / 2, y, CREAM + (255,))
        bottom = y + bb[3]
    if SUB:
        f_sub = passend(SUB, "DMMono-Regular.ttf", 38, 16, W * 0.88)
        sbb = td.textbbox((0, 0), SUB, font=f_sub)
        tracked(SUB, f_sub, 16 * ss, WS / 2, bottom + 15 * ss - sbb[1], sub_col + (235,))
    f_c = ImageFont.truetype(f"{FONT_DIR}/DMMono-Regular.ttf", 30 * ss)
    cbb = td.textbbox((0, 0), "dj funghi", font=f_c)
    yc = HS - 46 * ss - cbb[3]
    if ARTIST:
        tracked(ARTIST, f_c, 10 * ss, 46 * ss, yc, sub_col + (225,), "l")
    if DATE:
        tracked(DATE, f_c, 6 * ss, WS - 46 * ss, yc, sub_col + (225,), "r")

    a = layer.split()[3]
    glow = Image.new("RGBA", (WS, HS), tuple(int(v) for v in ACCENT) + (0,))
    glow.putalpha(a.filter(ImageFilter.GaussianBlur(7 * ss)).point(lambda v: min(255, int(v * 0.55 * GLOW))))
    shadow = Image.new("RGBA", (WS, HS), (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", (WS, HS), (5, 6, 5, 0)), (int(1.5 * ss), int(2.5 * ss)),
                 a.filter(ImageFilter.GaussianBlur(2 * ss)).point(lambda v: int(v * 0.35)))
    comp = Image.alpha_composite(Image.alpha_composite(glow, shadow), layer)
    arr = np.asarray(comp, np.float32)
    al = arr[..., 3:4] / 255.0
    pre = cv2.resize(arr[..., :3] * al, (W, H), interpolation=cv2.INTER_AREA)
    al = cv2.resize(al, (W, H), interpolation=cv2.INTER_AREA)[..., None]
    return pre, al


def setup():
    keys = anim.field_keyframes()
    st = anim.build_static()
    if not (TITLE or SUB):
        st["clear"] = st["clear"] * 0
    return keys, st, text_overlay()


def render(f, state):
    keys, st, txt = state
    # Leuchten: Glow-Anteil des Hintergrunds mitskalieren
    _, with_text = anim.render_frame(f, keys, st, txt)
    return with_text


def preview_frames():
    return [("Anfang", 0), ("Viertel", LOOP // 4), ("Mitte", LOOP // 2), ("Dreiviertel", 3 * LOOP // 4)]
