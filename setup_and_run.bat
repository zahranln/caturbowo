@echo off
chcp 65001 >nul
title Catur Pro Desktop - Stockfish NNUE (Windows 11)
cd /d "%~dp0"

echo ============================================================
echo   CATUR PRO DESKTOP - STOCKFISH NNUE ^& GAME REVIEW (WIN 11)
echo ============================================================
echo.

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python belum terpasang di Windows kamu!
    echo Unduh Python 3.10+ di: https://www.python.org/downloads/
    echo PENTING: Saat install, centang "Add python.exe to PATH".
    echo.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Membuat virtual environment Python...
    python -m venv .venv
    if %errorlevel% neq 0 (
        echo [ERROR] Gagal membuat venv.
        pause
        exit /b 1
    )
)

echo [2/3] Memeriksa dependensi (python-chess ^& pywebview)...
".venv\Scripts\python.exe" -c "import chess, webview" >nul 2>nul
if %errorlevel% neq 0 (
    ".venv\Scripts\pip.exe" install --upgrade pip >nul 2>nul
    ".venv\Scripts\pip.exe" install -r requirements.txt
    if %errorlevel% neq 0 (
        echo [ERROR] Gagal menginstall library Python. Pastikan koneksi internet aktif.
        pause
        exit /b 1
    )
)

if not exist "engine\stockfish*.exe" (
    echo [3/3] Stockfish belum ada di folder engine\ - mengunduh Stockfish resmi...
    ".venv\Scripts\python.exe" download_stockfish.py
    echo.
)

echo [START] Membuka Catur Pro Desktop...
start "" ".venv\Scripts\pythonw.exe" main.py
exit /b 0
