# Funghis Mix-Studio – Technik-Übersicht

Für Leute, die den Code lesen wollen. Die Bedienung steht in `LIESMICH.txt`.

## Worum es geht

Mix-Studio macht aus einem DJ-Mix (WAV/MP3, 1–2 h) ein YouTube-Video in 1080p30.
Dafür wird ein **animierter Loop von 30–90 s** gerendert, der **taktgenau** zum Mix passt.
Der Loop wird dann per `-stream_loop` unter den kompletten Mix gelegt, ohne ihn neu zu kodieren.
Die Grafik ist komplett prozedural: Fließfelder, Partikel, Sprites aus Pillow und Glow.
Es gibt keine Bild-Assets außer den Schriften.

Wie es entstanden ist: Der Auftraggeber programmiert nicht selbst. Den Code haben Claude Code
und Claude (claude.ai) nach seinen Vorgaben geschrieben, in mehreren Runden mit visueller Kontrolle.
Variablen und Kommentare sind deshalb auf Deutsch.

## Aufbau

```
mix_studio.py   Tk-GUI (tkinterdnd2): Drop, Look-Auswahl, dynamische Regler, 4 Vorschaubilder,
                Probe-Clip, Fortschritt. Rechnet selbst nichts, startet nur Prozesse.
oberflaeche.py  Aussehen: Farben, Kopfzeile mit Logo (bilder/logo.png, Fenstersymbol aus
                bilder/maskottchen.png), Karten, Schieberegler, Hilfe-Fenster („?“ bzw. F1).
                Fehlen die Bilder, zeichnet es ersatzweise einen Fliegenpilz.
takt.py         Tempo-/Phasenanalyse des Mixes -> BPM, BARS, LOOP, OFFSET
bauen.py        Orchestrierung: Looks finden, runner-Prozesse starten, Teilstücke zusammenfügen,
                2-Pass-Kodierung, Mix drunterlegen, Thumbnail
runner.py       führt EINEN Look in einem eigenen Prozess aus (info | prepare | preview | render)
looks/<name>/   je ein Look: look.py (Schnittstelle) + eigene Hilfsmodule + fonts/
```

Datenfluss beim Bauen eines Videos:

```
Mix ──takt.py──> BPM/BARS/OFFSET ──(Umgebungsvariablen)──┐
GUI-Regler/Texte ────────────────────────────────────────┤
                                                         v
          runner.py prepare   (einmal: Caches, z. B. Fließfeld-Keyframes je Seed)
          runner.py render ×N (N = Kerne-2, max. 10; jeder rendert einen Frame-Bereich
                               -> rawvideo -> ffmpeg x264 CRF 14 -> teil_XX.mp4)
          ffmpeg concat (copy) -> loop_master.mp4
          ffmpeg 2-Pass x264 6 Mbit/s, GOP 60 -> "<Titel> (Loop).mp4"
          ffmpeg -stream_loop -1 + Mix (AAC 320k), -t als AUSGANGS-Option -> Video
```

## Look-Schnittstelle

Die vollständige Spezifikation steht in `ANLEITUNG_Neuer_Look.md`. Kurzfassung:

```python
NAME, BEAT_SYNC, LOOP, REGLER          # Modul-Konstanten
setup() -> state                       # einmal pro Prozess
render(f, state) -> uint8[1080,1920,3] # Frame f, muss für jedes f unabhängig funktionieren
preview_frames() -> [(name, f), ...]   # optional
```

Die Parameter kommen als **Umgebungsvariablen**: TITLE, SUB, ARTIST, DATE, BPM, BARS, OFFSET und jeder
REGLER-Key. So bleibt ein Look ein ganz normales Skript, das man auch allein testen kann. Das war
wichtig, weil neue Looks im Claude-Chat entstehen und dort ohne Mix-Studio laufen müssen.
`OFFSET` legt `runner.py` auf: es rendert `render((f + OFFSET) % LOOP)`.

## Die interessanten Stellen

