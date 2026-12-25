# -*- coding: utf-8 -*-
"""Funghis Mix-Studio – Optik: Farben, Fliegenpilz-Logo, Banner, Hilfe-Fenster.

Alles wird zur Laufzeit mit Pillow gezeichnet; es gibt keine Bilddateien.
Fehlt eine Schrift aus schriften/, wird auf eine Systemschrift ausgewichen.
"""

import tkinter as tk

import numpy as np
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk

from sprache import T

APP_NAME = "Funghis Mix-Studio"
VERSION = "2.2"

DUNKEL = "#121019"
KARTE = "#1b1824"
FELD = "#272331"
RAND = "#2e2a3b"
AKZENT = "#ff3d7f"
AKZENT_HELL = "#ff6b9d"
AKZENT2 = "#3dd9ff"
TEXT = "#f1eef7"
GRAU = "#9a94a8"
SCHRIFT = "Segoe UI"

SCHRIFTEN = Path(__file__).resolve().parent / "schriften"
BILDER = Path(__file__).resolve().parent / "bilder"
LOGO = BILDER / "logo.png"                 # Funghis-Mix-Studio-Logo (transparent)
MASKOTTCHEN = BILDER / "maskottchen.png"   # Pilz-Maskottchen fürs Fenstersymbol
KOPF_H = 128                               # Höhe der Kopfzeile


def _font(name, size):
    for p in (SCHRIFTEN / name, Path(name)):
        try:
            return ImageFont.truetype(str(p), size)
        except Exception:
            pass
    for fallback in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(fallback, size)
        except Exception:
            pass
    return ImageFont.load_default()


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ------------------------------------------------------------------ Fliegenpilz
def fliegenpilz(groesse=96, glanz=True):
    """Glänzender Fliegenpilz als RGBA-Bild (quadratisch), 4-fach überabgetastet."""
    S = 4
    n = groesse * S
    cx = n / 2
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)

    def maske(zeichne):
        m = Image.new("L", (n, n), 0)
        zeichne(ImageDraw.Draw(m))
        return np.asarray(m, np.float32) / 255.0

    sw_o, sw_u = n * 0.13, n * 0.18
    hw, hh, cy = n * 0.47, n * 0.38, n * 0.50
    top, bot = cy, n * 0.96
    stiel = maske(lambda d: (d.polygon([(cx - sw_o, top), (cx + sw_o, top), (cx + sw_u, bot - n * 0.03),
                                        (cx - sw_u, bot - n * 0.03)], fill=255),
                             d.ellipse([cx - sw_u, bot - n * 0.07, cx + sw_u, bot], fill=255)))
    ring = maske(lambda d: d.chord([cx - sw_o * 1.6, top + n * 0.06, cx + sw_o * 1.6, top + n * 0.16], 0, 180, fill=255))
    hut = maske(lambda d: d.pieslice([cx - hw, cy - hh, cx + hw, cy + hh], 180, 360, fill=255))
    unter = maske(lambda d: d.chord([cx - hw * 0.97, cy - hh * 0.10, cx + hw * 0.97, cy + hh * 0.16], 0, 180, fill=255))

    def tupfen(d):
        for dx, dy, r in ((-0.55, -0.35, 0.075), (-0.18, -0.68, 0.085), (0.26, -0.50, 0.095), (0.62, -0.22, 0.065),
                          (-0.80, -0.08, 0.05), (0.02, -0.22, 0.06), (0.47, -0.78, 0.05), (-0.42, -0.80, 0.045)):
            x, y, rr, sq = cx + dx * hw, cy + dy * hh, r * n, 1 - 0.45 * abs(dx)
            d.ellipse([x - rr * sq, y - rr * 0.75, x + rr * sq, y + rr * 0.75], fill=255)
    punkte = maske(tupfen) * hut

    rgb = np.zeros((n, n, 3), np.float32)
    a = np.zeros((n, n), np.float32)

    def lege(m, farbe):
        nonlocal rgb, a
        rgb = rgb * (1 - m[..., None]) + np.asarray(farbe, np.float32) * m[..., None]
        a = np.maximum(a, m)

    seite = np.clip((xx - (cx - sw_u)) / (2 * sw_u), 0, 1)[..., None]
    creme = np.array([246, 238, 222], np.float32)
    lege(stiel, creme * (1.0 - 0.35 * seite ** 2))
    lege(ring, [252, 247, 238])
    v = np.clip((yy - (cy - hh)) / hh, 0, 1)[..., None]
    rund = np.clip(1 - ((xx - cx) / hw) ** 2, 0, 1)[..., None]
    rot = np.array([238, 42, 48], np.float32) * (1 - 0.35 * v) * (0.65 + 0.35 * rund)
    lege(hut, rot)
    lege(unter * (1 - hut * 0.0), [205, 180, 155])
    lege(punkte, [255, 251, 245])
    if glanz:
        g = np.exp(-(((xx - (cx - hw * 0.35)) / (hw * 0.28)) ** 2 + ((yy - (cy - hh * 0.75)) / (hh * 0.12)) ** 2))
        g = g * hut * 0.55
        rgb = rgb * (1 - g[..., None]) + 255 * g[..., None]
    img = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), a * 255]).astype(np.uint8), "RGBA")
    return img.resize((groesse, groesse), Image.LANCZOS)


