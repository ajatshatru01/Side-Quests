@echo off
setlocal
set "py=%~dp0..\..\.venv\Scripts\python.exe"
if not exist "%py%" set "py=python"
"%py%" -B -u "%~dp0uci.py"
