# -*- coding: utf-8 -*-
"""Funghis Mix-Studio.

Mix reinziehen -> Takt wird erkannt -> Look wählen, Text + Regler -> Vorschau -> Video bauen.
Looks liegen in looks/<name>/look.py (siehe ANLEITUNG_Neuer_Look.md).
Aussehen (Farben, Logo, Hilfe-Fenster) steckt in oberflaeche.py.
"""
import datetime
import json
import os
import random
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageTk
from tkinterdnd2 import DND_FILES, TkinterDnD

import bauen
import extras
import sprache
import takt
import oberflaeche as ui
from oberflaeche import (AKZENT, AKZENT2, AKZENT_HELL, APP_NAME, DUNKEL, FELD, GRAU, KARTE, RAND, SCHRIFT,
                         TEXT)
from sprache import T, look_wort

ORDNER = Path(__file__).resolve().parent
FERTIG = ORDNER / "fertig"
ARBEIT = ORDNER / "_arbeit"
EINSTELLUNGEN = ORDNER / "einstellungen.json"
TAKT_CACHE = ARBEIT / "takt_cache.json"
ANLEITUNG = {"de": ORDNER / "ANLEITUNG_Neuer_Look.md", "en": ORDNER / "GUIDE_New_Look.md"}
AUDIO_ENDUNGEN = {".wav", ".mp3", ".flac", ".aif", ".aiff", ".m4a", ".ogg"}
TW, TH = 304, 171          # Vorschau-Kachel
KNOPF = "#2b2637"          # normale Knöpfe
KNOPF_HOVER = "#3a3349"
ABGEBROCHEN = "__abgebrochen__"
EXTRAS_STANDARD = {
    "tracks_an": True,             # Tracknamen im Video einblenden
    "intro_outro": False,          # Intro (Titelkarte) + Abspann mit Platz für YouTube-Endkarten
    "reaktion_an": False,          # Leuchten/Farbe reagieren auf die Lautstärke
    "mehrere_an": False,           # mehrere Looks im Wechsel
    "logo": "",                    # PNG für Intro, Abspann, Thumbnail, Hochkant
    "outro_text": "",                 # leer = Standardtext der eingestellten Sprache
    "reaktion": 60,                # Stärke 10–100
    "intervall": 15,               # Minuten pro Look
    "looks": [],                   # weitere Looks für den Wechsel
    "hk_laenge": 30,               # Hochkant-Clip: Sekunden
    "hk_start": "",                # leer = automatisch die stärkste Stelle
    "hk_hinweis": "",                 # leer = Standardtext der eingestellten Sprache
    "kodierer": "auto",            # auto = Grafikkarte, falls vorhanden / cpu
}


