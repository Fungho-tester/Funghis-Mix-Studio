# Funghis Mix Studio – Technical overview

For people who want to read the code. How to use it is in `README.txt`.
(German version: `TECHNIK.md`. Code identifiers and comments are in German.)

## What it does

Mix Studio turns a DJ mix (WAV/MP3, 1–2 h) into a 1080p30 YouTube video.
It renders an **animated loop of 30–90 s** that is **beat-locked** to the mix.
Without extras, the loop is laid under the whole mix with `-stream_loop`, without re-encoding.
All graphics are procedural: flow fields, particles, Pillow sprites and glow.
There are no image assets apart from fonts and the app logo.

How it came about: the author does not program. The code was written by Claude Code
and Claude (claude.ai) to his specifications, over several rounds with visual checks.

## Structure

```
mix_studio.py   Tk GUI (tkinterdnd2): drop, look selection, dynamic sliders, 4 preview tiles,
                test clip, progress, extras, presets. Computes nothing itself, only starts processes.
oberflaeche.py  Look & feel: colors, header with logo, cards, slider, toggle switch, help window (F1).
extras.py       Everything around the finished video: tracklist/chapters, loudness envelope, overlays
                (intro, outro, track cards, vertical frame, thumbnail – all Pillow PNGs),
                final assembly in a single ffmpeg filter graph, vertical clip, GPU encoder detection
sprache.py      German/English: T("German text", **placeholders) + EN dictionary; look sliders,
                palettes and look names via LOOK_EN / LOOK_NAMEN_EN (or NAME_EN / label_en / choices_en
                in the look). Switching language restarts the app so that really every text changes.
pruefe_sprache.py  checks that every T("…") and every look slider has an English translation
takt.py         tempo/phase analysis of the mix -> BPM, BARS, LOOP, OFFSET
bauen.py        orchestration: find looks, start runner processes, join parts, 2-pass encode,
                lay the mix underneath, simple thumbnail
runner.py       runs ONE look in its own process (info | prepare | preview | render)
looks/<name>/   one look each: look.py (interface) + its own helper modules + fonts/
```

Data flow when building a video:

```
mix ──takt.py──> BPM/BARS/OFFSET ──(environment variables)──┐
GUI sliders/texts ──────────────────────────────────────────┤
                                                            v
          runner.py prepare   (once: caches, e.g. flow-field keyframes per seed)
          runner.py render ×N (N = cores-2, max 10; each renders a frame range
                               -> rawvideo -> ffmpeg x264 CRF 14 -> teil_XX.mp4)
          ffmpeg concat (copy) -> loop_master.mp4
          ffmpeg 2-pass x264 6 Mbit/s, GOP 60 -> "<title> (Loop).mp4"
          no extras:    ffmpeg -stream_loop -1 + mix (AAC 320k, copy), -t as OUTPUT option -> video
          with extras:  final assembly (see below), re-encoded -> video
          then:         thumbnail from text-free preview frames + YouTube description with chapters
```

## Final assembly with extras (`extras.montage`)

As soon as one extra is on, the video is rebuilt in **one** ffmpeg pass. The filter graph is
written to `_arbeit/montage.txt` and passed via `-/filter_complex` (too long for the command line).

- **Looks:** each section is a finite concat list repeating the high-quality `loop_master` (CRF 14)
  often enough, followed by `trim` and an `xfade` chain (4 s crossfade). Look changes happen only on
  whole loop boundaries, so every section starts at loop frame 0 and the beat continues seamlessly.
  I deliberately avoided `-stream_loop` combined with `trim` because I wasn't sure ffmpeg would end the input cleanly.
- **Music reaction:** Python measures the loudness envelope (RMS per video frame, attack 0.4 s,
  release 2 s, normalized to the 8th–97th percentile). From it, a `sendcmd` file sends commands every 0.1 s to
  `blend@glow` (luma-only screen glow from a downscaled, blurred copy) and `eq@react` (saturation, brightness).
- **Overlays:** Pillow PNGs as `-loop 1 -t` inputs with alpha fades, shifted to their time with `setpts`
  and chained with `overlay=eof_action=pass`. Before an overlay's first frame, framesync passes the video through.
- **Encoder:** a GPU encoder is searched in the order `h264_amf`, `h264_nvenc`, `h264_qsv`, otherwise x264 is used.
  Measured on an RX 6600: 139 fps versus 60 fps with x264 medium.
- **Vertical clip:** the section is re-rendered without text, from the strongest part of the mix (maximum
  loudness sum, rounded to a bar boundary). Then: 9:16 with a blurred background, the 16:9 picture in the middle
  and a PNG frame with the texts.

