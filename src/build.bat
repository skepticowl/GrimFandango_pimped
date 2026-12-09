@echo off
rem Builds 21x9_mod\Lua.dll (needs Visual Studio 2022 Build Tools, x86).
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvarsall.bat" x86 >nul
cd /d "%~dp0"
cl /nologo /O2 /W3 /MT /LD /D_CRT_SECURE_NO_WARNINGS gfwide.c /Fe:..\21x9_mod\Lua.dll /link opengl32.lib user32.lib kernel32.lib
