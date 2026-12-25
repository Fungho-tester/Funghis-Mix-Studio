# 🎛️ Funghis Mix-Studio

**Ein kostenloses Werkzeug, das aus Ihrem DJ-Mix ein ansehnliches Video für YouTube, Instagram und TikTok macht.**
Mix rein, Look aussuchen, „Video bauen“ drücken. Tee kochen. Fertig.

![Das Programmfenster von Funghis Mix-Studio: links Mix und Vorschau, rechts Look, Texte und Regler](bilder/screenshot.png)

---

## Willkommen

Wenn Sie hier gelandet sind, haben Sie wahrscheinlich einen 60-minütigen Mix aufgenommen, der klingt wie pures Gold. Und jetzt sitzen Sie seit drei Tagen vor After Effects oder DaVinci, weil Sie ihn auf YouTube hochladen wollen und ein statisches JPEG sich einfach nicht „richtig“ anfühlt.

Oder Sie haben sich verlaufen. Das passiert. In der Techno-Abteilung eines großen Elektronikmarkts passiert das auch ständig.

## Worum geht es hier?

Ich bin Autor (Self-Publisher, ja, mit KI, nein, nicht ungeprüft) und arbeite eigentlich in einem stinklangweiligen 9-to-5-Job. Nebenbei lege ich auch selbst auf, nach über zehn Jahren Pause und mit der festen Überzeugung, eigentlich keinen Bock mehr zu haben. Und ich kenne DJs. Ich weiß also, dass sich jeder von Ihnen schon mal einen zurechtgezuckelt hat, bis das Visualizer-Video für den nächsten Upload endlich fertig war.

Weil ich weder Zeit noch Lust habe, mich in 400 Ebenen von After Effects einzuarbeiten, habe ich mir mit Hilfe von KI (Claude Code) ein Werkzeug gebaut.

Das Ding funktioniert. Es ist kostenlos. Und Sie dürfen es haben.

## Was macht es?

Funghis Mix-Studio nimmt Ihren Mix (WAV oder MP3, gern ein bis zwei Stunden), misst das Tempo, wirft das Ganze in eine prozedurale Mühle und rendert daraus ein anständiges Video in 1080p.

- **Keine vorgefertigten Clips.** Die Hintergründe (Wellenformen, Lichteffekte, Partikel, Farbverläufe) werden live in Python/numpy aus dem Nichts gerechnet.
- **Audio-Reaktivität.** Das Bild bewegt sich zum Takt. Weil ein statisches Bild zu einem Bassdrop ein Verbrechen gegen die Menschlichkeit ist.
- **31 Looks.** Von Vinyl über Neonregen bis Pilz-Disco. Jeder mit eigenen Reglern für Farben, Muster und Leuchten.
- **Tracknamen im Bild.** Tracklist eintragen, und das Video blendet bei jedem Trackwechsel den Namen ein. Die YouTube-Beschreibung mit Kapiteln schreibt das Programm gleich mit.
- **Mehrere Looks in einem Video.** Alle paar Minuten wechselt die Optik mit weicher Überblendung. Dazu auf Wunsch Intro, Abspann und ein Bild, das bei Drops aufleuchtet.
- **Hochkant-Clip.** 15 bis 60 Sekunden im Format 9:16 für TikTok, Reels und Shorts. Die lauteste Stelle im Mix sucht sich das Programm selbst.
- **Deutsch und Englisch.** Umschalten oben rechts im Fenster.
- **Einfach.** Mix rein, Look aussuchen, „Video bauen“ drücken. Tee kochen. Fertig.

## 🎨 Die Looks

Alle Bilder stammen direkt aus dem Programm, so wie die Looks ab Werk eingestellt sind. Im Video bewegt sich das Ganze natürlich, und zwar im Takt. Nur Mycel lässt sich von keinem Beat hetzen.

