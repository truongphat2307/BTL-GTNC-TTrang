@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\simulate.ps1" %*
exit /b %errorlevel%
