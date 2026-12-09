@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvarsall.bat" x86 >nul
cd /d "%~dp0"
cl /nologo /O2 /W3 /MT /LD /D_CRT_SECURE_NO_WARNINGS gfwide.c /Fe:..\Widescreen_mod\Lua.dll /link opengl32.lib user32.lib kernel32.lib
