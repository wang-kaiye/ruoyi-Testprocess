@echo off
rem ============================================================
rem  Headless load test (60s, 20 users) and export CSV + HTML
rem  Start the backend first, then run this script.
rem ============================================================
setlocal
chcp 65001 >nul
set ROOT=%~dp0..
cd /d "%ROOT%"
if not exist reports mkdir reports

autotest\.venv\Scripts\locust.exe -f perf\locustfile.py --headless -u 20 -r 5 -t 60s ^
  --host http://127.0.0.1:8080 --csv reports\locust --html reports\locust.html

echo Done. See reports\locust.html and reports\locust_stats.csv
