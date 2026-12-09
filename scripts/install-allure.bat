@echo off
rem Download Allure commandline 2.29.0 into tools\ (about 37 MB)
setlocal
chcp 65001 >nul
set ROOT=%~dp0..
set URL=https://repo.maven.apache.org/maven2/io/qameta/allure/allure-commandline/2.29.0/allure-commandline-2.29.0.zip

if exist "%ROOT%\tools\allure-2.29.0\bin\allure.bat" (
  echo Allure already installed.
  exit /b 0
)

if not exist "%ROOT%\tools" mkdir "%ROOT%\tools"
echo Downloading Allure ...
powershell -NoProfile -Command "Invoke-WebRequest -Uri '%URL%' -OutFile '%ROOT%\tools\allure.zip'"
if errorlevel 1 (
  echo [ERROR] Download failed.
  exit /b 1
)
powershell -NoProfile -Command "Expand-Archive -Path '%ROOT%\tools\allure.zip' -DestinationPath '%ROOT%\tools' -Force"
echo Done: tools\allure-2.29.0\bin\allure.bat
