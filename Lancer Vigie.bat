@echo off
cd /d "%~dp0"
title Vigie

fc requirements.txt ".venv\installe.txt" >nul 2>&1 && goto lancer

set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=python"
if not defined PY (
  echo Vigie a besoin de Python 3.10 au minimum.
  echo Installe-le depuis https://www.python.org/downloads/ puis relance ce fichier.
  pause
  exit /b 1
)

echo Installation des composants de Vigie dans ce dossier...
%PY% -m venv .venv || goto echec
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto echec
copy /y requirements.txt ".venv\installe.txt" >nul

:lancer
start "" ".venv\Scripts\pythonw.exe" -m vigie %*
exit /b 0

:echec
echo.
echo L'installation n'a pas abouti. Regarde ta connexion puis relance ce fichier.
pause
exit /b 1