def maskottchen(groesse=64):
    """Pilz-Maskottchen aus bilder/ (Ersatz: gezeichneter Fliegenpilz)."""
    try:
        return Image.open(MASKOTTCHEN).convert("RGBA").resize((groesse, groesse), Image.LANCZOS)
    except Exception:
        return fliegenpilz(groesse)


def logo_icon():
    """Fensterbild (PhotoImage), 64 px."""
    return ImageTk.PhotoImage(maskottchen(64))


# ------------------------------------------------------------------ Banner
def banner(breite, hoehe=KOPF_H):
    """Kopfzeile: Verlauf, Lichtschein, Logo oben links. Gibt (PIL-Bild, x-Ende des Logos) zurück."""
    w, h = max(400, int(breite)), hoehe
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    base = np.array(hex_rgb(DUNKEL), np.float32)
    pink = np.array(hex_rgb(AKZENT), np.float32)
    cyan = np.array(hex_rgb(AKZENT2), np.float32)
    gold = np.array((255, 196, 40), np.float32)
    glow1 = np.exp(-(((xx - 150) / 220) ** 2 + ((yy - h / 2) / 70) ** 2))[..., None]
    glow2 = np.exp(-(((xx - w * 0.85) / (w * 0.35)) ** 2 + ((yy - h) / 70) ** 2))[..., None]
    img = base[None, None] * (1 - 0.15 * yy[..., None] / h) + gold[None, None] * glow1 * 0.10 \
        + pink[None, None] * glow1 * 0.08 + cyan[None, None] * glow2 * 0.07
    line_y = h - 2
    t = np.clip(xx[line_y:line_y + 2] / w, 0, 1)[..., None]
    img[line_y:line_y + 2] = (pink * (1 - t) + cyan * t) * (0.9 - 0.7 * t) + base * (0.1 + 0.7 * t)
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
    try:
        logo = Image.open(LOGO).convert("RGBA")
        lh = h - 12
        logo = logo.resize((int(logo.width * lh / logo.height), lh), Image.LANCZOS)
        x0, y0 = 18, 5
        schein = Image.new("RGBA", im.size, (0, 0, 0, 0))
        schein.paste((255, 190, 60, 90), (x0, y0), logo.split()[3])
        im = Image.alpha_composite(im, schein.filter(ImageFilter.GaussianBlur(9)))
        im.alpha_composite(logo, (x0, y0))
        return im.convert("RGB"), x0 + logo.width
    except Exception:
        # Ersatz ohne Logo-Datei: gezeichneter Pilz + Schriftzug
        pilz = fliegenpilz(h - 20)
        im.alpha_composite(pilz, (24, 10))
        d = ImageDraw.Draw(im)
        f1 = _font("Lobster-Regular.ttf", 42)
        d.text((24 + h, h / 2), "Funghis Mix-Studio", font=f1, fill=hex_rgb(AKZENT) + (255,), anchor="lm")
        return im.convert("RGB"), int(24 + h + d.textlength("Funghis Mix-Studio", font=f1))


