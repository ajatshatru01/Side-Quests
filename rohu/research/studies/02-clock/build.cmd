@echo off
setlocal
cd /d "%~dp0..\..\..\engines\g7"
set "py=..\..\.venv\Scripts\python.exe"
set "s=..\classic\src"
"%py%" ..\g6\pack_joint.py || exit /b 1
"%py%" -m ziglang c++ -std=c++17 -O3 -march=x86_64_v3 -DROHU_JOINT -DROHU_STUDY02 -I..\g6 -I%s% main.cpp %s%\uci.cpp %s%\perft.cpp %s%\board.cpp %s%\movegen.cpp %s%\attacks.cpp %s%\zobrist.cpp %s%\search.cpp %s%\eval.cpp %s%\fragility.cpp %s%\tt.cpp -o ..\..\experiments\study02\G7-study02.exe || exit /b 1
