@echo off
setlocal
cd /d "%~dp0"
set "py=..\..\.venv\Scripts\python.exe"
set "s=..\classic\src"
set "target=Rohu-G8.exe"
set "extra="
if /i "%~1"=="trace" (
  set "target=trace.exe"
  set "extra=-DROHU_TRACE_ONLY"
)
"%py%" ..\g6\pack_joint.py || exit /b 1
"%py%" -m ziglang c++ -std=c++17 -O3 -march=x86_64_v3 -DROHU_JOINT -DROHU_G8 %extra% -I. -I..\g6 -I%s% ..\g7\main.cpp %s%\uci.cpp %s%\perft.cpp %s%\board.cpp %s%\movegen.cpp %s%\attacks.cpp %s%\zobrist.cpp %s%\search.cpp %s%\eval.cpp %s%\fragility.cpp %s%\tt.cpp -o %target% || exit /b 1