# ------------------------------------------------------------------ Bausteine
def hover(knopf, normal, drueber):
    knopf.bind("<Enter>", lambda e: knopf.config(bg=drueber) if str(knopf["state"]) != "disabled" else None)
    knopf.bind("<Leave>", lambda e: knopf.config(bg=normal))


def karte(eltern, titel, symbol=""):
    """Karte mit Rahmen und kleiner Überschrift. Gibt (äußerer Rahmen, Innenfläche) zurück."""
    aussen = tk.Frame(eltern, bg=KARTE, highlightthickness=1, highlightbackground=RAND, highlightcolor=RAND)
    kopf = tk.Frame(aussen, bg=KARTE)
    kopf.pack(fill="x", padx=14, pady=(10, 4))
    tk.Label(kopf, text=f"{symbol}  {titel.upper()}" if symbol else titel.upper(), bg=KARTE, fg=AKZENT_HELL,
             font=(SCHRIFT, 9, "bold")).pack(side="left")
    innen = tk.Frame(aussen, bg=KARTE)
    innen.pack(fill="both", expand=True, padx=14, pady=(0, 12))
    return aussen, innen


class Schieber(tk.Canvas):
    """Schicker Schieberegler: Spur, pinke Füllung, runder Knopf, Wert rechts daneben."""

    def __init__(self, eltern, von, bis, schritt, variable, befehl=None, bg=KARTE, breite=240):
        super().__init__(eltern, height=26, width=breite, bg=bg, highlightthickness=0, cursor="hand2")
        self.von, self.bis, self.schritt = von, bis, schritt
        self.var, self.befehl = variable, befehl
        st = repr(schritt)
        self.stellen = len(st.split(".")[1].rstrip("0")) if isinstance(schritt, float) and "." in st else 0
        self.bind("<Configure>", lambda e: self.zeichne())
        self.bind("<Button-1>", self._zieh)
        self.bind("<B1-Motion>", self._zieh)
        self.bind("<ButtonRelease-1>", lambda e: self.befehl and self.befehl())
        self._spur = variable.trace_add("write", lambda *_: self.zeichne())
        self.bind("<Destroy>", lambda e: self._weg())

    def _weg(self):
        try:
            self.var.trace_remove("write", self._spur)
        except Exception:
            pass

    def _x(self):
        return 10, max(30, self.winfo_width() - 58)

    def _zieh(self, e):
        x0, x1 = self._x()
        a = min(1.0, max(0.0, (e.x - x0) / (x1 - x0)))
        v = self.von + a * (self.bis - self.von)
        v = round(round(v / self.schritt) * self.schritt, 6)
        v = min(self.bis, max(self.von, v))
        self.var.set(int(round(v)) if self.stellen == 0 else v)

    def zeichne(self):
        self.delete("all")
        try:
            v = float(self.var.get())
        except (tk.TclError, ValueError):
            return
        x0, x1 = self._x()
        y = 13
        a = 0 if self.bis == self.von else (v - self.von) / (self.bis - self.von)
        kx = x0 + min(1, max(0, a)) * (x1 - x0)
        self.create_line(x0, y, x1, y, fill=RAND, width=5, capstyle="round")
        self.create_line(x0, y, kx, y, fill=AKZENT, width=5, capstyle="round")
        self.create_oval(kx - 8, y - 8, kx + 8, y + 8, fill=TEXT, outline=AKZENT, width=2)
        text = f"{v:.{self.stellen}f}" if self.stellen else str(int(round(v)))
        self.create_text(self.winfo_width() - 4, y, text=text, anchor="e", fill=TEXT, font=(SCHRIFT, 10))