## Look interface

The full specification is in `GUIDE_New_Look.md` (German: `ANLEITUNG_Neuer_Look.md`). In short:

```python
NAME, NAME_EN, BEAT_SYNC, LOOP, REGLER   # module constants (NAME_EN optional)
setup() -> state                         # once per process
render(f, state) -> uint8[1080,1920,3]   # frame f, must work independently for every f
preview_frames() -> [(name, f), ...]     # optional
```

Parameters arrive as **environment variables**: TITLE, SUB, ARTIST, DATE, BPM, BARS, OFFSET and every
REGLER key. That keeps a look an ordinary script you can test on its own. This mattered because new
looks are created in Claude chat and have to run there without Mix Studio.
`runner.py` applies `OFFSET`: it renders `render((f + OFFSET) % LOOP)`.

## The interesting parts

- **Seamless loop:** every motion runs a whole number of cycles per `LOOP`.
  - The flow field interpolates periodically over 32 keyframes (Catmull-Rom). The keyframes come from 4D simplex noise on a circle in the time plane.
  - If the background period is not a divisor, it is scaled very slightly (`BG_SCALE`).
  - You can check it with `render(0) == render(LOOP)`.
- **Beat analysis (`takt.py`):**
  - Kick-drum onset envelope (35–140 Hz, hop 2.9 ms) and a coarse BPM by autocorrelation in 30-s windows.
  - Then a fine search to 0.001 BPM: it looks for the tempo at which the beat **phase** is most coherent across the whole mix (weighted phasor sum over 15-s windows).
  - The loop length is a whole number of bars, chosen so that at 30 fps it lands almost exactly on whole frames (drift over the whole mix usually < 20 ms).
  - The emphasis is on the exact tempo, not just the coarse estimate: an error of only 0.02 BPM adds up to several hundred ms after an hour.
- **Parallelism:** no shared state. Every worker is its own process with its own `setup()` and its own encoder. That costs some RAM and setup time but makes chat-generated looks robust: they may use module globals. `cv2.setNumThreads(1)` prevents oversubscription.
- **Progress:** workers report on stdout with lines prefixed `@@`. Anything else a look prints is ignored.
- **ffmpeg pitfalls** we ran into:
  - `-shortest` together with `-stream_loop -1 -c copy` fills up memory.
  - `-t` as an input option is ignored with copy and the file grows forever. The right way is `-t` as an output option.

Performance: one frame takes 0.7–0.8 s on one core. A loop of 1400–2600 frames takes about
5–9 minutes on 16 threads. Without extras, encoding and assembling a 60-minute video takes about 2 minutes.

## Known weaknesses (honestly)

- **No automated tests.** Checked by hand: seam check, previews, full runs. For translations there is `pruefe_sprache.py`.
- **`anim.py` exists as a copy in each look.** That is deliberate so looks stay self-contained and can come from the chat. It is still code duplication.
- **Environment variables as the parameter channel** are pragmatic but untyped. A small JSON file per run would be cleaner.
- **Only tested on Windows.** That includes `CREATE_NO_WINDOW`, `.bat` and `os.startfile`. The core should be portable.
- **GUI threads** hand over to Tk via `root.after(0, …)`. It runs stably, but Tk does not officially guarantee it.
- **Translation uses the German text as the key** (gettext style without gettext). Simple, but if someone changes a German text, the English falls back to German silently. `python pruefe_sprache.py --looks` catches that.
- **No packaging** (pyproject, installer). Dependencies are in `requirements.txt`.
- **The music reaction works on loudness, not spectrum or onsets.** It catches drops and breaks well,
  but not individual instruments. And because it sits in the ffmpeg graph, it affects the whole picture rather than individual layers of the look.
- **The tracklist has to be typed in or placed next to the mix as .txt/.cue.** Reading the Engine DJ history
  (SQLite) would be the next step.
- **The beat is a fixed grid.** Mixes with tempo changes or loosely beatmatched tracks drift in places by up to about ¼ beat. A beat-tracking map with time warping would be the next step.

## Trying the parts without the GUI

```bat
python takt.py "my_mix.wav"
set BPM=128& set BARS=29& set TITLE=TEST& python runner.py preview looks\vinyl preview_folder
python runner.py info looks\vinyl
python pruefe_sprache.py --looks
```

Tested with Python 3.12.10, numpy 2.5.4, opencv-python 5.1.0, opensimplex 0.4.5.1,
Pillow 13.0.0, tkinterdnd2 0.6.4 and ffmpeg 9.0.2 on Windows 10 (16 threads, 16 GB RAM).
