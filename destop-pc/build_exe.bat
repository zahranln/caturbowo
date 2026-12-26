@echo off
chcp 65001 >nul
title Build Catur Ala Prabowo (.EXE)
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Jalankan setup_and_run.bat terlebih dahulu!
    pause
    exit /b 1
)

echo Menginstall PyInstaller...
".venv\Scripts\pip.exe" install --upgrade pyinstaller

echo Membangun aplikasi standalone Windows (.exe)...
".venv\Scripts\pyinstaller.exe" --noconfirm --clean --windowed --name "Catur Ala Prabowo" ^
  --add-data "ui;ui" ^
  --add-data "engine;engine" ^
  --collect-all webview ^
  --collect-all clr_loader ^
  --collect-all pythonnet ^
  main.py

echo.
echo Selesai! Hasil build ada di folder: dist\Catur Ala Prabowo\Catur Ala Prabowo.exe
pause
