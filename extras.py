# -*- coding: utf-8 -*-
"""Extras rund ums fertige Video.

- Tracklist lesen (Text, CUE), YouTube-Kapitel und Beschreibung schreiben
- Lautstärke-Verlauf des Mixes (für Musik-Reaktion und die beste Stelle für Hochkant-Clips)
- Einblendungen als PNG: Intro, Outro, Track-Karten, Hochkant-Rahmen, Thumbnail
- Endmontage: ein oder mehrere Looks mit Überblendung, Musik-Reaktion, Einblendungen, Ton
- Hochkant-Clip 9:16
- Kodierer: Grafikkarte (AMD/NVIDIA/Intel), sonst x264

Alle Zwischendateien liegen in _arbeit/ und werden dort relativ angesprochen (ffmpeg läuft mit cwd=_arbeit).
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import bauen
from sprache import T

ORDNER, ARBEIT = bauen.ORDNER, bauen.ARBEIT
W, H, FPS = 1920, 1080, 30
INTRO_SEK = 5.5          # so lange steht die Intro-Karte (die letzten 2 s blendet sie aus)
OUTRO_SEK = 20.0         # Abspann: Platz für YouTube-Endkarten (max. 20 s)
UEBERBLENDUNG = 4.0      # Sekunden Überblendung beim Look-Wechsel
KARTE_SEK = 9.0          # so lange steht ein Trackname
GOLD = (255, 201, 74)

SCHRIFT_ORDNER = [ORDNER / "schriften", ORDNER / "looks" / "vinyl" / "fonts"]
TITEL_SCHRIFT = ["Anton-Regular.ttf", "impact.ttf", "arialbd.ttf"]
TEXT_SCHRIFT = ["seguisb.ttf", "segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"]
MONO_SCHRIFT = ["DMMono-Regular.ttf", "consola.ttf", "cour.ttf"]
FEIN_SCHRIFT = ["PoiretOne-Regular.ttf", "segoeuil.ttf", "arial.ttf"]


# ================================================================== Schrift & Zeichnen
def schrift(namen, groesse):
    for n in namen:
        for p in [o / n for o in SCHRIFT_ORDNER] + [Path(n)]:
            try:
                return ImageFont.truetype(str(p), int(groesse))
            except OSError:
                pass
    return ImageFont.load_default(int(groesse))


def breite(d, text, f, sperrung=0):
    return d.textlength(text, font=f) + sperrung * max(0, len(text) - 1)


def gesperrt(d, xy, text, f, fill, sperrung=0, anker="l"):
    """Text mit Buchstaben-Sperrung. anker: l / m / r (horizontal), y = Oberkante der Zeile."""
    x, y = xy
    b = breite(d, text, f, sperrung)
    x = x - b / 2 if anker == "m" else x - b if anker == "r" else x
    for z in text:
        d.text((x, y), z, font=f, fill=fill)
        x += d.textlength(z, font=f) + sperrung
    return b


def umbrechen(d, text, f, max_b, max_zeilen=3):
    woerter, zeilen, zeile = text.split(), [], ""
    for w in woerter:
        probe = f"{zeile} {w}".strip()
        if breite(d, probe, f) <= max_b or not zeile:
            zeile = probe
        else:
            zeilen.append(zeile)
            zeile = w
    if zeile:
        zeilen.append(zeile)
    return zeilen if len(zeilen) <= max_zeilen else None


def kuerzen(d, text, f, max_b):
    if breite(d, text, f) <= max_b:
        return text
    while text and breite(d, text + "…", f) > max_b:
        text = text[:-1]
    return text.rstrip() + "…"


def glow(ebene, radius, staerke=1.0):
    """Leuchtschein einer RGBA-Ebene (für hinter den Text)."""
    g = ebene.filter(ImageFilter.GaussianBlur(radius))
    if staerke != 1.0:
        a = np.asarray(g, np.float32)
        a[..., 3] = np.clip(a[..., 3] * staerke, 0, 255)
        g = Image.fromarray(a.astype(np.uint8), "RGBA")
    return g


def lade_logo(pfad, max_b, max_h):
    if not pfad:
        return None
    try:
        logo = Image.open(pfad).convert("RGBA")
    except Exception:
        return None
    s = min(max_b / logo.width, max_h / logo.height)
    return logo.resize((max(1, int(logo.width * s)), max(1, int(logo.height * s))), Image.LANCZOS)


def mit_schein(bild, logo, xy, farbe=(255, 255, 255), radius=18, alpha=110):
    """Logo mit weichem Schein auf ein RGBA-Bild setzen."""
    schein = Image.new("RGBA", bild.size, (0, 0, 0, 0))
    schein.paste(farbe + (alpha,), (int(xy[0]), int(xy[1])), logo.split()[3])
    bild.alpha_composite(schein.filter(ImageFilter.GaussianBlur(radius)))
    bild.alpha_composite(logo, (int(xy[0]), int(xy[1])))


# ================================================================== Tracklist & Kapitel
_ZEIT = re.compile(r"(?<![\d:])(\d{1,2}:\d{2}(?::\d{2})?)(?![\d:])")


def sek_aus(text):
    s = 0
    for teil in text.split(":"):
        s = s * 60 + int(teil)
    return s


def zeit_kapitel(sek, lang=False):
    sek = int(round(sek))
    h, rest = divmod(sek, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if (h or lang) else f"{m}:{s:02d}"


def lies_cue(text):
    tracks, aktuell = [], None
    for zeile in text.splitlines():
        z = zeile.strip()
        if z.upper().startswith("TRACK "):
            aktuell = {"titel": "", "kuenstler": "", "sek": None}
            tracks.append(aktuell)
        elif aktuell is not None:
            m = re.match(r'(TITLE|PERFORMER)\s+"?(.*?)"?$', z, re.I)
            if m:
                aktuell["titel" if m.group(1).upper() == "TITLE" else "kuenstler"] = m.group(2).strip()
            m = re.match(r"INDEX\s+01\s+(\d+):(\d+):(\d+)", z, re.I)
            if m:
                aktuell["sek"] = int(m.group(1)) * 60 + int(m.group(2)) + int(m.group(3)) / 75
    erg = []
    for t in tracks:
        if t["sek"] is None:
            continue
        name = f"{t['kuenstler']} - {t['titel']}" if t["kuenstler"] and t["titel"] else t["titel"] or t["kuenstler"]
        if name:
            erg.append((float(t["sek"]), name))
    return erg


def lies_tracklist(text):
    """Erkennt Zeilen wie „0:00 Künstler - Titel“, „01. [12:34] Künstler – Titel“, „Künstler - Titel 1:02:03“
    oder eine CUE-Datei. Gibt [(sekunden, "Künstler - Titel"), …] sortiert zurück."""
    if re.search(r"^\s*TRACK\s+\d+", text, re.M | re.I) and "INDEX" in text.upper():
        return sorted(lies_cue(text))
    erg = []
    for zeile in text.splitlines():
        m = _ZEIT.search(zeile)
        if not m:
            continue
        rest = (zeile[:m.start()] + " " + zeile[m.end():])
        rest = re.sub(r"^\s*\d{1,3}\s*[.)]\s*", "", rest.strip())            # „01.“ vorne
        rest = re.sub(r"\[\s*\]|\(\s*\)", " ", rest)                         # leere Klammern um die Zeit
        rest = re.sub(r"^[\s\-–—|:.\]\)]+|[\s\-–—|:\[\(]+$", "", rest)       # Trenner an den Rändern
        rest = re.sub(r"\s+", " ", rest).strip()
        if rest:
            erg.append((float(sek_aus(m.group(1))), rest))
    return sorted(erg)


def tracklist_neben(audio):
    """Liegt neben dem Mix eine gleichnamige .txt/.cue? Dann deren Inhalt."""
    for endung in (".cue", ".txt"):
        p = Path(audio).with_suffix(endung)
        if p.exists():
            try:
                return p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                return p.read_text(encoding="cp1252", errors="replace")
    return None


def kapitel_text(tracks, dauer):
    """YouTube-Kapitel: erstes bei 0:00, mindestens 10 s Abstand. Gibt (Text, Warnung) zurück."""
    if not tracks:
        return "", None
    lang = dauer >= 3600
    zeilen, letzte = [], None
    for i, (sek, name) in enumerate(tracks):
        sek = 0.0 if i == 0 else sek
        if letzte is not None and sek - letzte < 10:
            continue
        zeilen.append(f"{zeit_kapitel(sek, lang)} {name}")
        letzte = sek
    warnung = None
    if len(zeilen) < 3:
        warnung = "YouTube zeigt Kapitel erst ab 3 Einträgen an."
    return "\n".join(zeilen), warnung


def beschreibung(werte, tracks, dauer):
    titel = werte.get("TITLE", "").strip()
    sub = werte.get("SUB", "").strip()
    artist = werte.get("ARTIST", "").strip()
    teile = [t for t in (titel, sub) if t]
    kopf = " – ".join(teile) if teile else "DJ-Mix"
    text = [kopf + (f" | {artist}" if artist else ""), ""]
    kap, warnung = kapitel_text(tracks, dauer)
    if kap:
        text += ["Tracklist:", kap, ""]
    return "\n".join(text).rstrip() + "\n", warnung


# ================================================================== Lautstärke-Verlauf
def energie(audio, schluessel):
    """Lautheit pro Videobild (30/s), 0 = ruhigste Stellen, 1 = Drops. Wird in _arbeit gecacht."""
    ARBEIT.mkdir(exist_ok=True)
    cache = ARBEIT / f"energie_{hashlib.md5(schluessel.encode('utf-8')).hexdigest()[:12]}.npy"
    if cache.exists():
        return np.load(cache)
    roh = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(audio), "-ac", "1", "-ar", "12000",
                          "-f", "f32le", "-"], capture_output=True, creationflags=bauen.KEIN_FENSTER).stdout
    x = np.frombuffer(roh, np.float32)
    n = len(x) // 400                                    # 12000 / 30 = 400 Samples pro Bild
    rms = np.sqrt(np.mean(x[:n * 400].reshape(n, 400).astype(np.float64) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms + 1e-6)
    # Hüllkurve: steigt in ~0,4 s, fällt in ~2 s -> Drops blühen auf, Breaks werden ruhig
    auf, ab = 1 - np.exp(-1 / (0.4 * FPS)), 1 - np.exp(-1 / (2.0 * FPS))
    env = np.empty_like(db)
    v = db[: FPS * 5].mean() if n else 0.0
    for i, d in enumerate(db):
        v += (d - v) * (auf if d > v else ab)
        env[i] = v
    lo, hi = np.percentile(env, 8), np.percentile(env, 97)
    e = np.clip((env - lo) / max(hi - lo, 1e-3), 0, 1).astype(np.float32) ** 1.6
    np.save(cache, e)
    return e


def staerkste_stelle(e, sek, dauer, takt_info=None):
    """Start (s) des lautesten/dichtesten Abschnitts der Länge sek – nicht ganz am Anfang/Ende, auf eine Taktgrenze."""
    n = int(sek * FPS)
    rand = int(min(90, dauer * 0.1) * FPS)
    if len(e) < n + 2 * rand + 1:
        start = max(0.0, (dauer - sek) / 2)
    else:
        summe = np.convolve(e, np.ones(n, np.float32), "valid")
        bereich = summe[rand: len(summe) - rand]
        start = (rand + int(np.argmax(bereich))) / FPS
    if takt_info:
        takt_sek = takt_info["loop"] / FPS / takt_info["bars"]
        eins = ((takt_info["loop"] - takt_info["offset"]) % takt_info["loop"]) / FPS
        start = eins + round((start - eins) / takt_sek) * takt_sek
    return float(min(max(0.0, start), max(0.0, dauer - sek)))


def reaktion_befehle(e, dauer, staerke, datei):
    """sendcmd-Datei: alle 0,1 s Leuchten (blend), Sättigung und Helligkeit (eq) nach der Lautheit."""
    zeilen, letzt = [], None
    for i in range(int(dauer * 10) + 1):
        t = i / 10
        v = float(e[min(len(e) - 1, int(t * FPS))]) if len(e) else 0.5
        g = staerke * 0.55 * v ** 1.3
        s = 1.0 + staerke * (0.30 * v - 0.25 * (1 - v))
        b = -staerke * 0.05 * (1 - v)
        werte = (round(g, 3), round(s, 3), round(b, 3))
        if werte != letzt:
            zeilen.append(f"{t:.1f} blend@glow c0_opacity {werte[0]}, eq@react saturation {werte[1]}, "
                          f"eq@react brightness {werte[2]};\n")
            letzt = werte
    Path(datei).write_text("".join(zeilen), encoding="utf-8")


# ================================================================== Einblendungen (PNG)
def _leinwand(b, h, s=2, farbe=(0, 0, 0, 0)):
    return Image.new("RGBA", (b * s, h * s), farbe)


def intro_bild(werte, logo_pfad, ziel):
    """Schwarze Titelkarte, aus der das Video aufblendet."""
    s = 2
    im = _leinwand(W, H, s, (6, 5, 9, 255))
    yy, xx = np.mgrid[0:H * s:4, 0:W * s:4].astype(np.float32)
    schein = np.exp(-(((xx - W * s / 2) / (W * s * 0.35)) ** 2 + ((yy - H * s * 0.45) / (H * s * 0.4)) ** 2))
    sch = Image.fromarray((schein * 34).astype(np.uint8), "L").resize(im.size, Image.BILINEAR)
    im.alpha_composite(Image.merge("RGBA", (sch, sch, sch.point(lambda v: min(255, int(v * 1.25))), sch)))
    d = ImageDraw.Draw(im)
    artist = werte.get("ARTIST", "").strip().upper()
    titel = werte.get("TITLE", "").strip().upper()
    sub = werte.get("SUB", "").strip()
    logo = lade_logo(logo_pfad, 760 * s, 470 * s)
    y = 0
    if logo:
        y = int(H * s * 0.43 - logo.height / 2)
        mit_schein(im, logo, ((W * s - logo.width) / 2, y), radius=30 * s, alpha=70)
        y += logo.height + 50 * s
    else:
        y = int(H * s * 0.34)
        if artist:
            f = schrift(TITEL_SCHRIFT, 150 * s)
            text_ebene = _leinwand(W, H, s)
            ImageDraw.Draw(text_ebene).text((W * s / 2, y), artist, font=f, fill=(255, 255, 255, 255), anchor="mt")
            im.alpha_composite(glow(text_ebene, 22 * s, 0.6))
            im.alpha_composite(text_ebene)
            y += 190 * s
            artist = ""
    if artist:
        f = schrift(MONO_SCHRIFT, 30 * s)
        gesperrt(d, (W * s / 2, y), artist, f, GOLD + (235,), 14 * s, "m")
        y += 62 * s
    if titel:
        f = schrift(TITEL_SCHRIFT, 76 * s)
        zeilen = umbrechen(d, titel, f, W * s * 0.8, 2) or [kuerzen(d, titel, f, W * s * 0.8)]
        for z in zeilen:
            d.text((W * s / 2, y), z, font=f, fill=(245, 242, 250, 255), anchor="mt")
            y += 92 * s
    if sub:
        f = schrift(FEIN_SCHRIFT, 38 * s)
        d.text((W * s / 2, y + 6 * s), sub, font=f, fill=(200, 195, 215, 230), anchor="mt")
    im.resize((W, H), Image.LANCZOS).save(ziel)


def outro_bild(werte, logo_pfad, text, ziel):
    """Abspann-Ebene: Bild wird abgedunkelt, oben Dankeschön – Mitte/unten bleibt frei für YouTube-Endkarten."""
    s = 2
    im = _leinwand(W, H, s)
    verlauf = np.linspace(228, 130, H * s, dtype=np.float32)[:, None].repeat(4, 1)
    a = Image.fromarray(verlauf.astype(np.uint8), "L").resize(im.size)
    im.paste((4, 3, 8, 255), (0, 0), a)
    d = ImageDraw.Draw(im)
    y = 70 * s
    logo = lade_logo(logo_pfad, 420 * s, 150 * s)
    if logo:
        mit_schein(im, logo, ((W * s - logo.width) / 2, y), radius=16 * s, alpha=60)
        y += logo.height + 28 * s
    if text:
        f = schrift(TITEL_SCHRIFT, 84 * s)
        ebene = _leinwand(W, H, s)
        ImageDraw.Draw(ebene).text((W * s / 2, y), text, font=f, fill=(255, 255, 255, 255), anchor="mt")
        im.alpha_composite(glow(ebene, 20 * s, 0.5))
        im.alpha_composite(ebene)
        y += 112 * s
    artist = werte.get("ARTIST", "").strip().upper()
    if artist:
        gesperrt(d, (W * s / 2, y), artist, schrift(MONO_SCHRIFT, 28 * s), GOLD + (235,), 14 * s, "m")
    im.resize((W, H), Image.LANCZOS).save(ziel)


def track_karte(nr, name, ziel):
    """Kleine Karte „TRACK 03 / Künstler – Titel“. Gibt (Breite, Höhe) zurück."""
    s = 2
    f_label = schrift(MONO_SCHRIFT, 19 * s)
    f_name = schrift(TEXT_SCHRIFT, 36 * s)
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    name = kuerzen(probe, name.replace(" - ", " – "), f_name, 1050 * s)
    tb = breite(probe, name, f_name)
    b, h = int(tb + 64 * s), 104 * s
    im = Image.new("RGBA", (b + 40 * s, h + 40 * s), (0, 0, 0, 0))
    schatten = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(schatten).rounded_rectangle([20 * s, 26 * s, 20 * s + b, 26 * s + h], 16 * s, fill=(0, 0, 0, 120))
    im.alpha_composite(schatten.filter(ImageFilter.GaussianBlur(10 * s)))
    d = ImageDraw.Draw(im)
    x0, y0 = 20 * s, 20 * s
    d.rounded_rectangle([x0, y0, x0 + b, y0 + h], 16 * s, fill=(12, 10, 18, 178))
    d.rounded_rectangle([x0, y0, x0 + 6 * s, y0 + h], 3 * s, fill=GOLD + (255,))
    gesperrt(d, (x0 + 32 * s, y0 + 16 * s), f"TRACK {nr:02d}", f_label, GOLD + (240,), 5 * s)
    d.text((x0 + 32 * s, y0 + 44 * s), name, font=f_name, fill=(250, 248, 255, 255))
    im = im.resize((im.width // s, im.height // s), Image.LANCZOS)
    im.save(ziel)
    return im.size


# ================================================================== Thumbnail
def _farbigkeit(bild):
    a = np.asarray(bild.convert("RGB").resize((320, 180)), np.float32)
    rg, yb = a[..., 0] - a[..., 1], 0.5 * (a[..., 0] + a[..., 1]) - a[..., 2]
    farbe = np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2)
    hell = a.mean()
    return farbe + 0.35 * min(hell, 120)


def akzentfarbe(bild):
    a = np.asarray(bild.convert("RGB").resize((160, 90)), np.float32).reshape(-1, 3)
    sat = a.max(1) - a.min(1)
    wahl = a[sat >= np.percentile(sat, 96)]
    f = wahl.mean(0) if len(wahl) else np.array([255, 61, 127], np.float32)
    f = f / max(f.max(), 1) * 255
    return tuple(int(v) for v in f)


def thumbnail_bauen(kandidaten, werte, logo_pfad, ziel):
    """YouTube-Vorschaubild 1280×720: bestes Bild des Looks, großer Titel, Logo, kräftige Farben."""
    bilder = [Image.open(p).convert("RGB") for p in kandidaten if Path(p).exists()]
    if not bilder:
        raise RuntimeError(T("Keine Bilder für das Thumbnail."))
    hg = max(bilder, key=_farbigkeit).resize((1280, 720), Image.LANCZOS)
    hg = ImageEnhance.Contrast(ImageEnhance.Color(hg).enhance(1.3)).enhance(1.08)
    akzent = akzentfarbe(hg)
    s = 2
    B, Hh = 1280 * s, 720 * s
    im = hg.resize((B, Hh), Image.LANCZOS).convert("RGBA")
    links = np.clip(1 - np.linspace(0, 1, B) / 0.72, 0, 1) ** 1.4 * 215
    unten = np.clip((np.linspace(0, 1, Hh) - 0.62) / 0.38, 0, 1) ** 1.5 * 150
    a = np.maximum(links[None, :], unten[:, None]).astype(np.uint8)
    dunkel = Image.new("RGBA", (B, Hh), (5, 4, 9, 255))
    dunkel.putalpha(Image.fromarray(a, "L"))
    im.alpha_composite(dunkel)

    titel = werte.get("TITLE", "").strip().upper() or "DJ MIX"
    sub = werte.get("SUB", "").strip()
    artist = werte.get("ARTIST", "").strip().upper()
    logo = lade_logo(logo_pfad, 420 * s, 400 * s)
    max_b = (700 if logo else 1060) * s
    d = ImageDraw.Draw(im)
    for groesse in range(150, 60, -6):
        f = schrift(TITEL_SCHRIFT, groesse * s)
        zeilen = umbrechen(d, titel, f, max_b, 3)
        if zeilen:
            break
    else:
        zeilen = [kuerzen(d, titel, f, max_b)]
    zeilen_h = int(groesse * 1.08 * s)
    block = len(zeilen) * zeilen_h + (60 * s if sub else 0)
    y = max(60 * s, (Hh - block) // 2 - 30 * s)
    ebene = Image.new("RGBA", (B, Hh), (0, 0, 0, 0))
    de = ImageDraw.Draw(ebene)
    for i, z in enumerate(zeilen):
        de.text((64 * s, y + i * zeilen_h), z, font=f, fill=akzent + (255,))
    im.alpha_composite(glow(ebene, 26 * s, 1.4))
    ebene = Image.new("RGBA", (B, Hh), (0, 0, 0, 0))
    de = ImageDraw.Draw(ebene)
    for i, z in enumerate(zeilen):
        de.text((64 * s, y + i * zeilen_h), z, font=f, fill=(255, 255, 255, 255), stroke_width=5 * s,
                stroke_fill=(8, 6, 12, 255))
    im.alpha_composite(ebene)
    d = ImageDraw.Draw(im)
    y += len(zeilen) * zeilen_h + 10 * s
    if sub:
        fs = schrift(TEXT_SCHRIFT, 38 * s)
        d.text((68 * s, y), kuerzen(d, sub, fs, max_b), font=fs, fill=(235, 232, 245, 255), stroke_width=2 * s,
               stroke_fill=(8, 6, 12, 200))
    if artist:
        fa = schrift(TITEL_SCHRIFT, 40 * s)
        tb = breite(d, artist, fa, 6 * s)
        x0, y0 = 64 * s, Hh - 104 * s
        d.rounded_rectangle([x0, y0, x0 + tb + 44 * s, y0 + 64 * s], 12 * s, fill=akzent + (235,))
        hell = sum(akzent) / 3 > 150
        gesperrt(d, (x0 + 22 * s, y0 + 6 * s), artist, fa, (12, 10, 16, 255) if hell else (255, 255, 255, 255), 6 * s)
    if logo:
        mit_schein(im, logo, (B - logo.width - 70 * s, (Hh - logo.height) / 2 - 10 * s), akzent, 26 * s, 150)
    im.convert("RGB").resize((1280, 720), Image.LANCZOS).save(ziel, quality=93)


# ================================================================== Hochkant-Rahmen
HK_B, HK_H = 1080, 1920
HK_FENSTER_Y = 600            # Oberkante des 16:9-Bildes im Hochformat (1080 × 608)


def hochkant_bild(werte, logo_pfad, hinweis, trackname, ziel):
    """Texte und Rahmen fürs Hochformat (transparent, das Video läuft dahinter)."""
    s = 2
    im = _leinwand(HK_B, HK_H, s)
    d = ImageDraw.Draw(im)
    oben = np.clip(1 - np.linspace(0, 1, HK_H * s) / 0.32, 0, 1) ** 1.2 * 150
    unten = np.clip((np.linspace(0, 1, HK_H * s) - 0.62) / 0.38, 0, 1) ** 1.2 * 150
    a = Image.fromarray(np.maximum(oben, unten).astype(np.uint8)[:, None].repeat(4, 1), "L").resize(im.size)
    im.paste((5, 4, 9, 255), (0, 0), a)
    d = ImageDraw.Draw(im)
    mitte = HK_B * s / 2
    y = 150 * s
    logo = lade_logo(logo_pfad, 520 * s, 190 * s)
    if logo:
        mit_schein(im, logo, ((HK_B * s - logo.width) / 2, y), radius=16 * s, alpha=80)
        y += logo.height + 26 * s
    else:
        y += 60 * s
    artist = werte.get("ARTIST", "").strip().upper()
    if artist:
        gesperrt(d, (mitte, y), artist, schrift(MONO_SCHRIFT, 30 * s), GOLD + (240,), 12 * s, "m")
        y += 58 * s
    titel = werte.get("TITLE", "").strip().upper()
    if titel:
        platz = HK_FENSTER_Y * s - 30 * s - y
        for groesse in range(104, 40, -4):
            f = schrift(TITEL_SCHRIFT, groesse * s)
            zeilen = umbrechen(d, titel, f, 960 * s, 3)
            if zeilen and len(zeilen) * groesse * 1.1 * s <= platz:
                break
        zeilen = zeilen or [kuerzen(d, titel, f, 960 * s)]
        ebene = _leinwand(HK_B, HK_H, s)
        de = ImageDraw.Draw(ebene)
        for i, z in enumerate(zeilen):
            de.text((mitte, y + i * groesse * 1.1 * s), z, font=f, fill=(255, 255, 255, 255), anchor="mt")
        im.alpha_composite(glow(ebene, 18 * s, 0.6))
        im.alpha_composite(ebene)
    # Rahmen um das Videofenster
    fy0, fy1 = HK_FENSTER_Y * s, (HK_FENSTER_Y + 608) * s
    d.rectangle([0, fy0 - 3 * s, HK_B * s, fy0], fill=(255, 255, 255, 70))
    d.rectangle([0, fy1, HK_B * s, fy1 + 3 * s], fill=(255, 255, 255, 70))
    y = fy1 + 50 * s
    if trackname:
        f = schrift(TEXT_SCHRIFT, 34 * s)
        gesperrt(d, (mitte, y), "NOW PLAYING", schrift(MONO_SCHRIFT, 20 * s), GOLD + (230,), 6 * s, "m")
        d.text((mitte, y + 36 * s), kuerzen(d, trackname.replace(" - ", " – "), f, 960 * s), font=f,
               fill=(245, 243, 250, 255), anchor="mt")
        y += 120 * s
    sub = werte.get("SUB", "").strip()
    if sub and not trackname:
        f = schrift(FEIN_SCHRIFT, 44 * s)
        d.text((mitte, y), kuerzen(d, sub, f, 960 * s), font=f, fill=(230, 226, 240, 240), anchor="mt")
        y += 90 * s
    if hinweis:
        f = schrift(TEXT_SCHRIFT, 36 * s)
        tb = breite(d, hinweis, f) + 46 * s                       # Text + Play-Dreieck
        x0 = mitte - tb / 2 - 36 * s
        d.rounded_rectangle([x0, y, x0 + tb + 72 * s, y + 76 * s], 38 * s, fill=(255, 61, 127, 235))
        dx, dy = x0 + 36 * s, y + 38 * s
        d.polygon([(dx, dy - 14 * s), (dx, dy + 14 * s), (dx + 24 * s, dy)], fill=(255, 255, 255, 255))
        d.text((dx + 46 * s, dy), hinweis, font=f, fill=(255, 255, 255, 255), anchor="lm")
    im.resize((HK_B, HK_H), Image.LANCZOS).save(ziel)


# ================================================================== Kodierer
_KODIERER = {}


def gpu_kodierer():
    """Erster Grafikkarten-Kodierer, der hier wirklich läuft (AMD, NVIDIA, Intel) – oder None."""
    if "gpu" in _KODIERER:
        return _KODIERER["gpu"]
    gefunden = None
    for enc in ("h264_amf", "h264_nvenc", "h264_qsv"):
        try:
            r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                                "testsrc2=s=1280x720:r=30:d=0.5", "-pix_fmt", "yuv420p" if enc != "h264_qsv" else "nv12",
                                "-c:v", enc, "-f", "null", "-"], capture_output=True, timeout=30,
                               creationflags=bauen.KEIN_FENSTER)
            if r.returncode == 0:
                gefunden = enc
                break
        except Exception:
            pass
    _KODIERER["gpu"] = gefunden
    return gefunden


GPU_NAMEN = {"h264_amf": "AMD-Grafikkarte", "h264_nvenc": "NVIDIA-Grafikkarte", "h264_qsv": "Intel-Grafik"}


def kodierer_args(wahl, qualitaet):
    """wahl: "auto" (Grafikkarte wenn möglich) oder "cpu"."""
    enc = gpu_kodierer() if wahl == "auto" else None
    klein = qualitaet == "720p"
    rate, spitze = ("3.5M", "5M") if klein else ("7M", "10M")
    gemeinsam = ["-g", "60", "-r", "30"]
    if enc == "h264_amf":
        return enc, ["-c:v", enc, "-quality", "quality", "-rc", "vbr_peak", "-b:v", rate, "-maxrate", spitze,
                     "-bufsize", spitze, "-pix_fmt", "yuv420p"] + gemeinsam
    if enc == "h264_nvenc":
        return enc, ["-c:v", enc, "-preset", "p5", "-rc", "vbr", "-cq", "21", "-b:v", rate, "-maxrate", spitze,
                     "-bufsize", spitze, "-pix_fmt", "yuv420p"] + gemeinsam
    if enc == "h264_qsv":
        return enc, ["-c:v", enc, "-preset", "slow", "-b:v", rate, "-maxrate", spitze, "-pix_fmt", "nv12"] + gemeinsam
    return "libx264", ["-c:v", "libx264", "-preset", "medium", "-crf", "21" if klein else "20", "-maxrate", spitze,
                       "-bufsize", spitze, "-pix_fmt", "yuv420p"] + gemeinsam


# ================================================================== Endmontage
def _wiederhol_liste(master, loop_sek, laenge, name):
    """concat-Liste, die den Loop so oft hintereinanderlegt, dass laenge Sekunden zusammenkommen."""
    n = int(laenge / max(loop_sek, 0.5)) + 2
    (ARBEIT / name).write_text("ffconcat version 1.0\n" + f"file '{Path(master).name}'\n" * n, encoding="utf-8")
    return name


def look_abschnitte(looks, dauer, intervall_min, loop_frames):
    """Wann welcher Look läuft. Wechsel nur an ganzen Loop-Grenzen, damit der Takt nahtlos weiterläuft.
    looks: Liste von Indizes/Namen. Gibt [(look, start_s, ende_s)] zurück."""
    if len(looks) < 2:
        return [(looks[0], 0.0, dauer)]
    schritt = max(1, round(intervall_min * 60 * FPS / loop_frames)) * loop_frames / FPS
    grenzen = [0.0]
    while grenzen[-1] + schritt < dauer - min(schritt / 2, 120):
        grenzen.append(grenzen[-1] + schritt)
    grenzen.append(dauer)
    return [(looks[i % len(looks)], grenzen[i], grenzen[i + 1]) for i in range(len(grenzen) - 1)]


def montage(abschnitte, masters, audio, dauer, ziel, opt, abbruch, fortschritt):
    """Baut das komplette Video in einem ffmpeg-Durchgang.

    abschnitte: [(look, start, ende)]   masters: {look: (pfad, loop_sek)}
    opt: intro, outro, outro_text, logo, tracks ([(s, name)]), tracks_an, reaktion (0..1), energie,
         werte, qualitaet, kodierer ("auto"/"cpu")
    """
    eingaben, filter_teile = [], []
    # ---- Looks
    for k, (look, start, ende) in enumerate(abschnitte):
        laenge = ende - start + (UEBERBLENDUNG if k < len(abschnitte) - 1 else 0)
        master, loop_sek = masters[look]
        eingaben += ["-f", "concat", "-safe", "0", "-i", _wiederhol_liste(master, loop_sek, laenge, f"abschnitt_{k}.txt")]
        filter_teile.append(f"[{k}:v]trim=duration={laenge:.3f},setpts=PTS-STARTPTS,fps={FPS},format=yuv420p,"
                            f"settb=AVTB[s{k}]")
    aktuell = "s0"
    for k in range(1, len(abschnitte)):
        filter_teile.append(f"[{aktuell}][s{k}]xfade=transition=fade:duration={UEBERBLENDUNG}:"
                            f"offset={abschnitte[k][1]:.3f}[x{k}]")
        aktuell = f"x{k}"
    audio_nr = len(abschnitte)
    eingaben += ["-i", str(audio)]
    naechste = audio_nr + 1

    # ---- Musik-Reaktion
    if opt.get("reaktion", 0) > 0 and opt.get("energie") is not None:
        reaktion_befehle(opt["energie"], dauer, opt["reaktion"], ARBEIT / "reaktion.cmd")
        filter_teile.append(f"[{aktuell}]sendcmd=f=reaktion.cmd,split=2[rm][rg];"
                            f"[rg]scale=480:270,gblur=sigma=9,scale={W}:{H}[rb];"
                            f"[rm][rb]blend@glow=c0_mode=screen:c0_opacity=0:c1_opacity=0:c2_opacity=0,"
                            f"eq@react=saturation=1:brightness=0[re]")
        aktuell = "re"

    # ---- Einblendungen
    ov = []      # (png, start, länge, x, y, einblenden, ausblenden)
    werte = opt.get("werte", {})
    intro_ende = INTRO_SEK if opt.get("intro") else 0.0
    outro_start = dauer - OUTRO_SEK if opt.get("outro") else dauer
    if opt.get("intro"):
        intro_bild(werte, opt.get("logo"), ARBEIT / "intro.png")
        ov.append(("intro.png", 0.0, INTRO_SEK, 0, 0, 0.0, 2.0))
    if opt.get("tracks_an") and opt.get("tracks"):
        for nr, (sek, name) in enumerate(opt["tracks"], 1):
            start = max(sek + 2.5, intro_ende + 0.5)
            if start + KARTE_SEK > outro_start - 0.5 or start + KARTE_SEK > dauer:
                continue
            png = f"karte_{nr:02d}.png"
            b, h = track_karte(nr, name, ARBEIT / png)
            ov.append((png, start, KARTE_SEK, 46 - 20, H - 110 - h + 20, 0.7, 0.8))
    if opt.get("outro"):
        outro_bild(werte, opt.get("logo"), opt.get("outro_text", ""), ARBEIT / "outro.png")
        ov.append(("outro.png", outro_start, OUTRO_SEK, 0, 0, 1.5, 0.0))
    for j, (png, start, laenge, x, y, ein, aus) in enumerate(ov):
        eingaben += ["-loop", "1", "-framerate", str(FPS), "-t", f"{laenge:.3f}", "-i", png]
        f = f"[{naechste}:v]format=rgba"
        if ein > 0:
            f += f",fade=t=in:st=0:d={ein}:alpha=1"
        if aus > 0:
            f += f",fade=t=out:st={laenge - aus:.3f}:d={aus}:alpha=1"
        f += f",setpts=PTS+{start:.3f}/TB[o{j}];[{aktuell}][o{j}]overlay={x}:{y}:eof_action=pass:format=auto[c{j}]"
        filter_teile.append(f)
        aktuell = f"c{j}"
        naechste += 1

    # ---- Schluss: Auf-/Abblenden, Größe
    schluss = []
    if opt.get("intro"):
        schluss.append("fade=t=in:st=0:d=1.2")
    if opt.get("outro"):
        schluss.append(f"fade=t=out:st={dauer - 2.0:.3f}:d=2")
    if opt.get("qualitaet") == "720p":
        schluss.append("scale=1280:720:flags=lanczos")
    schluss.append("format=yuv420p")
    filter_teile.append(f"[{aktuell}]" + ",".join(schluss) + "[v]")
    ton = []
    if opt.get("intro"):
        ton.append("afade=t=in:st=0:d=1.5")
    if opt.get("outro"):
        ton.append(f"afade=t=out:st={dauer - 4.0:.3f}:d=4")
    if ton:
        filter_teile.append(f"[{audio_nr}:a]" + ",".join(ton) + "[a]")
        ton_map = "[a]"
    else:
        ton_map = f"{audio_nr}:a"

    (ARBEIT / "montage.txt").write_text(";\n".join(filter_teile), encoding="utf-8")
    enc, enc_args = kodierer_args(opt.get("kodierer", "auto"), opt.get("qualitaet", "1080p"))
    bauen._ffmpeg(eingaben + ["-/filter_complex", "montage.txt", "-map", "[v]", "-map", ton_map,
                              "-t", f"{dauer:.3f}"] + enc_args +
                  ["-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", str(ziel)],
                  "Endmontage", abbruch, dauer, fortschritt)
    return enc


def hochkant(teil, audio, ab, sek, rahmen_png, ziel, abbruch, fortschritt):
    """9:16-Clip: unscharfer Hintergrund, das 16:9-Bild in der Mitte, Texte drüber, Ton mit Ein-/Ausblenden."""
    graph = (f"[0:v]split=2[a][b];[a]scale=-2:960,crop=540:960,gblur=sigma=14,scale={HK_B}:{HK_H},"
             f"eq=brightness=-0.08:saturation=1.2[hg];[b]scale={HK_B}:608[vg];[hg][vg]overlay=0:{HK_FENSTER_Y}[m];"
             f"[1:v]format=rgba[r];[m][r]overlay=0:0,fade=t=in:st=0:d=0.4,fade=t=out:st={sek - 0.8:.3f}:d=0.8,"
             f"format=yuv420p[v];[2:a]afade=t=in:st=0:d=0.4,afade=t=out:st={sek - 1.5:.3f}:d=1.5[t]")
    (ARBEIT / "hochkant.txt").write_text(graph, encoding="utf-8")
    bauen._ffmpeg(["-i", teil, "-loop", "1", "-framerate", str(FPS), "-t", f"{sek:.3f}", "-i", rahmen_png,
                   "-ss", f"{ab:.3f}", "-t", f"{sek:.3f}", "-i", str(audio),
                   "-/filter_complex", "hochkant.txt", "-map", "[v]", "-map", "[t]", "-t", f"{sek:.3f}",
                   "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30",
                   "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(ziel)],
                  "Hochkant-Clip", abbruch, sek, fortschritt)


def speichere_tracklisten(daten):
    ARBEIT.mkdir(exist_ok=True)
    (ARBEIT / "tracklisten.json").write_text(json.dumps(daten, indent=1, ensure_ascii=False), encoding="utf-8")


def lade_tracklisten():
    try:
        return json.loads((ARBEIT / "tracklisten.json").read_text(encoding="utf-8"))
    except Exception:
        return {}
