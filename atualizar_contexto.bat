@echo off
cd /d "%~dp0"
powershell -ExecutionPolicy Bypass -File ".\scripts\verify_ygo.ps1"
if %errorlevel% neq 0 (
    echo.
    echo ERRO na verificacao! Veja a mensagem acima.
    pause
    exit /b %errorlevel%
)
explorer ".\notebooklm_bundle"
