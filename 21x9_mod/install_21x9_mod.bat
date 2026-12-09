@echo off
rem 21:9 setup (ultrawide monitors): crops the game's 16:9 picture to 21:9 and scrolls to follow Manny.
rem In the game, choose the 16:9 format in the Special menu. Close the game before running this.
cd /d "%~dp0..\.."
if not exist "GrimFandango.exe" (echo Put the GrimFandango_pimped folder inside the game folder, next to GrimFandango.exe. & pause & exit /b 1)
if not exist "%~dp0Lua.dll" (echo 21x9_mod\Lua.dll is missing: download it from the release page or build it with src\build.bat. & pause & exit /b 1)
if not exist "GrimFandango_pimped_backup" (
  mkdir "GrimFandango_pimped_backup"
  copy /y "x86\shaders\compiled\textured_gamma_quad_v.glsl" "GrimFandango_pimped_backup\" >nul
  copy /y "x86\shaders\compiled\textured_gamma_quad_p.glsl" "GrimFandango_pimped_backup\" >nul
)
if not exist "Lua_orig.dll" (ren "Lua.dll" "Lua_orig.dll" || (echo Close the game and try again. & pause & exit /b 1))
copy /y "%~dp0textured_gamma_quad_v.glsl" "x86\shaders\compiled\" >nul
copy /y "%~dp0textured_gamma_quad_p.glsl" "x86\shaders\compiled\" >nul
copy /y "%~dp0Lua.dll" "Lua.dll" >nul || (echo Close the game and try again. & pause & exit /b 1)
copy /y "%~dp0GFWide.ini" "GFWide.ini" >nul
echo 21:9 mod installed. Settings: GFWide.ini in the game folder.
pause
