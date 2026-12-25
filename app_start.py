# -*- coding: utf-8 -*-
"""Startpunkt für die fertige Windows-Version (Funghis-Mix-Studio.exe).

Wer Mix-Studio mit Python startet, braucht diese Datei nicht: dort läuft weiter
"Mix-Studio starten.bat" bzw. mix_studio.py.

In der .exe gibt es kein separates Python, das runner.py starten könnte. Deshalb ruft
bauen.py dann die .exe selbst mit "--runner ..." auf, und diese Datei leitet den Aufruf
an runner.py weiter. Außerdem liegt ffmpeg/ffprobe neben der .exe und wird hier in den
Suchpfad gelegt.
"""
import multiprocessing
import os
import sys


def main():
    multiprocessing.freeze_support()      # manche Looks rechnen mit mehreren Prozessen
    hier = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    os.environ["PATH"] = hier + os.pathsep + os.path.join(hier, "ffmpeg") + os.pathsep + os.environ.get("PATH", "")

    if len(sys.argv) > 1 and sys.argv[1] == "--runner":
        import runner
        sys.argv = [sys.argv[0]] + sys.argv[2:]
        runner.main()
        return

    import mix_studio
    mix_studio.Fenster().los()


if __name__ == "__main__":
    main()