<table>
<tr>
<td align="center" width="33%"><img src="bilder/looks/retrowelle.webp" alt="Look „Retrowelle“"><br>Retrowelle</td>
<td align="center" width="33%"><img src="bilder/looks/pixel-arcade.webp" alt="Look „Pixel-Arcade“"><br>Pixel-Arcade</td>
<td align="center" width="33%"><img src="bilder/looks/goa-pilz.webp" alt="Look „Goa-Pilz“"><br>Goa-Pilz</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/neonregen.webp" alt="Look „Neonregen“"><br>Neonregen</td>
<td align="center" width="33%"><img src="bilder/looks/hochspannung.webp" alt="Look „Hochspannung“"><br>Hochspannung</td>
<td align="center" width="33%"><img src="bilder/looks/farbtunnel.webp" alt="Look „Farbtunnel“"><br>Farbtunnel</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/vinyl.webp" alt="Look „Vinyl“"><br>Vinyl</td>
<td align="center" width="33%"><img src="bilder/looks/konfetti-party.webp" alt="Look „Konfetti-Party“"><br>Konfetti-Party</td>
<td align="center" width="33%"><img src="bilder/looks/myzel-leuchten.webp" alt="Look „Myzel-Leuchten“"><br>Myzel-Leuchten</td>
</tr>
</table>

<details>
<summary><b>Die übrigen 22 Looks ansehen</b></summary>
<br>

<table>
<tr>
<td align="center" width="33%"><img src="bilder/looks/aetherwellen.webp" alt="Look „Ätherwellen“"><br>Ätherwellen</td>
<td align="center" width="33%"><img src="bilder/looks/fraktalrausch.webp" alt="Look „Fraktalrausch“"><br>Fraktalrausch</td>
<td align="center" width="33%"><img src="bilder/looks/goldene-zwanziger.webp" alt="Look „Goldene Zwanziger“"><br>Goldene Zwanziger</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/interferenz.webp" alt="Look „Interferenz“"><br>Interferenz</td>
<td align="center" width="33%"><img src="bilder/looks/kassette.webp" alt="Look „Kassette“"><br>Kassette</td>
<td align="center" width="33%"><img src="bilder/looks/lavalampe.webp" alt="Look „Lavalampe“"><br>Lavalampe</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/mandala.webp" alt="Look „Mandala“"><br>Mandala</td>
<td align="center" width="33%"><img src="bilder/looks/mycel.webp" alt="Look „Mycel“"><br>Mycel</td>
<td align="center" width="33%"><img src="bilder/looks/orbit.webp" alt="Look „Orbit“"><br>Orbit</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/oszilloskop.webp" alt="Look „Oszilloskop“"><br>Oszilloskop</td>
<td align="center" width="33%"><img src="bilder/looks/papierkraniche.webp" alt="Look „Papierkraniche“"><br>Papierkraniche</td>
<td align="center" width="33%"><img src="bilder/looks/pilz-disco.webp" alt="Look „Pilz-Disco“"><br>Pilz-Disco</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/pilz-trip.webp" alt="Look „Pilz-Trip“"><br>Pilz-Trip</td>
<td align="center" width="33%"><img src="bilder/looks/pilzplanet.webp" alt="Look „Pilzplanet“"><br>Pilzplanet</td>
<td align="center" width="33%"><img src="bilder/looks/polarnacht.webp" alt="Look „Polarnacht“"><br>Polarnacht</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/rillenglanz.webp" alt="Look „Rillenglanz“"><br>Rillenglanz</td>
<td align="center" width="33%"><img src="bilder/looks/saeurebad.webp" alt="Look „Säurebad“"><br>Säurebad</td>
<td align="center" width="33%"><img src="bilder/looks/sakura-nacht.webp" alt="Look „Sakura-Nacht“"><br>Sakura-Nacht</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/silvesternacht.webp" alt="Look „Silvesternacht“"><br>Silvesternacht</td>
<td align="center" width="33%"><img src="bilder/looks/sternbilder.webp" alt="Look „Sternbilder“"><br>Sternbilder</td>
<td align="center" width="33%"><img src="bilder/looks/tiefsee.webp" alt="Look „Tiefsee“"><br>Tiefsee</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/tropennacht.webp" alt="Look „Tropennacht“"><br>Tropennacht</td>
</tr>
</table>

