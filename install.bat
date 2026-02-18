@echo off
title Bot Trading LLM - Installation
color 0E

echo.
echo ========================================
echo   Installation du Bot Trading LLM
echo ========================================
echo.
echo Lancement du script PowerShell...
echo.

PowerShell -ExecutionPolicy Bypass -File "%~dp0install_windows.ps1"
