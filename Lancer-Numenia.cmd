@echo off
setlocal
cd /d "%~dp0"
if /i "%~1"=="--terminal" (
    if exist ".venv\Scripts\python.exe" (
        ".venv\Scripts\python.exe" start_numenia.py %*
    ) else (
        py -3 start_numenia.py %*
    )
    if errorlevel 1 pause
) else (
    if exist ".venv\Scripts\pythonw.exe" (
        start "" ".venv\Scripts\pythonw.exe" start_numenia.py %*
    ) else (
        where pyw >nul 2>nul
        if not errorlevel 1 (
            start "" pyw -3 start_numenia.py %*
        ) else (
            start "" py -3 start_numenia.py %*
        )
    )
)
endlocal
