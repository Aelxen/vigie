@echo off
cd /d "%~dp0"
title Vigie

rem Copie faite avec git : se met a jour, puis se relance car ce fichier a pu changer.
rem Hors ligne ou avec des changements locaux, git ne touche a rien et Vigie s'ouvre.
if not defined VIGIE_MAJ if exist ".git" (
  set "VIGIE_MAJ=1"
  set "GIT_TERMINAL_PROMPT=0"
  echo Recherche d'une mise a jour...
  git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=8 pull --ff-only --quiet >nul 2>&1
  "%~f0" %*
)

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
