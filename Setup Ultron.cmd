@echo off
rem Run this once on a new PC. It installs what Ultron needs and adds a desktop shortcut.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup-windows.ps1" %*
pause
