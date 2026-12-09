@echo off
rem Builds VOXPATCH001.LAB in the game folder: Manny's lines resampled to 48 kHz from your own game files.
rem Voice language: en (default), it, fr, es, de, pt. Example: make_voices.bat it
rem Needs Python 3 with numpy and scipy (pip install numpy scipy).
cd /d "%~dp0"
if not exist "..\GrimFandango.exe" (echo Put the GrimFandango_pimped folder inside the game folder, next to GrimFandango.exe. & pause & exit /b 1)
set LANGUAGE=%1
if "%LANGUAGE%"=="" set LANGUAGE=en
python audio\make_voices.py %LANGUAGE%
pause
