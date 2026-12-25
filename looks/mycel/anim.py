# -*- coding: utf-8 -*-
"""DJ Funghi – animierter Mycel-Loop (1920x1080, nahtlos).
Aufruf:  python3 anim.py test   -> Einzelbilder + Naht-Check
         python3 anim.py render -> komplette Videos (mit/ohne Text)
"""
import sys, os, math, subprocess
import numpy as np
import cv2
import opensimplex
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")
OUT_DIR = os.path.join(HERE, "cache")
os.makedirs(OUT_DIR, exist_ok=True)
W, H = 1920, 1080
FPS, SECONDS = 30, 16
N = FPS * SECONDS            # 480 Frames, Frame N == Frame 0
SUBS = 3                     # Zwischenzeitpunkte pro Frame (Bewegungsunschärfe)
K = 32                       # Keyframes des Fließfelds rund um den Zeitkreis
R1, R2 = 0.15, 0.09          # Radius des Zeitkreises (je größer, desto lebendiger)
SEED = 1337
GLOW_F = 1.0

CREAM = (238, 227, 205)
GROUND_DARK = np.array((10, 12, 11), np.float32)
GROUND_MID = np.array((19, 24, 21), np.float32)
OCHRE = np.array((196, 149, 78), np.float32)
TEAL = np.array((84, 145, 138), np.float32)
PLUM = np.array((148, 80, 100), np.float32)
RUST = np.array((176, 96, 58), np.float32)

opensimplex.seed(SEED)

# ------------------------------------------------------------------ Fließfeld
GW, GH = 242, 137            # Gitter, 1 Zelle = 8 px
GS = 8
gx_px = np.arange(GW) * GS
gy_px = np.arange(GH) * GS


def _keyframe(args):
    """Ein Keyframe des Fließfelds (läuft parallel in eigenen Prozessen)."""
    k, seed = args
    opensimplex.seed(seed)
    phi = 2 * math.pi * k / K
    n1 = opensimplex.noise4array(gx_px * 0.0022 + 11.0, gy_px * 0.0022 - 4.0,
                                 np.array([R1 * math.cos(phi) + 100.0]),
                                 np.array([R1 * math.sin(phi) - 60.0]))[0, 0]
    n2 = opensimplex.noise4array(gx_px * 0.0011 - 30.0, gy_px * 0.0011 + 8.0,
                                 np.array([R2 * math.cos(phi) - 40.0]),
                                 np.array([R2 * math.sin(phi) + 20.0]))[0, 0]
    return ((n1 * 2.2 + n2 * 1.1) * math.pi).astype(np.float32)


def field_keyframes():
    path = f"{OUT_DIR}/field_keys.npy"
    if os.path.exists(path):
        return np.load(path)
    from concurrent.futures import ProcessPoolExecutor
    seed = opensimplex.get_seed()
    with ProcessPoolExecutor(max_workers=max(1, min(K, (os.cpu_count() or 2) - 2))) as ex:
        keys = np.stack(list(ex.map(_keyframe, [(k, seed) for k in range(K)])))
    tmp = path[:-4] + ".tmp.npy"
    np.save(tmp, keys)
    os.replace(tmp, path)
    return keys


def field_at(keys, f):
    """Catmull-Rom über die Keyframes, periodisch -> nahtloser Loop."""
    u = (f % N) * K / N
    k0 = int(math.floor(u))
    s = u - k0
    p0, p1, p2, p3 = (keys[(k0 - 1) % K], keys[k0 % K], keys[(k0 + 1) % K], keys[(k0 + 2) % K])
    return 0.5 * ((2 * p1) + (-p0 + p2) * s + (2 * p0 - 5 * p1 + 4 * p2 - p3) * s ** 2
                  + (-p0 + 3 * p1 - 3 * p2 + p3) * s ** 3)


