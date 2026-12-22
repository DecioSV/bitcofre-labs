@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title Instalar BitCofre LABS - Seu Bit LABS
rem ============================================================
rem  BitCofre LABS - instalador tudo-em-um para Windows
rem  1) Procura o Python 3.11+ (py launcher ou PATH); o atalho
rem     falso da Microsoft Store NAO passa no teste
rem  2) Se nao tiver, baixa o instalador OFICIAL do python.org
rem     e instala so para o seu usuario, com pip e PATH
rem  3) Cria o ambiente isolado de construcao em
rem     %LocalAppData%\BitCofreLABS-build\venv com as
rem     dependencias FIXADAS (packaging\requirements-windows.txt)
rem  4) Gera o BitCofreLABS.exe (arquivo unico, icone do cofre)
rem  5) Instala em %LocalAppData%\Programs\BitCofreLABS e cria
rem     atalhos na Area de Trabalho e no Menu Iniciar >
rem     Particular, mais o DESINSTALAR.bat e o manual
rem  Precisa de internet na primeira vez. Nao precisa ser
rem  administrador. O cofre mora em %APPDATA%\BitCofreLABS,
rem  fora da pasta do programa: atualizar ou desinstalar NAO
rem  apaga nem sobrescreve o cofre.
rem ============================================================

rem --- Achar a pasta do app (este .bat pode estar na raiz do
rem     pacote ou dentro de packaging\) ---
set "RAIZ=%~dp0"
if not exist "%RAIZ%main.py" set "RAIZ=%~dp0..\"
cd /d "%RAIZ%"
if not exist "main.py" (
  echo [ERRO] Nao achei o main.py. Descompacte o ZIP inteiro e
  echo rode o INSTALAR-WINDOWS.bat de dentro da pasta descompactada.
  pause
  exit /b 1
)
if not exist "packaging\icone.ico" (
  echo [ERRO] Nao achei packaging\icone.ico. Descompacte o ZIP
  echo inteiro, sem apagar nenhuma pasta, e rode de novo.
  pause
  exit /b 1
)
if not exist "packaging\requirements-windows.txt" (
  echo [ERRO] Nao achei packaging\requirements-windows.txt.
  echo Descompacte o ZIP inteiro e rode de novo.
  pause
  exit /b 1
)

echo.
echo  ============================================================
echo   BitCofre LABS - Seu Bit LABS - instalador para Windows
echo   Sem prazo, sem pressao, so cafe e confusao.
echo  ============================================================
echo.
echo  Este instalador vai, nesta ordem:
echo    1. Procurar o Python 3.11 ou mais novo neste computador
echo    2. Se nao tiver, baixar e instalar o Python oficial
echo       (python.org), so para o seu usuario
echo    3. Preparar as bibliotecas (janelas e criptografia) num
echo       ambiente isolado seu, nas versoes fixadas
echo    4. Gerar o BitCofreLABS.exe e criar os atalhos
echo.
echo  Precisa de internet nesta primeira vez e de alguns minutos.
echo  Nao precisa ser administrador. Seu cofre fica em
echo  %%APPDATA%%\BitCofreLABS e NAO e apagado ao atualizar.
echo.
pause

rem ============================================================
rem  ETAPA 1 - Procurar Python 3.11 ou mais novo
rem ============================================================
echo.
echo  [1/5] Procurando o Python 3.11+...
set "PYEXE="
call :testa_python "py -3"
if not defined PYEXE call :testa_python "python"
if not defined PYEXE call :testa_python "python3"
if defined PYEXE goto :python_ok

rem ============================================================
rem  ETAPA 2 - Baixar e instalar o Python oficial
rem ============================================================
echo  Python 3.11+ nao encontrado. Vou baixar o instalador
echo  oficial do python.org (Python 3.12.7, 64 bits)...
set "PYURL=https://www.python.org/ftp/python/3.12.7/python-3.12.7-amd64.exe"
set "PYINST=%TEMP%\python-3.12.7-amd64-seubit.exe"
if exist "%PYINST%" del /q "%PYINST%" >nul 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%PYURL%' -OutFile '%PYINST%' -UseBasicParsing"
if not exist "%PYINST%" (
  echo  Tentando de novo com o curl do Windows...
  curl.exe -L -o "%PYINST%" "%PYURL%"
)
if not exist "%PYINST%" goto :sem_internet
for %%F in ("%PYINST%") do set "TAMANHO=%%~zF"
if !TAMANHO! LSS 10000000 goto :sem_internet

echo  Instalando o Python so para o seu usuario (com pip e PATH)...
echo  Isso leva um minutinho. Nao feche esta janela.
start /wait "" "%PYINST%" /quiet InstallAllUsers=0 PrependPath=1 Include_pip=1 Include_launcher=1 Include_test=0 AssociateFiles=0
if errorlevel 1 goto :erro_python

