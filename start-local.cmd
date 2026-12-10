@echo off
cd /d "%~dp0"
if exist "..\.venv\Scripts\python.exe" goto local
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto failed
.venv\Scripts\python.exe -c "import django,cryptography" 2>nul
if errorlevel 1 .venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
.venv\Scripts\python.exe server.py
goto failed
:local
..\.venv\Scripts\python.exe server.py
:failed
pause

