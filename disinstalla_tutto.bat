@echo off
rem Rimuove GrimFandango_pimped: ripristina shader e Lua.dll originali. Le mod in Mods\ (grimhd, gfai) non vengono toccate.
cd /d "%~dp0.."
if not exist "GrimFandango.exe" (echo Metti la cartella GrimFandango_pimped dentro la cartella del gioco. & pause & exit /b 1)
if exist "GrimFandango_pimped_backup\textured_gamma_quad_v.glsl" copy /y "GrimFandango_pimped_backup\*.glsl" "x86\shaders\compiled\" >nul
if exist "Lua_orig.dll" (
  del /q "Lua.dll" || (echo Chiudi il gioco e riprova & pause & exit /b 1)
  ren "Lua_orig.dll" "Lua.dll"
)
if exist "GFWide.ini" del /q "GFWide.ini"
echo GrimFandango_pimped rimossa.
pause
