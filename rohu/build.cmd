@echo off
setlocal
cd /d "%~dp0"
set "py=%~dp0.venv\Scripts\python.exe"
if not exist "%py%" (
  echo Create .venv and install requirements.txt first. See README.md.
  exit /b 1
)
pushd engines\classic
"%py%" -m ziglang c++ -std=c++17 -O3 -march=x86_64_v3 -Isrc src\main.cpp src\attacks.cpp src\zobrist.cpp src\board.cpp src\movegen.cpp src\eval.cpp src\fragility.cpp src\tt.cpp src\search.cpp src\datagen.cpp src\perft.cpp src\uci.cpp -o rohu.exe
if errorlevel 1 exit /b 1
popd
call engines\g4\build.cmd rohu4 search || exit /b 1
call engines\g5\build.cmd rohu5 search || exit /b 1
"%py%" -m ziglang cc -O2 tools\uci_launcher.c -o engines\g4\Rohu-G4.exe || exit /b 1
copy /y engines\g4\Rohu-G4.exe engines\g5\Rohu-G5.exe >nul || exit /b 1
call engines\g6\build.cmd || exit /b 1
call engines\g7\build.cmd || exit /b 1
call engines\g8\build.cmd || exit /b 1
if /i "%~1"=="research" (
  call engines\g6\build.cmd embed || exit /b 1
  call engines\g4\build.cmd inputs inputs || exit /b 1
  call engines\g5\build.cmd summaries summaries || exit /b 1
  call engines\g5\build.cmd graphbench graphbench || exit /b 1
)
echo Built Rohu 0.8, G4, G5, G6, G7 and G8 Experimental.
