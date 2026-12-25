@echo off
rem Funghis Mix-Studio - einmalige Einrichtung
cd /d "%~dp0"
chcp 65001 >nul
echo.
echo === Funghis Mix-Studio: Einrichtung ===
echo.
where python >nul 2>nul
if errorlevel 1 (
  echo Python wurde nicht gefunden.
  echo Bitte Python 3.12 von https://www.python.org/downloads/ installieren
  echo und beim Setup "Add python.exe to PATH" anhaken. Danach diese Datei erneut starten.
  pause
  exit /b 1
)
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Beim Installieren der Pakete ist etwas schiefgegangen. Bitte die Meldung oben lesen.
  pause
  exit /b 1
)
echo.
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo HINWEIS: ffmpeg wurde nicht gefunden. Ohne ffmpeg und ffprobe kann kein Video gebaut werden.
  echo Am einfachsten: in einer Konsole  winget install Gyan.FFmpeg  ausfuehren.
) else (
  echo ffmpeg gefunden.
)
echo.
echo Fertig! Ab jetzt einfach "Mix-Studio starten.bat" doppelklicken.
pause
