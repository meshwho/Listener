# Listener

A lightweight Windows desktop app for local, near-real-time speech transcription using Faster Whisper and NVIDIA CUDA. No API key required.

**[Download the latest Windows release](https://github.com/meshwho/Listener/releases/latest)**

## Requirements

- Windows 10/11 (64-bit).
- Compatible NVIDIA GPU and up-to-date NVIDIA graphics driver.
- Compatible CUDA 12 cuBLAS and cuDNN 9 libraries.
- Internet access for the initial model download (approximately 1.6 GB, plus space for the app and cache).

CPU-only operation is not currently supported.

## Quick start

1. Download the Windows ZIP from [Releases](https://github.com/meshwho/Listener/releases/latest).
2. Extract the entire archive, keeping `_internal` and `cuda` alongside `WhisperLive.exe`.
3. Launch `WhisperLive.exe`. No separate Python installation is required.
4. Open Settings (`Настройки`) to choose the audio source, language, transcription mode and history limit.
5. Click Start (`Начать`). The app checks CUDA and downloads the model if it is missing. Subsequent sessions reuse the local cache.
   The startup panel displays eight initialization stages, actual byte-based model download progress and completed library checks. GPU loading and test inference show an indeterminate progress animation because those operations do not expose an exact percentage.
6. Use New phrase (`Новая фраза`) to finish the current message without stopping capture.

If CUDA initialization fails, check the bundled libraries and install or update the [NVIDIA driver](https://www.nvidia.com/Download/index.aspx).

## Run from source

With Python 3.11 installed, open PowerShell:

```powershell
git clone https://github.com/meshwho/Listener.git
cd Listener
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Place the compatible NVIDIA runtime DLLs in the `cuda\` directory beside `main.py`, or make them available on your system. Then run:

```powershell
python main.py
```

To build a Windows executable, install PyInstaller (`pip install pyinstaller`) and run `.\build.bat`. Keep the complete output directory `dist\WhisperLive` together.

## ChatGPT desktop integration (source version)

Open one ChatGPT desktop window and select a conversation. Click `В ChatGPT` on a transcript card to paste its text into the composer. By default, review and send the message yourself. Enable `ChatGPT: сразу отправлять сообщение` in Settings to automatically submit after the app verifies the inserted text. If verification fails, send manually. If the composer cannot be detected, the text remains on the clipboard for manual paste. This is experimental Windows UI automation; compatibility depends on the ChatGPT app version. No API key is required. Text sent to ChatGPT is handled by that service.

To send several transcript cards together, click `Выбрать`, check the desired cards, and click `В ChatGPT (N)`. The selected text is combined in chronological order into one message. The same auto-send setting applies. ChatGPT automation runs in a dedicated worker thread so transcription and the Listener interface remain responsive during transfer. Only one transfer is allowed at a time; close waits for active transfers to finish.

The live audio meter shows the input RMS level in dBFS and marks the configured speech-detection threshold. It measures captured sound independently of transcription progress.

The audio queue is limited to 30 seconds or 300 blocks. Live previews slow down above 0.3 seconds of pending audio and pause at 2 seconds; final transcription continues. Under sustained overload, the oldest pending audio is discarded, phrases are separated across gaps, and the UI reports lost audio. The queue indicator measures pending audio, not end-to-end latency.

## Privacy

Audio transcription runs locally. An internet connection is needed for the initial model download; no audio is sent to a transcription API. Transcript history is stored locally and can be cleared in the app. Only record audio when you have permission to do so.

## License

Listener's own source code is licensed under the [MIT License](LICENSE). Third-party libraries, NVIDIA runtime components and model weights retain their respective licenses and redistribution terms.
