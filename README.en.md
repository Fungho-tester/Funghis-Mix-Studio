# 🎛️ Funghis Mix-Studio

[Deutsch](README.md) | **English**

**A free tool that turns your DJ mix into a good-looking video for YouTube, Instagram and TikTok.**
Drop in your mix, pick a look, hit “Build video”. Make some tea. Done.

![The Funghis Mix-Studio window: mix and preview on the left, look, texts and sliders on the right](bilder/screenshot-en.png)

---

## Welcome

If you've ended up here, you have probably recorded a 60-minute mix that sounds like pure gold. And now you've been stuck in After Effects or DaVinci for three days, because you want to put it on YouTube and a static JPEG just doesn't feel “right”.

Or you took a wrong turn. It happens. It also happens all the time in the techno section of any large electronics store.

## What is this about?

I'm an author (self-published, yes, with AI, no, not unchecked) with a mind-numbingly boring 9-to-5 job. On the side I DJ as well, after a break of more than ten years and in the firm belief that I was completely over it. And I know DJs. So I know that every one of you has, at some point, fiddled yourself half to death before the visualizer video for the next upload was finally done.

Since I have neither the time nor the patience to work my way through 400 layers of After Effects, I built myself a tool with the help of AI (Claude Code).

The thing works. It's free. And you can have it.

## What does it do?

Funghis Mix-Studio takes your mix (WAV or MP3, one to two hours is fine), measures the tempo, throws everything into a procedural grinder and renders a decent 1080p video out of it.

- **No canned clips.** The backgrounds (waveforms, light effects, particles, color gradients) are computed live from nothing in Python/numpy.
- **Audio-reactive.** The picture moves to the beat. Because a static image over a bass drop is a crime against humanity.
- **31 looks.** From vinyl to neon rain to shroom disco. Each with its own sliders for things like colors, patterns and glow.
- **Track names on screen.** Enter your tracklist and the video shows the name at every track change. The program also writes the YouTube description for you, chapters included.
- **Several looks in one video.** The visuals change every few minutes with a smooth crossfade. If you like, add an intro, an outro and a picture that lights up on the drops.
- **Vertical clip.** 15 to 60 seconds in 9:16 for TikTok, Reels and Shorts. The program finds the loudest part of your mix by itself.
- **English and German.** Switch at the top right of the window.
- **Simple.** Drop in your mix, pick a look, hit “Build video”. Make some tea. Done.

## 🎨 The looks

All pictures come straight from the program, with every look at its factory settings. In the video it all moves, of course, and it moves to the beat. Only Mycelium refuses to be rushed by any beat.

<table>
<tr>
<td align="center" width="33%"><img src="bilder/looks/retrowelle.webp" alt="Look “Retro Wave”"><br>Retro Wave</td>
<td align="center" width="33%"><img src="bilder/looks/pixel-arcade.webp" alt="Look “Pixel Arcade”"><br>Pixel Arcade</td>
<td align="center" width="33%"><img src="bilder/looks/goa-pilz.webp" alt="Look “Goa Shroom”"><br>Goa Shroom</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/neonregen.webp" alt="Look “Neon Rain”"><br>Neon Rain</td>
<td align="center" width="33%"><img src="bilder/looks/hochspannung.webp" alt="Look “High Voltage”"><br>High Voltage</td>
<td align="center" width="33%"><img src="bilder/looks/farbtunnel.webp" alt="Look “Color Tunnel”"><br>Color Tunnel</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/vinyl.webp" alt="Look “Vinyl”"><br>Vinyl</td>
<td align="center" width="33%"><img src="bilder/looks/konfetti-party.webp" alt="Look “Confetti Party”"><br>Confetti Party</td>
<td align="center" width="33%"><img src="bilder/looks/myzel-leuchten.webp" alt="Look “Mycelium Glow”"><br>Mycelium Glow</td>
</tr>
</table>

<details>
<summary><b>Show the other 22 looks</b></summary>
<br>

