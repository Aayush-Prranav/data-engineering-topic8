@echo off
setlocal
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
set PY=python
where python >nul 2>nul || set PY=py
%PY% --version || (echo Python was not found. Install Python 3.10+ from python.org and run this again. & pause & exit /b 1)
echo.
echo Installing numpy, pandas, matplotlib if needed...
%PY% -m pip install --quiet --disable-pip-version-check numpy pandas matplotlib
echo.
echo ===== Collecting DeepSeek answers (1,499 reviews). Paste your DeepSeek API key at the prompt; it will not be shown. =====
%PY% -B partb\strong.py --provider openai-compatible --base-url https://api.deepseek.com --model deepseek-v4-flash --price-in 0.14 --price-out 0.28 --max-tokens 1024 --workers 8
echo.
echo ===== Analysis =====
%PY% -B partb\analyze_b.py --strong private\strong_deepseek-v4-flash.csv
echo.
echo DONE. Results are in partb\out\  (tables_b.md, sweep.png, reliability.png)
pause
