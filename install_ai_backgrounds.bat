@echo off
rem Aligns the images you put in ai_done\ and installs them into Mods\gfai (for making your own backgrounds).
rem To use the ready-made backgrounds instead, extract the release zip into the game folder.
cd /d "%~dp0"
python ai\backgrounds.py install
pause
