@echo off
rem Numenia S64 — lanceur CLI : numenia talk --brut
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" scripts\numenia.py %*
) else (
    py -3 scripts\numenia.py %*
)
exit /b %errorlevel%
