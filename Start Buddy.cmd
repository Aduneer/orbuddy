@echo off
rem Double-click this to start Buddy. The work is done in brain\start.cmd: read it first if you like.
if exist "%~dp0brain\start.cmd" goto go
echo Buddy's other files aren't here. If you opened this from inside the ZIP: right-click the ZIP,
echo choose Extract All, and start it again from the folder that makes.
echo.
pause
exit /b 1
:go
call "%~dp0brain\start.cmd"