def zeit_text(sek):
    sek = int(sek)
    h, rest = divmod(sek, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def sicherer_name(text):
    return re.sub(r'[<>:"/\\|?*]', "", text).strip().rstrip(".") or "mix"


def lade_json(pfad, standard):
    try:
        return json.loads(Path(pfad).read_text(encoding="utf-8"))
    except Exception:
        return standard


def speichere_json(pfad, daten):
    try:
        Path(pfad).parent.mkdir(exist_ok=True)
        Path(pfad).write_text(json.dumps(daten, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def oeffne(pfad):
    """Datei/Ordner mit dem Standardprogramm öffnen (Windows, sonst xdg-open/open)."""
    try:
        os.startfile(pfad)
    except AttributeError:
        subprocess.Popen(["xdg-open" if os.name != "darwin" else "open", str(pfad)])


class Fenster:
    def __init__(self):
        try:                                   # eigenes Taskleisten-Symbol unter Windows
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("funghi.mixstudio")
        except Exception:
            pass
        self.root = TkinterDnD.Tk()
        self.root.title(APP_NAME)
        self.root.withdraw()                       # erst zeigen, wenn alles in der richtigen Sprache steht
        self.root.configure(bg=DUNKEL)
        self.root.minsize(1200, 900)
        b, h = 1300, 985
        sh = self.root.winfo_screenheight()
        h = min(h, max(820, sh - 80))
        self.root.geometry(f"{b}x{h}+{max(0, (self.root.winfo_screenwidth() - b) // 2)}+{max(0, (sh - h) // 2 - 20)}")
        try:
            self.root._icon = ui.logo_icon()
            self.root.iconphoto(True, self.root._icon)
        except Exception:
            self.root._icon = None

        self.einst = lade_json(EINSTELLUNGEN, {})
        if "werte" not in self.einst:      # alte Einstellungen aus Version 1 verwerfen
            self.einst = {"werte": {}}
        sprache.setze(self.einst.get("sprache"))       # ohne Einstellung: Sprache von Windows
        global FERTIG
        FERTIG = ORDNER / T("fertig")
        self.extras = dict(EXTRAS_STANDARD, **self.einst.get("extras", {}))
        for k in ("outro_text", "hk_hinweis"):           # Standardtexte der anderen Sprache mitwechseln
            if self.extras[k] in sprache.STANDARD_TEXTE[k].values():
                self.extras[k] = ""
        self.einst["extras"] = self.extras
        self.einst.setdefault("voreinstellungen", {})
        self.audio = None
        self.takt = None
        self.takt_schluessel = None
        self.tracks = []
        self.looks = {p.name: p for p in bauen.finde_looks()}
        self.infos = {}
        self.regler_vars = {}
        self.laeuft = False
        self.abbruch = threading.Event()
        self.vorschau_abbruch = threading.Event()
        self.vorschau_nr = 0
        self._vorschau_job = None
        self._banner_job = None
        self._banner_breite = 0
        self.letztes_video = None
        self.kacheln = []
        self.vorschau_pfade = []
        self.hilfe = ui.Hilfe(self.root)
        threading.Thread(target=extras.gpu_kodierer, daemon=True).start()     # Grafikkarte schon mal suchen

        self._stil()
        self._baue_oberflaeche()
        self.root.drop_target_register(DND_FILES)
        self.root.dnd_bind("<<Drop>>", self._drop)
        self.root.dnd_bind("<<DropEnter>>", lambda e: self._ablage_hell(True, e))
        self.root.dnd_bind("<<DropLeave>>", lambda e: self._ablage_hell(False, e))
        self.root.protocol("WM_DELETE_WINDOW", self._schliessen)
        self.root.bind("<F1>", self.hilfe.zeigen)
        self.root.deiconify()

        if not self.looks:
            messagebox.showerror(APP_NAME, T("Keine Looks gefunden in\n{pfad}", pfad=bauen.LOOKS))
            return
        start = self.einst.get("look") if self.einst.get("look") in self.looks else (
            "vinyl" if "vinyl" in self.looks else next(iter(self.looks)))
        self.look_var.set(start)
        self.root.after(100, self._look_gewechselt)
        if not self.einst.get("hilfe_gesehen"):      # beim allerersten Start Kurzanleitung zeigen
            self.einst["hilfe_gesehen"] = True
            speichere_json(EINSTELLUNGEN, self.einst)
            self.root.after(700, self.hilfe.zeigen)

    # ================================================================== Aufbau
    def _stil(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("Balken.Horizontal.TProgressbar", troughcolor=FELD, background=AKZENT, thickness=10,
                    bordercolor=FELD, lightcolor=AKZENT_HELL, darkcolor=AKZENT)
        s.configure("TCombobox", fieldbackground=FELD, background=KNOPF, foreground=TEXT, arrowcolor=TEXT,
                    bordercolor=RAND, lightcolor=FELD, darkcolor=FELD, padding=4)
        s.map("TCombobox", fieldbackground=[("readonly", FELD)], foreground=[("readonly", TEXT)],
              selectbackground=[("readonly", FELD)], selectforeground=[("readonly", TEXT)],
              background=[("active", KNOPF_HOVER)], bordercolor=[("focus", AKZENT)])
        s.configure("Duenn.Vertical.TScrollbar", troughcolor=KARTE, background=RAND, bordercolor=KARTE,
                    lightcolor=RAND, darkcolor=RAND, arrowcolor=GRAU, gripcount=0)
        self.root.option_add("*TCombobox*Listbox.background", FELD)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", AKZENT)
        self.root.option_add("*TCombobox*Listbox.selectForeground", "white")
        self.root.option_add("*TCombobox*Listbox.font", (SCHRIFT, 11))

    def _knopf(self, eltern, text, befehl, haupt=False, **kw):
        normal, drueber = (AKZENT, AKZENT_HELL) if haupt else (KNOPF, KNOPF_HOVER)
        opt = dict(font=(SCHRIFT, 10), bg=normal, fg="white" if haupt else TEXT, activebackground=drueber,
                   activeforeground="white" if haupt else TEXT, disabledforeground="#77708a",
                   relief="flat", bd=0, highlightthickness=0, cursor="hand2", padx=12, pady=5)
        opt.update(kw)
        k = tk.Button(eltern, text=text, command=befehl, **opt)
        ui.hover(k, opt["bg"], drueber)
        return k

    def _label(self, eltern, text, bg=KARTE, **kw):
        opt = dict(bg=bg, fg=TEXT, font=(SCHRIFT, 10))
        opt.update(kw)
        return tk.Label(eltern, text=text, **opt)

    def _eingabe(self, eltern, var):
        return tk.Entry(eltern, textvariable=var, font=(SCHRIFT, 11), bg=FELD, fg=TEXT, insertbackground=TEXT,
                        relief="flat", highlightthickness=1, highlightbackground=RAND, highlightcolor=AKZENT)

    def _baue_oberflaeche(self):
        # ---------------- Kopf: Banner mit Logo und „?“
        self.kopf = tk.Canvas(self.root, height=ui.KOPF_H, bg=DUNKEL, highlightthickness=0)
        self.kopf.pack(fill="x")
        self.kopf.bind("<Configure>", self._kopf_neu)

        haupt = self._haupt = tk.Frame(self.root, bg=DUNKEL)
        haupt.pack(fill="both", expand=True, padx=18, pady=(14, 0))

        # ---------------- links: Mix + Vorschau
        links = tk.Frame(haupt, bg=DUNKEL)
        links.pack(side="left", fill="y")

        aussen, innen = ui.karte(links, T("Dein Mix"), "🎵")
        aussen.pack(fill="x")
        self.ablage = tk.Canvas(innen, height=64, bg=KARTE, highlightthickness=0, cursor="hand2")
        self.ablage.pack(fill="x")
        self.ablage.bind("<Configure>", lambda e: self._ablage_zeichnen())
        self.ablage.bind("<Button-1>", lambda e: self._audio_waehlen())
        self.ablage.bind("<Enter>", lambda e: self._ablage_hell(True))
        self.ablage.bind("<Leave>", lambda e: self._ablage_hell(False))
        self._ablage_text = T("Mix hierher ziehen – oder klicken")
        self._ablage_unter = "WAV · MP3 · FLAC · AIFF · M4A · OGG"
        self._ablage_an = False
        self.takt_label = self._label(innen, T("Ohne Mix rechnet die Vorschau mit 145 BPM."), fg=GRAU, anchor="w",
                                      font=(SCHRIFT, 9))
        self.takt_label.pack(fill="x", pady=(6, 0))

        aussen, innen = ui.karte(links, T("Vorschau"), "🖼")
        aussen.pack(fill="both", expand=True, pady=(12, 0))
        raster = tk.Frame(innen, bg=KARTE)
        raster.pack()
        self._leer = ImageTk.PhotoImage(Image.new("RGB", (TW, TH), (10, 8, 14)))
        for i in range(4):
            zelle = tk.Frame(raster, bg=KARTE)
            zelle.grid(row=i // 2, column=i % 2, padx=4, pady=3)
            bild = tk.Label(zelle, image=self._leer, bg="#000000", cursor="hand2", bd=0,
                            highlightthickness=2, highlightbackground=RAND)
            bild.pack()
            bild.bind("<Button-1>", lambda e, n=i: self._gross_zeigen(n))
            bild.bind("<Enter>", lambda e, b=bild: b.config(highlightbackground=AKZENT))
            bild.bind("<Leave>", lambda e, b=bild: b.config(highlightbackground=RAND))
            name = self._label(zelle, "", fg=GRAU, font=(SCHRIFT, 9))
            name.pack(anchor="w")
            self.kacheln.append((bild, name))
        self.vorschau_status = self._label(innen, "", fg=GRAU, font=(SCHRIFT, 9), anchor="w")
        self.vorschau_status.pack(fill="x", pady=(2, 0))
        zeile = tk.Frame(innen, bg=KARTE)
        zeile.pack(fill="x", pady=(6, 0))
        self._knopf(zeile, T("🖼  Vorschau neu"), self._vorschau_starten).pack(side="left")
        self.probe_knopf = self._knopf(zeile, T("▶  Probe-Clip (8 s mit Ton)"), self._probe)
        self.probe_knopf.pack(side="left", padx=8)
        self._label(zeile, T("Klick auf ein Bild = groß"), fg=GRAU, font=(SCHRIFT, 9)).pack(side="right")

        # ---------------- rechts: Look, Text, Regler
        rechts = tk.Frame(haupt, bg=DUNKEL)
        rechts.pack(side="left", fill="both", expand=True, padx=(16, 0))

        aussen, innen = ui.karte(rechts, "Look", "✨")
        aussen.pack(fill="x")
        z = tk.Frame(innen, bg=KARTE)
        z.pack(fill="x")
        self.look_var = tk.StringVar()                 # Ordnername des Looks (intern)
        self.look_anzeige = tk.StringVar()             # was im Menü steht (übersetzt)
        self._anzeige_zu_look = {self._look_name(n): n for n in self.looks}
        box = ttk.Combobox(z, textvariable=self.look_anzeige, values=list(self._anzeige_zu_look), state="readonly",
                           font=(SCHRIFT, 12), width=20)
        box.pack(side="left")
        box.bind("<<ComboboxSelected>>",
                 lambda e: (self.look_var.set(self._anzeige_zu_look[self.look_anzeige.get()]), self._look_gewechselt()))
        self.look_var.trace_add("write", lambda *_: self.look_anzeige.set(self._look_name(self.look_var.get())))
        self._knopf(z, "📁", lambda: oeffne(bauen.LOOKS), padx=8).pack(side="left", padx=(8, 0))
        self._knopf(z, T("＋ Neuer Look"), self._anleitung).pack(side="left", padx=8)
        z = tk.Frame(innen, bg=KARTE)
        z.pack(fill="x", pady=(8, 0))
        self._label(z, T("Voreinstellung"), fg=GRAU).pack(side="left")
        self.preset_var = tk.StringVar()
        self.preset_box = ttk.Combobox(z, textvariable=self.preset_var, state="readonly", width=22,
                                       font=(SCHRIFT, 10), values=sorted(self.einst["voreinstellungen"]))
        self.preset_box.pack(side="left", padx=(8, 0))
        self.preset_box.bind("<<ComboboxSelected>>", lambda e: self._preset_laden(self.preset_var.get()))
        self._knopf(z, T("💾  Speichern"), self._preset_speichern, pady=3).pack(side="left", padx=(8, 0))
        self._knopf(z, "🗑", self._preset_loeschen, padx=8, pady=3).pack(side="left", padx=(6, 0))
        self.look_info = self._label(innen, "", fg=GRAU, font=(SCHRIFT, 9), anchor="w")
        self.look_info.pack(fill="x", pady=(6, 0))

        aussen, innen = ui.karte(rechts, T("Text im Video"), "✏")
        aussen.pack(fill="x", pady=(12, 0))
        self.text_vars = {}
        heute = sprache.datum(datetime.date.today())
        gespeichert = self.einst.get("text", {})
        innen.columnconfigure(1, weight=3)
        innen.columnconfigure(3, weight=2)
        felder = (("TITLE", T("Titel"), "", 0, 1, 3), ("SUB", T("Untertitel"), "", 1, 1, 3),
                  ("ARTIST", T("DJ-Name"), "dj funghi", 2, 1, 1), ("DATE", T("Datum"), heute, 2, 3, 1))
        for key, name, standard, reihe, spalte, breite in felder:
            self._label(innen, name, anchor="w", fg=GRAU).grid(row=reihe, column=spalte - 1, sticky="w",
                                                                padx=(0 if spalte == 1 else 12, 8), pady=3)
            var = tk.StringVar(value=gespeichert.get(key, standard))
            if key == "DATE" and not gespeichert:
                var.set(heute)
            self.text_vars[key] = var
            self._eingabe(innen, var).grid(row=reihe, column=spalte, columnspan=breite, sticky="ew", ipady=4, pady=3)
            var.trace_add("write", lambda *_: self._geaendert())
        self._label(innen, T("DJ-Name steht unten links, Datum unten rechts. Leer lassen = wird nicht angezeigt."),
                    fg=GRAU, font=(SCHRIFT, 8), anchor="w").grid(row=3, column=0, columnspan=4, sticky="w", pady=(2, 0))

        aussen, innen = ui.karte(rechts, T("Feinschliff"), "🎚")
        aussen.pack(fill="both", expand=True, pady=(12, 0))
        # scrollbarer Bereich, falls ein Look viele Regler hat
        self.regler_canvas = tk.Canvas(innen, bg=KARTE, highlightthickness=0)
        self.regler_scroll = ttk.Scrollbar(innen, orient="vertical", command=self.regler_canvas.yview,
                                           style="Duenn.Vertical.TScrollbar")
        self.regler_canvas.configure(yscrollcommand=self.regler_scroll.set)
        self.regler_canvas.pack(side="left", fill="both", expand=True)
        self.regler_rahmen = tk.Frame(self.regler_canvas, bg=KARTE)
        self._regler_fenster = self.regler_canvas.create_window(0, 0, window=self.regler_rahmen, anchor="nw")
        self.regler_rahmen.bind("<Configure>", lambda e: self._regler_groesse())
        self.regler_canvas.bind("<Configure>", lambda e: self._regler_groesse())
        self.regler_canvas.bind("<Enter>", lambda e: self.root.bind_all("<MouseWheel>", self._rad))
        self.regler_canvas.bind("<Leave>", lambda e: self.root.unbind_all("<MouseWheel>"))

        # ---------------- unten: Video bauen
        aussen, innen = ui.karte(self.root, T("Video bauen"), "🎬")
        aussen.pack(side="bottom", fill="x", padx=18, pady=(12, 16), before=self._haupt)
        # Zeile 1: Extras zum An-/Ausschalten
        z = tk.Frame(innen, bg=KARTE)
        z.pack(fill="x", pady=(0, 8))
        self.extra_vars = {}
        for key, text in (("tracks_an", T("Tracknamen")), ("intro_outro", T("Intro & Abspann")),
                          ("reaktion_an", T("Musik-Reaktion")), ("mehrere_an", T("Mehrere Looks"))):
            var = tk.BooleanVar(value=bool(self.extras[key]))
            self.extra_vars[key] = var
            ui.Schalter(z, text, var, self._extras_gekippt).pack(side="left", padx=(0, 18))
        self._knopf(z, T("⚙  Extras …"), self._extras_fenster, pady=3).pack(side="right")
        self.hk_knopf = self._knopf(z, T("📱  Hochkant-Clip"), self._hochkant, pady=3)
        self.hk_knopf.pack(side="right", padx=(0, 8))
        self.tracks_knopf = self._knopf(z, T("📝  Tracklist"), self._tracklist_fenster, pady=3)
        self.tracks_knopf.pack(side="right", padx=(0, 8))
        # Zeile 2: bauen
        z = tk.Frame(innen, bg=KARTE)
        z.pack(fill="x")
        self._label(z, T("Qualität"), fg=GRAU).pack(side="left")
        self.qual_var = tk.StringVar(value=self.einst.get("qualitaet", "1080p"))
        q = ttk.Combobox(z, textvariable=self.qual_var, values=["1080p", "720p"], state="readonly", width=7,
                         font=(SCHRIFT, 10))
        q.pack(side="left", padx=(8, 16))
        q.bind("<<ComboboxSelected>>", lambda e: self._geaendert())
        self.start_knopf = self._knopf(z, T("🎬  Video bauen"), self._start, haupt=True,
                                       font=(SCHRIFT, 13, "bold"), padx=28, pady=7)
        self.start_knopf.pack(side="left")
        self._knopf(z, T("📂  Ordner „fertig“"), self._ordner_oeffnen).pack(side="right")
        self.abbruch_knopf = self._knopf(z, T("■  Abbrechen"), self._abbrechen)
        mitte = tk.Frame(z, bg=KARTE)
        mitte.pack(side="left", fill="x", expand=True, padx=16)
        self.balken = ttk.Progressbar(mitte, style="Balken.Horizontal.TProgressbar", maximum=1000)
        self.balken.pack(fill="x", pady=(4, 3))
        self.status = tk.StringVar(value=T("Zieh deinen Mix ins Fenster."))
        tk.Label(mitte, textvariable=self.status, bg=KARTE, fg=GRAU, font=(SCHRIFT, 10), anchor="w",
                 justify="left").pack(fill="x")

    # ---------------------------------------------------------------- Kopf & Ablage
    def _kopf_neu(self, e=None):
        if self._banner_job:
            self.root.after_cancel(self._banner_job)
        self._banner_job = self.root.after(60, self._kopf_zeichnen)

    def _kopf_zeichnen(self):
        self._banner_job = None
        w = self.kopf.winfo_width()
        if w < 50:
            return
        c = self.kopf
        if w != self._banner_breite:
            self._banner_breite = w
            bild, self._logo_ende = ui.banner(w, ui.KOPF_H)
            self._banner_foto = ImageTk.PhotoImage(bild)
        c.delete("all")
        c.create_image(0, 0, image=self._banner_foto, anchor="nw")
        # „powered by funghobooks.com“ rechts neben dem Logo, auf Höhe von „Mix Studio“
        px, py = self._logo_ende + 18, ui.KOPF_H - 22
        c.create_text(px, py - 22, text="powered by", anchor="sw", fill=GRAU, font=(SCHRIFT, 10, "italic"))
        c.create_text(px, py, text="funghobooks.com", anchor="sw", fill="#ffc94a", font=(SCHRIFT, 13, "bold"),
                      tags="web")
        c.tag_bind("web", "<Button-1>", lambda e: __import__("webbrowser").open("https://funghobooks.com"))
        c.tag_bind("web", "<Enter>", lambda e: c.config(cursor="hand2"))
        c.tag_bind("web", "<Leave>", lambda e: c.config(cursor=""))
        x, y = w - 40, ui.KOPF_H // 2
        # Sprachschalter DE | EN links neben dem „?“
        sx = x - 40
        for kurz in ("EN", "DE"):
            an = sprache.SPRACHE == kurz.lower()
            c.create_rectangle(sx - 34, y - 13, sx, y + 13, fill=AKZENT if an else FELD, outline=AKZENT if an else RAND,
                               tags=("sprache", f"sp_{kurz}"))
            c.create_text(sx - 17, y, text=kurz, fill="white" if an else GRAU, font=(SCHRIFT, 9, "bold"),
                          tags=("sprache", f"sp_{kurz}"))
            c.tag_bind(f"sp_{kurz}", "<Button-1>", lambda e, k=kurz.lower(): self._sprache_wechseln(k))
            sx -= 36
        c.tag_bind("sprache", "<Enter>", lambda e: c.config(cursor="hand2"))
        c.tag_bind("sprache", "<Leave>", lambda e: c.config(cursor=""))
        c.create_text(sx - 14, y, text=T("Mix rein  ·  Look wählen  ·  Video raus"), anchor="e", fill=GRAU,
                      font=(SCHRIFT, 10))
        c.create_oval(x - 17, y - 17, x + 17, y + 17, fill=FELD, outline=AKZENT, width=2, tags=("hilfe", "kreis"))
        c.create_text(x, y, text="?", fill=TEXT, font=(SCHRIFT, 15, "bold"), tags="hilfe")
        c.tag_bind("hilfe", "<Button-1>", self.hilfe.zeigen)
        c.tag_bind("hilfe", "<Enter>", lambda e: (c.itemconfig("kreis", fill=AKZENT), c.config(cursor="hand2")))
        c.tag_bind("hilfe", "<Leave>", lambda e: (c.itemconfig("kreis", fill=FELD), c.config(cursor="")))

    def _ablage_zeichnen(self):
        c = self.ablage
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        farbe = AKZENT if self._ablage_an else "#4a4360"
        fuell = "#2a1f30" if self._ablage_an else FELD
        r, x0, y0, x1, y1 = 10, 2, 2, w - 3, h - 3
        pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1,
               x0, y1 - r, x0, y0 + r, x0, y0]
        c.create_polygon(pts, smooth=True, fill=fuell, outline=farbe, width=2, dash=(6, 4))
        c.create_text(28, h / 2, text="⬇", fill=AKZENT if self._ablage_an else AKZENT_HELL, font=(SCHRIFT, 20))
        c.create_text(56, h / 2 - 9, text=self._ablage_text, anchor="w", fill=TEXT, font=(SCHRIFT, 11, "bold"))
        c.create_text(56, h / 2 + 11, text=self._ablage_unter, anchor="w", fill=GRAU, font=(SCHRIFT, 9))

    def _ablage_hell(self, an, ereignis=None):
        self._ablage_an = an
        self._ablage_zeichnen()
        return ereignis.action if ereignis is not None else None

    def _ablage_setzen(self, oben, unten):
        self._ablage_text, self._ablage_unter = oben, unten
        self._ablage_zeichnen()

    def _regler_groesse(self):
        c = self.regler_canvas
        c.itemconfigure(self._regler_fenster, width=c.winfo_width())
        c.configure(scrollregion=c.bbox("all"))
        zu_hoch = self.regler_rahmen.winfo_reqheight() > c.winfo_height() + 2
        if zu_hoch and not self.regler_scroll.winfo_ismapped():
            self.regler_scroll.pack(side="right", fill="y")
        elif not zu_hoch and self.regler_scroll.winfo_ismapped():
            self.regler_scroll.pack_forget()
            c.yview_moveto(0)

    def _rad(self, e):
        if self.regler_scroll.winfo_ismapped():
            self.regler_canvas.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")

    # ================================================================== Looks & Regler
    def _look_ordner(self):
        return self.looks[self.look_var.get()]

    def _look_gewechselt(self):
        name = self.look_var.get()
        self.einst["look"] = name
        self.look_info.config(text=T("Look wird geladen …"))

        def hole():
            try:
                info = bauen.look_info(self.looks[name], self._werte(nur_text=True))
                self.root.after(0, self._zeige_regler, name, info)
            except Exception as fehler:
                self.root.after(0, messagebox.showerror, APP_NAME, str(fehler))
        threading.Thread(target=hole, daemon=True).start()

    def _zeige_regler(self, name, info):
        self.infos[name] = info
        for w in self.regler_rahmen.winfo_children():
            w.destroy()
        self.regler_vars = {}
        gespeichert = self.einst["werte"].get(name, {})
        self.regler_rahmen.columnconfigure(1, weight=1)
        for reihe, r in enumerate(info["regler"]):
            key = r["key"]
            self._label(self.regler_rahmen, sprache.regler_label(r), anchor="w").grid(
                row=reihe, column=0, sticky="w", padx=(0, 12), pady=2)
            zelle = tk.Frame(self.regler_rahmen, bg=KARTE)
            zelle.grid(row=reihe, column=1, sticky="ew", pady=2)
            wert = gespeichert.get(key, r.get("default"))
            if "choices" in r:
                var = tk.StringVar(value=wert if wert in r["choices"] else r["default"])   # interner Wert
                anzeige = sprache.regler_auswahl(r)                                     # {intern: angezeigt}
                zurueck = {a: i for i, a in anzeige.items()}
                avar = tk.StringVar(value=anzeige.get(var.get(), var.get()))
                cb = ttk.Combobox(zelle, textvariable=avar, values=list(anzeige.values()), state="readonly",
                                  width=18, font=(SCHRIFT, 10))
                cb.pack(side="left")
                cb.bind("<<ComboboxSelected>>",
                        lambda e, v=var, a=avar, z=zurueck: (v.set(z[a.get()]), self._geaendert()))
                var.trace_add("write", lambda *_, v=var, a=avar, an=anzeige: a.set(an.get(v.get(), v.get())))
            elif r.get("wuerfel"):
                var = tk.IntVar(value=int(wert))
                tk.Spinbox(zelle, from_=r["min"], to=r["max"], textvariable=var, width=8, font=(SCHRIFT, 10),
                           bg=FELD, fg=TEXT, buttonbackground=KNOPF, relief="flat", insertbackground=TEXT,
                           highlightthickness=1, highlightbackground=RAND, highlightcolor=AKZENT,
                           command=self._geaendert).pack(side="left", ipady=2)
                self._knopf(zelle, T("🎲  würfeln"),
                            lambda v=var, a=r["min"], b=r["max"]: (v.set(random.randint(a, b)), self._geaendert()),
                            pady=2).pack(side="left", padx=8)
                var.trace_add("write", lambda *_: self._geaendert())
            else:
                schritt = r.get("step", 1)
                var = tk.DoubleVar(value=float(wert)) if isinstance(schritt, float) else tk.IntVar(value=int(wert))
                ui.Schieber(zelle, r["min"], r["max"], schritt, var, self._geaendert).pack(fill="x", expand=True)
            self.regler_vars[key] = var
        zeile = tk.Frame(self.regler_rahmen, bg=KARTE)
        zeile.grid(row=len(info["regler"]), column=0, columnspan=2, sticky="w", pady=(8, 0))
        self._knopf(zeile, T("↺  Standardwerte"), self._standard).pack(side="left")
        self.regler_canvas.yview_moveto(0)
        self._zeige_look_info()
        self._vorschau_starten()

    def _zeige_look_info(self):
        info = self.infos.get(self.look_var.get())
        if not info:
            return
        if info["beat_sync"]:
            text = T("●  Tanzt im Takt deines Mixes.")
            if self.takt:
                text += T("   Loop: {takte} Takte = {sek} s", takte=self.takt["bars"], sek=f"{self.takt['loop'] / 30:.0f}")
        else:
            text = T("●  Ruhiger Loop, nicht taktgebunden.")
        self.look_info.config(text=text)

    def _standard(self):
        info = self.infos.get(self.look_var.get())
        for r in info["regler"]:
            self.regler_vars[r["key"]].set(r["default"])
        self._geaendert()

    def _werte(self, nur_text=False):
        w = {k: v.get().strip() for k, v in self.text_vars.items()}
        if self.takt:
            w.update(BPM=self.takt["bpm"], BARS=self.takt["bars"], OFFSET=self.takt["offset"])
        if not nur_text:
            for k, v in self.regler_vars.items():
                try:
                    w[k] = v.get()
                except tk.TclError:
                    pass
        return w

    def _geaendert(self):
        if not self.regler_vars:
            return
        name = self.look_var.get()
        werte = {}
        for k, v in self.regler_vars.items():
            try:
                werte[k] = v.get()
            except tk.TclError:
                return
        self.einst["werte"][name] = werte
        self.einst["text"] = {k: v.get() for k, v in self.text_vars.items()}
        self.einst["qualitaet"] = self.qual_var.get()
        speichere_json(EINSTELLUNGEN, self.einst)
        if self._vorschau_job:
            self.root.after_cancel(self._vorschau_job)
        self._vorschau_job = self.root.after(1200, self._vorschau_starten)

    # ================================================================== Vorschau
    def _vorschau_starten(self):
        self._vorschau_job = None
        if self.laeuft or not self.regler_vars:
            return
        self.vorschau_abbruch.set()                 # laufende Vorschau abbrechen
        self.vorschau_abbruch = threading.Event()
        self.vorschau_nr += 1
        nr, abbruch = self.vorschau_nr, self.vorschau_abbruch
        look, werte = self._look_ordner(), self._werte()
        ziel = ARBEIT / f"vorschau_{nr % 2}"
        self.vorschau_status.config(text=T("Vorschau wird gerechnet … (neues Muster: ca. 15 s)"))

        def arbeite():
            try:
                erg = bauen.vorschau(look, werte, ziel,
                                     lambda i: self.root.after(0, self.vorschau_status.config,
                                                               {"text": T("Vorschau: Bild {i} von 4 …", i=i)}), abbruch)
                if nr == self.vorschau_nr:
                    self.root.after(0, self._zeige_vorschau, erg)
            except InterruptedError:
                pass
            except Exception as fehler:
                if nr == self.vorschau_nr:
                    self.root.after(0, self.vorschau_status.config, {"text": T("Vorschau-Fehler, siehe Meldung.")})
                    self.root.after(0, messagebox.showerror, APP_NAME, str(fehler))
        threading.Thread(target=arbeite, daemon=True).start()

    def _zeige_vorschau(self, erg):
        self.vorschau_pfade = [p for _, p in erg]
        self._fotos = []
        for i, (bild, name) in enumerate(self.kacheln):
            if i < len(erg):
                foto = ImageTk.PhotoImage(Image.open(erg[i][1]).resize((TW, TH), Image.LANCZOS))
                self._fotos.append(foto)
                bild.config(image=foto)
                name.config(text=look_wort(erg[i][0]))
            else:
                bild.config(image=self._leer)
                name.config(text="")
        self.vorschau_status.config(text=T("✓  Vorschau aktuell."))

    def _gross_zeigen(self, n):
        if n >= len(self.vorschau_pfade):
            return
        top = tk.Toplevel(self.root, bg="#000000")
        top.title(f"{APP_NAME} – {self.kacheln[n][1].cget('text')}")
        if self.root._icon:
            top.iconphoto(False, self.root._icon)
        bild = Image.open(self.vorschau_pfade[n])
        sw = min(1600, self.root.winfo_screenwidth() - 80)
        bild = bild.resize((sw, int(sw * 9 / 16)), Image.LANCZOS)
        foto = ImageTk.PhotoImage(bild)
        lbl = tk.Label(top, image=foto, bg="#000000", cursor="hand2")
        lbl.image = foto
        lbl.pack()
        lbl.bind("<Button-1>", lambda e: top.destroy())
        top.bind("<Escape>", lambda e: top.destroy())

    def _probe(self):
        if self.laeuft:
            return
        self._sperren(True, T("⏳  Probe-Clip …"))
        look, werte = self._look_ordner(), self._werte()

        def arbeite():
            try:
                info = bauen.look_info(look, werte)
                loop = info["loop"]
                # Stelle im Mix: 10 Minuten rein (oder Mitte bei kurzen Mixen)
                ab = min(600.0, self.takt["dauer"] / 2) if self.takt else 0.0
                start = int(round(ab * 30)) % loop
                teil = ARBEIT / "probe_bild.mp4"
                bauen.render_loop(look, werte, 240, teil,
                                  lambda a, b: self.root.after(0, self._fortschritt, a / b,
                                                               T("Probe-Clip: Bild {a} von {b}", a=a, b=b)),
                                  self.abbruch, lambda t: self.root.after(0, self.status.set, t), start=start)
                ziel = ARBEIT / "Probe-Clip.mp4"
                bauen.probe_clip(teil, str(self.audio) if self.audio else None, ab, 8.0, ziel, self.abbruch)
                self.root.after(0, self._fertig_probe, ziel, ab)
            except InterruptedError:
                self.root.after(0, self._fertig, None, ABGEBROCHEN)
            except Exception as fehler:
                self.root.after(0, self._fertig, None, str(fehler))
        threading.Thread(target=arbeite, daemon=True).start()

    def _fertig_probe(self, ziel, ab):
        self._sperren(False)
        self.balken["value"] = 0
        self.status.set(T("Probe-Clip ab {zeit} im Mix spielt im Video-Player.", zeit=zeit_text(ab)))
        oeffne(ziel)

    # ================================================================== Mix
    def _drop(self, ereignis):
        self._ablage_hell(False)
        for pfad in (Path(p) for p in self.root.tk.splitlist(ereignis.data)):
            if pfad.suffix.lower() in AUDIO_ENDUNGEN:
                self._setze_audio(pfad)
                return ereignis.action
        messagebox.showinfo(APP_NAME, T("Bitte eine Audiodatei reinziehen (WAV, MP3, FLAC, AIFF)."))
        return ereignis.action

    def _audio_waehlen(self):
        if self.laeuft:
            return
        pfad = filedialog.askopenfilename(title=T("Mix wählen"), initialdir=self.einst.get("audio_ordner", ""),
                                          filetypes=[("Audio", "*.wav *.mp3 *.flac *.aif *.aiff *.m4a *.ogg"),
                                                     (T("Alle Dateien"), "*.*")])
        if pfad:
            self._setze_audio(Path(pfad))

    def _setze_audio(self, pfad):
        if self.laeuft:
            return
        self.audio, self.takt = pfad, None
        self.einst["audio_ordner"] = str(pfad.parent)
        self._ablage_setzen(pfad.name, T("Takt wird analysiert …  (anderen Mix? einfach drüberziehen)"))
        if not self.text_vars["TITLE"].get().strip() or self.einst.get("titel_aus_datei", True):
            self.text_vars["TITLE"].set(pfad.stem.upper())
        schluessel = f"{pfad}|{pfad.stat().st_size}|{int(pfad.stat().st_mtime)}"
        self.takt_schluessel = schluessel
        self._tracks_fuer_mix()
        cache = lade_json(TAKT_CACHE, {})
        if schluessel in cache:
            self._takt_fertig(cache[schluessel])
            return
        self.takt_label.config(text=T("Takt wird analysiert … (ca. 20 s)"))

        def arbeite():
            try:
                erg = takt.analysiere(pfad, meldung=lambda t: self.root.after(0, self.takt_label.config,
                                                                              {"text": T("Takt-Analyse: ") + t}))
                cache = lade_json(TAKT_CACHE, {})
                cache[schluessel] = erg
                speichere_json(TAKT_CACHE, cache)
                self.root.after(0, self._takt_fertig, erg)
            except Exception as fehler:
                self.root.after(0, self.takt_label.config, {"text": T("Takt-Analyse fehlgeschlagen: {fehler}", fehler=fehler)})
        threading.Thread(target=arbeite, daemon=True).start()

    def _takt_fertig(self, erg):
        self.takt = erg
        self._ablage_setzen(self.audio.name, T("Länge {zeit}  ·  anderen Mix? einfach drüberziehen",
                                              zeit=zeit_text(erg["dauer"])))
        guete = T("sehr sauber") if erg["treffer"] > 0.75 else "ok" if erg["treffer"] > 0.5 else T("unruhig (Tempowechsel?)")
        self.takt_label.config(text=T("♪  {bpm} BPM  ·  Takt {guete} ({anteil} der Kicks im Raster)",
                                      bpm=f"{erg['bpm']:.2f}", guete=guete, anteil=f"{erg['treffer']:.0%}"),
                               fg=AKZENT2)
        self._zeige_look_info()
        self.status.set(T("Bereit. Look einstellen und „Video bauen“ klicken."))
        self._vorschau_starten()

    # ================================================================== Bauen
    def _sperren(self, an, text=None):
        self.laeuft = an
        self.abbruch.clear()
        self.start_knopf.config(state="disabled" if an else "normal",
                                text=(text or T("⏳  Baue Video …")) if an else T("🎬  Video bauen"),
                                bg=KNOPF if an else AKZENT)
        self.probe_knopf.config(state="disabled" if an else "normal")
        self.hk_knopf.config(state="disabled" if an else "normal")
        if an:
            self.abbruch_knopf.pack(side="right", padx=(0, 8))
            self.startzeit = time.time()
            self.balken["value"] = 0
        else:
            self.abbruch_knopf.pack_forget()

    def _start(self):
        if self.laeuft:
            return
        if not self.audio:
            messagebox.showinfo(APP_NAME, T("Erst deinen Mix reinziehen."))
            return
        ex = self._extras_jetzt()
        looks = self._look_liste(ex)
        info = self.infos.get(self.look_var.get())
        if ((info and info["beat_sync"]) or len(looks) > 1 or ex["reaktion_an"]) and not self.takt:
            messagebox.showinfo(APP_NAME, T("Die Takt-Analyse läuft noch. Einen Moment …"))
            return
        if ex["mehrere_an"] and len(looks) < 2:
            if not messagebox.askyesno(APP_NAME, T("„Mehrere Looks“ ist an, aber unter ⚙ Extras ist noch kein weiterer "
                                                   "Look ausgewählt.\n\nTrotzdem nur mit diesem einen Look bauen?")):
                return
        werte = self._werte()
        FERTIG.mkdir(exist_ok=True)
        ARBEIT.mkdir(exist_ok=True)
        ziel = FERTIG / f"{self._dateiname(werte)}.mp4"
        if ziel.exists() and not messagebox.askyesno(APP_NAME, T("„{name}“ gibt es schon.\nÜberschreiben?", name=ziel.name)):
            return
        self.vorschau_abbruch.set()
        self._sperren(True)
        auftrag = dict(looks=looks, werte=werte, audio=self.audio, ziel=ziel, qualitaet=self.qual_var.get(), ex=ex,
                       tracks=list(self.tracks), takt=dict(self.takt) if self.takt else None,
                       schluessel=self.takt_schluessel or str(self.audio))
        threading.Thread(target=self._arbeite, args=(auftrag,), daemon=True).start()

    def _dateiname(self, werte):
        kuenstler = werte.get("ARTIST", "").strip()
        titel = werte.get("TITLE") or self.audio.stem
        return sicherer_name(f"{titel} - {kuenstler}" if kuenstler else titel)

    def _look_liste(self, ex):
        """Hauptlook zuerst, dann die unter Extras gewählten (nur wenn „Mehrere Looks“ an ist)."""
        haupt = self.look_var.get()
        if not ex["mehrere_an"]:
            return [haupt]
        return [haupt] + [n for n in ex["looks"] if n in self.looks and n != haupt]

    def _werte_fuer(self, name, werte_haupt):
        """Werte für einen Look: Texte und Takt vom Hauptlook, Regler = zuletzt bei diesem Look eingestellt."""
        if name == self.look_var.get():
            return dict(werte_haupt)
        w = {k: werte_haupt[k] for k in ("TITLE", "SUB", "ARTIST", "DATE", "BPM", "BARS", "OFFSET") if k in werte_haupt}
        w.update(self.einst["werte"].get(name, {}))
        return w

    def _arbeite(self, a):
        ziel, ex, looks = a["ziel"], a["ex"], a["looks"]
        loop_ziel = ziel.with_name(ziel.stem + " (Loop).mp4")
        mehrere = len(looks) > 1
        mit_montage = mehrere or ex["intro_outro"] or ex["reaktion_an"] or (ex["tracks_an"] and bool(a["tracks"]))
        # Anteile am Fortschrittsbalken: Loops malen / Loop kodieren / Video zusammenbauen / Thumbnail
        g_render, g_kod, g_end = (0.60, 0.07, 0.30) if mit_montage else (0.74, 0.12, 0.11)
        masters, hinweise = [], []
        self._hinweis = ""

        def zeige(anteil, text):
            self.root.after(0, self._fortschritt, anteil, text)
        try:
            dauer = (a["takt"]["dauer"] if a["takt"] else bauen.audio_laenge(a["audio"])) - 0.05
            basis, takt_loop, haupt_loop, loop_infos = 0.0, None, None, {}
            for i, name in enumerate(looks):
                werte = self._werte_fuer(name, a["werte"])
                ordner = self.looks[name]
                info = bauen.look_info(ordner, werte)
                loop = info["loop"]
                haupt_loop = haupt_loop or loop
                if info["beat_sync"]:
                    takt_loop = takt_loop or loop
                master = ARBEIT / f"loop_master_{i}.mp4"
                masters.append(master)
                anteil = g_render / len(looks)
                nr = f" {i + 1}/{len(looks)} „{self._look_name(name)}“" if mehrere else ""
                bauen.render_loop(ordner, werte, loop, master,
                                  lambda x, y, b=basis, an=anteil, nr=nr: zeige(
                                      b + an * x / y, T("Schritt 1 von 4: Loop{nr} malen – Bild {x} von {y} "
                                                        "({sek} s Loop)", nr=nr, x=x, y=y, sek=f"{y / 30:.0f}")),
                                  self.abbruch, lambda t: self.root.after(0, self.status.set, t))
                loop_infos[name] = (str(master), loop / 30)
                basis += anteil
            bauen.kodieren(masters[0], loop_ziel, a["qualitaet"], self.abbruch,
                           lambda x: zeige(g_render + g_kod * x, T("Schritt 2 von 4: Loop kodieren – {p} %", p=f"{x * 100:.0f}")),
                           haupt_loop / 30)
            basis = g_render + g_kod
            if mit_montage:
                e = None
                if ex["reaktion_an"]:
                    self.root.after(0, self.status.set, T("Lautstärke-Verlauf des Mixes wird gemessen …"))
                    e = extras.energie(a["audio"], a["schluessel"])
                abschnitte = extras.look_abschnitte(looks, dauer, ex["intervall"], takt_loop or haupt_loop)
                opt = dict(intro=ex["intro_outro"], outro=ex["intro_outro"], outro_text=self._text_oder_standard(ex, "outro_text"),
                           logo=ex["logo"] or None, tracks=a["tracks"], tracks_an=ex["tracks_an"],
                           reaktion=ex["reaktion"] / 100 if ex["reaktion_an"] else 0, energie=e, werte=a["werte"],
                           qualitaet=a["qualitaet"], kodierer=ex["kodierer"])
                enc = extras.gpu_kodierer() if ex["kodierer"] == "auto" else None
                womit = T(extras.GPU_NAMEN.get(enc, "Prozessor"))
                extras.montage(abschnitte, loop_infos, a["audio"], dauer, ziel, opt, self.abbruch,
                               lambda x: zeige(basis + g_end * x,
                                               T("Schritt 3 von 4: Video zusammenbauen ({womit}) – {p} %",
                                                 womit=womit, p=f"{x * 100:.0f}")))
            else:
                bauen.mix_drunter(loop_ziel, a["audio"], ziel, dauer, self.abbruch,
                                  lambda x: zeige(basis + g_end * x, T("Schritt 3 von 4: Mix drunterlegen – {p} %", p=f"{x * 100:.0f}")))
            zeige(basis + g_end, T("Schritt 4 von 4: Thumbnail und YouTube-Beschreibung …"))
            self._thumbnail_bauen(looks[0], a["werte"], ex["logo"], ziel.with_name(ziel.stem + " (Thumbnail).jpg"),
                                  loop_ziel)
            text, warnung = extras.beschreibung(a["werte"], a["tracks"], dauer)
            ziel.with_name(ziel.stem + T(" (YouTube-Beschreibung)") + ".txt").write_text(text, encoding="utf-8")
            if warnung and a["tracks"]:
                hinweise.append(T(warnung))
            if ex["tracks_an"] and not a["tracks"]:
                hinweise.append(T("Tracknamen waren an, aber es gibt noch keine Tracklist zu diesem Mix."))
            for m in masters:
                m.unlink(missing_ok=True)
        except InterruptedError:
            ziel.unlink(missing_ok=True)
            self.root.after(0, self._fertig, None, ABGEBROCHEN)
        except Exception as fehler:
            ziel.unlink(missing_ok=True)
            self.root.after(0, self._fertig, None, str(fehler))
        else:
            self._hinweis = "  ".join(hinweise)
            self.root.after(0, self._fertig, ziel, None)

    def _thumbnail_bauen(self, look_name, werte, logo, ziel, loop_ziel):
        """Großes YouTube-Thumbnail aus textfreien Bildern des Looks. Notlösung: Standbild aus dem Loop."""
        try:
            leer = dict(werte, TITLE="", SUB="", ARTIST="", DATE="")
            erg = bauen.vorschau(self.looks[look_name], leer, ARBEIT / "thumb_bilder", abbruch=self.abbruch)
            extras.thumbnail_bauen([p for _, p in erg], werte, logo or None, ziel)
        except InterruptedError:
            raise
        except Exception:
            bauen.thumbnail(loop_ziel, ziel)

    # ================================================================== Hochkant-Clip
    def _hochkant(self):
        if self.laeuft:
            return
        if not self.audio:
            messagebox.showinfo(APP_NAME, T("Erst deinen Mix reinziehen."))
            return
        if not self.regler_vars:
            return
        info = self.infos.get(self.look_var.get())
        if info and info["beat_sync"] and not self.takt:
            messagebox.showinfo(APP_NAME, T("Die Takt-Analyse läuft noch. Einen Moment …"))
            return
        ex = self._extras_jetzt()
        sek = float(ex["hk_laenge"])
        dauer = self.takt["dauer"] if self.takt else bauen.audio_laenge(self.audio)
        ab = None
        if ex["hk_start"].strip():
            try:
                ab = float(extras.sek_aus(ex["hk_start"].strip()))
            except ValueError:
                messagebox.showerror(APP_NAME, T("Die Startstelle für den Hochkant-Clip bitte als Minuten:Sekunden "
                                                 "eintragen, z. B. 23:45 (unter ⚙ Extras)."))
                return
            ab = min(max(0.0, ab), max(0.0, dauer - sek))
        self.vorschau_abbruch.set()
        self._sperren(True, T("⏳  Hochkant-Clip …"))
        threading.Thread(target=self._hochkant_arbeite, daemon=True,
                         args=(self._look_ordner(), self._werte(), ab, sek, dauer, ex)).start()

    def _hochkant_arbeite(self, look, werte, ab, sek, dauer, ex):
        teil = ARBEIT / "hochkant_bild.mp4"
        try:
            if ab is None:
                self.root.after(0, self.status.set, T("Suche die stärkste Stelle im Mix …"))
                ab = extras.staerkste_stelle(extras.energie(self.audio, self.takt_schluessel or str(self.audio)),
                                             sek, dauer, self.takt)
            loop = bauen.look_info(look, werte)["loop"]
            leer = dict(werte, TITLE="", SUB="", ARTIST="", DATE="")       # Texte macht der Hochkant-Rahmen
            bauen.render_loop(look, leer, int(round(sek * 30)), teil,
                              lambda x, y: self.root.after(0, self._fortschritt, 0.85 * x / y,
                                                           T("Hochkant-Clip ab {zeit}: Bild {x} von {y}", zeit=zeit_text(ab), x=x, y=y)),
                              self.abbruch, lambda t: self.root.after(0, self.status.set, t),
                              start=int(round(ab * 30)) % loop)
            track = ""
            for t, name in self.tracks:
                if t <= ab + sek / 2:
                    track = name
            extras.hochkant_bild(werte, ex["logo"] or None, self._text_oder_standard(ex, "hk_hinweis"), track, ARBEIT / "hochkant_rahmen.png")
            m, s = divmod(int(ab), 60)
            ziel = FERTIG / (self._dateiname(werte) + T(" (Hochkant ab {m}m{s}s)", m=m, s=f"{s:02d}") + ".mp4")
            FERTIG.mkdir(exist_ok=True)
            extras.hochkant(teil, self.audio, ab, sek, "hochkant_rahmen.png", ziel, self.abbruch,
                            lambda x: self.root.after(0, self._fortschritt, 0.85 + 0.15 * x,
                                                      T("Hochkant-Clip wird zusammengesetzt …")))
            teil.unlink(missing_ok=True)
        except InterruptedError:
            self.root.after(0, self._fertig, None, ABGEBROCHEN)
        except Exception as fehler:
            self.root.after(0, self._fertig, None, str(fehler))
        else:
            self.root.after(0, self._fertig_hochkant, ziel)

    def _fertig_hochkant(self, ziel):
        self._sperren(False)
        self.balken["value"] = 1000
        self.letztes_video = ziel
        self.status.set(T("✅ Hochkant-Clip fertig: {name}", name=ziel.name))
        oeffne(ziel)

    # ================================================================== Tracklist
    def _tracks_fuer_mix(self):
        """Tracklist zum Mix: zuletzt hier eingetragen – sonst gleichnamige .txt/.cue neben dem Mix."""
        gespeichert = extras.lade_tracklisten().get(str(self.audio))
        self._tracks_text = gespeichert if gespeichert is not None else (extras.tracklist_neben(self.audio) or "")
        self.tracks = extras.lies_tracklist(self._tracks_text)
        self._tracks_knopf_text()

    def _tracks_knopf_text(self):
        self.tracks_knopf.config(text=T("📝  Tracklist") + (f" ({len(self.tracks)})" if self.tracks else ""))

    def _dialog(self, titel):
        top = tk.Toplevel(self.root, bg=DUNKEL)
        top.title(f"{APP_NAME} – {titel}")
        top.transient(self.root)
        try:
            top.iconphoto(False, self.root._icon)
        except Exception:
            pass
        return top

    def _tracklist_fenster(self):
        if not self.audio:
            messagebox.showinfo(APP_NAME, T("Erst deinen Mix reinziehen – die Tracklist gehört zum Mix."))
            return
        top = self._dialog(T("Tracklist"))
        aussen, innen = ui.karte(top, T("Tracklist zu „{name}“", name=self.audio.name), "📝")
        aussen.pack(fill="both", expand=True, padx=18, pady=(16, 0))
        self._label(innen, T("Eine Zeile pro Track mit Startzeit im Mix, zum Beispiel:\n"
                             "0:00 Künstler - Titel\n4:35 Künstler - Titel\n1:02:10 Künstler - Titel\n"
                             "CUE-Dateien gehen auch. Eine gleichnamige .txt oder .cue neben dem Mix wird "
                             "automatisch geladen."), fg=GRAU, font=(SCHRIFT, 9), justify="left",
                    anchor="w").pack(fill="x", pady=(0, 8))
        feld = tk.Text(innen, width=78, height=18, bg=FELD, fg=TEXT, insertbackground=TEXT, font=("Consolas", 10),
                       relief="flat", wrap="none", highlightthickness=1, highlightbackground=RAND,
                       highlightcolor=AKZENT, undo=True)
        feld.pack(fill="both", expand=True)
        feld.insert("1.0", self._tracks_text)
        info = self._label(innen, "", fg=AKZENT2, font=(SCHRIFT, 10), anchor="w")
        info.pack(fill="x", pady=(8, 0))

        def pruefen(*_):
            tr = extras.lies_tracklist(feld.get("1.0", "end-1c"))
            if tr:
                info.config(text=T("✓  {n} Tracks erkannt  ·  erster bei {a}  ·  letzter bei {b}", n=len(tr),
                                   a=zeit_text(tr[0][0]), b=zeit_text(tr[-1][0])), fg=AKZENT2)
            else:
                info.config(text=T("Noch keine Zeile mit Startzeit erkannt."), fg=GRAU)
        feld.bind("<KeyRelease>", pruefen)
        pruefen()

        def laden():
            pfad = filedialog.askopenfilename(parent=top, title=T("Tracklist laden"), initialdir=str(self.audio.parent),
                                              filetypes=[("Tracklist", "*.txt *.cue *.csv"), (T("Alle Dateien"), "*.*")])
            if pfad:
                try:
                    inhalt = Path(pfad).read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    inhalt = Path(pfad).read_text(encoding="cp1252", errors="replace")
                feld.delete("1.0", "end")
                feld.insert("1.0", inhalt)
                pruefen()

        def uebernehmen():
            text = feld.get("1.0", "end-1c")
            daten = extras.lade_tracklisten()
            daten[str(self.audio)] = text
            extras.speichere_tracklisten(daten)
            self._tracks_text = text
            self.tracks = extras.lies_tracklist(text)
            self._tracks_knopf_text()
            top.destroy()

        unten = tk.Frame(top, bg=DUNKEL)
        unten.pack(fill="x", padx=18, pady=14)
        self._knopf(unten, T("📂  Datei laden …"), laden).pack(side="left")
        self._knopf(unten, T("Leeren"), lambda: (feld.delete("1.0", "end"), pruefen())).pack(side="left", padx=8)
        self._knopf(unten, T("✓  Übernehmen"), uebernehmen, haupt=True).pack(side="right")
        self._knopf(unten, T("Abbrechen"), top.destroy).pack(side="right", padx=8)
        feld.focus_set()

    # ================================================================== Extras
    def _extras_jetzt(self):
        ex = dict(self.extras)
        for k, var in self.extra_vars.items():
            ex[k] = bool(var.get())
        return ex

    def _einst_speichern(self):
        speichere_json(EINSTELLUNGEN, self.einst)

    def _extras_gekippt(self):
        for k, var in self.extra_vars.items():
            self.extras[k] = bool(var.get())
        self._einst_speichern()
        if self.extras["mehrere_an"] and not [n for n in self.extras["looks"] if n in self.looks]:
            self.status.set(T("Mehrere Looks: unter ⚙ Extras auswählen, welche Looks dazukommen."))
            self._extras_fenster()
        elif self.extras["tracks_an"] and self.audio and not self.tracks:
            self.status.set(T("Tracknamen: über „📝 Tracklist“ die Startzeiten der Tracks eintragen."))

    def _extras_fenster(self):
        if getattr(self, "_ex_top", None) is not None and self._ex_top.winfo_exists():
            self._ex_top.lift()
            return
        top = self._ex_top = self._dialog(T("Extras"))
        top.resizable(False, False)
        ex = self.extras
        v = {k: tk.StringVar(value=str(ex[k])) for k in ("logo", "hk_start", "kodierer", "hk_laenge")}
        for k in ("outro_text", "hk_hinweis"):
            v[k] = tk.StringVar(value=self._text_oder_standard(ex, k))
        v["reaktion"] = tk.IntVar(value=int(ex["reaktion"]))
        v["intervall"] = tk.IntVar(value=int(ex["intervall"]))
        klein = dict(fg=GRAU, font=(SCHRIFT, 9), anchor="w", justify="left")

        def karte(titel, symbol, spalte, zeile):
            aussen, innen = ui.karte(raster, titel, symbol)
            aussen.grid(row=zeile, column=spalte, sticky="nsew", padx=6, pady=6)
            return innen
        raster = tk.Frame(top, bg=DUNKEL)
        raster.pack(fill="both", expand=True, padx=12, pady=(12, 0))
        raster.columnconfigure((0, 1), weight=1, uniform="sp")

        # ---- Logo
        innen = karte(T("Dein Logo"), "🍄", 0, 0)
        z = tk.Frame(innen, bg=KARTE)
        z.pack(fill="x")
        self._eingabe(z, v["logo"]).pack(side="left", fill="x", expand=True, ipady=3)

        def logo_waehlen():
            pfad = filedialog.askopenfilename(parent=top, title=T("Logo wählen"), initialdir=str(ORDNER / "bilder"),
                                              filetypes=[(T("Bild"), "*.png *.jpg *.jpeg *.webp")])
            if pfad:
                v["logo"].set(pfad)
        self._knopf(z, T("Wählen …"), logo_waehlen, pady=3).pack(side="left", padx=(8, 0))
        self._knopf(z, "✕", lambda: v["logo"].set(""), padx=8, pady=3).pack(side="left", padx=(6, 0))
        self._label(innen, T("Erscheint im Intro, im Abspann, im Thumbnail und im Hochkant-Clip.\n"
                             "Am besten ein PNG mit durchsichtigem Hintergrund."), **klein).pack(fill="x", pady=(6, 0))

        # ---- Intro & Abspann
        innen = karte(T("Intro & Abspann"), "🎞", 1, 0)
        z = tk.Frame(innen, bg=KARTE)
        z.pack(fill="x")
        self._label(z, T("Text im Abspann"), fg=GRAU).pack(side="left")
        self._eingabe(z, v["outro_text"]).pack(side="left", fill="x", expand=True, padx=(8, 0), ipady=3)
        self._label(innen, T("Intro: 5 s Titelkarte mit Logo, Bild und Ton blenden weich auf.\n"
                             "Abspann: die letzten 20 s – Bild dunkler, Platz für YouTube-Endkarten."),
                    **klein).pack(fill="x", pady=(6, 0))

        # ---- Musik-Reaktion
        innen = karte(T("Musik-Reaktion"), "🔊", 0, 1)
        z = tk.Frame(innen, bg=KARTE)
        z.pack(fill="x")
        self._label(z, T("Stärke"), fg=GRAU).pack(side="left")
        ui.Schieber(z, 10, 100, 1, v["reaktion"]).pack(side="left", fill="x", expand=True, padx=(8, 0))
        self._label(innen, T("Bei Drops leuchtet das Bild auf und die Farben werden kräftiger,\n"
                             "in ruhigen Passagen wird es sanfter."), **klein).pack(fill="x", pady=(6, 0))

        # ---- Export
        innen = karte(T("Export"), "⚡", 1, 1)
        gpu = extras.gpu_kodierer()
        for wert, text in (("auto", T("Grafikkarte – schneller  ({name} erkannt)", name=T(extras.GPU_NAMEN[gpu]))
                            if gpu else T("Grafikkarte – keine gefunden, nutzt den Prozessor")),
                           ("cpu", T("Prozessor (x264) – langsamer, minimal kleinere Dateien"))):
            tk.Radiobutton(innen, text=text, value=wert, variable=v["kodierer"], bg=KARTE, fg=TEXT, selectcolor=FELD,
                           activebackground=KARTE, activeforeground=TEXT, font=(SCHRIFT, 10), bd=0,
                           highlightthickness=0, anchor="w", cursor="hand2").pack(fill="x")
        self._label(innen, T("Gilt fürs Zusammenbauen mit Extras (Tracknamen, Intro, Reaktion, Look-Wechsel)."),
                    **klein).pack(fill="x", pady=(4, 0))

        # ---- Mehrere Looks
        innen = karte(T("Mehrere Looks"), "🔀", 0, 2)
        z = tk.Frame(innen, bg=KARTE)
        z.pack(fill="x")
        self._label(z, T("Wechsel alle"), fg=GRAU).pack(side="left")
        tk.Spinbox(z, from_=3, to=60, textvariable=v["intervall"], width=4, font=(SCHRIFT, 10), bg=FELD, fg=TEXT,
                   buttonbackground=KNOPF, relief="flat", insertbackground=TEXT, highlightthickness=1,
                   highlightbackground=RAND, highlightcolor=AKZENT).pack(side="left", padx=8, ipady=2)
        self._label(z, T("Minuten, weich überblendet"), fg=GRAU).pack(side="left")
        haupt = self.look_var.get()
        self._label(innen, T("Startet mit „{name}“, danach im Wechsel:", name=self._look_name(haupt)), **klein).pack(fill="x", pady=(8, 2))
        liste = tk.Frame(innen, bg=KARTE)
        liste.pack(fill="x")
        look_vars = {}
        andere = [n for n in self.looks if n != haupt]
        for i, name in enumerate(andere):
            var = tk.BooleanVar(value=name in ex["looks"])
            look_vars[name] = var
            tk.Checkbutton(liste, text=self._look_name(name), variable=var, bg=KARTE, fg=TEXT, selectcolor=FELD, activebackground=KARTE,
                           activeforeground=TEXT, font=(SCHRIFT, 9), bd=0, highlightthickness=0, anchor="w",
                           cursor="hand2").grid(row=i // 3, column=i % 3, sticky="w", padx=(0, 10))
        self._label(innen, T("Jeder Look nutzt seine zuletzt eingestellten Regler und braucht\n"
                             "eigene Rechenzeit (je ca. 5–9 Minuten)."), **klein).pack(fill="x", pady=(6, 0))

        # ---- Hochkant
        innen = karte(T("Hochkant-Clip (TikTok · Reels · Shorts)"), "📱", 1, 2)
        felder = tk.Frame(innen, bg=KARTE)
        felder.pack(fill="x")
        felder.columnconfigure(1, weight=1)
        self._label(felder, T("Länge"), fg=GRAU).grid(row=0, column=0, sticky="w", pady=3)
        ttk.Combobox(felder, textvariable=v["hk_laenge"], values=["15", "30", "45", "60"], state="readonly", width=5,
                     font=(SCHRIFT, 10)).grid(row=0, column=1, sticky="w", padx=8, pady=3)
        self._label(felder, T("Startstelle"), fg=GRAU).grid(row=1, column=0, sticky="w", pady=3)
        self._eingabe(felder, v["hk_start"]).grid(row=1, column=1, sticky="ew", padx=8, pady=3, ipady=3)
        self._label(felder, T("Knopf-Text"), fg=GRAU).grid(row=2, column=0, sticky="w", pady=3)
        self._eingabe(felder, v["hk_hinweis"]).grid(row=2, column=1, sticky="ew", padx=8, pady=3, ipady=3)
        self._label(innen, T("Länge in Sekunden. Startstelle als Minuten:Sekunden, z. B. 23:45 –\n"
                             "leer = automatisch die stärkste Stelle im Mix (auf den Takt genau)."),
                    **klein).pack(fill="x", pady=(6, 0))

        def speichern():
            vorher = [n for n in ex["looks"] if n in self.looks]
            for k in ("logo", "hk_start", "kodierer"):
                ex[k] = v[k].get().strip()
            for k in ("outro_text", "hk_hinweis"):           # Standardtext nicht festschreiben (Sprachwechsel)
                text = v[k].get().strip()
                ex[k] = "" if text == sprache.STANDARD_TEXTE[k][sprache.SPRACHE] else text
            for k in ("reaktion", "intervall", "hk_laenge"):
                try:
                    ex[k] = int(v[k].get())
                except (tk.TclError, ValueError):
                    pass
            ex["intervall"] = min(60, max(3, ex["intervall"]))
            ex["looks"] = [n for n, var in look_vars.items() if var.get()]
            if ex["looks"] and not vorher:                    # erste Auswahl -> Schalter gleich mit anmachen
                self.extra_vars["mehrere_an"].set(True)
                ex["mehrere_an"] = True
            self._einst_speichern()
            top.destroy()

        unten = tk.Frame(top, bg=DUNKEL)
        unten.pack(fill="x", padx=18, pady=(8, 16))
        self._label(unten, T("Die Schalter für die Extras sitzen unten im Hauptfenster."), bg=DUNKEL, fg=GRAU,
                    font=(SCHRIFT, 9)).pack(side="left")
        self._knopf(unten, T("✓  Fertig"), speichern, haupt=True).pack(side="right")
        top.protocol("WM_DELETE_WINDOW", speichern)
        top.bind("<Escape>", lambda e: speichern())

    # ================================================================== Voreinstellungen
    def _preset_werte_aktualisieren(self):
        self.preset_box.config(values=sorted(self.einst["voreinstellungen"]))

    def _preset_speichern(self):
        if not self.regler_vars:
            return
        name = simpledialog.askstring(APP_NAME, T("Name für diese Voreinstellung (z. B. „Pilz-Disco-Setup“):"),
                                      initialvalue=self.preset_var.get(), parent=self.root)
        name = (name or "").strip()
        if not name:
            return
        presets = self.einst["voreinstellungen"]
        if name in presets and not messagebox.askyesno(APP_NAME, T("„{name}“ gibt es schon. Überschreiben?", name=name)):
            return
        werte = {}
        for k, var in self.regler_vars.items():
            try:
                werte[k] = var.get()
            except tk.TclError:
                pass
        presets[name] = {"look": self.look_var.get(), "werte": werte,
                         "text": {k: self.text_vars[k].get() for k in ("SUB", "ARTIST")},
                         "extras": {k: w for k, w in self._extras_jetzt().items() if k != "hk_start"},
                         "qualitaet": self.qual_var.get()}
        self._einst_speichern()
        self._preset_werte_aktualisieren()
        self.preset_var.set(name)
        self.status.set(T("Voreinstellung „{name}“ gespeichert: Look, Regler, Untertitel, DJ-Name und Extras.", name=name))

    def _preset_laden(self, name):
        p = self.einst["voreinstellungen"].get(name)
        if not p or self.laeuft:
            return
        if p["look"] not in self.looks:
            messagebox.showerror(APP_NAME, T("Der Look „{name}“ aus dieser Voreinstellung ist nicht mehr da.", name=p["look"]))
            return
        for k, wert in p.get("text", {}).items():         # zuerst Texte (die speichern sonst die alten Regler)
            if k in self.text_vars:
                self.text_vars[k].set(wert)
        self.einst["werte"][p["look"]] = dict(p["werte"])
        self.extras.update(p.get("extras", {}))
        for k, var in self.extra_vars.items():
            var.set(bool(self.extras[k]))
        if p.get("qualitaet") in ("1080p", "720p"):
            self.qual_var.set(p["qualitaet"])
        self.look_var.set(p["look"])
        self._look_gewechselt()
        self._einst_speichern()
        self.status.set(T("Voreinstellung „{name}“ geladen.", name=name))

    def _preset_loeschen(self):
        name = self.preset_var.get()
        if not name:
            messagebox.showinfo(APP_NAME, T("Erst oben eine Voreinstellung auswählen."))
            return
        if messagebox.askyesno(APP_NAME, T("Voreinstellung „{name}“ löschen?", name=name)):
            self.einst["voreinstellungen"].pop(name, None)
            self._einst_speichern()
            self._preset_werte_aktualisieren()
            self.preset_var.set("")

    def _fortschritt(self, anteil, text):
        self.balken["value"] = anteil * 1000
        vergangen = time.time() - self.startzeit
        rest = T("  ·  noch ca. {zeit}", zeit=zeit_text(vergangen / anteil - vergangen)) if anteil > 0.03 else ""
        self.status.set(text + rest)

    def _fertig(self, ziel, fehler):
        self._sperren(False)
        if ziel:
            self.balken["value"] = 1000
            gb = ziel.stat().st_size / 1024 ** 3
            self.status.set(T("✅ Fertig in {zeit}: {name} ({gb} GB), dazu Loop, Thumbnail und YouTube-Beschreibung.",
                              zeit=zeit_text(time.time() - self.startzeit), name=ziel.name, gb=f"{gb:.1f}")
                            + ("  ⚠ " + self._hinweis if getattr(self, "_hinweis", "") else ""))
            self.letztes_video = ziel
            if messagebox.askyesno(APP_NAME, T("Fertig!\n\n{name}\n\nOrdner öffnen?", name=ziel.name)):
                self._ordner_oeffnen()
        else:
            self.balken["value"] = 0
            self.status.set(T("Abgebrochen.") if fehler == ABGEBROCHEN else T("❌ Fehler, siehe Meldung."))
            if fehler != ABGEBROCHEN:
                messagebox.showerror(APP_NAME, fehler)

    def _abbrechen(self):
        if self.laeuft:
            self.abbruch.set()
            self.status.set(T("Breche ab …"))

    def _ordner_oeffnen(self):
        FERTIG.mkdir(exist_ok=True)
        if self.letztes_video and self.letztes_video.exists() and os.name == "nt":
            subprocess.Popen(["explorer", "/select,", str(self.letztes_video)])
        else:
            oeffne(FERTIG)

    def _anleitung(self):
        datei = ANLEITUNG[sprache.SPRACHE] if ANLEITUNG[sprache.SPRACHE].exists() else ANLEITUNG["de"]
        if datei.exists():
            oeffne(datei)

    # ================================================================== Sprache
    def _look_name(self, ordner):
        """Anzeigename eines Looks im Menü (Ordnername, auf Englisch übersetzt)."""
        return sprache.look_name(ordner)

    def _text_oder_standard(self, ex, key):
        return ex.get(key) or sprache.STANDARD_TEXTE[key][sprache.SPRACHE]

    def _sprache_wechseln(self, neu):
        if neu == sprache.SPRACHE:
            return
        if self.laeuft:
            messagebox.showinfo(APP_NAME, T("Bitte warten, bis das Video fertig ist."))
            return
        self.einst["sprache"] = neu
        self._einst_speichern()
        self.abbruch.set()
        self.vorschau_abbruch.set()
        # Neu starten – so steht wirklich jeder Text in der neuen Sprache
        subprocess.Popen([sys.executable, str(Path(__file__).resolve())], cwd=str(ORDNER))
        self.root.destroy()

    def _schliessen(self):
        if self.laeuft and not messagebox.askyesno(APP_NAME, T("Es wird gerade gebaut. Wirklich beenden?")):
            return
        self.abbruch.set()
        self.vorschau_abbruch.set()
        self.root.destroy()

    def los(self):
        self.root.mainloop()


if __name__ == "__main__":
    Fenster().los()
