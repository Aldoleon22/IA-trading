@echo off
title Bot Trading LLM - RX 5700 GPU Mode
color 0B

echo.
echo ========================================
echo   Bot Trading LLM - Demarrage GPU
echo ========================================
echo.

:: Configurer le support GPU AMD RX 5700 (gfx1010)
set HSA_OVERRIDE_GFX_VERSION=10.1.0

:: Verifier si Ollama tourne
curl -s http://localhost:11434/api/tags >nul 2>&1
if %errorlevel% neq 0 (
    echo [*] Demarrage d'Ollama sur GPU AMD...
    start /B ollama serve >nul 2>&1
    timeout /t 5 /nobreak >nul
)

:: Verifier le venv
if not exist ".venv\Scripts\python.exe" (
    echo [!] Environnement non installe. Lancez d'abord:
    echo     Double-cliquez sur install.bat
    echo.
    pause
    exit /b 1
)

echo [*] GPU: AMD RX 5700 ^(8GB VRAM^)
echo [*] LLM: Mistral 7B ^(~5-15 sec/analyse^)
echo [*] Dashboard web: http://localhost:8080
echo [*] Ctrl+C pour arreter
echo.

.venv\Scripts\python.exe main.py %*

pause
