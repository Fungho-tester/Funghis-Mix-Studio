# -*- coding: utf-8 -*-
"""Sprache: Deutsch / English.

Im Code steht jeder sichtbare Text auf Deutsch in T("…"). Ist Englisch eingestellt, kommt die Übersetzung
aus EN. Platzhalter wie {name} werden in beiden Sprachen gleich gefüllt: T("Hallo {name}", name=x).
Fehlt eine Übersetzung, erscheint der deutsche Text (kein Absturz).

Looks: Regler-Beschriftungen, Farbpaletten, Vorschau-Namen und Look-Namen übersetzt LOOK_EN / LOOK_NAMEN_EN.
Ein Look kann das auch selbst: NAME_EN, im REGLER "label_en" und "choices_en" (gleiche Reihenfolge wie "choices").
"""
import locale

SPRACHE = "de"
SPRACHEN = ("de", "en")


def system_sprache():
    """Deutsch, wenn Windows auf Deutsch läuft – sonst Englisch."""
    try:
        import ctypes
        return "de" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x07 else "en"
    except Exception:
        name = (locale.getlocale()[0] or "").lower()
        return "de" if name.startswith(("de", "german")) else "en"


def setze(sprache):
    global SPRACHE
    SPRACHE = sprache if sprache in SPRACHEN else system_sprache()
    return SPRACHE


def T(text, **werte):
    s = EN.get(text, text) if SPRACHE == "en" else text
    return s.format(**werte) if werte else s


def look_wort(text):
    return LOOK_EN.get(text, text) if SPRACHE == "en" else text


def look_name(ordner):
    return LOOK_NAMEN_EN.get(ordner, ordner) if SPRACHE == "en" else ordner


def regler_label(r):
    label = r.get("label", r["key"])
    return (r.get("label_en") or LOOK_EN.get(label, label)) if SPRACHE == "en" else label


def regler_auswahl(r):
    """{interner Wert: angezeigter Text} für ein Auswahl-Menü eines Reglers."""
    werte = list(r["choices"])
    if SPRACHE != "en":
        return {w: w for w in werte}
    eigene = r.get("choices_en") if len(r.get("choices_en") or []) == len(werte) else None
    anzeige = {}
    for i, w in enumerate(werte):
        a = eigene[i] if eigene else LOOK_EN.get(w, w)
        anzeige[w] = a if a not in anzeige.values() else f"{a} ({w})"
    return anzeige


MONATE_EN = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def datum(tag):
    return f"{MONATE_EN[tag.month - 1]} {tag.day}, {tag.year}" if SPRACHE == "en" else tag.strftime("%d.%m.%Y")


# Texte im Video, die man unter „Extras“ ändern kann (leer = Standard der eingestellten Sprache)
STANDARD_TEXTE = {
    "outro_text": {"de": "Danke fürs Zuhören!", "en": "Thanks for listening!"},
    "hk_hinweis": {"de": "Ganzer Mix auf YouTube", "en": "Full mix on YouTube"},
}

