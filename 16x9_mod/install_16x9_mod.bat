@echo off
rem 16:9 setup (TVs and 16:9 monitors): picture filters (anti-dithering, FXAA), no crop, no scrolling.
rem In the game, choose the 16:9 format in the Special menu. Close the game before running this.
cd /d "%~dp0..\.."
if not exist "GrimFandango.exe" (echo Put the GrimFandango_pimped folder inside the game folder, next to GrimFandango.exe. & pause & exit /b 1)
if not exist "GrimFandango_pimped_backup" (
  mkdir "GrimFandango_pimped_backup"
  copy /y "x86\shaders\compiled\textured_gamma_quad_v.glsl" "GrimFandango_pimped_backup\" >nul
  copy /y "x86\shaders\compiled\textured_gamma_quad_p.glsl" "GrimFandango_pimped_backup\" >nul
)
copy /y "%~dp0textured_gamma_quad_v.glsl" "x86\shaders\compiled\" >nul
copy /y "%~dp0textured_gamma_quad_p.glsl" "x86\shaders\compiled\" >nul
rem if the 21:9 mod was installed, keep its Lua.dll but switch scrolling off
if exist "Lua_orig.dll" if exist "GFWide.ini" powershell -NoProfile -Command "(Get-Content GFWide.ini) -replace '^Enabled=1','Enabled=0' | Set-Content GFWide.ini"
echo 16:9 mod installed.
pause