rem O PATH desta janela nao se atualiza sozinho: procurar direto
rem onde o instalador oficial coloca o Python do usuario.
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" set "PYEXE=%LocalAppData%\Programs\Python\Python312\python.exe"
if not defined PYEXE call :testa_python "py -3"
if not defined PYEXE goto :erro_python

:python_ok
echo  Python encontrado: !PYEXE!
"!PYEXE!" --version

rem ============================================================
rem  ETAPA 3 - Ambiente isolado + bibliotecas fixadas
rem  (fica em %LocalAppData%\BitCofreLABS-build\venv, fora da
rem   pasta de dados do cofre; pode ser apagado depois, o
rem   instalador recria se precisar atualizar)
rem ============================================================
echo.
echo  [2/5] Preparando as bibliotecas num ambiente isolado...
echo  (PySide6 = janelas, argon2-cffi + cryptography = o cofre,
echo   PyInstaller = gera o .exe; tudo em versao fixada)
set "VENV=%LocalAppData%\BitCofreLABS-build\venv"
if not exist "%LocalAppData%\BitCofreLABS-build" mkdir "%LocalAppData%\BitCofreLABS-build"
if not exist "!VENV!\Scripts\python.exe" (
  "!PYEXE!" -m venv "!VENV!"
  if errorlevel 1 (
    echo  Ambiente isolado nao criou; tentando garantir o pip...
    "!PYEXE!" -m ensurepip --upgrade
    "!PYEXE!" -m venv "!VENV!"
    if errorlevel 1 goto :erro_pip
  )
)
set "VPY=!VENV!\Scripts\python.exe"
"!VPY!" -m ensurepip --upgrade >nul 2>nul
"!VPY!" -m pip install --upgrade pip
if errorlevel 1 goto :erro_pip
"!VPY!" -m pip install -r packaging\requirements-windows.txt
if errorlevel 1 goto :erro_pip

rem ============================================================
rem  ETAPA 4 - Gerar o BitCofreLABS.exe
rem ============================================================
echo.
echo  [3/5] Gerando o BitCofreLABS.exe (leva alguns minutos)...
set "EXTRA_MANUAL="
if exist "MANUAL-WINDOWS.md" set EXTRA_MANUAL=--add-data "MANUAL-WINDOWS.md;."
"!VPY!" -m PyInstaller --noconfirm --clean --onefile --windowed --name BitCofreLABS --icon packaging\icone.ico --add-data "assets;assets" !EXTRA_MANUAL! --hidden-import argon2.low_level main.py
if errorlevel 1 goto :erro_build
if not exist "dist\BitCofreLABS.exe" goto :erro_build

rem ============================================================
rem  ETAPA 5 - Instalar e criar atalhos
rem ============================================================
echo.
echo  [4/5] Instalando e criando os atalhos...
set "DESTINO=%LocalAppData%\Programs\BitCofreLABS"
if not exist "!DESTINO!" mkdir "!DESTINO!"
copy /y "dist\BitCofreLABS.exe" "!DESTINO!\BitCofreLABS.exe" >nul
if errorlevel 1 goto :erro_copia
copy /y "packaging\icone.ico" "!DESTINO!\icone.ico" >nul
if exist "MANUAL-WINDOWS.md" copy /y "MANUAL-WINDOWS.md" "!DESTINO!\MANUAL-WINDOWS.md" >nul
if exist "MANUAL-WINDOWS.pdf" copy /y "MANUAL-WINDOWS.pdf" "!DESTINO!\MANUAL-WINDOWS.pdf" >nul
if exist "MANUAL.pdf" copy /y "MANUAL.pdf" "!DESTINO!\MANUAL.pdf" >nul
if exist "DESINSTALAR.bat" copy /y "DESINSTALAR.bat" "!DESTINO!\DESINSTALAR.bat" >nul
if exist "packaging\DESINSTALAR.bat" copy /y "packaging\DESINSTALAR.bat" "!DESTINO!\DESINSTALAR.bat" >nul

set "ALVO_EXE=!DESTINO!\BitCofreLABS.exe"
set "ALVO_ICO=!DESTINO!\icone.ico"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws=New-Object -ComObject WScript.Shell; $pastas=@([Environment]::GetFolderPath('Desktop'), (Join-Path ([Environment]::GetFolderPath('Programs')) 'Particular')); foreach($p in $pastas){ New-Item -ItemType Directory -Force -Path $p | Out-Null; $s=$ws.CreateShortcut((Join-Path $p 'BitCofre LABS.lnk')); $s.TargetPath=$env:ALVO_EXE; $s.WorkingDirectory=(Split-Path $env:ALVO_EXE); $s.IconLocation=$env:ALVO_ICO; $s.Description='BitCofre LABS - Seu Bit LABS - cofre local de senhas'; $s.Save() }"
if errorlevel 1 echo  [AVISO] Nao consegui criar os atalhos, mas o programa esta instalado em: !DESTINO!

