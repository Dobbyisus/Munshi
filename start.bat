@echo off
rem Double-click this file to start Munshi's flower and speak. The first time, it also sets everything up.
rem To type instead of speaking, double-click start-typing.bat.
chcp 65001 >nul
cd /d "%~dp0"

if exist ".venv\munshi-ready.txt" goto key

echo Setting up Munshi. This takes a few minutes, and only happens once.
python -c "import sys; sys.exit(sys.version_info < (3, 11))" 2>nul
if errorlevel 1 goto nopython
python -m venv .venv
if errorlevel 1 goto failed
.venv\Scripts\python -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
echo ready> ".venv\munshi-ready.txt"

:key
if exist ".env" goto run
copy ".env.example" ".env" >nul
echo.
echo Munshi needs a Sarvam API key. You can get one at https://indus.sarvam.ai/key-management
echo Notepad will open. Paste your key after SARVAM_API_KEY= and save the file.
start "" notepad ".env"
echo When you have saved it, come back here.
pause

:run
if "%~1"=="typing" (
    .venv\Scripts\python -m munshi
) else (
    .venv\Scripts\python -m munshi.voice
)
goto end

:nopython
echo.
echo Munshi needs Python 3.11 or newer. Get it from https://www.python.org/downloads/
echo Tick "Add python.exe to PATH" while installing, then double-click this file again.
goto end

:failed
echo.
echo The setup did not finish. Check your internet and double-click this file again.

:end
echo.
pause