class Schalter(tk.Frame):
    """Kippschalter (an/aus) mit Beschriftung – Klick auf Schalter oder Text kippt ihn."""

    def __init__(self, eltern, text, variable, befehl=None, bg=KARTE):
        super().__init__(eltern, bg=bg, cursor="hand2")
        self.var, self.befehl = variable, befehl
        self.c = tk.Canvas(self, width=40, height=22, bg=bg, highlightthickness=0, cursor="hand2")
        self.c.pack(side="left")
        self.l = tk.Label(self, text=text, bg=bg, fg=TEXT, font=(SCHRIFT, 10), cursor="hand2")
        self.l.pack(side="left", padx=(6, 0))
        for w in (self, self.c, self.l):
            w.bind("<Button-1>", self._klick)
        self._spur = variable.trace_add("write", lambda *_: self.zeichne())
        self.bind("<Destroy>", lambda e: self._weg() if e.widget is self else None)
        self.zeichne()

    def _weg(self):
        try:
            self.var.trace_remove("write", self._spur)
        except Exception:
            pass

    def _klick(self, e=None):
        self.var.set(not self.var.get())
        if self.befehl:
            self.befehl()

    def zeichne(self):
        c = self.c
        c.delete("all")
        an = bool(self.var.get())
        farbe = AKZENT if an else "#3a3448"
        c.create_oval(2, 3, 18, 19, fill=farbe, outline="")
        c.create_oval(22, 3, 38, 19, fill=farbe, outline="")
        c.create_rectangle(10, 3, 30, 19, fill=farbe, outline="")
        x = 30 if an else 10
        c.create_oval(x - 6, 5, x + 6, 17, fill="white" if an else "#9a94a8", outline="")
        self.l.config(fg=TEXT if an else GRAU)