# ====================================================================== Programm
EN = {
    # Ordner & Dateien
    "fertig": "output",
    " (YouTube-Beschreibung)": " (YouTube description)",
    " (Hochkant ab {m}m{s}s)": " (vertical from {m}m{s}s)",
    # Kopf
    "Mix rein  ·  Look wählen  ·  Video raus": "Mix in  ·  pick a look  ·  video out",
    "Bitte warten, bis das Video fertig ist.": "Please wait until the video is finished.",
    # Mix
    "Dein Mix": "Your mix",
    "Mix hierher ziehen – oder klicken": "Drag your mix here – or click",
    "Ohne Mix rechnet die Vorschau mit 145 BPM.": "Without a mix, the preview uses 145 BPM.",
    "Mix wählen": "Choose mix",
    "Alle Dateien": "All files",
    "Bitte eine Audiodatei reinziehen (WAV, MP3, FLAC, AIFF).": "Please drop an audio file (WAV, MP3, FLAC, AIFF).",
    "Takt wird analysiert …  (anderen Mix? einfach drüberziehen)":
        "Analyzing the beat …  (other mix? just drop it on top)",
    "Takt wird analysiert … (ca. 20 s)": "Analyzing the beat … (about 20 s)",
    "Takt-Analyse: ": "Beat analysis: ",
    "Takt-Analyse fehlgeschlagen: {fehler}": "Beat analysis failed: {fehler}",
    "Länge {zeit}  ·  anderen Mix? einfach drüberziehen": "Length {zeit}  ·  other mix? just drop it on top",
    "sehr sauber": "very tight",
    "unruhig (Tempowechsel?)": "unsteady (tempo changes?)",
    "♪  {bpm} BPM  ·  Takt {guete} ({anteil} der Kicks im Raster)":
        "♪  {bpm} BPM  ·  beat {guete} ({anteil} of kicks on the grid)",
    "Mix wird eingelesen …": "Reading the mix …",
    "Bassdrum wird gesucht …": "Finding the kick drum …",
    "Tempo wird bestimmt …": "Detecting the tempo …",
    "Tempo wird auf 0,001 BPM genau gesucht …": "Fine-tuning the tempo to 0.001 BPM …",
    # Vorschau
    "Vorschau": "Preview",
    "🖼  Vorschau neu": "🖼  Refresh preview",
    "▶  Probe-Clip (8 s mit Ton)": "▶  Test clip (8 s with sound)",
    "Klick auf ein Bild = groß": "Click a picture = full size",
    "Vorschau wird gerechnet … (neues Muster: ca. 15 s)": "Rendering preview … (new pattern: about 15 s)",
    "Vorschau: Bild {i} von 4 …": "Preview: picture {i} of 4 …",
    "Vorschau-Fehler, siehe Meldung.": "Preview error, see message.",
    "✓  Vorschau aktuell.": "✓  Preview up to date.",
    "⏳  Probe-Clip …": "⏳  Test clip …",
    "Probe-Clip: Bild {a} von {b}": "Test clip: frame {a} of {b}",
    "Probe-Clip ab {zeit} im Mix spielt im Video-Player.": "Test clip from {zeit} in the mix is playing in your video player.",
    # Look
    "＋ Neuer Look": "＋ New look",
    "Voreinstellung": "Preset",
    "💾  Speichern": "💾  Save",
    "Look wird geladen …": "Loading look …",
    "●  Tanzt im Takt deines Mixes.": "●  Dances to the beat of your mix.",
    "   Loop: {takte} Takte = {sek} s": "   Loop: {takte} bars = {sek} s",
    "●  Ruhiger Loop, nicht taktgebunden.": "●  Calm loop, not tied to the beat.",
    "🎲  würfeln": "🎲  shuffle",
    "↺  Standardwerte": "↺  Defaults",
    "Feinschliff": "Fine-tuning",
    # Text
    "Text im Video": "Text in the video",
    "Titel": "Title",
    "Untertitel": "Subtitle",
    "DJ-Name": "DJ name",
    "Datum": "Date",
    "DJ-Name steht unten links, Datum unten rechts. Leer lassen = wird nicht angezeigt.":
        "DJ name goes bottom left, date bottom right. Leave empty = not shown.",
    # Bauen
    "Video bauen": "Build video",
    "🎬  Video bauen": "🎬  Build video",
    "⏳  Baue Video …": "⏳  Building video …",
    "Tracknamen": "Track names",
    "Intro & Abspann": "Intro & outro",
    "Musik-Reaktion": "Music reaction",
    "Mehrere Looks": "Multiple looks",
    "⚙  Extras …": "⚙  Extras …",
    "📱  Hochkant-Clip": "📱  Vertical clip",
    "📝  Tracklist": "📝  Tracklist",
    "Qualität": "Quality",
    "📂  Ordner „fertig“": "📂  Output folder",
    "■  Abbrechen": "■  Cancel",
    "Zieh deinen Mix ins Fenster.": "Drag your mix into the window.",
    "Bereit. Look einstellen und „Video bauen“ klicken.": "Ready. Set up your look and click “Build video”.",
    "Erst deinen Mix reinziehen.": "Drop your mix in first.",
    "Die Takt-Analyse läuft noch. Einen Moment …": "The beat analysis is still running. One moment …",
    "„Mehrere Looks“ ist an, aber unter ⚙ Extras ist noch kein weiterer Look ausgewählt.\n\n"
    "Trotzdem nur mit diesem einen Look bauen?":
        "“Multiple looks” is on, but no other look is selected under ⚙ Extras yet.\n\n"
        "Build with just this one look anyway?",
    "„{name}“ gibt es schon.\nÜberschreiben?": "“{name}” already exists.\nOverwrite?",
    "Schritt 1 von 4: Loop{nr} malen – Bild {x} von {y} ({sek} s Loop)":
        "Step 1 of 4: painting loop{nr} – frame {x} of {y} ({sek} s loop)",
    "Schritt 2 von 4: Loop kodieren – {p} %": "Step 2 of 4: encoding loop – {p} %",
    "Lautstärke-Verlauf des Mixes wird gemessen …": "Measuring the loudness of the mix …",
    "Schritt 3 von 4: Video zusammenbauen ({womit}) – {p} %": "Step 3 of 4: assembling video ({womit}) – {p} %",
    "Schritt 3 von 4: Mix drunterlegen – {p} %": "Step 3 of 4: adding the mix – {p} %",
    "Schritt 4 von 4: Thumbnail und YouTube-Beschreibung …": "Step 4 of 4: thumbnail and YouTube description …",
    "Tracknamen waren an, aber es gibt noch keine Tracklist zu diesem Mix.":
        "Track names were on, but there is no tracklist for this mix yet.",
    "YouTube zeigt Kapitel erst ab 3 Einträgen an.": "YouTube only shows chapters with 3 or more entries.",
    "  ·  noch ca. {zeit}": "  ·  about {zeit} left",
    "✅ Fertig in {zeit}: {name} ({gb} GB), dazu Loop, Thumbnail und YouTube-Beschreibung.":
        "✅ Done in {zeit}: {name} ({gb} GB), plus loop, thumbnail and YouTube description.",
    "Fertig!\n\n{name}\n\nOrdner öffnen?": "Done!\n\n{name}\n\nOpen folder?",
    "Abgebrochen.": "Cancelled.",
    "❌ Fehler, siehe Meldung.": "❌ Error, see message.",
    "Breche ab …": "Cancelling …",
    "Es wird gerade gebaut. Wirklich beenden?": "A video is being built. Quit anyway?",
    "Prozessor": "CPU",
    "AMD-Grafikkarte": "AMD graphics card",
    "NVIDIA-Grafikkarte": "NVIDIA graphics card",
    "Intel-Grafik": "Intel graphics",
    # Hochkant
    "⏳  Hochkant-Clip …": "⏳  Vertical clip …",
    "Die Startstelle für den Hochkant-Clip bitte als Minuten:Sekunden eintragen, z. B. 23:45 (unter ⚙ Extras).":
        "Please enter the start of the vertical clip as minutes:seconds, e.g. 23:45 (under ⚙ Extras).",
    "Suche die stärkste Stelle im Mix …": "Finding the strongest part of the mix …",
    "Hochkant-Clip ab {zeit}: Bild {x} von {y}": "Vertical clip from {zeit}: frame {x} of {y}",
    "Hochkant-Clip wird zusammengesetzt …": "Assembling vertical clip …",
    "✅ Hochkant-Clip fertig: {name}": "✅ Vertical clip done: {name}",
    # Tracklist
    "Tracklist": "Tracklist",
    "Tracklist zu „{name}“": "Tracklist for “{name}”",
    "Erst deinen Mix reinziehen – die Tracklist gehört zum Mix.": "Drop your mix in first – the tracklist belongs to the mix.",
    "Eine Zeile pro Track mit Startzeit im Mix, zum Beispiel:\n0:00 Künstler - Titel\n4:35 Künstler - Titel\n"
    "1:02:10 Künstler - Titel\nCUE-Dateien gehen auch. Eine gleichnamige .txt oder .cue neben dem Mix wird "
    "automatisch geladen.":
        "One line per track with its start time in the mix, for example:\n0:00 Artist - Title\n4:35 Artist - Title\n"
        "1:02:10 Artist - Title\nCUE files work too. A .txt or .cue with the same name next to the mix is "
        "loaded automatically.",
    "✓  {n} Tracks erkannt  ·  erster bei {a}  ·  letzter bei {b}": "✓  {n} tracks found  ·  first at {a}  ·  last at {b}",
    "Noch keine Zeile mit Startzeit erkannt.": "No line with a start time found yet.",
    "Tracklist laden": "Load tracklist",
    "📂  Datei laden …": "📂  Load file …",
    "Leeren": "Clear",
    "✓  Übernehmen": "✓  Apply",
    "Abbrechen": "Cancel",
    # Extras
    "Extras": "Extras",
    "Mehrere Looks: unter ⚙ Extras auswählen, welche Looks dazukommen.":
        "Multiple looks: choose under ⚙ Extras which looks to add.",
    "Tracknamen: über „📝 Tracklist“ die Startzeiten der Tracks eintragen.":
        "Track names: enter the start times of your tracks via “📝 Tracklist”.",
    "Dein Logo": "Your logo",
    "Logo wählen": "Choose logo",
    "Bild": "Image",
    "Wählen …": "Choose …",
    "Erscheint im Intro, im Abspann, im Thumbnail und im Hochkant-Clip.\n"
    "Am besten ein PNG mit durchsichtigem Hintergrund.":
        "Shown in the intro, the outro, the thumbnail and the vertical clip.\n"
        "Best: a PNG with a transparent background.",
    "Text im Abspann": "Outro text",
    "Intro: 5 s Titelkarte mit Logo, Bild und Ton blenden weich auf.\n"
    "Abspann: die letzten 20 s – Bild dunkler, Platz für YouTube-Endkarten.":
        "Intro: 5 s title card with logo, picture and sound fade in softly.\n"
        "Outro: the last 20 s – darker picture, room for YouTube end screens.",
    "Stärke": "Strength",
    "Bei Drops leuchtet das Bild auf und die Farben werden kräftiger,\nin ruhigen Passagen wird es sanfter.":
        "On drops the picture lights up and colors get stronger,\nin quiet parts it calms down.",
    "Export": "Export",
    "Grafikkarte – schneller  ({name} erkannt)": "Graphics card – faster  ({name} found)",
    "Grafikkarte – keine gefunden, nutzt den Prozessor": "Graphics card – none found, using the CPU",
    "Prozessor (x264) – langsamer, minimal kleinere Dateien": "CPU (x264) – slower, slightly smaller files",
    "Gilt fürs Zusammenbauen mit Extras (Tracknamen, Intro, Reaktion, Look-Wechsel).":
        "Used when assembling with extras (track names, intro, reaction, look changes).",
    "Wechsel alle": "Change every",
    "Minuten, weich überblendet": "minutes, with a soft crossfade",
    "Startet mit „{name}“, danach im Wechsel:": "Starts with “{name}”, then rotates through:",
    "Jeder Look nutzt seine zuletzt eingestellten Regler und braucht\neigene Rechenzeit (je ca. 5–9 Minuten).":
        "Each look uses its last slider settings and needs its own\nrender time (about 5–9 minutes each).",
    "Hochkant-Clip (TikTok · Reels · Shorts)": "Vertical clip (TikTok · Reels · Shorts)",
    "Länge": "Length",
    "Startstelle": "Start",
    "Knopf-Text": "Button text",
    "Länge in Sekunden. Startstelle als Minuten:Sekunden, z. B. 23:45 –\n"
    "leer = automatisch die stärkste Stelle im Mix (auf den Takt genau).":
        "Length in seconds. Start as minutes:seconds, e.g. 23:45 –\n"
        "empty = the strongest part of the mix, picked automatically (on the beat).",
    "Die Schalter für die Extras sitzen unten im Hauptfenster.": "The switches for the extras are at the bottom of the main window.",
    "✓  Fertig": "✓  Done",
    # Voreinstellungen
    "Name für diese Voreinstellung (z. B. „Pilz-Disco-Setup“):": "Name for this preset (e.g. “Mushroom disco setup”):",
    "„{name}“ gibt es schon. Überschreiben?": "“{name}” already exists. Overwrite?",
    "Voreinstellung „{name}“ gespeichert: Look, Regler, Untertitel, DJ-Name und Extras.":
        "Preset “{name}” saved: look, sliders, subtitle, DJ name and extras.",
    "Der Look „{name}“ aus dieser Voreinstellung ist nicht mehr da.": "The look “{name}” from this preset no longer exists.",
    "Voreinstellung „{name}“ geladen.": "Preset “{name}” loaded.",
    "Erst oben eine Voreinstellung auswählen.": "Choose a preset above first.",
    "Voreinstellung „{name}“ löschen?": "Delete preset “{name}”?",
    # Fehler
    "Keine Looks gefunden in\n{pfad}": "No looks found in\n{pfad}",
    "Der Look ist mit einem Fehler abgebrochen:": "The look stopped with an error:",
    "Der Look hat keine Infos geliefert.": "The look did not return any info.",
    "FFmpeg ist beim Schritt „{was}“ gescheitert:": "FFmpeg failed at step “{was}”:",
    "Teilstück {nr} ist abgebrochen:": "Part {nr} stopped:",
    "Look wird vorbereitet …": "Preparing look …",
    "Keine Bilder für das Thumbnail.": "No pictures for the thumbnail.",
    "Zusammenfügen": "joining parts",
    "Kodieren (1/2)": "encoding (1/2)",
    "Kodieren (2/2)": "encoding (2/2)",
    "Zusammenbau": "assembling",
    "Probe-Clip": "Test clip",
    "Thumbnail": "thumbnail",
    "Endmontage": "final assembly",
    "Hochkant-Clip": "vertical clip",
    # Hilfe
    "So funktioniert's": "How it works",
    "Tipps": "Tips",
    "Alles klar!": "Got it!",
    "F1 öffnet diese Hilfe": "F1 opens this help",
    "Mix reinziehen": "Drop in your mix",
    "Zieh deine Mix-Datei (WAV, MP3, FLAC …) ins Fenster oder klick auf das Feld. "
    "Das Tempo wird automatisch erkannt, das dauert ca. 20 Sekunden.":
        "Drag your mix file (WAV, MP3, FLAC …) into the window or click the box. "
        "The tempo is detected automatically, which takes about 20 seconds.",
    "Look wählen": "Pick a look",
    "Im Menü „Look“ suchst du dir eine Optik aus. Jeder Look tanzt im Takt deines Mixes.":
        "Choose a visual style in the “Look” menu. Every look dances to the beat of your mix.",
    "Texte eintragen": "Enter your texts",
    "Titel, Untertitel, unten links dein DJ-Name, unten rechts z. B. das Datum. "
    "Was leer bleibt, erscheint auch nicht im Video.":
        "Title, subtitle, your DJ name bottom left, e.g. the date bottom right. "
        "Anything left empty won't appear in the video.",
    "An den Reglern drehen": "Play with the sliders",
    "Farben, Muster (🎲 würfelt ein neues), Leuchten … Die vier Vorschaubilder "
    "rechnen sich nach jeder Änderung neu. Klick auf ein Bild zeigt es groß.":
        "Colors, pattern (🎲 shuffles a new one), glow … The four preview pictures "
        "update after every change. Click a picture to see it full size.",
    "8 Sekunden mit Ton, ab Minute 10 deines Mixes. So siehst du, ob alles im Takt sitzt.":
        "8 seconds with sound, from minute 10 of your mix. That shows you whether everything is on the beat.",
    "Extras anschalten": "Switch on extras",
    "Unten: Tracknamen, Intro & Abspann, Musik-Reaktion, mehrere Looks. "
    "Logo, Stärke, Look-Wechsel usw. stellst du unter „⚙ Extras“ ein.":
        "At the bottom: track names, intro & outro, music reaction, multiple looks. "
        "Logo, strength, look changes etc. are set under “⚙ Extras”.",
    "Je nach PC 10–30 Minuten. Danach liegen im Ordner „fertig“ das Video, der Loop allein, "
    "ein Thumbnail und eine YouTube-Beschreibung (mit Kapiteln, wenn es eine Tracklist gibt).":
        "10–30 minutes depending on your PC. Then the “output” folder holds the video, the loop on its own, "
        "a thumbnail and a YouTube description (with chapters if there is a tracklist).",
    "720p ist deutlich schneller, wenn du nur etwas ausprobieren willst.":
        "720p is much faster if you just want to try something out.",
    "Deine Einstellungen pro Look werden gemerkt. „↺ Standardwerte“ setzt sie zurück.":
        "Your settings are remembered for each look. “↺ Defaults” resets them.",
    "„Abbrechen“ stoppt jederzeit, ohne etwas kaputt zu machen.": "“Cancel” stops at any time without breaking anything.",
    "Eigene Looks kannst du dir von Claude bauen lassen. Die Anleitung öffnet sich über „Neuer Look“.":
        "You can have Claude build your own looks. “New look” opens the guide.",
    "„📱 Hochkant-Clip“ macht 15–60 s im Format 9:16 für TikTok, Reels und Shorts – von selbst an der "
    "stärksten Stelle deines Mixes.":
        "“📱 Vertical clip” makes 15–60 s in 9:16 for TikTok, Reels and Shorts – automatically from the "
        "strongest part of your mix.",
    "Liegt neben dem Mix eine gleichnamige .txt oder .cue mit der Tracklist, wird sie automatisch geladen.":
        "If a .txt or .cue tracklist with the same name sits next to the mix, it is loaded automatically.",
    "„💾 Speichern“ bei Voreinstellung merkt sich Look, Regler und Extras unter einem Namen.":
        "“💾 Save” next to Preset stores look, sliders and extras under a name.",
}

