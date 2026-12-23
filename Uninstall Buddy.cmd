@echo off
rem Takes Buddy off this PC. It says what goes and asks first. The work is done in brain\uninstall.ps1: read it first if you like.
if not exist "%~dp0brain\uninstall.ps1" goto notwhole
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0brain\uninstall.ps1" %*
echo.
pause
exit /b
:notwhole
echo Buddy's other files aren't here. Open this from Buddy's own folder, not from inside the ZIP.
echo.
pause
exit /b 1
