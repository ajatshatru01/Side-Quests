@echo off
setlocal
cd /d "%~dp0"
set "py=..\..\.venv\Scripts\python.exe"
set "s=..\classic\src"
set "sources=%s%\board.cpp %s%\movegen.cpp %s%\attacks.cpp %s%\zobrist.cpp"
if "%1"=="embed" (
  "%py%" -m ziglang c++ -std=c++17 -O3 -march=x86_64_v3 -ffast-math -I%s% -shared embed.cpp %sources% -o embed.dll
  exit /b
)
"%py%" -m ziglang c++ -std=c++17 -O3 -march=x86_64_v3 -I%s% -shared search.cpp %sources% %s%\search.cpp %s%\eval.cpp %s%\fragility.cpp %s%\tt.cpp -o rohu6.dll || exit /b 1
"%py%" -m ziglang cc -O2 ..\..\tools\uci_launcher.c -o Rohu-G6.exe || exit /b 1
copy /y Rohu-G6.exe ..\g6-joint\Rohu-G6-Joint.exe >nul || exit /b 1
call standalone.cmd || exit /b 1
