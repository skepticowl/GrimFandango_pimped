@echo off
rem Crea VOXPATCH001.LAB nella cartella del gioco: voci di Manny ricampionate a 48 kHz.
rem Lingua delle voci: it (predefinita), en, fr, es, de, pt. Esempio: crea_voci.bat en
rem Serve Python 3 con numpy e scipy (pip install numpy scipy).
cd /d "%~dp0"
if not exist "..\GrimFandango.exe" (echo Metti questa cartella dentro la cartella del gioco. & pause & exit /b 1)
set LINGUA=%1
if "%LINGUA%"=="" set LINGUA=it
python audio\crea_voci.py %LINGUA%
pause
