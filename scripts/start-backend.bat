@echo off
rem ============================================================
rem  Start RuoYi backend (JDK 17) in a hidden window
rem  Requires: JAVA_HOME points to JDK 17, Redis on localhost:6379
rem ============================================================
setlocal
chcp 65001 >nul
set ROOT=%~dp0..
set JAR=%ROOT%\backend\ruoyi-admin\target\ruoyi-admin.jar

if not exist "%JAR%" (
  echo [ERROR] jar not found: %JAR%
  echo Run: cd backend ^&^& mvn -B -DskipTests package
  exit /b 1
)

if "%JAVA_HOME%"=="" (
  echo [ERROR] JAVA_HOME is not set. Point it to your JDK 17 directory.
  exit /b 1
)

echo Starting backend with %JAVA_HOME%\bin\java.exe ...
start "ruoyi-backend" /b "%JAVA_HOME%\bin\java.exe" -Dfile.encoding=UTF-8 -jar "%JAR%"
echo Backend starting. Check http://127.0.0.1:8080/getInfo (401 means it is up).