</details>

## ⬇️ Download

**👉 [Funghis Mix-Studio für Windows herunterladen](https://github.com/Fungho-tester/Funghis-Mix-Studio/releases/latest/download/Funghis-Mix-Studio-windows.zip)**

1. ZIP herunterladen und entpacken.
2. `Funghis-Mix-Studio.exe` im entpackten Ordner starten.
3. Mix ins Fenster ziehen, Look aussuchen, an den Reglern drehen.
4. „Video bauen“ klicken. Tee kochen. Das fertige Video liegt danach im Ordner `fertig`.

Python und FFmpeg müssen Sie dafür **nicht** installieren, alles ist schon im ZIP. Ältere Versionen finden Sie auf der Seite [Releases](https://github.com/Fungho-tester/Funghis-Mix-Studio/releases).

> Windows zeigt beim ersten Start vielleicht eine blaue Warnung („Der Computer wurde durch Windows geschützt“). Das liegt daran, dass das Programm nicht teuer signiert ist, nicht daran, dass es beißt. Über „Weitere Informationen → Trotzdem ausführen“ geht es weiter.

## 🎬 FFmpeg (nur für die Python-Version)

Das Mix-Studio rechnet die Bilder selbst, zum fertigen Video zusammengeklebt werden sie aber von **FFmpeg** (samt seinem kleinen Bruder ffprobe), dem kostenlosen Schweizer Taschenmesser für Audio und Video. In der fertigen Windows-Version ist FFmpeg schon dabei. Wer das Programm aus dem Quellcode mit Python startet, muss FFmpeg selbst installieren, und zwar so, dass es im Systempfad (PATH) liegt. Ohne FFmpeg kein Video.

So kommt FFmpeg auf einen Windows-Rechner:

1. Eingabeaufforderung öffnen und `winget install Gyan.FFmpeg` eingeben, **oder**
2. FFmpeg von [ffmpeg.org](https://ffmpeg.org/download.html) laden und den `bin`-Ordner zur PATH-Variable hinzufügen.

Test: In einer neuen Eingabeaufforderung `ffmpeg -version` eingeben. Wenn eine Versionsnummer erscheint statt einer Beschwerde, ist alles gut.

## 🛠️ Für Bastler: Start aus dem Quellcode

> Getestet unter Windows 10/11 mit Python 3.12. Wenn Sie Mac oder Linux nutzen: Viel Glück, Pull Requests sind willkommen.

**Was Sie vorher brauchen:**
- Python 3.12 von [python.org](https://www.python.org/downloads/). Beim Setup unbedingt „Add python.exe to PATH“ anhaken.
- FFmpeg (siehe oben).

**Dann:**
1. Oben auf dieser Seite **Code → Download ZIP** klicken und entpacken (oder das Repository klonen).
2. `Installieren.bat` doppelklicken. Das installiert die Pakete aus der `requirements.txt` und prüft, ob FFmpeg da ist.
3. `Mix-Studio starten.bat` doppelklicken.
4. Mix ins Fenster ziehen, Look aussuchen, an den Reglern drehen.
5. „Video bauen“ klicken. Tee kochen. Das fertige Video liegt danach im Ordner `fertig`.

Wer unter die Haube schauen will: [TECHNIK.md](TECHNIK.md) erklärt den Aufbau, [ANLEITUNG_Neuer_Look.md](ANLEITUNG_Neuer_Look.md) zeigt, wie man mit Claude eigene Looks baut. Both are also available in English: [TECHNICAL.md](TECHNICAL.md) and [GUIDE_New_Look.md](GUIDE_New_Look.md).

## Wie ist das entstanden? (Die Origin Story)

**Kurze Antwort:** Ich kann nicht programmieren. Ich habe in meinem Leben noch keine drei Zeilen Python geschrieben.

**Lange Antwort:** Ich habe mit Claude Code (der KI) gestritten, diskutiert und verhandelt, bis das Ding lief. Ich habe keine Ahnung, wie man numpy speicherschonend optimiert, aber ich weiß, wie ein fertiges Video aussehen muss, damit es auf dem Handy nicht wie Müll aussieht. Ich habe das Tool am Ergebnis geprüft, nicht am Code.

Das hier ist der Beweis, dass man im Jahr 2026 kein Informatik-Studium braucht, um sich seine eigenen Werkzeuge zu bauen. Man braucht nur eine sehr klare Vorstellung davon, was man will, und die Geduld, der KI zu erklären, warum ihr erster Entwurf Mist ist.

## 🚧 Der Support-Bremser (Bitte wirklich lesen)

**Ich biete keinen Tech-Support.**

Ich bin Autor, kein Entwickler. Wenn das Tool bei Ihnen abstürzt, weil Sie Windows 7 nutzen oder eine exotische Python-Version haben, kann ich Ihnen nicht helfen. Ich weiß selbst nicht immer, was unter der Haube passiert. Ich habe nur so lange auf die KI eingeprügelt, bis es bei mir lief.

- Es funktioniert bei mir.
- Es kann bei Ihnen kaputtgehen.
- Pull Requests und Bugfixes sind herzlich willkommen. Wenn Sie den Code verbessern: nur zu.

Wenn Sie mir eine E-Mail schreiben, weil es nicht läuft, werde ich höflich antworten und Ihnen empfehlen, die Fehlermeldung zu lesen.

## 🐞 Bekannte Macken

- Der Render-Prozess kann auf älteren CPUs etwas dauern. Gehen Sie in der Zeit Tee kochen. Oder auflegen.
- Es gibt keine automatischen Tests. Geprüft wird am fertigen Video. Wenn das Video gut aussieht und der Bass drückt, ist der Code gut. Basta.
- Die KI neigt beim Generieren von Code manchmal zu Over-Engineering. Wenn Sie im Code etwas finden, das aussieht, als hätte es ein betrunkener Mathematiker geschrieben: Wahrscheinlich hat er das. Ändern Sie es.

## 📜 Lizenz & eine kleine Bitte

Dieses Projekt steht unter der [MIT-Lizenz](LICENSE). Das bedeutet: Sie dürfen den Code nehmen, verändern, in Ihr eigenes Projekt einbauen und damit sogar Geld verdienen. Die Lizenz verlangt nur, dass der Copyright-Hinweis und der Lizenztext erhalten bleiben.

**Und jetzt die Bitte, ganz ohne Kleingedrucktes:** Oben in der Kopfzeile des Programms steht neben dem Logo ein Link zu [funghobooks.com](https://funghobooks.com). Ich würde mich sehr freuen, wenn der dort bleibt, auch in umgebauten Versionen. Pflicht ist das nicht, aber es wäre ein schöner Zug.

Warum? Weil das hier ein kleines Tauschgeschäft ist. Ich schenke Ihnen ein Tool, das Ihnen Stunden an Bastelei spart. Im Gegenzug steht mein Name klein in der Ecke. Wenn Ihnen das Tool hilft, schauen Sie vielleicht mal auf meiner Seite vorbei. Ich schreibe ehrliche Ratgeber über das Auswandern, Lebenshilfe und Satire, die man bitte nicht nachmachen sollte.

Es ist keine Schleichwerbung. Es ist ein Autogramm. Wie bei einem schönen Möbelstück, wo der Schreiner seinen Namen auf die Unterseite schreibt.

---

Viel Erfolg beim Auflegen und Rendern.

**Funghi Funghsen**
*Geschrieben mit KI. Geprüft von einem Menschen mit Sonnenbrille.*
[funghobooks.com](https://funghobooks.com)
