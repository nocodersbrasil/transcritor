@echo off
setlocal
title Transcritor - instalar
cd /d "%~dp0"

echo ============================================================
echo  TRANSCRITOR - preparar este computador
echo ============================================================

if exist "%~dp0ferramentas\preparar.py" goto procurar
echo.
echo Faltam arquivos do projeto ao lado deste instalar.bat.
echo Se baixou um ZIP: clique nele com o lado direito do mouse,
echo escolha "Extrair Tudo" e abra o instalar.bat da pasta nova.
goto falhou

:procurar
call :achar_python
if defined PY312 goto preparar

echo.
echo Falta o Python 3.12, a linguagem usada para criar o Transcritor.
echo Vou pedir ao Windows o instalador oficial, gratuito.
echo Se existir outro Python neste computador, ele continua como estava.
echo.
set "RESPOSTA="
set /p "RESPOSTA=Posso instalar o Python 3.12? (S/N): "
if defined RESPOSTA set "RESPOSTA=%RESPOSTA:"=%"
if defined RESPOSTA set "RESPOSTA=%RESPOSTA: =%"
if /i "%RESPOSTA%"=="S" goto instalar_python
if /i "%RESPOSTA%"=="SIM" goto instalar_python
echo.
echo Sem o Python 3.12 o Transcritor fica parado.
echo Quando quiser instalar, abra o instalar.bat de novo.
goto falhou

:instalar_python
where winget >nul 2>nul
if errorlevel 1 goto sem_winget
winget install --id Python.Python.3.12 -e --source winget --scope user --accept-package-agreements --accept-source-agreements
call :achar_python
if defined PY312 goto preparar
echo.
echo O Python 3.12 ainda falta. Confira a internet, reinicie o
echo computador e abra o instalar.bat de novo.
goto falhou

:sem_winget
echo.
echo O instalador de programas do Windows (winget) falta neste computador.
echo Abra a Microsoft Store, atualize o "Instalador de Aplicativo"
echo e abra o instalar.bat de novo.
goto falhou

:preparar
echo.
echo Python 3.12 encontrado em:
echo "%PY312%"
"%PY312%" -X utf8 "%~dp0ferramentas\preparar.py"
if errorlevel 1 goto falhou
echo.
pause
exit /b 0

:falhou
echo.
pause
exit /b 1

rem ------------------------------------------------------------
rem Procura um Python 3.12 de 64 bits e guarda em PY312.
rem Outras versoes sao ignoradas e ficam intactas.
rem ------------------------------------------------------------
:achar_python
set "PY312="
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
call :testar "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
call :testar "%ProgramFiles%\Python312\python.exe"
if defined PY312 exit /b 0
for /f "delims=" %%P in ('py -3.12 -c "import sys; print(sys.executable)" 2^>nul') do call :testar "%%P"
if defined PY312 exit /b 0
for /f "delims=" %%P in ('where python 2^>nul') do call :testar "%%P"
exit /b 0

:testar
if defined PY312 exit /b 0
if not exist "%~1" exit /b 0
"%~1" -c "import sys; sys.exit(not (sys.version_info[:2] == (3, 12) and sys.maxsize > 2**32))" >nul 2>nul
if errorlevel 1 exit /b 0
set "PY312=%~1"
exit /b 0
