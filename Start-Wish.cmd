@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto install
where py >nul 2>&1
if errorlevel 1 goto systempython
py -3.12 -m venv .venv
if not errorlevel 1 goto install
py -3 -m venv .venv
if not errorlevel 1 goto install
:systempython
python -m venv .venv
if errorlevel 1 goto failed
:install
"%PY%" -m pip install --upgrade ".[desktop,studio]"
if errorlevel 1 goto failed
".venv\Scripts\wish-cad.exe" studio diagnose
if errorlevel 1 goto failed
".venv\Scripts\wish-cad.exe" studio catalog
if errorlevel 1 goto failed
echo Use the MCP executable:
echo "%CD%\.venv\Scripts\wish-cad-mcp.exe"
echo For the first render, run Render-Tea.cmd with Blender installed. SketchUp requires the RBZ.
if not "%~1"=="--no-pause" pause
exit /b 0
:failed
echo Setup failed. Read the first error above. Recommended: 64-bit Python 3.12.
if not "%~1"=="--no-pause" pause
exit /b 1