N_LINES, STEPS, STEP_LEN = 620, 320, 5.0
rng = np.random.default_rng(SEED + 100)
START_X = rng.uniform(0, W, N_LINES).astype(np.float32)
START_Y = rng.uniform(0, H, N_LINES).astype(np.float32)
THICK = rng.random(N_LINES) < 0.15


def trace(F):
    x = START_X.copy()
    y = START_Y.copy()
    alive = np.ones(N_LINES, bool)
    px = np.empty((STEPS + 1, N_LINES), np.float32)
    py = np.empty((STEPS + 1, N_LINES), np.float32)
    length = np.ones(N_LINES, np.int32)
    px[0], py[0] = x, y
    for s in range(STEPS):
        ang = cv2.remap(F, (x / GS).reshape(1, -1), (y / GS).reshape(1, -1),
                        cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).ravel()
        x = np.where(alive, x + np.cos(ang) * STEP_LEN, x)
        y = np.where(alive, y + np.sin(ang) * STEP_LEN * 0.85, y)
        out = (x < -50) | (x > W + 50) | (y < -50) | (y > H + 50)
        alive &= ~out
        px[s + 1], py[s + 1] = x, y
        length += alive.astype(np.int32)
    return px, py, length


def draw_lines(px, py, length):
    mask = np.zeros((H, W), np.uint8)
    thin, thick = [], []
    for i in range(N_LINES):
        n = int(length[i])
        if n < 3:
            continue
        pts = (np.stack([px[:n, i], py[:n, i]], 1) * 16).astype(np.int32).reshape(-1, 1, 2)
        (thick if THICK[i] else thin).append(pts)
    cv2.polylines(mask, thin, False, 255, 1, cv2.LINE_AA, 4)
    cv2.polylines(mask, thick, False, 255, 2, cv2.LINE_AA, 4)
    return mask.astype(np.float32) / 255.0


# ------------------------------------------------------------ statische Ebenen
def coarse_noise(fx, ox, oy, step=12):
    xs = np.arange(0, W + step, step)
    ys = np.arange(0, H + step, step)
    n = opensimplex.noise2array(xs * fx + ox, ys * fx + oy)
    n = ((n + 1) * 0.5).astype(np.float32)
    return cv2.resize(n, (len(xs) * step, len(ys) * step), interpolation=cv2.INTER_LINEAR)[:H, :W]


def build_static():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    xf, yf = xx / (W - 1), yy / (H - 1)
    dist = np.sqrt(((xf - 0.5) * 1.35) ** 2 + ((yf - 0.46) * 1.35) ** 2)
    radial = np.clip(1.0 - dist, 0, 1) ** 1.6
    base = GROUND_DARK + (GROUND_MID - GROUND_DARK) * radial[..., None]

    edge_y = np.clip(np.minimum(yf, 1 - yf) * 6.0, 0, 1)
    edge_x = np.clip(np.minimum(xf, 1 - xf) * 6.0, 0, 1)
    edge = (0.35 + 0.65 * edge_y) * (0.55 + 0.45 * edge_x)

    h1 = coarse_noise(0.0018, 500, -200)
    h2 = coarse_noise(0.0026, -900, 650)
    teal_m = np.clip((h1 - 0.46) * 3.0, 0, 1)
    plum_m = np.clip((0.36 - h1) * 3.0, 0, 1) * 0.95
    rust_m = np.clip((h2 - 0.50) * 2.8, 0, 1) * 0.95
    ochre_m = np.clip(1.0 - (teal_m + plum_m + rust_m), 0, 1)
    color = (OCHRE * ochre_m[..., None] + TEAL * teal_m[..., None]
             + PLUM * plum_m[..., None] + RUST * rust_m[..., None]).astype(np.float32)

    ss = 2
    ring = Image.new("L", (W * ss, H * ss), 0)
    rd = ImageDraw.Draw(ring)
    for (cx, cy, rmax, nr, peak) in [(0.10, 0.20, 0.42, 9, 235), (0.90, 0.80, 0.40, 8, 200),
                                     (0.5, 1.12, 0.60, 10, 160), (0.08, 0.88, 0.34, 7, 170)]:
        for k in range(nr):
            r = H * ss * rmax * (k + 1) / nr
            a = int(peak * (1 - k / nr) ** 1.3)
            if a > 0:
                rd.ellipse([W * ss * cx - r, H * ss * cy - r * 0.94, W * ss * cx + r, H * ss * cy + r * 0.94],
                           outline=a, width=ss)
    ring = ring.filter(ImageFilter.GaussianBlur(1.6)).resize((W, H), Image.LANCZOS)
    ring_a = np.asarray(ring, np.float32) / 255.0

    dxn = (xx - W * 0.5) / (W * 0.62 / 2)
    dyn = (yy - H * 0.5) / (H * 0.40 / 2)
    clear = (np.clip(1.0 - (dxn ** 2 + dyn ** 2), 0, 1) ** 1.4)[..., None] * 0.62

    vig = (1.0 - 0.30 * np.clip(dist - 0.35, 0, 1))[..., None]
    grain = np.random.default_rng(SEED + 9).normal(0, 1.8, (H, W, 1)).astype(np.float32)
    return dict(base=base, edge=edge, color=color, ring_a=ring_a[..., None], clear=clear, vig=vig, grain=grain)


