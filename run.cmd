@echo off
setlocal
set "OMP_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "NUMEXPR_NUM_THREADS=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONUTF8=1"
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" -S -B "%~dp0run.py" %*
) else if exist "%USERPROFILE%\anaconda3\python.exe" (
    "%USERPROFILE%\anaconda3\python.exe" -S -B "%~dp0run.py" %*
) else (
    where.exe py.exe >nul 2>nul
    if errorlevel 1 (
        python.exe -S -B "%~dp0run.py" %*
    ) else (
        py.exe -3 -S -B "%~dp0run.py" %*
    )
)
exit /b %errorlevel%
