@echo off
setlocal
cd /d "%~dp0"
set "s=..\engines\classic\src"
"..\.venv\Scripts\python.exe" -m ziglang c++ -std=c++17 -O3 -march=x86_64_v3 -I%s% worker.cpp %s%\board.cpp %s%\movegen.cpp %s%\attacks.cpp %s%\zobrist.cpp -o worker.exe || exit /b 1
