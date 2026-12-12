@echo off
setlocal
set "DIR=%~dp0"
set "PY=%DIR%.venv\Scripts\python.exe"

if not exist "%PY%" (
  py -3.12 -m venv "%DIR%.venv" || python -m venv "%DIR%.venv"
)
"%PY%" -c "import numpy, PIL, reportlab" >nul 2>nul || "%PY%" -m pip install -r "%DIR%requirements.txt"
"%PY%" "%DIR%app.py" %*
endlocal
