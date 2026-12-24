@echo off
rem windows opens a .ps1 in an editor on a double click
rem errorlevel 2: n, the second of /c yn
choice /c yn /m "DEV: build the images and start the web apps"
if errorlevel 2 exit /b
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_dev.ps1"
pause