# ====================================================================== Looks
LOOK_NAMEN_EN = {
    "aetherwellen": "ether-waves", "farbtunnel": "color-tunnel", "fraktalrausch": "fractal-rush",
    "goa-pilz": "goa-shroom", "goldene-zwanziger": "golden-twenties", "hochspannung": "high-voltage",
    "interferenz": "interference", "kassette": "cassette", "konfetti-party": "confetti-party",
    "lavalampe": "lava-lamp", "mandala": "mandala", "mycel": "mycelium", "myzel-leuchten": "mycelium-glow",
    "neonregen": "neon-rain", "orbit": "orbit", "oszilloskop": "oscilloscope", "papierkraniche": "paper-cranes",
    "pilz-disco": "shroom-disco", "pilz-trip": "shroom-trip", "pilzplanet": "shroom-planet",
    "pixel-arcade": "pixel-arcade", "polarnacht": "polar-night", "retrowelle": "retro-wave",
    "rillenglanz": "groove-shine", "saeurebad": "acid-bath", "sakura-nacht": "sakura-night",
    "silvesternacht": "new-years-eve", "sternbilder": "constellations", "tiefsee": "deep-sea",
    "tropennacht": "tropical-night", "vinyl": "vinyl",
}

LOOK_EN = {
    # ---- Regler
    "Farben": "Colors", "Muster": "Pattern", "Leuchten": "Glow", "Beat-Puls": "Beat pulse",
    "Farbenspiel": "Color play", "Noten": "Notes", "Flug-Radios": "Flying radios", "Lichtstreifen": "Light streaks",
    "Spiralen-Drall": "Spiral twist", "Leuchtkanten": "Glowing edges", "Fraktal-Form": "Fractal shape",
    "Farbbänder (dicht)": "Color bands (density)", "Zucken im Takt": "Twitch on the beat", "Funken": "Sparks",
    "Tupfen & Sporen": "Dots & spores", "Kaleidoskop": "Kaleidoscope", "Fadenbild": "Thread picture",
    "Lichtwellen": "Light waves", "Déco-Muster": "Deco pattern", "Champagnerperlen": "Champagne bubbles",
    "Glitzer": "Glitter", "Platinen-Muster": "Circuit pattern", "Farbwellen": "Color waves", "Blitze": "Lightning",
    "Leiterbahn-Impulse": "Circuit pulses", "Schwebende Bauteile": "Floating parts", "Tanzbahnen": "Dance paths",
    "Ringdichte": "Ring density", "Schärfe der Linien": "Line sharpness", "Zentren tanzen": "Dancing centers",
    "Pegel-Muster": "Meter pattern", "LED-Pegel": "LED meters", "Bandsalat": "Tape tangle",
    "Kassette hüpft": "Cassette bounces", "Konfetti-Wurf": "Confetti throw", "Konfetti-Menge": "Confetti amount",
    "Luftballons": "Balloons", "Lichtkreise": "Light circles", "Blasen-Muster": "Bubble pattern",
    "70er-Ringe": "70s rings", "Nebenlampen": "Side lamps", "Drehung": "Rotation", "Lauflichter": "Chaser lights",
    "Hintergrund-Muster": "Background pattern", "Fadenmuster": "Thread pattern", "Anzahl Fäden": "Number of threads",
    "Loop-Länge (s, kürzer = schneller)": "Loop length (s, shorter = faster)", "Nebel": "Fog", "Sporen": "Spores",
    "Myzel-Impulse": "Mycelium pulses", "Glühwürmchen": "Fireflies", "Schriftzug": "Sign text", "Regen": "Rain",
    "Tropfen an der Scheibe": "Drops on the glass", "Neon-Flackern": "Neon flicker", "Sternennebel": "Star nebula",
    "Monde": "Moons", "Kometen": "Comets", "Figuren-Reihenfolge": "Figure order", "Nachleuchten": "Afterglow",
    "Wellenform unten": "Waveform at the bottom", "Raster": "Grid", "Landschaft": "Landscape",
    "Anzahl Kraniche": "Number of cranes", "Papierlagen wippen": "Paper layers sway", "Schattentiefe": "Shadow depth",
    "Tupfen & Glitzer": "Dots & glitter", "Scheinwerfer": "Spotlights", "Spiegelkugel-Punkte": "Mirror-ball dots",
    "Pilz wippt": "Mushroom sways", "Tupfen-Muster": "Dot pattern", "Spirale": "Spiral", "Pilze hüpfen": "Mushrooms hop",
    "Sporen-Funken": "Spore sparks", "Planet & Sterne": "Planet & stars", "Sterne": "Stars",
    "Sternschnuppen": "Shooting stars", "Pilz hüpft": "Mushroom hops", "Scroll-Tempo": "Scroll speed",
    "Röhrenbild-Zeilen": "CRT lines", "Kristallform": "Crystal shape", "Nordlicht": "Northern lights",
    "Schnee": "Snow", "Eisnadeln": "Ice needles", "Gitter-Tempo": "Grid speed", "Palmen": "Palm trees",
    "Scanlines": "Scanlines", "Clubrauch": "Club smoke", "Lichtkegel": "Light beams", "Equalizer": "Equalizer",
    "Schlieren-Muster": "Swirl pattern", "Verwirbelung": "Turbulence", "Glanz": "Shine", "Seifenblasen": "Soap bubbles",
    "Zweigform": "Branch shape", "Blütenblätter": "Petals", "Wolken": "Clouds", "Wellenringe": "Ripples",
    "Feuerwerk-Dichte": "Firework density", "Größe der Bursts": "Burst size", "Rauch": "Smoke",
    "Himmelsblitz": "Sky flash", "Sternenhimmel": "Starry sky", "Milchstraße": "Milky Way", "Astrolabium": "Astrolabe",
    "Namen der Sternbilder": "Constellation names", "Lichtstrahlen": "Light rays", "Plankton": "Plankton",
    "Luftblasen": "Air bubbles", "Quallen im Hintergrund": "Jellyfish in the background",
    "Blätter & Wolken": "Leaves & clouds", "Blätter wiegen": "Leaves sway", "Glitzern auf dem Wasser": "Sparkle on the water",
    "Wolkenschleier": "Cloud veil", "Kick-Stärke": "Kick strength", "Spektrum-Ring": "Spectrum ring",
    "Glitzerstaub": "Glitter dust",
    # ---- Farbpaletten
    "Bernstein": "Amber", "Mitternacht": "Midnight", "Bordeaux": "Bordeaux", "Smaragd": "Emerald",
    "Regenbogen": "Rainbow", "Neon": "Neon", "Feuer": "Fire", "Gift": "Toxic", "Acid": "Acid", "Lava": "Lava",
    "Eisblume": "Frost flower", "Schwarzlicht": "Blacklight", "Psy-Grün": "Psy green", "Sonnenaufgang": "Sunrise",
    "Ozean": "Ocean", "Gatsby-Gold": "Gatsby gold", "Champagner-Rosé": "Champagne rosé", "Nachtblau": "Night blue",
    "Neon-Nacht": "Neon night", "Kupfer-Türkis": "Copper turquoise", "Plasma": "Plasma", "Polarlicht": "Aurora",
    "RGB": "RGB", "Pop-Art": "Pop art", "Sonnenuntergang": "Sunset", "Retro-Pink": "Retro pink", "Chrom": "Chrome",
    "Gold": "Gold", "Mint": "Mint", "Geburtstag": "Birthday", "Gold & Silber": "Gold & silver", "Pastell": "Pastel",
    "Klassik": "Classic", "Lila-Pink": "Purple pink", "Grün-Blau": "Green blue", "Gold-Indigo": "Gold indigo",
    "Lotus": "Lotus", "Türkis-Kupfer": "Turquoise copper", "Smaragd-Silber": "Emerald silver", "Mycel": "Mycelium",
    "Lila-Gold": "Purple gold", "Glut": "Embers", "Wald": "Forest", "Eis": "Ice", "Biolumineszenz": "Bioluminescence",
    "Mondpilz": "Moon mushroom", "Zauberwald": "Enchanted forest", "Pink-Cyan": "Pink cyan",
    "Rot-Blau": "Red blue", "Grün-Violett": "Green violet", "Bernstein-Blau": "Amber blue", "Saturn-Gold": "Saturn gold",
    "Kosmos-Violett": "Cosmic violet", "Eisriese": "Ice giant", "Mars-Glut": "Mars glow", "Phosphor": "Phosphor",
    "Eisblau": "Ice blue", "Synthwave": "Synthwave", "Abendrot": "Afterglow red", "Kirschblüte": "Cherry blossom",
    "Herbst": "Autumn", "Disco": "Disco", "Hippie": "Hippie", "Zuckerwatte": "Cotton candy", "Nacht": "Night",
    "Lila": "Purple", "Morgenrot": "Dawn", "Gameboy": "Gameboy", "Rosa Dämmerung": "Pink dusk",
    "Goldnacht": "Golden night", "Miami": "Miami", "Outrun": "Outrun", "Cyber-Grün": "Cyber green",
    "Eis-Neon": "Ice neon", "Club-Rot": "Club red", "Schwarz-Gold": "Black gold", "Neon-Blau": "Neon blue",
    "Smaragd-Lounge": "Emerald lounge", "Ölfilm": "Oil slick", "Bonbon": "Candy", "Galaxie": "Galaxy",
    "Mondnacht": "Moonlit night", "Pflaumenblüte": "Plum blossom", "Silberblüte": "Silver blossom",
    "Champagner": "Champagne", "Royal": "Royal", "Bunt": "Colorful", "Silber": "Silver",
    "Mitternachtsblau": "Midnight blue", "Koralle": "Coral", "Abyss": "Abyss", "Lagune": "Lagoon", "Violett": "Violet",
    # ---- Vorschau-Bilder
    "Anfang": "Start", "Viertel": "Quarter", "Mitte": "Middle", "Dreiviertel": "Three quarters",
    "Abklingen": "Fading out", "Aufblühen": "Blooming", "Blasen steigen": "Bubbles rising",
    "Blüte voll offen": "Blossom fully open", "Druckwelle": "Shockwave", "Eisnadeln auf der Eins": "Ice needles on the one",
    "Funkenregen": "Shower of sparks", "Gleiten": "Gliding", "Große Chrysantheme": "Big chrysanthemum",
    "Im Flug": "In flight", "Impulse unterwegs": "Pulses travelling", "Kick auf der 1": "Kick on the 1",
    "Kick auf der 3": "Kick on the 3", "Komet": "Comet", "Konfetti fällt": "Confetti falling",
    "Konfetti-Schuss": "Confetti blast", "Laterne glüht": "Lantern glowing", "Lautsprecher-Puls": "Speaker pulse",
    "Lichtwelle auf der Eins": "Light wave on the one", "Nadeln verglühen": "Needles burning out",
    "Neon stottert": "Neon stutters", "Perlenschauer": "Shower of bubbles", "Rakete steigt": "Rocket rising",
    "Schwimmstoß": "Swim stroke", "Sporenwolke": "Spore cloud", "Sprung": "Jump", "Spät": "Late",
    "Sternbild entsteht": "Constellation forming", "Sternschnuppe": "Shooting star", "Taktschlag": "Beat",
    "Taktschlag mit Blitzen": "Beat with lightning", "Vollständig": "Complete", "Welle auf der Eins": "Wave on the one",
    "Welle läuft": "Wave travelling", "Zwischen den Schlägen": "Between beats", "zwischen den Schlägen": "between beats",
    "Überblendung": "Crossfade",
}
