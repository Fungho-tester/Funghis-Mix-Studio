@echo off
rem Startet Funghis Mix-Studio ohne schwarzes Konsolenfenster.
cd /d "%~dp0"
start "" pythonw mix_studio.py
