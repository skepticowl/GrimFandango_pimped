@echo off
rem Installs the recoloured in-scene movies (elevators, conveyor belts, crowds...) that match the AI backgrounds.
rem The game cannot read these movies from a GrimMod folder on its own: they need the Lua.dll proxy,
rem which this script installs too (the game's own Lua.dll is kept as Lua_orig.dll).
rem Close the game before running this. Install the AI backgrounds (Mods\gfai) first.
cd /d "%~dp0.."
if not exist "GrimFandango.exe" (echo Put the GrimFandango_pimped_movies folder inside the game folder, next to GrimFandango.exe. & pause & exit /b 1)
if not exist "Mods\gfai\info.json" (echo Install the AI backgrounds first: Mods\gfai is missing. & pause & exit /b 1)
if not exist "%~dp0Lua.dll" (echo Lua.dll is missing next to this script: download it from the release page. & pause & exit /b 1)
if not exist "Lua_orig.dll" (ren "Lua.dll" "Lua_orig.dll" || (echo Close the game and try again. & pause & exit /b 1))
copy /y "%~dp0Lua.dll" "Lua.dll" >nul || (echo Close the game and try again. & pause & exit /b 1)
rem without the 21:9 mod, keep the picture as it is (no crop, no scrolling)
if not exist "GFWide.ini" (echo [GFWide]& echo Enabled=0& echo Log=0) > "GFWide.ini"
for /d %%d in ("%~dp0MOVIE0*") do xcopy /e /i /y /q "%%d" "Mods\gfai\assets\%%~nxd" >nul
echo Movies installed. To remove them, delete the MOVIE0* folders in Mods\gfai\assets.
pause
