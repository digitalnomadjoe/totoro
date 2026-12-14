@echo off
rem Run a Python script with the Python that ships with QGIS (it has PyQGIS + GDAL).
rem   PowerShell / cmd:  .\qgis-python.cmd pipeline.py run --apn 027-310-011-000 --county shasta
rem   Git Bash (Claude Code's shell):  ./qgis-python.cmd pipeline.py run --apn 027-310-011-000 --county shasta
rem Finds QGIS in "C:\Program Files\QGIS *" (standalone installer) or C:\OSGeo4W (network installer).
rem To pin a specific QGIS, point TOTORO_QGIS_PYTHON at its bin\python-qgis*.bat:
rem   PowerShell: $env:TOTORO_QGIS_PYTHON = "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat"
rem   Git Bash:   export TOTORO_QGIS_PYTHON='C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat'
rem   cmd:        set "TOTORO_QGIS_PYTHON=C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat"
setlocal
set "QGISPY=%TOTORO_QGIS_PYTHON%"
if not defined QGISPY for /d %%D in ("%ProgramFiles%\QGIS *") do (
  for %%F in ("%%~D\bin\python-qgis*.bat") do set "QGISPY=%%~F"
)
if not defined QGISPY for %%F in ("C:\OSGeo4W\bin\python-qgis*.bat" "C:\OSGeo4W64\bin\python-qgis*.bat") do (
  if exist "%%~F" set "QGISPY=%%~F"
)
if not defined QGISPY (
  echo QGIS was not found. Install it from https://qgis.org/download/ or set TOTORO_QGIS_PYTHON ^(see the top of this file^).
  exit /b 1
)
echo [qgis-python] using %QGISPY% 1>&2
call "%QGISPY%" %*
exit /b %ERRORLEVEL%
