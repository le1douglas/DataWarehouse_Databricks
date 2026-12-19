@echo off
rem double-click launcher of setup\03_setup_prod.ps1: windows opens a .ps1 in an editor on a double click
rem - asks first, naming the release in .env.prod: y runs the script, n closes the window without doing anything
rem - %~dp0: the folder of this file, with its trailing backslash
rem - pause: the window stays open at the end, so its output can be read
setlocal
set "release=(no RELEASE in .env.prod)"
for /f "tokens=1,* delims==" %%a in ('findstr /b "RELEASE=" "%~dp0.env.prod" 2^>nul') do set "release=%%b"
choice /c yn /m "PROD: build the image of %release% and start the web apps"
if errorlevel 2 exit /b
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\03_setup_prod.ps1"
pause
