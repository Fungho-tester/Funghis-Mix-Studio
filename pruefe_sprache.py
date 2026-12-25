# -*- coding: utf-8 -*-
"""Prüft, ob jeder sichtbare Text eine englische Übersetzung hat.

    python pruefe_sprache.py            -> Programmtexte prüfen
    python pruefe_sprache.py --looks    -> zusätzlich Regler, Paletten und Look-Namen aller Looks

Findet: T("…")-Texte ohne Eintrag in sprache.EN, Übersetzungen mit anderen Platzhaltern
und Looks, deren Beschriftungen weder im Look (label_en / choices_en / NAME_EN) noch in LOOK_EN stehen.
"""
import ast
import re
import sys
from pathlib import Path

ORDNER = Path(__file__).resolve().parent
sys.path.insert(0, str(ORDNER))
import sprache  # noqa: E402

DATEIEN = ["mix_studio.py", "oberflaeche.py", "extras.py", "bauen.py", "takt.py"]
# Texte, die als Variable in T() landen (Schrittnamen von ffmpeg, Kodierer, Warnungen)
INDIREKT = ["Zusammenfügen", "Kodieren (1/2)", "Kodieren (2/2)", "Zusammenbau", "Probe-Clip", "Thumbnail",
            "Endmontage", "Hochkant-Clip", "Prozessor", "YouTube zeigt Kapitel erst ab 3 Einträgen an."]


def texte():
    gefunden = list(INDIREKT)
    for datei in DATEIEN:
        baum = ast.parse((ORDNER / datei).read_text(encoding="utf-8"))
        for knoten in ast.walk(baum):
            if (isinstance(knoten, ast.Call) and getattr(knoten.func, "id", None) == "T" and knoten.args
                    and isinstance(knoten.args[0], ast.Constant)):
                gefunden.append(knoten.args[0].value)
            if isinstance(knoten, ast.ClassDef) and knoten.name == "Hilfe":       # Hilfe-Texte
                for z in knoten.body:
                    if isinstance(z, ast.Assign):
                        for eintrag in ast.literal_eval(z.value):
                            gefunden += list(eintrag) if isinstance(eintrag, tuple) else [eintrag]
    import extras
    gefunden += list(extras.GPU_NAMEN.values())
    return list(dict.fromkeys(gefunden))


def main():
    fehler = []
    for t in texte():
        if t not in sprache.EN:
            fehler.append(f"Keine Übersetzung: {t!r}")
        elif set(re.findall(r"{(\w+)}", t)) != set(re.findall(r"{(\w+)}", sprache.EN[t])):
            fehler.append(f"Platzhalter passen nicht: {t!r}")
    if "--looks" in sys.argv:
        import bauen
        for ordner in bauen.finde_looks():
            info = bauen.look_info(ordner, {})
            if ordner.name not in sprache.LOOK_NAMEN_EN and not info.get("name_en"):
                fehler.append(f"Look-Name ohne Englisch: {ordner.name}")
            for r in info["regler"]:
                label = r.get("label", r["key"])
                if not r.get("label_en") and label not in sprache.LOOK_EN:
                    fehler.append(f"{ordner.name}: Regler ohne Englisch: {label!r}")
                if "choices" in r and len(r.get("choices_en") or []) != len(r["choices"]):
                    for c in r["choices"]:
                        if c not in sprache.LOOK_EN:
                            fehler.append(f"{ordner.name}: Auswahl ohne Englisch: {c!r} (bleibt so stehen)")
    print("\n".join(fehler) if fehler else "Alles übersetzt.")
    return 1 if any(not f.endswith("(bleibt so stehen)") for f in fehler) else 0


if __name__ == "__main__":
    sys.exit(main())
