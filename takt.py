# -*- coding: utf-8 -*-
"""Takt-Analyse eines DJ-Mixes (nach analyse.py aus einem früheren Look-Projekt).

analysiere(pfad) -> dict(bpm, bars, loop, offset, dauer, treffer)
  bpm     exaktes Tempo (0,001 BPM), bei dem die Beat-Phase über den ganzen Mix am stabilsten ist
  bars    Loop-Länge in ganzen Takten, die bei 30 fps fast exakt auf ganze Frames fällt
  loop    Loop-Länge in Frames
  offset  Frame-Verschiebung, damit Bild 0 auf der 1 liegt
  treffer Anteil der Kicks, die ±30 ms auf dem Raster liegen (Qualitätsmaß)
"""
import os
import subprocess

import numpy as np

from sprache import T

SR, HOP, NFFT, FPS_VIDEO = 11025, 32, 1024, 30
KEIN_FENSTER = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def analysiere(pfad, max_frames=3000, meldung=lambda text: None):
    meldung(T("Mix wird eingelesen …"))
    raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(pfad), "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True, creationflags=KEIN_FENSTER).stdout
    x = np.frombuffer(raw, np.float32)
    dur = len(x) / SR

    meldung(T("Bassdrum wird gesucht …"))
    frames = (len(x) - NFFT) // HOP
    win = np.hanning(NFFT).astype(np.float32)
    freqs = np.fft.rfftfreq(NFFT, 1 / SR)
    low = (freqs >= 35) & (freqs <= 140)
    L = np.empty(frames, np.float32)
    view = np.lib.stride_tricks.sliding_window_view(x, NFFT)
    for s in range(0, frames, 20000):
        idx = np.arange(s, min(s + 20000, frames))
        L[idx] = np.log1p(np.abs(np.fft.rfft(view[idx * HOP] * win, axis=1))[:, low].sum(1))
    ol = np.maximum(np.diff(L, prepend=L[0]), 0).astype(np.float64)
    fps = SR / HOP
    t = np.arange(len(ol)) / fps

    meldung(T("Tempo wird bestimmt …"))
    W = int(30 * fps)
    bpms = []
    for s in range(0, len(ol) - W, W):
        seg = ol[s:s + W] - ol[s:s + W].mean()
        f = np.fft.rfft(seg, 2 * W)
        ac = np.fft.irfft(f * np.conj(f))[:W]
        lags = np.arange(int(fps * 60 / 170), int(fps * 60 / 110))
        l = lags[np.argmax(ac[lags])]
        y0, y1, y2 = ac[l - 1], ac[l], ac[l + 1]
        nenner = (y0 - 2 * y1 + y2)
        bpms.append(60 * fps / (l + (0.5 * (y0 - y2) / nenner if nenner else 0)))
    coarse = float(np.median(bpms))

    def phases(bpm, win=15):
        P = 60 / bpm
        ang = 2 * np.pi * (t % P) / P
        Wn = int(win * fps)
        out = []
        for s in range(0, len(ol) - Wn, Wn):
            o = ol[s:s + Wn]
            z = (o * np.exp(1j * ang[s:s + Wn])).sum() / (o.sum() + 1e-9)
            out.append((s / fps, (np.angle(z) % (2 * np.pi)) / (2 * np.pi) * P, abs(z)))
        return np.array(out), P

    def coherence(bpm):
        res, P = phases(bpm)
        s = res[res[:, 2] > 0.3]
        if len(s) == 0:
            return 0.0
        return np.abs(np.sum(s[:, 2] * np.exp(2j * np.pi * s[:, 1] / P))) / s[:, 2].sum()

    meldung(T("Tempo wird auf 0,001 BPM genau gesucht …"))
    grid = np.arange(round(coarse, 1) - 0.3, round(coarse, 1) + 0.3, 0.01)
    b1 = max(grid, key=coherence)
    bpm = float(max(np.arange(b1 - 0.01, b1 + 0.0105, 0.001), key=coherence))

    res, P = phases(bpm)
    s = res[res[:, 2] > 0.3]
    if len(s) == 0:
        s = res
    best_c, best_sc, bd = 0.0, 1e9, None
    for c in np.linspace(0, P, 600):
        d = (s[:, 1] - c + P / 2) % P - P / 2
        sc = np.average(np.abs(d), weights=s[:, 2] + 1e-9)
        if sc < best_sc:
            best_c, best_sc, bd = c, sc, d
    w = s[:, 2] + 1e-9
    treffer = float(np.sum(w * (np.abs(bd) < 0.03)) / w.sum())

    fpb = FPS_VIDEO * 240 / bpm
    cands = []
    for bars in range(4, 90):
        Lf = bars * fpb
        Li = round(Lf)
        drift = abs(Lf - Li) * (dur * FPS_VIDEO / Li) / FPS_VIDEO * 1000
        if Li <= max_frames:
            cands.append((drift, bars, Li))
    drift, bars, loop = min(cands)
    offset = round(fpb - best_c * FPS_VIDEO) % round(fpb)
    return {"bpm": round(bpm, 3), "bars": int(bars), "loop": int(loop), "offset": int(offset),
            "dauer": round(dur, 3), "treffer": round(treffer, 3), "drift_ms": round(drift, 1)}


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(analysiere(sys.argv[1], meldung=print), indent=2))
