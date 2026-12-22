@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title BitCofre LABS - Seu Bit LABS
rem Caminho simples: roda o BitCofre direto do codigo, sem
rem gerar o .exe. Precisa do Python 3.11+ ja instalado; as
rem bibliotecas vao num ambiente isolado (.venv) nesta pasta.
rem O cofre continua em %APPDATA%\BitCofreLABS, igual ao .exe.
rem Sem Python ou querendo atalhos? Rode o INSTALAR-WINDOWS.bat.
set "RAIZ=%~dp0"
if not exist "%RAIZ%main.py" set "RAIZ=%~dp0..\"
cd /d "%RAIZ%"
if not exist "main.py" (
  echo [ERRO] Nao achei o main.py. Descompacte o ZIP inteiro e
  echo rode o INICIAR.bat de dentro da pasta descompactada.
  pause
  exit /b 1
)
echo.
echo  BitCofre LABS - Seu Bit LABS
echo  Sem prazo, sem pressao, so cafe e confusao.
echo.
set "PYEXE="
call :testa_python "py -3"
if not defined PYEXE call :testa_python "python"
if not defined PYEXE call :testa_python "python3"
if not defined PYEXE (
  echo  [ERRO] Python 3.11+ nao encontrado neste computador.
  echo  (O atalho da Microsoft Store nao conta como Python.)
  echo.
  echo  Jeito facil: feche esta janela e clique duas vezes em
  echo  INSTALAR-WINDOWS.bat - ele baixa e instala o Python
  echo  oficial, gera o programa e cria os atalhos sozinho.
  echo.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo  Criando o ambiente isolado (.venv) e instalando as
  echo  bibliotecas. Precisa de internet nesta primeira vez...
  "!PYEXE!" -m venv .venv
  if errorlevel 1 goto :erro
  ".venv\Scripts\python.exe" -m ensurepip --upgrade >nul 2>nul
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  if errorlevel 1 goto :erro
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto :erro
)
echo  Abrindo o BitCofre LABS...
".venv\Scripts\python.exe" main.py
if errorlevel 1 (
  echo.
  echo  [ERRO] O BitCofre LABS fechou com erro. Guarde um print
  echo  desta tela e mostre para quem te passou o programa.
  pause
)
exit /b 0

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
echo  [ERRO] Nao consegui preparar o ambiente. Confira a
echo  internet e tente de novo, ou use o INSTALAR-WINDOWS.bat.
echo  Se repetir, guarde um print desta tela.
pause
exit /b 1
