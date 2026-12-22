@echo off
rem Starts the buddy's brain in the tray. The first run makes its Python
rem environment (.venv) and installs what requirements.txt lists into it.
rem .venv\installed.txt is a copy of that list, written once everything is in and
rem imports: a setup that stopped halfway, or a changed list, is set up again.
rem The desktop shortcut (shortcut.py) starts it too.
setlocal
cd /d "%~dp0"
if not exist requirements.txt goto notwhole
set "VPY=.venv\Scripts\python.exe"
if not exist .venv\Scripts\pythonw.exe goto setup
"%VPY%" -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>&1 || goto setup
fc /b requirements.txt .venv\installed.txt >nul 2>&1 || goto setup
:run
start "" .venv\Scripts\pythonw.exe buddy_brain.py
exit /b 0

:setup
title Buddy
mode con cols=76 lines=16 >nul 2>&1
cls
echo.
echo       .-------.
echo      /         \      Hi! Buddy is getting ready.
echo     ^|   #   #   ^|
echo      \         /      A small window with a progress bar comes next.
echo       '-------'       This black one closes by itself.
echo.
rem Whisper and llama.cpp need Microsoft's C++ runtime and don't bring it: without it the
rem setup ran to the end and then failed with "DLL load failed", which helps nobody.
if not exist "%SystemRoot%\System32\msvcp140.dll" goto noruntime
if not exist "%SystemRoot%\System32\vcruntime140_1.dll" goto noruntime
rem 64-bit only: the packages have no 32-bit builds.
set "PY=python"
python -c "import sys; sys.exit(sys.version_info < (3, 12) or sys.maxsize < 2**32)" >nul 2>&1 && goto found
set "PY=py -3"
py -3 -c "import sys; sys.exit(sys.version_info < (3, 12) or sys.maxsize < 2**32)" >nul 2>&1 && goto found
rem No Python here: Buddy gets one of its own, with uv, into .buddy in your user folder.
rem Nothing goes into Windows itself, and uv is checked against its SHA-256 first.
echo   First, the language Buddy is written in: Python, about 40 MB.
set "BUDDY=%USERPROFILE%\.buddy"
set "UV=%BUDDY%\uv\uv.exe"
set "UVZIP=%BUDDY%\uv.zip"
set "UV_PYTHON_INSTALL_DIR=%BUDDY%\python"
set "UV_CACHE_DIR=%BUDDY%\uv-cache"
set "UV_PYTHON_INSTALL_BIN=0"
set "UV_PYTHON_INSTALL_REGISTRY=0"
set "UV_NO_CONFIG=1"
rem One that stopped halfway through unpacking doesn't run: then it's fetched again.
"%UV%" --version >nul 2>&1 && goto ownpython
mkdir "%BUDDY%\uv" >nul 2>&1
"%SystemRoot%\System32\curl.exe" -fL --retry 3 -# -o "%UVZIP%" https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-pc-windows-msvc.zip
if errorlevel 1 goto nopython
"%SystemRoot%\System32\certutil.exe" -hashfile "%UVZIP%" SHA256 | "%SystemRoot%\System32\findstr.exe" /i 4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f >nul
if errorlevel 1 goto nopython
rem From inside the folder: tar can't open a path with letters outside Windows' code page (a user called Lukasz with his real L).
pushd "%BUDDY%\uv"
"%SystemRoot%\System32\tar.exe" -xf ..\uv.zip
set "TARRED=%errorlevel%"
popd
if not "%TARRED%"=="0" goto nopython
del /q "%UVZIP%" >nul 2>&1

:ownpython
"%UV%" venv --clear --seed --managed-python --python 3.15 .venv
if errorlevel 1 goto nopython
rmdir /s /q "%UV_CACHE_DIR%" >nul 2>&1
goto packages

:nopython
del /q "%UVZIP%" >nul 2>&1
echo.
echo That didn't work: is the internet on? Start this again to retry. Or install Python 3.12 or
echo newer from https://www.python.org/downloads/ (tick "Add python.exe to PATH") and start this again.
goto failed

:found
"%VPY%" -c "import sys, pip; sys.exit(sys.version_info < (3, 12))" >nul 2>&1 && goto packages
%PY% -m venv --clear .venv
if errorlevel 1 goto broken

:packages
rem From here on a proper window shows how far it is (setup_window.py). Without Tk, this one goes on.
if not exist .venv\Scripts\pythonw.exe goto plain
"%VPY%" -c "import tkinter; tkinter.Tcl()" >nul 2>&1 || goto plain
start "" .venv\Scripts\pythonw.exe setup_window.py
exit /b 0

:plain
del /q .venv\installed.txt >nul 2>&1
echo.
echo Getting the packages Buddy is made with, from pypi.org. They go into brain\.venv, nowhere else.
echo.
"%VPY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto broken
echo.
echo And the speech recognition.
"%VPY%" -m pip install --disable-pip-version-check --no-deps faster-whisper==1.2.1
if errorlevel 1 goto broken
echo.
echo Checking that everything works...
rem PyAV is left out on purpose (requirements.txt); the brain puts the same stand-in there.
"%VPY%" -c "import sys, types; sys.modules['av'] = types.ModuleType('av'); import PIL, numpy, pystray, sounddevice, faster_whisper, discord, nacl, davey"
if errorlevel 1 goto broken
copy /y requirements.txt .venv\installed.txt >nul
if errorlevel 1 goto broken
echo.
echo Done. Look for the icon with two eyes in the tray, next to the clock.
echo The first time, Buddy's window opens too, in a browser.
goto run

:notwhole
echo Buddy's other files aren't here. If you opened this from inside the ZIP: right-click the ZIP,
echo choose Extract All, and double-click Start Buddy in the folder that makes.
goto failed

:noruntime
echo Windows is missing Microsoft's Visual C++ runtime, which the speech recognition and the model need.
echo Get it from Microsoft (it's free), install it, and start this again:
echo https://aka.ms/vs/17/release/vc_redist.x64.exe
goto failed

:broken
echo.
echo Setting up didn't work: the lines above say why. Often it's the internet connection,
echo a Buddy that's still running (quit it in the tray first), or a Python so new that a package has no build for it yet (3.15 is the tested one).
echo Start this again to retry. If it keeps failing, quit Buddy, delete the folder
echo %~dp0.venv
echo and try once more.

:failed
echo.
pause
exit /b 1
