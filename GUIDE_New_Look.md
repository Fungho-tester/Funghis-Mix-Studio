# A new look for Mix Studio

This is how to get a new look from Claude chat into your Mix Studio.

## Steps

1. Start a new conversation in Claude chat (claude.ai).
2. Copy the **whole block below** (starting with "TASK") into the chat. Underneath, describe what you'd like. For example:
   *"Look 'Neon Jungle': green vines made of light, a parrot nodding to the beat, emerald and gold colors."*
3. Attach these two files as a template:
   - `looks\vinyl\look.py`
   - `looks\vinyl\anim.py`
4. Ask for preview pictures and keep refining the look until you like it.
5. Download the finished folder and put it here: `Mix-Studio\looks\<name>\`. It must contain `look.py`, `anim.py` (if used) and `fonts\`.
6. Restart Mix Studio. The look appears in the "Look" menu.

---

```
TASK: Build a new animated loop look for my program "Mix Studio"
(DJ mix videos for YouTube, 1920x1080, 30 fps). As a quality and code template I am attaching
look.py and anim.py from the look "Vinyl". Please follow this interface exactly:

FOLDER  looks/<name>/look.py  (+ own helper files like anim.py, + fonts/ with OFL fonts)
ALLOWED only numpy, opencv-python (cv2), opensimplex, Pillow, standard library. ffmpeg is available.

look.py MUST contain:
  NAME      = "Display name"
  NAME_EN   = "English display name"     # Mix Studio is bilingual (German / English)
  BEAT_SYNC = True/False       # True: motion on the beat (like the record in Vinyl)
  LOOP      = int              # loop length in frames (30 fps)
                               # with BEAT_SYNC: LOOP = round(BARS * 4 * 60 / BPM * 30)
  REGLER    = [ ... ]          # sliders for the user interface, examples:
     {"key": "PALETTE", "label": "Farben", "label_en": "Colors",
      "choices": ["Mitternacht", "Glut"], "choices_en": ["Midnight", "Embers"], "default": "Mitternacht"}
     {"key": "SEED", "label": "Muster", "label_en": "Pattern", "min": 1, "max": 9999, "default": 7, "wuerfel": True}
     {"key": "GLOW", "label": "Leuchten", "label_en": "Glow", "min": 0, "max": 100, "default": 50}
     ("label" = German, "label_en" = English; "choices" are the internal values,
      "choices_en" is what English users see, in the same order. "wuerfel" = shuffle button.)
  def setup() -> state                 # once per process: caches, sprites, text layer
  def render(f, state) -> np.ndarray   # frame f (0..LOOP-1), uint8, shape (1080, 1920, 3), RGB
  def preview_frames() -> [(name, f), ...]   # optional: 4 meaningful preview frames

SETTINGS arrive as environment variables (os.environ), never on the command line:
  TITLE, SUB            title and subtitle
  ARTIST                text bottom left (default "dj funghi"), empty = draw nothing
  DATE                  text bottom right (usually a date), empty = draw nothing
  BPM, BARS, OFFSET     with BEAT_SYNC; Mix Studio measures them itself. Defaults: BPM 145, BARS 29
  every REGLER key      e.g. int(os.environ.get("GLOW", 50))

REQUIRED:
- Seamless: render(LOOP) must equal render(0). Everything that moves runs whole cycles
  per loop (see BG_CYC, REVS, WOB, ST_CYC in Vinyl).
- render(f) must work independently for every f (Mix Studio renders in parallel across
  several processes, each calls setup() itself, and frames are not computed in order).
- Store caches (e.g. flow field keyframes) per seed in looks/<name>/cache/.
- No __main__ required. You can test with:
    import look; s = look.setup(); Image.fromarray(look.render(0, s)).save("test.png")
- Target: under about 1 s render time per frame.
- Put license-free fonts (OFL) into fonts/.

QUALITY like Vinyl:
- dark background, 2–3 matching colors
- one clear main motif with shine/glow
- fine particles and lines, motion blur (subframes), vignette and grain
- elegant type with letter spacing, title at the top, ARTIST bottom left, DATE bottom right
- keep the background a little clearer behind text and motif

At the end, deliver the complete folder looks/<name>/ as a download.
```

---

## If a look throws an error

Mix Studio shows the error text in a message. Copy it into the same chat and add: *"Mix Studio reports this."*
