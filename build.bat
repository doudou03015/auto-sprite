@echo off
setlocal
chcp 65001 > nul
cd /d "%~dp0"

set "APP_NAME=精灵"
set "VERSION=1.0.0"
set "ZIP_NAME=auto-sprite-v%VERSION%-windows.zip"

echo.
echo ===================================
echo Building %APP_NAME% desktop automation tool
echo ===================================
echo.

python -m pip install -r requirements.txt
if errorlevel 1 goto :error

python -m pip install -r requirements-dev.txt
if errorlevel 1 goto :error

python -m PyInstaller --noconfirm 精灵.spec
if errorlevel 1 goto :error

if exist "dist\%ZIP_NAME%" del /f /q "dist\%ZIP_NAME%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Compress-Archive -Path 'dist\精灵' -DestinationPath 'dist\%ZIP_NAME%' -Force"
if errorlevel 1 goto :error
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-FileHash 'dist\%ZIP_NAME%' -Algorithm SHA256"
if errorlevel 1 goto :error

echo.
echo Build completed.
echo EXE: dist\精灵\精灵.exe
echo ZIP: dist\%ZIP_NAME%
goto :end

:error
echo.
echo Build failed.
exit /b 1

:end
if "%AUTOSPRITE_NO_PAUSE%"=="1" goto :eof
pause
