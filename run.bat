@echo off
echo ========================================================
echo   MULTIBAGGER DAILY PIPELINE
echo   Scan -^> Pick Top 29 -^> AI Panel -^> Final 5
echo ========================================================
echo.

cd /d "%~dp0"

echo Starting daily pipeline...
echo.
python daily_pipeline.py
pause