class Hilfe:
    """Kurzanleitung als eigenes Fenster (Knopf „?“ oder F1)."""

    SCHRITTE = [
        ("Mix reinziehen", "Zieh deine Mix-Datei (WAV, MP3, FLAC …) ins Fenster oder klick auf das Feld. "
                           "Das Tempo wird automatisch erkannt, das dauert ca. 20 Sekunden."),
        ("Look wählen", "Im Menü „Look“ suchst du dir eine Optik aus. Jeder Look tanzt im Takt deines Mixes."),
        ("Texte eintragen", "Titel, Untertitel, unten links dein DJ-Name, unten rechts z. B. das Datum. "
                            "Was leer bleibt, erscheint auch nicht im Video."),
        ("An den Reglern drehen", "Farben, Muster (🎲 würfelt ein neues), Leuchten … Die vier Vorschaubilder "
                                  "rechnen sich nach jeder Änderung neu. Klick auf ein Bild zeigt es groß."),
        ("Probe-Clip", "8 Sekunden mit Ton, ab Minute 10 deines Mixes. So siehst du, ob alles im Takt sitzt."),
        ("Extras anschalten", "Unten: Tracknamen, Intro & Abspann, Musik-Reaktion, mehrere Looks. "
                              "Logo, Stärke, Look-Wechsel usw. stellst du unter „⚙ Extras“ ein."),
        ("Video bauen", "Je nach PC 10–30 Minuten. Danach liegen im Ordner „fertig“ das Video, der Loop allein, "
                        "ein Thumbnail und eine YouTube-Beschreibung (mit Kapiteln, wenn es eine Tracklist gibt)."),
    ]
    TIPPS = [
        "720p ist deutlich schneller, wenn du nur etwas ausprobieren willst.",
        "Deine Einstellungen pro Look werden gemerkt. „↺ Standardwerte“ setzt sie zurück.",
        "„Abbrechen“ stoppt jederzeit, ohne etwas kaputt zu machen.",
        "Eigene Looks kannst du dir von Claude bauen lassen. Die Anleitung öffnet sich über „Neuer Look“.",
        "„📱 Hochkant-Clip“ macht 15–60 s im Format 9:16 für TikTok, Reels und Shorts – von selbst an der "
        "stärksten Stelle deines Mixes.",
        "Liegt neben dem Mix eine gleichnamige .txt oder .cue mit der Tracklist, wird sie automatisch geladen.",
        "„💾 Speichern“ bei Voreinstellung merkt sich Look, Regler und Extras unter einem Namen.",
    ]

    def __init__(self, root):
        self.root = root
        self.fenster = None

    def zeigen(self, *_):
        if self.fenster and self.fenster.winfo_exists():
            self.fenster.lift()
            return
        top = tk.Toplevel(self.root, bg=DUNKEL)
        self.fenster = top
        top.title(f"{APP_NAME} – " + T("So funktioniert's"))
        top.resizable(False, False)
        top.transient(self.root)
        try:
            top.iconphoto(False, self.root._icon)
        except Exception:
            pass
        kopf = tk.Frame(top, bg=DUNKEL)
        kopf.pack(fill="x", padx=24, pady=(18, 6))
        self._pilz = ImageTk.PhotoImage(maskottchen(64))
        tk.Label(kopf, image=self._pilz, bg=DUNKEL).pack(side="left")
        tk.Label(kopf, text=T("So funktioniert's"), bg=DUNKEL, fg=TEXT, font=(SCHRIFT, 20, "bold")).pack(side="left", padx=12)
        tk.Frame(top, bg=AKZENT, height=2).pack(fill="x", padx=24, pady=(0, 10))

        for i, (titel, text) in enumerate(self.SCHRITTE, 1):
            titel, text = T(titel), T(text)
            z = tk.Frame(top, bg=DUNKEL)
            z.pack(fill="x", padx=24, pady=5)
            c = tk.Canvas(z, width=34, height=34, bg=DUNKEL, highlightthickness=0)
            c.create_oval(2, 2, 32, 32, fill=AKZENT, outline="")
            c.create_text(17, 17, text=str(i), fill="white", font=(SCHRIFT, 12, "bold"))
            c.pack(side="left", anchor="n", padx=(0, 12))
            t = tk.Frame(z, bg=DUNKEL)
            t.pack(side="left", fill="x", expand=True)
            tk.Label(t, text=titel, bg=DUNKEL, fg=TEXT, font=(SCHRIFT, 11, "bold"), anchor="w").pack(fill="x")
            tk.Label(t, text=text, bg=DUNKEL, fg=GRAU, font=(SCHRIFT, 10), anchor="w", justify="left",
                     wraplength=520).pack(fill="x")

        aussen, innen = karte(top, T("Tipps"), "💡")
        aussen.pack(fill="x", padx=24, pady=(12, 8))
        for tipp in self.TIPPS:
            tk.Label(innen, text="•  " + T(tipp), bg=KARTE, fg=GRAU, font=(SCHRIFT, 10), anchor="w", justify="left",
                     wraplength=540).pack(fill="x", pady=1)

        unten = tk.Frame(top, bg=DUNKEL)
        unten.pack(fill="x", padx=24, pady=(6, 18))
        tk.Label(unten, text=f"{APP_NAME} {VERSION}  ·  " + T("F1 öffnet diese Hilfe"), bg=DUNKEL, fg=GRAU,
                 font=(SCHRIFT, 9)).pack(side="left")
        ok = tk.Button(unten, text=T("Alles klar!"), command=top.destroy, font=(SCHRIFT, 11, "bold"), bg=AKZENT,
                       fg="white", activebackground=AKZENT_HELL, activeforeground="white", relief="flat",
                       bd=0, highlightthickness=0, cursor="hand2", padx=18, pady=4)
        ok.pack(side="right")
        hover(ok, AKZENT, AKZENT_HELL)
        top.bind("<Escape>", lambda e: top.destroy())
