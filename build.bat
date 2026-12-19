@echo off
setlocal
cd /d D:\SouTi
set PY=D:\AutoAnswer\.venv\Scripts\python.exe
set PYI=D:\AutoAnswer\.venv\Scripts\pyinstaller.exe

%PYI% --noconfirm --clean --windowed ^
  --name "小团搜题" ^
  --icon "D:\SouTi\app.ico" ^
  --add-data "D:\SouTi\config.json;." ^
  --add-data "D:\SouTi\web;web" ^
  --collect-all rapidocr_onnxruntime ^
  --collect-all onnxruntime ^
  --collect-all PyQt5.QtWebEngineWidgets ^
  --collect-all PyQt5.QtWebEngineCore ^
  --hidden-import openai ^
  --hidden-import mss ^
  --hidden-import keyboard ^
  --hidden-import PIL.Image ^
  --hidden-import web_view ^
  --hidden-import PyQt5.QtWebEngineWidgets ^
  --hidden-import PyQt5.QtWebEngineCore ^
  --distpath "D:\SouTi\dist" ^
  --workpath "D:\SouTi\build" ^
  --specpath "D:\SouTi" ^
  "D:\SouTi\app.py"

echo EXITCODE=%ERRORLEVEL%
