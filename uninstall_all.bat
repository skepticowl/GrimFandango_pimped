@echo off
rem Removes the 16:9 / 21:9 mods: restores the original shaders and Lua.dll, removes the recoloured movies.
rem Files the launcher set aside are put back. Mods (grimhd, gfai) and VOXPATCH001.LAB are not deleted: delete them by hand if you want.
cd /d "%~dp0.."
if not exist "GrimFandango.exe" (echo Put the GrimFandango_pimped folder inside the game folder, next to GrimFandango.exe. & pause & exit /b 1)
rem put back what the launcher set aside (GrimMod, resampled voices, AI backgrounds)
set "OFF=GrimFandango_pimped_backup\disabled"
if exist "%OFF%\glu32.dll" move /y "%OFF%\glu32.dll" . >nul
if exist "%OFF%\VOXPATCH001.LAB" move /y "%OFF%\VOXPATCH001.LAB" . >nul
if exist "%OFF%\Lua.dll" del /q "%OFF%\Lua.dll"
if exist "%OFF%\gfai" if not exist "Mods\gfai" move "%OFF%\gfai" "Mods\gfai" >nul
if exist "GrimFandango_pimped_backup\textured_gamma_quad_v.glsl" copy /y "GrimFandango_pimped_backup\*.glsl" "x86\shaders\compiled\" >nul
if exist "Lua_orig.dll" (
  del /q "Lua.dll" || (echo Close the game and try again. & pause & exit /b 1)
  ren "Lua_orig.dll" "Lua.dll"
)
if exist "GFWide.ini" del /q "GFWide.ini"
rem the recoloured movies need the Lua.dll proxy: remove them with it
for /d %%d in ("Mods\gfai\assets\MOVIE0*") do rd /s /q "%%d"
echo GrimFandango_pimped removed.
pause
