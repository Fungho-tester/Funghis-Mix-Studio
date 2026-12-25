# Neuer Look für Funghis Mix-Studio

So kommt ein neuer Look aus dem Claude-Chat in dein Funghis Mix-Studio.

## So gehst du vor

1. Öffne im Claude-Chat ein neues Gespräch.
2. Kopiere den **ganzen Block unten** (ab „AUFTRAG“) in den Chat. Darunter schreibst du, was du dir wünschst. Zum Beispiel:
   *„Look ‚Neon Jungle‘: grüne Lianen aus Licht, ein Papagei, der im Takt nickt, Farben Smaragd und Gold.“*
3. Häng als Vorlage diese beiden Dateien an:
   - `looks\vinyl\look.py`
   - `looks\vinyl\anim.py`
4. Lass dir Vorschaubilder zeigen und verbessere den Look so lange, bis er dir gefällt.
5. Lade den fertigen Ordner herunter. Lege ihn so ab: `Mix-Studio\looks\<name>\`. Darin müssen `look.py`, `anim.py` (falls benutzt) und `fonts\` liegen.
6. Starte Mix-Studio neu. Der Look erscheint im Menü „Look“.

---

```
AUFTRAG: Baue einen neuen animierten Loop-Look für mein Programm „Funghis Mix-Studio“
(DJ-Mix-Videos für YouTube, 1920x1080, 30 fps). Als Qualitäts- und Code-Vorlage hänge ich
look.py und anim.py vom Look „Vinyl“ an. Halte dich bitte genau an diese Schnittstelle:

ORDNER  looks/<name>/look.py  (+ eigene Hilfsdateien wie anim.py, + fonts/ mit OFL-Schriften)
ERLAUBT  nur numpy, opencv-python (cv2), opensimplex, Pillow, Standardbibliothek. ffmpeg ist da.

look.py MUSS enthalten:
  NAME      = "Anzeigename"
  BEAT_SYNC = True/False       # True: Bewegungen im Takt (wie die Platte in Vinyl)
  LOOP      = int              # Länge des Loops in Frames (30 fps)
                               # bei BEAT_SYNC: LOOP = round(BARS * 4 * 60 / BPM * 30)
  REGLER    = [ ... ]          # Regler für die Oberfläche, Beispiele:
     {"key": "PALETTE", "label": "Farben", "choices": ["A", "B"], "default": "A"}
     {"key": "SEED", "label": "Muster", "min": 1, "max": 9999, "default": 7, "wuerfel": True}
     {"key": "GLOW", "label": "Leuchten", "min": 0, "max": 100, "default": 50}
ZWEISPRACHIG (Mix-Studio gibt es auf Deutsch und Englisch), bitte zusätzlich:
  NAME_EN   = "English name"
  in jedem Regler "label_en": "English label", bei Auswahl-Reglern zusätzlich
  "choices_en": [...] in derselben Reihenfolge wie "choices" (die deutschen Werte bleiben die internen)
  def setup() -> state                 # einmal pro Prozess: Caches, Sprites, Text-Ebene
  def render(f, state) -> np.ndarray   # Bild f (0..LOOP-1), uint8, Form (1080, 1920, 3), RGB
  def preview_frames() -> [(name, f), ...]   # optional: 4 aussagekräftige Vorschau-Frames

EINSTELLUNGEN kommen als Umgebungsvariablen (os.environ), nie als Kommandozeile:
  TITLE, SUB            Titel und Untertitel
  ARTIST                Text unten links (Default "dj funghi"), leer = nichts zeichnen
  DATE                  Text unten rechts (meist Datum), leer = nichts zeichnen
  BPM, BARS, OFFSET     bei BEAT_SYNC; Mix-Studio misst sie selbst. Defaults: BPM 145, BARS 29
  jeder REGLER-key      z. B. int(os.environ.get("GLOW", 50))

PFLICHT:
- Nahtlos: render(LOOP) muss render(0) entsprechen. Alles, was sich bewegt, läuft
  ganze Zyklen pro Loop (siehe BG_CYC, REVS, WOB, ST_CYC in Vinyl).
- render(f) muss für jedes f unabhängig funktionieren (Mix-Studio rendert parallel in
  mehreren Prozessen, jeder ruft setup() selbst auf, und die Bilder werden nicht der Reihe nach berechnet).
- Caches (z. B. Fließfeld-Keyframes) nach Seed getrennt in looks/<name>/cache/ ablegen.
- Kein __main__-Zwang. Testen kannst du mit:
    import look; s = look.setup(); Image.fromarray(look.render(0, s)).save("test.png")
- Ziel: unter ca. 1 s Rechenzeit pro Bild.
- Lizenzfreie Schriften (OFL) mit in fonts/ legen.

QUALITÄT wie Vinyl:
- dunkler Grund, 2–3 abgestimmte Farben
- ein klares Hauptmotiv mit Glanz/Glow
- feine Partikel und Linien, Bewegungsunschärfe (Subframes), Vignette und Körnung
- edle Schrift mit Sperrung, Titel oben, ARTIST unten links, DATE unten rechts
- Hintergrund hinter Text und Motiv leicht freiräumen

Liefere am Ende den kompletten Ordner looks/<name>/ zum Herunterladen.
```

---

## Wenn ein Look Fehler wirft

Mix-Studio zeigt den Fehlertext in einer Meldung an. Kopiere ihn in denselben Chat und schreib dazu: *„Mix-Studio meldet das hier.“*
