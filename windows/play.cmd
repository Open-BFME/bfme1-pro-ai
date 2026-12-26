@echo off
setlocal DisableDelayedExpansion
title BFME 1 - Pro AI
echo Leave this window open while using Pro AI.
if not exist "%~dp0app\runtime\python.exe" (
  echo Extract the entire Pro AI Windows ZIP before playing.
  pause
  exit /b 1
)
"%~dp0app\runtime\python.exe" -I -B -X utf8 "%~dp0app\windows_ui.py"
if errorlevel 1 (
  echo Cannot start Pro AI. See the error above and check the extracted files.
  pause
  exit /b 1
)