<table>
<tr>
<td align="center" width="33%"><img src="bilder/looks/aetherwellen.webp" alt="Look “Ether Waves”"><br>Ether Waves</td>
<td align="center" width="33%"><img src="bilder/looks/fraktalrausch.webp" alt="Look “Fractal Rush”"><br>Fractal Rush</td>
<td align="center" width="33%"><img src="bilder/looks/goldene-zwanziger.webp" alt="Look “Golden Twenties”"><br>Golden Twenties</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/interferenz.webp" alt="Look “Interference”"><br>Interference</td>
<td align="center" width="33%"><img src="bilder/looks/kassette.webp" alt="Look “Cassette”"><br>Cassette</td>
<td align="center" width="33%"><img src="bilder/looks/lavalampe.webp" alt="Look “Lava Lamp”"><br>Lava Lamp</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/mandala.webp" alt="Look “Mandala”"><br>Mandala</td>
<td align="center" width="33%"><img src="bilder/looks/mycel.webp" alt="Look “Mycelium”"><br>Mycelium</td>
<td align="center" width="33%"><img src="bilder/looks/orbit.webp" alt="Look “Orbit”"><br>Orbit</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/oszilloskop.webp" alt="Look “Oscilloscope”"><br>Oscilloscope</td>
<td align="center" width="33%"><img src="bilder/looks/papierkraniche.webp" alt="Look “Paper Cranes”"><br>Paper Cranes</td>
<td align="center" width="33%"><img src="bilder/looks/pilz-disco.webp" alt="Look “Shroom Disco”"><br>Shroom Disco</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/pilz-trip.webp" alt="Look “Shroom Trip”"><br>Shroom Trip</td>
<td align="center" width="33%"><img src="bilder/looks/pilzplanet.webp" alt="Look “Shroom Planet”"><br>Shroom Planet</td>
<td align="center" width="33%"><img src="bilder/looks/polarnacht.webp" alt="Look “Polar Night”"><br>Polar Night</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/rillenglanz.webp" alt="Look “Groove Shine”"><br>Groove Shine</td>
<td align="center" width="33%"><img src="bilder/looks/saeurebad.webp" alt="Look “Acid Bath”"><br>Acid Bath</td>
<td align="center" width="33%"><img src="bilder/looks/sakura-nacht.webp" alt="Look “Sakura Night”"><br>Sakura Night</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/silvesternacht.webp" alt="Look “New Year's Eve”"><br>New Year's Eve</td>
<td align="center" width="33%"><img src="bilder/looks/sternbilder.webp" alt="Look “Constellations”"><br>Constellations</td>
<td align="center" width="33%"><img src="bilder/looks/tiefsee.webp" alt="Look “Deep Sea”"><br>Deep Sea</td>
</tr>
<tr>
<td align="center" width="33%"><img src="bilder/looks/tropennacht.webp" alt="Look “Tropical Night”"><br>Tropical Night</td>
</tr>
</table>

</details>

## ⬇️ Download