def build_text_overlay():
    """Liefert (premultiplied RGB, Alpha) in 1920x1080 – Schriftzug + Glow + Schatten."""
    ss = 2
    WS, HS = W * ss, H * ss
    layer = Image.new("RGBA", (WS, HS), (0, 0, 0, 0))
    td = ImageDraw.Draw(layer)

    def tracked(text, font, tracking, cx, y, fill):
        widths = [td.textbbox((0, 0), c, font=font) for c in text]
        total = sum(b[2] - b[0] for b in widths) + tracking * (len(text) - 1)
        x = cx - total / 2
        for c, b in zip(text, widths):
            td.text((x, y), c, font=font, fill=fill)
            x += (b[2] - b[0]) + tracking
        return total

    f_main = ImageFont.truetype(f"{FONT_DIR}/PoiretOne-Regular.ttf", 150 * ss)
    bb = td.textbbox((0, 0), "DJ FUNGHI", font=f_main)
    y = HS / 2 - (bb[1] + bb[3]) / 2 - 4 * ss
    tracked("DJ FUNGHI", f_main, 16 * ss, WS / 2, y, CREAM + (255,))
    main_bottom = y + bb[3]

    f_sub = ImageFont.truetype(f"{FONT_DIR}/DMMono-Regular.ttf", 38 * ss)
    sbb = td.textbbox((0, 0), "instant chaos", font=f_sub)
    sub_col = tuple(int(OCHRE[i] * 0.32 + CREAM[i] * 0.68) for i in range(3))
    tracked("instant chaos", f_sub, 16 * ss, WS / 2, main_bottom + 15 * ss - sbb[1], sub_col + (235,))

    f_cr = ImageFont.truetype(f"{FONT_DIR}/DMMono-Regular.ttf", 30 * ss)
    credit = "RADIO RHEINWELLE · 29.08.2026"
    widths = [td.textbbox((0, 0), c, font=f_cr) for c in credit]
    total = sum(b[2] - b[0] for b in widths) + 6 * ss * (len(credit) - 1)
    cbb = td.textbbox((0, 0), credit, font=f_cr)
    cr_col = tuple(int(OCHRE[i] * 0.35 + CREAM[i] * 0.65) for i in range(3))
    x = WS - 46 * ss - total
    yc = HS - 46 * ss - (cbb[3] - cbb[1])
    for c, b in zip(credit, widths):
        td.text((x, yc), c, font=f_cr, fill=cr_col + (225,))
        x += (b[2] - b[0]) + 6 * ss

    a = layer.split()[3]
    glow = Image.new("RGBA", (WS, HS), tuple(int(v) for v in OCHRE) + (0,))
    glow.putalpha(a.filter(ImageFilter.GaussianBlur(7 * ss)).point(lambda v: int(v * 0.55)))
    shadow = Image.new("RGBA", (WS, HS), (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", (WS, HS), (5, 6, 5, 0)), (int(1.5 * ss), int(2.5 * ss)),
                 a.filter(ImageFilter.GaussianBlur(2 * ss)).point(lambda v: int(v * 0.35)))
    comp = Image.alpha_composite(Image.alpha_composite(glow, shadow), layer)
    arr = np.asarray(comp, np.float32)
    alpha = arr[..., 3:4] / 255.0
    pre = arr[..., :3] * alpha
    pre = cv2.resize(pre, (W, H), interpolation=cv2.INTER_AREA)
    alpha = cv2.resize(alpha, (W, H), interpolation=cv2.INTER_AREA)[..., None]
    return pre, alpha


# ------------------------------------------------------------------ Frame
def render_frame(f, keys, st, txt):
    # Bewegungsunschärfe: mehrere Zeitpunkte innerhalb eines Frames mitteln (volle Verschlusszeit)
    dens = None
    for s in range(SUBS):
        ft = f + (s + 0.5) / SUBS - 0.5
        px, py, length = trace(field_at(keys, ft))
        d = draw_lines(px, py, length)
        dens = d if dens is None else dens + d
    dens = dens * (0.58 / SUBS)
    small = cv2.GaussianBlur(dens, (0, 0), 2.0)
    big = cv2.GaussianBlur(dens, (0, 0), 10.0)
    pulse = math.sin(2 * math.pi * f / N)                      # genau ein Atemzug pro Loop
    sig = np.clip(dens + small * 0.55 + big * 0.30 * (1 + 0.30 * pulse), 0, 1) * st["edge"]
    sig *= 1.0 + 0.05 * pulse
    sig3 = sig[..., None]
    base = st["base"]
    img = base + (st["color"] - base) * sig3 * 0.97
    img += (OCHRE * 0.6 - GROUND_DARK) * (big[..., None] * (0.15 * GLOW_F * (1 + 0.30 * pulse)))
    img += (PLUM - img) * (st["ring_a"] * 0.5)

    bg_only = np.clip(img * st["vig"] + st["grain"], 0, 255)
    img_t = img * (1 - st["clear"]) + base * st["clear"]
    with_text = img_t * st["vig"] + st["grain"]
    pre, alpha = txt
    with_text = np.clip(with_text * (1 - alpha) + pre, 0, 255)
    return bg_only.astype(np.uint8), with_text.astype(np.uint8)


def open_encoder(path):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", path]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "test"
    print("Fließfeld-Keyframes …", flush=True)
    keys = field_keyframes()
    print("statische Ebenen …", flush=True)
    st = build_static()
    txt = build_text_overlay()
    if mode == "test":
        import time
        for f in (0, 1, 60, 120, 180, 239):
            t = time.time()
            bg, wt = render_frame(f, keys, st, txt)
            Image.fromarray(wt).save(f"{OUT_DIR}/t_{f:03d}.png")
            Image.fromarray(bg).save(f"{OUT_DIR}/tb_{f:03d}.png")
            print(f"frame {f}: {time.time() - t:.2f}s", flush=True)
    else:
        e_bg = open_encoder(os.path.join(OUT_DIR, "loop-hintergrund.mp4"))
        e_wt = open_encoder(os.path.join(OUT_DIR, "loop-mit-text.mp4"))
        for f in range(N):
            bg, wt = render_frame(f, keys, st, txt)
            e_bg.stdin.write(bg.tobytes())
            e_wt.stdin.write(wt.tobytes())
            if f % 16 == 0:
                print(f"frame {f}/{N}", flush=True)
        e_bg.stdin.close(); e_wt.stdin.close()
        e_bg.wait(); e_wt.wait()
        print("fertig")
