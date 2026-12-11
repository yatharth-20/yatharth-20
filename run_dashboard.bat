@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    py -3 -m venv .venv
    if errorlevel 1 python -m venv .venv
    if errorlevel 1 goto setup_failed
)

".venv\Scripts\python.exe" -c "import pandas, plotly, streamlit" >nul 2>&1
if errorlevel 1 (
    echo Installing dashboard dependencies...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto setup_failed
)

echo Starting dashboard at http://localhost:8501
".venv\Scripts\python.exe" -m streamlit run app.py --server.headless true --server.address 127.0.0.1 --server.port 8501
if errorlevel 1 goto run_failed
exit /b 0

:setup_failed
echo Dashboard setup failed. Check the Python installation and try again.
pause
exit /b 1

:run_failed
echo Dashboard stopped with an error.
pause
exit /b 1
