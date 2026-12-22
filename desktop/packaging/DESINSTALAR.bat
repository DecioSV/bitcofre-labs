@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title Desinstalar BitCofre LABS - Seu Bit LABS
rem Remove o programa, os atalhos e o ambiente de construcao.
rem NAO apaga o cofre nem as preferencias em
rem %APPDATA%\BitCofreLABS. Nao precisa de administrador.
set "DESTINO=%LocalAppData%\Programs\BitCofreLABS"
set "CONSTRUCAO=%LocalAppData%\BitCofreLABS-build"
echo.
echo  Desinstalar o BitCofre LABS - Seu Bit LABS
echo.
echo  Isto apaga o programa em:
echo    !DESTINO!
echo  os atalhos da Area de Trabalho e do Menu Iniciar e o
echo  ambiente de construcao em:
echo    !CONSTRUCAO!
echo.
echo  Seu cofre NAO e apagado: ele continua em
echo  %%APPDATA%%\BitCofreLABS, com suas preferencias.
echo  (Se quiser remover tudo mesmo, apague essa pasta na mao
echo  depois - mas faca antes o backup unico cifrado e guarde
echo  as tres respostas: sem elas, nao ha recuperacao.)
echo.
set "CONFIRMA=N"
set /p "CONFIRMA=Tem certeza? [s/N] "
if /i not "!CONFIRMA!"=="s" (
  echo  Tudo bem, nada foi apagado.
  pause
  exit /b 0
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$pastas=@([Environment]::GetFolderPath('Desktop'), (Join-Path ([Environment]::GetFolderPath('Programs')) 'Particular')); foreach($p in $pastas){ Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $p 'BitCofre LABS.lnk') }"
if exist "!CONSTRUCAO!" rmdir /s /q "!CONSTRUCAO!" >nul 2>nul
rem A pasta do programa se apaga daqui a 2 segundos (este .bat
rem mora dentro dela, entao a remocao vai para outro processo).
start /min cmd /c "timeout /t 2 >nul & rmdir /s /q "!DESTINO!""
echo.
echo  Pronto: programa, atalhos e ambiente de construcao removidos.
echo  Seu cofre continua em %%APPDATA%%\BitCofreLABS.
echo  Ate logo! Sem prazo, sem pressao, so cafe e confusao.
pause
exit /b 0
