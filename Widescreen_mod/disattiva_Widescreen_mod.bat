@echo off
rem Configurazione TV 16:9: nessun ritaglio, nessuno scorrimento, filtri (gamma, anti-dithering, FXAA) attivi.
cd /d "%~dp0..\.."
if not exist "GrimFandango.exe" (echo Metti la cartella GrimFandango_pimped dentro la cartella del gioco. & pause & exit /b 1)
if not exist "GrimFandango_pimped_backup" (
  mkdir "GrimFandango_pimped_backup"
  copy /y "x86\shaders\compiled\textured_gamma_quad_v.glsl" "GrimFandango_pimped_backup\" >nul
  copy /y "x86\shaders\compiled\textured_gamma_quad_p.glsl" "GrimFandango_pimped_backup\" >nul
)
copy /y "%~dp0..\shader_mod\textured_gamma_quad_v.glsl" "x86\shaders\compiled\" >nul
copy /y "%~dp0..\shader_mod\textured_gamma_quad_p.glsl" "x86\shaders\compiled\" >nul
if exist "Lua_orig.dll" if exist "GFWide.ini" powershell -NoProfile -Command "(Get-Content GFWide.ini) -replace '^Enabled=1','Enabled=0' | Set-Content GFWide.ini"
echo Configurazione TV 16:9 attiva.
pause
