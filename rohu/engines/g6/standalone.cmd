@echo off
setlocal
cd /d "%~dp0"
set "py=..\..\.venv\Scripts\python.exe"
set "s=..\classic\src"
"%py%" pack_joint.py || exit /b 1
"%py%" -m ziglang c++ -std=c++17 -O3 -march=x86_64_v3 -DROHU_JOINT -I. -I%s% standalone.cpp %s%\uci.cpp %s%\perft.cpp %s%\board.cpp %s%\movegen.cpp %s%\attacks.cpp %s%\zobrist.cpp %s%\search.cpp %s%\eval.cpp %s%\fragility.cpp %s%\tt.cpp -o ..\g6-joint\Rohu-G6-Native.exe || exit /b 1
