@echo off
REM One-click setup and run for Windows. First run installs everything (a few minutes).
cd /d "%~dp0"
if not exist .venv (
    echo Creating virtual environment...
    python -m venv .venv || (echo Python not found. Install Python 3.10+ from python.org & pause & exit /b 1)
)
call .venv\Scripts\activate
echo Installing packages...
python -m pip install -q -r requirements.txt
if not exist .env copy .env.example .env >nul
echo Running tests...
python -m pytest -q
echo Starting the app at http://localhost:8501 ...
python -m streamlit run app.py
pause
