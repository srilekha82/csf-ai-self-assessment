@echo off
rem Starts the self-assessment on Windows. The first start sets up a private Python folder (.venv) here.
rem   start.bat                    a new assessment
rem   start.bat model              download the local model, if this version has one
rem   start.bat status^|next^|accept RUN_FOLDER ...   go on with one (GUIDE.md)
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if exist .venv\ready goto run
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set "PY=py -3"
if defined PY goto setup
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set "PY=python"
if defined PY goto setup
echo Python 3.10 or later is needed: get it from https://www.python.org/downloads/ and start again.
goto failed
:setup
echo First start: setting up (this needs the internet once)...
%PY% -m venv .venv || goto failed
.venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo The Python libraries could not be installed. Check the internet connection and start again.
  goto failed
)
echo ready> .venv\ready
:run
if /i "%~1"=="model" (
  .venv\Scripts\python.exe scripts\local_model.py fetch
) else if "%~1"=="" (
  .venv\Scripts\python.exe scripts\run.py new
) else (
  .venv\Scripts\python.exe scripts\run.py %*
)
set "CODE=%errorlevel%"
if "%~1"=="" pause
exit /b %CODE%
:failed
if "%~1"=="" pause
exit /b 1
