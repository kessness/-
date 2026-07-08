@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo ============================================
echo   Dating Simulation - Local Server
echo ============================================
echo.
echo   Frontend: http://127.0.0.1:5000
echo   Admin:    http://127.0.0.1:5000/admin
echo.
echo   Data stored in: data/game.db
echo   Images stored in: static/images/generated/
echo.
echo   ALL data persists across restarts.
echo   DO NOT delete the data/ folder.
echo.
echo   Press Ctrl+C to stop the server
echo ============================================
echo.
python -X utf8 app.py
pause
