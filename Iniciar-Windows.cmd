@echo off
setlocal
cd /d "%~dp0"
where py.exe >nul 2>&1
if not errorlevel 1 (
    py -3 -B -X utf8 extraer.py --abrir %*
) else (
    where python.exe >nul 2>&1
    if errorlevel 1 (
        echo Instala Python 3.11 o posterior desde python.org y ejecuta de nuevo este archivo.
        pause
        exit /b 1
    )
    python -B -X utf8 extraer.py --abrir %*
)
if errorlevel 1 (
    echo Phantom Flight Atlas no ha podido iniciarse.
    pause
    exit /b 1
)
