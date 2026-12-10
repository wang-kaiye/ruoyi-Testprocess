@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0services.ps1" stop %*
if errorlevel 1 pause
