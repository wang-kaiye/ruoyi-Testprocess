@echo off
rem ============================================================
rem  Init MySQL database for RuoYi (fresh import)
rem  Usage: scripts\init-db.bat [mysql_root_password]
rem ============================================================
setlocal
chcp 65001 >nul
set ROOT=%~dp0..
set MYSQL_EXE=mysql
if exist "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" set MYSQL_EXE=C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe

set DB_PWD=%1
if "%DB_PWD%"=="" set DB_PWD=123456
set MYSQL_PWD=%DB_PWD%

echo [1/3] Drop and create database ry-vue ...
"%MYSQL_EXE%" -uroot -e "DROP DATABASE IF EXISTS `ry-vue`; CREATE DATABASE `ry-vue` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;"
if errorlevel 1 goto :error

echo [2/3] Import schema and seed data ...
cmd /c ""%MYSQL_EXE%" -uroot --default-character-set=utf8mb4 ry-vue < "%ROOT%\backend\sql\ry_20261117.sql""
if errorlevel 1 goto :error
cmd /c ""%MYSQL_EXE%" -uroot --default-character-set=utf8mb4 ry-vue < "%ROOT%\backend\sql\quartz.sql""
if errorlevel 1 goto :error

echo [3/3] Disable captcha for automation ...
"%MYSQL_EXE%" -uroot --default-character-set=utf8mb4 ry-vue -e "update sys_config set config_value='false' where config_key='sys.account.captchaEnabled';"
if errorlevel 1 goto :error

echo Done. Database ry-vue is ready.
exit /b 0

:error
echo [ERROR] Database init failed.
exit /b 1
