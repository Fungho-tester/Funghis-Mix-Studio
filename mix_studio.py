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
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk
from tkinterdnd2 import DND_FILES, TkinterDnD

import bauen
import takt
import oberflaeche as ui
from oberflaeche import (AKZENT, AKZENT2, AKZENT_HELL, APP_NAME, DUNKEL, FELD, GRAU, KARTE, RAND, SCHRIFT,
                         TEXT)

ORDNER = Path(__file__).resolve().parent
FERTIG = ORDNER / "fertig"
ARBEIT = ORDNER / "_arbeit"
EINSTELLUNGEN = ORDNER / "einstellungen.json"
TAKT_CACHE = ARBEIT / "takt_cache.json"
ANLEITUNG = ORDNER / "ANLEITUNG_Neuer_Look.md"
AUDIO_ENDUNGEN = {".wav", ".mp3", ".flac", ".aif", ".aiff", ".m4a", ".ogg"}
TW, TH = 304, 171          # Vorschau-Kachel
KNOPF = "#2b2637"          # normale Knöpfe
KNOPF_HOVER = "#3a3349"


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
        self.root.configure(bg=DUNKEL)
        self.root.minsize(1200, 850)
        b, h = 1300, 930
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
        self.audio = None
        self.takt = None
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

        self._stil()
        self._baue_oberflaeche()
        self.root.drop_target_register(DND_FILES)
        self.root.dnd_bind("<<Drop>>", self._drop)
        self.root.dnd_bind("<<DropEnter>>", lambda e: self._ablage_hell(True, e))
        self.root.dnd_bind("<<DropLeave>>", lambda e: self._ablage_hell(False, e))
        self.root.protocol("WM_DELETE_WINDOW", self._schliessen)
        self.root.bind("<F1>", self.hilfe.zeigen)

        if not self.looks:
            messagebox.showerror(APP_NAME, f"Keine Looks gefunden in\n{bauen.LOOKS}")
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

        aussen, innen = ui.karte(links, "Dein Mix", "🎵")
        aussen.pack(fill="x")
        self.ablage = tk.Canvas(innen, height=64, bg=KARTE, highlightthickness=0, cursor="hand2")
        self.ablage.pack(fill="x")
        self.ablage.bind("<Configure>", lambda e: self._ablage_zeichnen())
        self.ablage.bind("<Button-1>", lambda e: self._audio_waehlen())
        self.ablage.bind("<Enter>", lambda e: self._ablage_hell(True))
        self.ablage.bind("<Leave>", lambda e: self._ablage_hell(False))
        self._ablage_text = "Mix hierher ziehen – oder klicken"
        self._ablage_unter = "WAV · MP3 · FLAC · AIFF · M4A · OGG"
        self._ablage_an = False
        self.takt_label = self._label(innen, "Ohne Mix rechnet die Vorschau mit 145 BPM.", fg=GRAU, anchor="w",
                                      font=(SCHRIFT, 9))
        self.takt_label.pack(fill="x", pady=(6, 0))

        aussen, innen = ui.karte(links, "Vorschau", "🖼")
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
        self._knopf(zeile, "🖼  Vorschau neu", self._vorschau_starten).pack(side="left")
        self.probe_knopf = self._knopf(zeile, "▶  Probe-Clip (8 s mit Ton)", self._probe)
        self.probe_knopf.pack(side="left", padx=8)
        self._label(zeile, "Klick auf ein Bild = groß", fg=GRAU, font=(SCHRIFT, 9)).pack(side="right")

        # ---------------- rechts: Look, Text, Regler
        rechts = tk.Frame(haupt, bg=DUNKEL)
        rechts.pack(side="left", fill="both", expand=True, padx=(16, 0))

        aussen, innen = ui.karte(rechts, "Look", "✨")
        aussen.pack(fill="x")
        z = tk.Frame(innen, bg=KARTE)
        z.pack(fill="x")
        self.look_var = tk.StringVar()
        box = ttk.Combobox(z, textvariable=self.look_var, values=list(self.looks), state="readonly",
                           font=(SCHRIFT, 12), width=20)
        box.pack(side="left")
        box.bind("<<ComboboxSelected>>", lambda e: self._look_gewechselt())
        self._knopf(z, "📁", lambda: oeffne(bauen.LOOKS), padx=8).pack(side="left", padx=(8, 0))
        self._knopf(z, "＋ Neuer Look", self._anleitung).pack(side="left", padx=8)
        self.look_info = self._label(innen, "", fg=GRAU, font=(SCHRIFT, 9), anchor="w")
        self.look_info.pack(fill="x", pady=(6, 0))

        aussen, innen = ui.karte(rechts, "Text im Video", "✏")
        aussen.pack(fill="x", pady=(12, 0))
        self.text_vars = {}
        heute = datetime.date.today().strftime("%d.%m.%Y")
        gespeichert = self.einst.get("text", {})
        innen.columnconfigure(1, weight=3)
        innen.columnconfigure(3, weight=2)
        felder = (("TITLE", "Titel", "", 0, 1, 3), ("SUB", "Untertitel", "", 1, 1, 3),
                  ("ARTIST", "DJ-Name", "dj funghi", 2, 1, 1), ("DATE", "Datum", heute, 2, 3, 1))
        for key, name, standard, reihe, spalte, breite in felder:
            self._label(innen, name, anchor="w", fg=GRAU).grid(row=reihe, column=spalte - 1, sticky="w",
                                                                padx=(0 if spalte == 1 else 12, 8), pady=3)
            var = tk.StringVar(value=gespeichert.get(key, standard))
            if key == "DATE" and not gespeichert:
                var.set(heute)
            self.text_vars[key] = var
            self._eingabe(innen, var).grid(row=reihe, column=spalte, columnspan=breite, sticky="ew", ipady=4, pady=3)
            var.trace_add("write", lambda *_: self._geaendert())
        self._label(innen, "DJ-Name steht unten links, Datum unten rechts. Leer lassen = wird nicht angezeigt.",
                    fg=GRAU, font=(SCHRIFT, 8), anchor="w").grid(row=3, column=0, columnspan=4, sticky="w", pady=(2, 0))

        aussen, innen = ui.karte(rechts, "Feinschliff", "🎚")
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
        aussen, innen = ui.karte(self.root, "Video bauen", "🎬")
        aussen.pack(side="bottom", fill="x", padx=18, pady=(12, 16), before=self._haupt)
        z = tk.Frame(innen, bg=KARTE)
        z.pack(fill="x")
        self._label(z, "Qualität", fg=GRAU).pack(side="left")
        self.qual_var = tk.StringVar(value=self.einst.get("qualitaet", "1080p"))
        q = ttk.Combobox(z, textvariable=self.qual_var, values=["1080p", "720p"], state="readonly", width=7,
                         font=(SCHRIFT, 10))
        q.pack(side="left", padx=(8, 16))
        q.bind("<<ComboboxSelected>>", lambda e: self._geaendert())
        self.start_knopf = self._knopf(z, "🎬  Video bauen", self._start, haupt=True,
                                       font=(SCHRIFT, 13, "bold"), padx=28, pady=7)
        self.start_knopf.pack(side="left")
        self._knopf(z, "📂  Ordner „fertig“", self._ordner_oeffnen).pack(side="right")
        self.abbruch_knopf = self._knopf(z, "■  Abbrechen", self._abbrechen)
        mitte = tk.Frame(z, bg=KARTE)
        mitte.pack(side="left", fill="x", expand=True, padx=16)
        self.balken = ttk.Progressbar(mitte, style="Balken.Horizontal.TProgressbar", maximum=1000)
        self.balken.pack(fill="x", pady=(4, 3))
        self.status = tk.StringVar(value="Zieh deinen Mix ins Fenster.")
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
        c.create_text(x - 34, y, text="Mix rein  ·  Look wählen  ·  Video raus", anchor="e", fill=GRAU,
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
        self.look_info.config(text="Look wird geladen …")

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
            self._label(self.regler_rahmen, r.get("label", key), anchor="w").grid(
                row=reihe, column=0, sticky="w", padx=(0, 12), pady=2)
            zelle = tk.Frame(self.regler_rahmen, bg=KARTE)
            zelle.grid(row=reihe, column=1, sticky="ew", pady=2)
            wert = gespeichert.get(key, r.get("default"))
            if "choices" in r:
                var = tk.StringVar(value=wert if wert in r["choices"] else r["default"])
                cb = ttk.Combobox(zelle, textvariable=var, values=r["choices"], state="readonly", width=18,
                                  font=(SCHRIFT, 10))
                cb.pack(side="left")
                cb.bind("<<ComboboxSelected>>", lambda e: self._geaendert())
            elif r.get("wuerfel"):
                var = tk.IntVar(value=int(wert))
                tk.Spinbox(zelle, from_=r["min"], to=r["max"], textvariable=var, width=8, font=(SCHRIFT, 10),
                           bg=FELD, fg=TEXT, buttonbackground=KNOPF, relief="flat", insertbackground=TEXT,
                           highlightthickness=1, highlightbackground=RAND, highlightcolor=AKZENT,
                           command=self._geaendert).pack(side="left", ipady=2)
                self._knopf(zelle, "🎲  würfeln",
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
        self._knopf(zeile, "↺  Standardwerte", self._standard).pack(side="left")
        self.regler_canvas.yview_moveto(0)
        self._zeige_look_info()
        self._vorschau_starten()

    def _zeige_look_info(self):
        info = self.infos.get(self.look_var.get())
        if not info:
            return
        if info["beat_sync"]:
            text = "●  Tanzt im Takt deines Mixes."
            if self.takt:
                text += f"   Loop: {self.takt['bars']} Takte = {self.takt['loop'] / 30:.0f} s"
        else:
            text = "●  Ruhiger Loop, nicht taktgebunden."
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
        self.vorschau_status.config(text="Vorschau wird gerechnet … (neues Muster: ca. 15 s)")

        def arbeite():
            try:
                erg = bauen.vorschau(look, werte, ziel,
                                     lambda i: self.root.after(0, self.vorschau_status.config,
                                                               {"text": f"Vorschau: Bild {i} von 4 …"}), abbruch)
                if nr == self.vorschau_nr:
                    self.root.after(0, self._zeige_vorschau, erg)
            except InterruptedError:
                pass
            except Exception as fehler:
                if nr == self.vorschau_nr:
                    self.root.after(0, self.vorschau_status.config, {"text": "Vorschau-Fehler, siehe Meldung."})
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
                name.config(text=erg[i][0])
            else:
                bild.config(image=self._leer)
                name.config(text="")
        self.vorschau_status.config(text="✓  Vorschau aktuell.")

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
        self._sperren(True, "⏳  Probe-Clip …")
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
                                                               f"Probe-Clip: Bild {a} von {b}"),
                                  self.abbruch, lambda t: self.root.after(0, self.status.set, t), start=start)
                ziel = ARBEIT / "Probe-Clip.mp4"
                bauen.probe_clip(teil, str(self.audio) if self.audio else None, ab, 8.0, ziel, self.abbruch)
                self.root.after(0, self._fertig_probe, ziel, ab)
            except InterruptedError:
                self.root.after(0, self._fertig, None, "Abgebrochen.")
            except Exception as fehler:
                self.root.after(0, self._fertig, None, str(fehler))
        threading.Thread(target=arbeite, daemon=True).start()

    def _fertig_probe(self, ziel, ab):
        self._sperren(False)
        self.balken["value"] = 0
        self.status.set(f"Probe-Clip ab {zeit_text(ab)} im Mix spielt im Video-Player.")
        oeffne(ziel)

    # ================================================================== Mix
    def _drop(self, ereignis):
        self._ablage_hell(False)
        for pfad in (Path(p) for p in self.root.tk.splitlist(ereignis.data)):
            if pfad.suffix.lower() in AUDIO_ENDUNGEN:
                self._setze_audio(pfad)
                return ereignis.action
        messagebox.showinfo(APP_NAME, "Bitte eine Audiodatei reinziehen (WAV, MP3, FLAC, AIFF).")
        return ereignis.action

    def _audio_waehlen(self):
        if self.laeuft:
            return
        pfad = filedialog.askopenfilename(title="Mix wählen", initialdir=self.einst.get("audio_ordner", ""),
                                          filetypes=[("Audio", "*.wav *.mp3 *.flac *.aif *.aiff *.m4a *.ogg"),
                                                     ("Alle Dateien", "*.*")])
        if pfad:
            self._setze_audio(Path(pfad))

    def _setze_audio(self, pfad):
        if self.laeuft:
            return
        self.audio, self.takt = pfad, None
        self.einst["audio_ordner"] = str(pfad.parent)
        self._ablage_setzen(pfad.name, "Takt wird analysiert …  (anderen Mix? einfach drüberziehen)")
        if not self.text_vars["TITLE"].get().strip() or self.einst.get("titel_aus_datei", True):
            self.text_vars["TITLE"].set(pfad.stem.upper())
        schluessel = f"{pfad}|{pfad.stat().st_size}|{int(pfad.stat().st_mtime)}"
        cache = lade_json(TAKT_CACHE, {})
        if schluessel in cache:
            self._takt_fertig(cache[schluessel])
            return
        self.takt_label.config(text="Takt wird analysiert … (ca. 20 s)")

        def arbeite():
            try:
                erg = takt.analysiere(pfad, meldung=lambda t: self.root.after(0, self.takt_label.config,
                                                                              {"text": "Takt-Analyse: " + t}))
                cache = lade_json(TAKT_CACHE, {})
                cache[schluessel] = erg
                speichere_json(TAKT_CACHE, cache)
                self.root.after(0, self._takt_fertig, erg)
            except Exception as fehler:
                self.root.after(0, self.takt_label.config, {"text": f"Takt-Analyse fehlgeschlagen: {fehler}"})
        threading.Thread(target=arbeite, daemon=True).start()

    def _takt_fertig(self, erg):
        self.takt = erg
        self._ablage_setzen(self.audio.name, f"Länge {zeit_text(erg['dauer'])}  ·  anderen Mix? einfach drüberziehen")
        guete = "sehr sauber" if erg["treffer"] > 0.75 else "ok" if erg["treffer"] > 0.5 else "unruhig (Tempowechsel?)"
        self.takt_label.config(text=f"♪  {erg['bpm']:.2f} BPM  ·  Takt {guete} ({erg['treffer']:.0%} der Kicks im Raster)",
                               fg=AKZENT2)
        self._zeige_look_info()
        self.status.set("Bereit. Look einstellen und „Video bauen“ klicken.")
        self._vorschau_starten()

    # ================================================================== Bauen
    def _sperren(self, an, text="⏳  Baue Video …"):
        self.laeuft = an
        self.abbruch.clear()
        self.start_knopf.config(state="disabled" if an else "normal", text=text if an else "🎬  Video bauen",
                                bg=KNOPF if an else AKZENT)
        self.probe_knopf.config(state="disabled" if an else "normal")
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
            messagebox.showinfo(APP_NAME, "Erst deinen Mix reinziehen.")
            return
        info = self.infos.get(self.look_var.get())
        if info and info["beat_sync"] and not self.takt:
            messagebox.showinfo(APP_NAME, "Die Takt-Analyse läuft noch. Einen Moment …")
            return
        werte = self._werte()
        FERTIG.mkdir(exist_ok=True)
        ARBEIT.mkdir(exist_ok=True)
        kuenstler = werte.get("ARTIST", "").strip()
        titel = werte.get("TITLE") or self.audio.stem
        name = sicherer_name(f"{titel} - {kuenstler}" if kuenstler else titel)
        ziel = FERTIG / f"{name}.mp4"
        if ziel.exists() and not messagebox.askyesno(APP_NAME, f"„{ziel.name}“ gibt es schon.\nÜberschreiben?"):
            return
        self.vorschau_abbruch.set()
        self._sperren(True)
        threading.Thread(target=self._arbeite, args=(self._look_ordner(), werte, self.audio, ziel, self.qual_var.get()),
                         daemon=True).start()

    def _arbeite(self, look, werte, audio, ziel, qualitaet):
        loop_ziel = ziel.with_name(ziel.stem + " (Loop).mp4")
        try:
            info = bauen.look_info(look, werte)
            loop = info["loop"]
            dauer = (self.takt["dauer"] if self.takt else bauen.audio_laenge(audio)) - 0.05
            master = ARBEIT / "loop_master.mp4"
            sek_loop = loop / 30
            bauen.render_loop(look, werte, loop, master,
                              lambda a, b: self.root.after(0, self._fortschritt, 0.75 * a / b,
                                                           f"Schritt 1 von 3: Loop malen – Bild {a} von {b} "
                                                           f"({sek_loop:.0f} s Loop)"),
                              self.abbruch, lambda t: self.root.after(0, self.status.set, t))
            bauen.kodieren(master, loop_ziel, qualitaet, self.abbruch,
                           lambda a: self.root.after(0, self._fortschritt, 0.75 + 0.12 * a,
                                                     f"Schritt 2 von 3: Loop kodieren – {a * 100:.0f} %"), sek_loop)
            bauen.mix_drunter(loop_ziel, audio, ziel, dauer, self.abbruch,
                              lambda a: self.root.after(0, self._fortschritt, 0.87 + 0.13 * a,
                                                        f"Schritt 3 von 3: Mix drunterlegen – {a * 100:.0f} %"))
            bauen.thumbnail(loop_ziel, ziel.with_name(ziel.stem + " (Thumbnail).jpg"))
            master.unlink(missing_ok=True)
        except InterruptedError:
            ziel.unlink(missing_ok=True)
            self.root.after(0, self._fertig, None, "Abgebrochen.")
        except Exception as fehler:
            ziel.unlink(missing_ok=True)
            self.root.after(0, self._fertig, None, str(fehler))
        else:
            self.root.after(0, self._fertig, ziel, None)

    def _fortschritt(self, anteil, text):
        self.balken["value"] = anteil * 1000
        vergangen = time.time() - self.startzeit
        rest = f"  ·  noch ca. {zeit_text(vergangen / anteil - vergangen)}" if anteil > 0.03 else ""
        self.status.set(text + rest)

    def _fertig(self, ziel, fehler):
        self._sperren(False)
        if ziel:
            self.balken["value"] = 1000
            gb = ziel.stat().st_size / 1024 ** 3
            self.status.set(f"✅ Fertig in {zeit_text(time.time() - self.startzeit)}: {ziel.name} ({gb:.1f} GB), "
                            f"dazu Loop und Thumbnail.")
            self.letztes_video = ziel
            if messagebox.askyesno(APP_NAME, f"Fertig!\n\n{ziel.name}\n\nOrdner öffnen?"):
                self._ordner_oeffnen()
        else:
            self.balken["value"] = 0
            self.status.set(fehler if fehler == "Abgebrochen." else "❌ Fehler, siehe Meldung.")
            if fehler != "Abgebrochen.":
                messagebox.showerror(APP_NAME, fehler)

    def _abbrechen(self):
        if self.laeuft:
            self.abbruch.set()
            self.status.set("Breche ab …")

    def _ordner_oeffnen(self):
        FERTIG.mkdir(exist_ok=True)
        if self.letztes_video and self.letztes_video.exists() and os.name == "nt":
            subprocess.Popen(["explorer", "/select,", str(self.letztes_video)])
        else:
            oeffne(FERTIG)

    def _anleitung(self):
        if ANLEITUNG.exists():
            oeffne(ANLEITUNG)

    def _schliessen(self):
        if self.laeuft and not messagebox.askyesno(APP_NAME, "Es wird gerade gebaut. Wirklich beenden?"):
            return
        self.abbruch.set()
        self.vorschau_abbruch.set()
        self.root.destroy()

    def los(self):
        self.root.mainloop()


if __name__ == "__main__":
    Fenster().los()
