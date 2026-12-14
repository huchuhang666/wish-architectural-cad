@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "WISH=.venv\Scripts\wish-cad.exe"
if exist "%WISH%" goto render
call Start-Wish.cmd --no-pause
if errorlevel 1 goto failed
:render
set "DEST=build\tea"
if exist "%DEST%" set "DEST=build\tea-%RANDOM%-%RANDOM%"
"%WISH%" studio visual --example tea --output "%DEST%"
if errorlevel 1 goto failed
echo Open "%DEST%\view_01.png" for the rendered image.
if not "%~1"=="--no-pause" pause
exit /b 0
:failed
echo Check Blender, WISH_BLENDER, available disk space and the error above.
if not "%~1"=="--no-pause" pause
exit /b 1