rem Conferencia rapida: o .exe responde a versao sem abrir janela.
start /wait "" "!ALVO_EXE!" --versao
if errorlevel 1 echo  [AVISO] O .exe foi instalado, mas a conferencia de versao nao respondeu. Tente abrir pelo atalho e, se der erro, guarde um print.

echo.
echo  [5/5] Pronto!
echo.
echo  ============================================================
echo   BitCofre LABS instalado. Bom teste!
echo  ============================================================
echo.
echo   - Atalho na Area de Trabalho: "BitCofre LABS"
echo   - Menu Iniciar, pasta "Particular"
echo   - Programa em: !DESTINO!
echo   - Manual do Windows na mesma pasta (MANUAL-WINDOWS)
echo   - Seu cofre e preferencias ficam em:
echo     %%APPDATA%%\BitCofreLABS
echo     (atualizar ou desinstalar NAO apaga o cofre)
echo   - Comece com dados ficticios de teste e faca o backup
echo     unico cifrado antes de migrar senhas reais.
echo.
echo   Na primeira abertura, se o Windows mostrar o aviso azul
echo   do SmartScreen ("O Windows protegeu o seu PC"), clique em
echo   "Mais informacoes" e depois em "Executar assim mesmo".
echo   E porque o programa e novo e nao tem assinatura digital
echo   paga. A primeira abertura tambem demora um pouco mais:
echo   o arquivo unico descompacta antes de abrir a janela.
echo.
set "ABRIR=S"
set /p "ABRIR=Quer abrir o BitCofre LABS agora? [S/n] "
if /i "!ABRIR!"=="n" goto :fim
start "" "!ALVO_EXE!"
:fim
echo.
echo  Ate logo! Sem prazo, sem pressao, so cafe e confusao.
pause
exit /b 0

rem ============================================================
rem  Sub-rotina: testa um comando de Python (versao 3.11+)
rem  O atalho falso da Microsoft Store (WindowsApps) e recusado.
rem  Uso: call :testa_python "py -3"  ->  define PYEXE se servir
rem ============================================================
:testa_python
set "CAND="
for /f "delims=" %%E in ('%~1 -c "import sys; print(sys.executable if sys.version_info >= (3,11) else '')" 2^>nul') do set "CAND=%%E"
if defined CAND (
  echo !CAND! | findstr /i /c:"WindowsApps" >nul
  if errorlevel 1 if exist "!CAND!" set "PYEXE=!CAND!"
)
exit /b 0

rem ============================================================
rem  Erros (mensagem clara + pausa; guarde um print da tela)
rem ============================================================
:sem_internet
echo.
echo  [ERRO] Nao consegui baixar o Python do python.org.
echo  Provavelmente este computador esta sem internet agora.
echo.
echo  O que fazer:
echo   1. Conecte na internet e rode este instalador de novo; OU
echo   2. Num outro computador, baixe o Python em
echo      https://www.python.org/downloads/ , traga num pen drive,
echo      instale marcando "Add python.exe to PATH" e rode este
echo      instalador de novo (ele pula a etapa do download).
echo.
echo  Seu cofre, se ja existir, nao foi tocado.
pause
exit /b 1

:erro_python
echo.
echo  [ERRO] O Python foi baixado, mas a instalacao nao terminou
echo  ou ele nao foi encontrado depois de instalar.
echo  Tente instalar na mao: https://www.python.org/downloads/
echo  marcando "Add python.exe to PATH", e rode este instalador
echo  de novo. Se repetir, guarde um print desta tela.
pause
exit /b 1

:erro_pip
echo.
echo  [ERRO] Nao consegui preparar as bibliotecas (pip).
echo  Confira a internet (o pip baixa os pacotes uma vez) e
echo  rode este instalador de novo. Nada foi apagado e seu
echo  cofre nao foi tocado.
echo  Se repetir, guarde um print desta tela.
pause
exit /b 1

:erro_build
echo.
echo  [ERRO] A geracao do BitCofreLABS.exe falhou.
echo  Rode este instalador de novo; se repetir, guarde um print
echo  da mensagem de erro acima e mostre para quem te passou
echo  o programa. Seu cofre nao foi tocado.
pause
exit /b 1

:erro_copia
echo.
echo  [ERRO] O BitCofreLABS.exe foi gerado em dist\BitCofreLABS.exe,
echo  mas nao consegui copiar para a pasta de instalacao.
echo  Feche o BitCofre LABS se ele estiver aberto e rode de novo.
pause
exit /b 1
