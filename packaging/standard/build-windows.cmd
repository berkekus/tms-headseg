@echo off
setlocal
set "PYTHONUTF8=1"
cd /d "%~dp0..\.."
if not exist "outputs\E5-fold1.zip" (
  echo Missing reviewed build input outputs\E5-fold1.zip
  exit /b 1
)
where uv >nul 2>&1 || (echo Install uv on the build computer. & exit /b 1)
if not exist "outputs\builder\Scripts\python.exe" (
  uv venv --python 3.14 outputs\builder || exit /b 1
)
set "PY=outputs\builder\Scripts\python.exe"
uv pip install --python "%PY%" pyinstaller==6.22.3 -r tools\mri_prototype\requirements.txt || exit /b 1
"%PY%" packaging\standard\build.py outputs\E5-fold1.zip || exit /b 1
echo Installer ready in outputs\standard
