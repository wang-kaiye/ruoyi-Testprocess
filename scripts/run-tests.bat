@echo off
rem ============================================================
rem  Run API automation tests and generate Allure report
rem  Usage: scripts\run-tests.bat [pytest args]
rem  Example: scripts\run-tests.bat -m smoke
rem ============================================================
setlocal
chcp 65001 >nul
set ROOT=%~dp0..
cd /d "%ROOT%\autotest"

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] virtual env not found. Run:
  echo   python -m venv .venv
  echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
  exit /b 1
)

".venv\Scripts\python.exe" -m pytest %*
set TEST_EXIT=%ERRORLEVEL%

if exist "%ROOT%\tools\allure-2.29.0\bin\allure.bat" (
  echo Generating Allure report ...
  call "%ROOT%\tools\allure-2.29.0\bin\allure.bat" generate reports\allure-results -o reports\allure-report --clean >nul
  echo Report: %ROOT%\autotest\reports\allure-report\index.html
)

exit /b %TEST_EXIT%
