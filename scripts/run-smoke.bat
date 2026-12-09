@echo off
rem Quick smoke test: only the @smoke cases (about 15 seconds)
setlocal
call "%~dp0run-tests.bat" -m smoke
exit /b %ERRORLEVEL%
