@echo off
setlocal
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
set PY=python
where python >nul 2>nul || set PY=py
echo ===== Claude Sonnet 5.5, two question phrasings (snippet, verdict), 1,499 reviews each. =====
echo ===== Paste your Anthropic API key at the prompt; it will not be shown. =====
%PY% -B partb\strong.py --provider anthropic --model claude-sonnet-5-5 --price-in 2 --price-out 10 --prompts snippet,verdict --workers 4 --no-temperature --max-tokens 400 --reuse-max-tokens 16
if errorlevel 1 (echo. & echo The API calls failed. Copy the error line above into the chat. & pause & exit /b 1)
echo.
echo ===== Analysis =====
%PY% -B partb\analyze_b.py --strong private\strong_claude-sonnet-5-5.csv >nul
%PY% -B partb\analyze_b.py --strong private\strong_claude-sonnet-5-5_verdict.csv >nul
%PY% -B partb\compare_models.py private\strong_deepseek-v4-flash.csv private\strong_claude-haiku-4-5.csv private\strong_claude-sonnet-5-5.csv private\strong_claude-sonnet-5-5_verdict.csv
echo.
echo DONE. Results are in partb\out\compare\compare.md
echo Press any key to close this window.
pause >nul
