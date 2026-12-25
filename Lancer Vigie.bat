@echo off
rem Vigie.pyw s'ouvre sans terminal. Ce fichier sert aux anciens raccourcis,
rem aux mises a jour depuis la 0.7, et a signaler que Python manque.
cd /d "%~dp0"
title Vigie

set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=pyw -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=pythonw"
if not defined PY (
  echo Vigie a besoin de Python 3.10 au minimum.
  echo Installe-le depuis https://www.python.org/downloads/ puis ouvre Vigie.pyw.
  pause
  exit /b 1
)
start "" %PY% Vigie.pyw %*
