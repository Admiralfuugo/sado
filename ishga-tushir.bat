@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0ishga-tushir.ps1" %*
if errorlevel 1 (pause & exit /b 1)
start http://localhost:3000
