@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title Gerar BitCofreLABS.exe
rem Gera SO o executavel (dist\BitCofreLABS.exe), sem instalar
rem atalhos. Para o caminho completo e facil, use o
rem INSTALAR-WINDOWS.bat. Este script pressupoe Python 3.11+
rem ja instalado e usa o ambiente isolado de construcao em
rem %LocalAppData%\BitCofreLABS-build\venv, com as dependencias
rem fixadas de packaging\requirements-windows.txt.
set "RAIZ=%~dp0"
if not exist "%RAIZ%main.py" set "RAIZ=%~dp0..\"
cd /d "%RAIZ%"
echo.
echo  Este script gera o executavel Windows BitCofreLABS.exe
echo  usando o PyInstaller. Rode num PC Windows com Python
echo  3.11+ instalado (python.org, marcando
echo  "Add python.exe to PATH").
echo  Sem Python? Use o INSTALAR-WINDOWS.bat, que instala tudo.
echo.
set "PYEXE="
call :testa_python "py -3"
if not defined PYEXE call :testa_python "python"
if not defined PYEXE goto :sem_python
echo  Python: !PYEXE!
set "VENV=%LocalAppData%\BitCofreLABS-build\venv"
if not exist "%LocalAppData%\BitCofreLABS-build" mkdir "%LocalAppData%\BitCofreLABS-build"
if not exist "!VENV!\Scripts\python.exe" (
  "!PYEXE!" -m venv "!VENV!"
  if errorlevel 1 goto :erro
)
set "VPY=!VENV!\Scripts\python.exe"
"!VPY!" -m ensurepip --upgrade >nul 2>nul
"!VPY!" -m pip install --upgrade pip
if errorlevel 1 goto :erro
"!VPY!" -m pip install -r packaging\requirements-windows.txt
if errorlevel 1 goto :erro
set "EXTRA_MANUAL="
if exist "MANUAL-WINDOWS.md" set EXTRA_MANUAL=--add-data "MANUAL-WINDOWS.md;."
"!VPY!" -m PyInstaller --noconfirm --clean --onefile --windowed --name BitCofreLABS --icon packaging\icone.ico --add-data "assets;assets" !EXTRA_MANUAL! --hidden-import argon2.low_level main.py
if errorlevel 1 goto :erro
echo.
echo  PRONTO! O executavel esta em:  dist\BitCofreLABS.exe
echo  Clique duas vezes nele para testar. Na primeira abertura
echo  o SmartScreen pode avisar: "Mais informacoes" e depois
echo  "Executar assim mesmo" (sem assinatura digital paga).
echo  O cofre fica em %%APPDATA%%\BitCofreLABS.
echo.
pause
exit /b 0

:sem_python
echo  [ERRO] Python 3.11+ nao encontrado.
echo  Rode o INSTALAR-WINDOWS.bat: ele baixa e instala o
echo  Python oficial e gera o .exe de uma vez.
pause
exit /b 1

:testa_python
set "CAND="
for /f "delims=" %%E in ('%~1 -c "import sys; print(sys.executable if sys.version_info >= (3,11) else '')" 2^>nul') do set "CAND=%%E"
if defined CAND (
  echo !CAND! | findstr /i /c:"WindowsApps" >nul
  if errorlevel 1 if exist "!CAND!" set "PYEXE=!CAND!"
)
exit /b 0

:erro
echo.
echo  [ERRO] Algo deu errado. Confira sua conexao e tente de novo.
echo  Se repetir, guarde um print desta tela.
pause
exit /b 1