- **Nahtloser Loop:** Jede Bewegung läuft eine ganze Zahl von Zyklen pro `LOOP`.
  - Das Fließfeld interpoliert periodisch über 32 Keyframes (Catmull-Rom). Die Keyframes kommen aus 4D-Simplex-Noise auf einem Kreis in der Zeitebene.
  - Ist die Hintergrund-Periode kein Teiler, wird sie minimal skaliert (`BG_SCALE`).
  - Prüfen kann man das mit `render(0) == render(LOOP)`.
- **Taktanalyse (`takt.py`):**
  - Bassdrum-Onset-Hüllkurve (35–140 Hz, Hop 2,9 ms) und Grob-BPM per Autokorrelation in 30-s-Fenstern.
  - Danach Feinsuche auf 0,001 BPM: Gesucht ist das Tempo, bei dem die Beat-**Phase** über den ganzen Mix am kohärentesten ist (gewichtete Phasoren-Summe über 15-s-Fenster).
  - Die Loop-Länge besteht aus ganzen Takten und ist so gewählt, dass sie bei 30 fps fast genau auf ganze Frames fällt (Drift über den ganzen Mix meist < 20 ms).
  - Bei der Feinsuche liegt der Wert auf dem Tempo und nicht nur auf der Grobschätzung: Schon 0,02 BPM Fehler machen nach einer Stunde mehrere hundert ms Versatz.
- **Parallelisierung:** Es gibt keinen gemeinsamen Zustand. Jeder Worker ist ein eigener Prozess mit eigenem `setup()` und eigenem Encoder. Das kostet etwas RAM und Setup-Zeit, macht aber chat-generierte Looks robust: Sie dürfen Modul-Globals verwenden. `cv2.setNumThreads(1)` verhindert Überbelegung.
- **Fortschritt:** Die Worker melden auf stdout Zeilen mit dem Präfix `@@`. Alles andere, was ein Look ausgibt, wird ignoriert.
- **ffmpeg-Fallen**, an denen wir hängengeblieben sind:
  - `-shortest` zusammen mit `-stream_loop -1 -c copy` lässt den Speicher volllaufen.
  - `-t` als Eingangsoption wird bei Copy ignoriert, dann wächst die Datei endlos. Richtig ist `-t` als Ausgangsoption.

Leistung: Ein Bild braucht 0,7–0,8 s auf einem Kern. Ein Loop mit 1400–2600 Frames dauert auf
16 Threads etwa 5–9 Minuten. Das Kodieren und Zusammensetzen eines Videos von 60 Minuten geht in etwa 2 Minuten.

## Bekannte Schwächen (ehrlich)

- **Keine automatischen Tests.** Geprüft wurde von Hand: Naht-Check, Vorschaubilder, Komplettläufe.
- **`anim.py` liegt pro Look als Kopie vor.** Das ist bewusst so, weil Looks eigenständig bleiben und aus dem Chat kommen. Trotzdem ist es Code-Duplikation.
- **Umgebungsvariablen als Parameter-Kanal** sind pragmatisch, aber untypisiert. Eine kleine JSON-Datei pro Lauf wäre sauberer.
- **Nur Windows** wurde getestet. Dazu gehören `CREATE_NO_WINDOW`, `.bat` und `os.startfile`. Der Kern sollte portabel sein.
- **GUI-Threads** übergeben an Tk per `root.after(0, …)`. Das läuft stabil, Tk garantiert es offiziell aber nicht.
- **Keine Paketierung** (pyproject, Installer). Die Abhängigkeiten stehen in `requirements.txt`.
- **Der Takt ist ein festes Raster.** Mixe mit Tempowechseln oder schlecht eingemischten Tracks driften stellenweise um bis zu ca. ¼ Schlag. Eine Beat-Tracking-Karte mit Zeitverzerrung wäre der nächste Schritt.

## Einzelteile ohne GUI ausprobieren

```bat
python takt.py "mein_mix.wav"
set BPM=128& set BARS=29& set TITLE=TEST& python runner.py preview looks\vinyl vorschau_ordner
python runner.py info looks\vinyl
```

Getestet mit Python 3.12.10, numpy 2.5.4, opencv-python 5.1.0, opensimplex 0.4.5.1,
Pillow 13.0.0, tkinterdnd2 0.6.4 und ffmpeg 9.0.2 unter Windows 10 (16 Threads, 16 GB RAM).
