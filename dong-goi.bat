@echo off
rem Dong goi ban release: dong-goi.bat [so phien ban], vd dong-goi.bat 1.2 (bo trong = ngay hom nay)
setlocal
cd /d "%~dp0"
set "PYTHONPATH="
if "%~1"=="" (python tools\build_release.py) else (python tools\build_release.py --version "%~1")
if errorlevel 1 (echo. & echo DONG GOI LOI - xem thong bao phia tren) else (echo. & echo File zip nam trong thu muc dist\)
pause
