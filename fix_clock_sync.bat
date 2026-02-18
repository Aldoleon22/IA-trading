@echo off
echo ========================================
echo SYNCHRONISATION HORLOGE WINDOWS
echo ========================================
echo.

echo [1/3] Arret du service de temps...
net stop w32time

echo.
echo [2/3] Synchronisation avec le serveur de temps...
w32tm /unregister
w32tm /register
net start w32time
w32tm /resync /force

echo.
echo [3/3] Verification...
w32tm /query /status

echo.
echo ========================================
echo TERMINE!
echo ========================================
echo.
echo Maintenant, testez a nouveau le bot:
echo   python main.py --terminal
echo.
pause
