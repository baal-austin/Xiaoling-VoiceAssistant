@echo off
cd /d "%~dp0"
set "PY=.venv\Scripts\pythonw.exe"
if exist ".venv\pythonw.exe" set "PY=.venv\pythonw.exe"
if not exist "%PY%" (
 echo Run setup.ps1 first
 pause
 exit /b 1
)
start "" "%PY%" "%~dp0main_v2.py"
