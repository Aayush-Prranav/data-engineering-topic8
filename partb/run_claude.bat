@echo off
setlocal
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
set PY=python
where python >nul 2>nul || set PY=py
echo ===== Collecting Claude Haiku 4.5 answers (1,499 reviews). Paste your Anthropic API key at the prompt; it will not be shown. =====
%PY% -B partb\strong.py --provider anthropic --model claude-haiku-4-5 --price-in 1 --price-out 5 --workers 4
echo.
echo ===== Analysis =====
%PY% -B partb\analyze_b.py --strong private\strong_claude-haiku-4-5.csv
echo.
echo DONE. Results are in partb\out\claude-haiku-4-5\
echo Press any key to close this window.
pause >nul
