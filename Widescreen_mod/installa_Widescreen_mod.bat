@echo off
rem Widescreen_mod: ritaglio 16:9 -> 21:9 con scorrimento che segue Manny (per monitor 21:9).
rem Nel gioco: formato 16:9 nel menu Speciale. Chiudere il gioco prima di lanciarlo.
cd /d "%~dp0..\.."
if not exist "GrimFandango.exe" (echo Metti la cartella GrimFandango_pimped dentro la cartella del gioco. & pause & exit /b 1)
if not exist "%~dp0Lua.dll" (echo Manca Widescreen_mod\Lua.dll: scarica la release o compila con src\build.bat. & pause & exit /b 1)
if not exist "GrimFandango_pimped_backup" (
  mkdir "GrimFandango_pimped_backup"
  copy /y "x86\shaders\compiled\textured_gamma_quad_v.glsl" "GrimFandango_pimped_backup\" >nul
  copy /y "x86\shaders\compiled\textured_gamma_quad_p.glsl" "GrimFandango_pimped_backup\" >nul
)
if not exist "Lua_orig.dll" (ren "Lua.dll" "Lua_orig.dll" || (echo Chiudi il gioco e riprova & pause & exit /b 1))
copy /y "%~dp0textured_gamma_quad_v.glsl" "x86\shaders\compiled\" >nul
copy /y "%~dp0textured_gamma_quad_p.glsl" "x86\shaders\compiled\" >nul
copy /y "%~dp0Lua.dll" "Lua.dll" >nul || (echo Chiudi il gioco e riprova & pause & exit /b 1)
copy /y "%~dp0GFWide.ini" "GFWide.ini" >nul
echo Widescreen_mod attiva (21:9).
pause
