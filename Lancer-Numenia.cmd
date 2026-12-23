@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" start_numenia.py %*
) else (
    py -3 start_numenia.py %*
)
if errorlevel 1 pause
endlocal