**👉 [Download Funghis Mix-Studio for Windows](https://github.com/Fungho-tester/Funghis-Mix-Studio/releases/latest/download/Funghis-Mix-Studio-windows.zip)**

1. Download the ZIP and unpack it.
2. Start `Funghis-Mix-Studio.exe` in the unpacked folder.
3. Drag your mix into the window, pick a look, play with the sliders.
4. Click “Build video”. Make some tea. The finished video will be waiting in the `output` folder.

The program starts in English unless your Windows is set to German. If it greets you in the wrong language, click **EN** at the top right. (With the German interface, the folder is called `fertig`, which is German for “done”.)

You do **not** need to install Python or FFmpeg for this, everything is already in the ZIP. Older versions are on the [Releases](https://github.com/Fungho-tester/Funghis-Mix-Studio/releases) page.

> Windows may show a blue warning the first time you start it (“Windows protected your PC”). That's because the program doesn't carry an expensive signature, not because it bites. Click “More info → Run anyway” to continue.

## 🎬 FFmpeg (only for the Python version)

Mix-Studio computes the pictures itself, but they are glued together into the finished video by **FFmpeg** (and its little brother ffprobe), the free Swiss Army knife for audio and video. The ready-made Windows version already includes FFmpeg. If you run the program from source with Python, you have to install FFmpeg yourself and make sure it is on your system PATH. No FFmpeg, no video.

How to get FFmpeg onto a Windows PC:

1. Open a command prompt and type `winget install Gyan.FFmpeg`, **or**
2. download FFmpeg from [ffmpeg.org](https://ffmpeg.org/download.html) and add its `bin` folder to the PATH variable.

To test it, open a new command prompt and type `ffmpeg -version`. If you get a version number instead of a complaint, you're all set.

## 🛠️ For tinkerers: running from source

> Tested on Windows 10/11 with Python 3.12. If you're on Mac or Linux: good luck, pull requests are welcome.

**What you need first:**
- Python 3.12 from [python.org](https://www.python.org/downloads/). Be sure to tick “Add python.exe to PATH” during setup.
- FFmpeg (see above).

**Then:**
1. Click **Code → Download ZIP** at the top of the [repository page](https://github.com/Fungho-tester/Funghis-Mix-Studio) and unpack it (or clone the repository).
2. Double-click `Installieren.bat` (German for “install”; its messages are in German too). It installs the packages from `requirements.txt` and checks whether FFmpeg is there.
3. Double-click `Mix-Studio starten.bat` (“start Mix-Studio”).
4. Drag your mix into the window, pick a look, play with the sliders.
5. Click “Build video”. Make some tea. The finished video will be waiting in the `output` folder.

If you want to look under the hood: [TECHNICAL.md](TECHNICAL.md) explains how it is put together, and [GUIDE_New_Look.md](GUIDE_New_Look.md) shows how to build your own looks with Claude. The code comments are in German. Consider it a free language course.

## How did this come about? (The origin story)

**Short answer:** I can't code. I have never written three lines of Python in my life.

**Long answer:** I argued, debated and negotiated with Claude Code (the AI) until the thing worked. I have no idea how to make numpy go easy on memory, but I do know what a finished video has to look like so that it doesn't look like garbage on a phone. I tested the tool by its results, not by its code.

This is proof that in 2026 you don't need a computer science degree to build your own tools. All you need is a very clear idea of what you want, and the patience to explain to the AI why its first draft is rubbish.

## 🚧 The support speed bump (please do read this)

**I don't offer tech support.**

I'm an author, not a developer. If the tool crashes on your machine because you're running Windows 7 or some exotic Python version, I can't help you. I don't always know what goes on under the hood myself. I just kept hammering away at the AI until it worked on my machine.

- It works on my machine.
- It may break on yours.
- Pull requests and bug fixes are very welcome. If you can improve the code, go for it.

If you email me because it doesn't work, I will reply politely and recommend that you read the error message.

## 🐞 Known quirks

- Rendering can take a while on older CPUs. Go and make some tea in the meantime. Or play some records.
- There are no automated tests. The finished video is the test. If the video looks good and the bass kicks, the code is good. End of discussion.
- AI sometimes tends to over-engineer the code it generates. If you find something in there that looks like it was written by a drunk mathematician: it probably was. Change it.

## 📜 License & a small request

This project is released under the [MIT License](LICENSE). That means you may take the code, change it, build it into your own project and even make money with it. The license only requires that the copyright notice and the license text stay in place.

**And now the request, with no fine print at all:** In the header of the program, next to the logo, there is a link to [funghobooks.com](https://funghobooks.com). I would be very happy if it stayed there, even in modified versions. You don't have to keep it, but it would be a nice gesture.

Why? Because this is a little trade. I give you a tool that saves you hours of fiddling. In return, my name sits quietly in the corner. If the tool helps you, maybe you'll drop by my website some time. I write honest guides about emigrating and about getting through life, plus satire that you should please not try at home.

This isn't stealth advertising. It's an autograph. Like on a fine piece of furniture, where the carpenter signs the underside.

---

Have fun mixing and rendering.

**Funghi Funghsen**
*Written with AI. Checked by a human in sunglasses.*
[funghobooks.com](https://funghobooks.com)
