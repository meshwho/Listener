@echo off
cd /d "%~dp0"

call .venv\Scripts\activate.bat

python -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --onedir ^
    --windowed ^
    --noupx ^
    --name WhisperLive ^
    --collect-all faster_whisper ^
    --collect-all ctranslate2 ^
    --collect-all pyaudiowpatch ^
    --collect-all onnxruntime ^
    --collect-all av ^
    --collect-all pywinauto ^
    --hidden-import comtypes.client ^
    --hidden-import win32gui ^
    --hidden-import win32process ^
    --hidden-import win32clipboard ^
    --hidden-import win32api ^
    --copy-metadata huggingface_hub ^
    main.py

if errorlevel 1 (
    echo BUILD FAILED
    pause
    exit /b 1
)

xcopy cuda dist\WhisperLive\cuda\ /E /I /Y

echo BUILD COMPLETE
pause