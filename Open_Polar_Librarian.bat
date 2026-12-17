@echo off
rem Double-click to start Polar Librarian (offline). Works from the unzipped folder.
cd /d "%~dp0"
title Polar Librarian launcher

rem --- settings (edit if your laptop has more free RAM) ---
if not defined SOP_GENERATOR_MODEL set SOP_GENERATOR_MODEL=llama3.2:1b-instruct-q4_K_M
rem   use llama3.2:3b for better answers when you have about 5 GB free RAM
if not defined SOP_NUM_GPU set SOP_NUM_GPU=0
if not defined SOP_NUM_CTX set SOP_NUM_CTX=4096
set PYTHONIOENCODING=utf-8

where python >nul 2>nul || (echo Python was not found. Install Python 3.10+ and run: pip install -r requirements.txt & pause & exit /b 1)

rem --- make sure Ollama is running ---
curl -s http://localhost:11434 >nul 2>nul || (echo Starting Ollama... & start "" /min ollama serve & timeout /t 4 >nul)

rem --- build the index on first run ---
if not exist "data\manifest.json" (
  echo First run: indexing the documents in polar_docs ...
  python -m src.build_library polar_docs --fresh
)

echo Starting the API on port 8100 and the page on port 5500 ...
start "Polar Librarian API" cmd /k "python -m uvicorn backend_api.main:app --port 8100"
start "Polar Librarian page" cmd /k "cd frontend && python -m http.server 5500"
timeout /t 5 >nul
start "" http://localhost:5500
echo.
echo Polar Librarian is open in your browser. Close the two black windows to stop it.
pause
