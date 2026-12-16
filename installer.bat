@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo === Installation de Lecteur vocal ===
echo.

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo Python n'est pas installé.
  echo Installez-le depuis https://www.python.org/downloads/
  echo en cochant "Add python.exe to PATH", puis relancez ce fichier.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Création de l'environnement...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo Échec de la création de l'environnement Python.
    pause
    exit /b 1
  )
)

echo Installation des modules (quelques minutes la première fois)...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo Échec de l'installation des modules.
  pause
  exit /b 1
)

echo.
echo Installation terminée. Lecteur vocal démarre.
echo Pour le relancer plus tard : double-clic sur lancer.bat
start "" "%~dp0.venv\Scripts\pythonw.exe" -m lecteur
echo.
pause
