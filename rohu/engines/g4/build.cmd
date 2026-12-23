@echo off
setlocal
cd /d "%~dp0"
set "py=..\..\.venv\Scripts\python.exe"
set "src=..\classic\src"
"%py%" -m ziglang c++ -std=c++17 -O3 -march=x86_64_v3 -ffast-math -I%src% -shared %2.cpp %src%\board.cpp %src%\movegen.cpp %src%\attacks.cpp %src%\zobrist.cpp -o %1.dll
