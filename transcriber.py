
import os
import sys
import ctypes

from pathlib import Path
from queue import Empty
from collections import deque
from threading import Event, Lock
from math import gcd
from time import monotonic


# ==================================================
# CUDA
# ==================================================

if getattr(sys, "frozen", False):
    base_dir = Path(sys.executable).resolve().parent
else:
    base_dir = Path(__file__).resolve().parent

cuda_dir = base_dir / "cuda"

dll_handle = None

if cuda_dir.exists():
    os.environ["PATH"] = (
        str(cuda_dir)
        + os.pathsep
        + os.environ["PATH"]
    )

    dll_handle = os.add_dll_directory(str(cuda_dir))


import numpy as np
import pyaudiowpatch as pyaudio

from scipy.signal import resample_poly
os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "120")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import ctranslate2
from faster_whisper import WhisperModel
from faster_whisper.utils import download_model
from PySide6.QtCore import QThread, Signal
from audio_queue import AudioQueue, SPLIT, STOP, adaptive_preview_interval
from model_download import download_with_progress, model_complete


class Transcriber(QThread):

    message = Signal(str)
    preview = Signal(str)
    status = Signal(str)
    error = Signal(str)
    startup_progress = Signal(int, str, int, str)

    def __init__(self):
        super().__init__()

        self.model = None

        self.stop_event = Event()
        self.queue_lock = Lock()
        self.level_lock = Lock()
        self.audio_level = 0.0
        self.audio_level_time = 0.0

        self.audio_queue = AudioQueue()

        self.source = "system"
        self.language = "uk"

        self.pause = 0.8
        self.threshold = 0.008

        self.realtime = True
        self.preview_interval = 0.8

    # ==================================================
    # НАСТРОЙКИ
    # ==================================================

    def configure(
        self,
        source,
        language,
        pause,
        threshold,
        realtime=True,
        preview_interval=0.8
    ):

        self.source = source
        self.language = language
        self.pause = pause
        self.threshold = threshold

        self.realtime = realtime
        self.preview_interval = preview_interval

        with self.queue_lock:

            self.audio_queue = AudioQueue()

            self.stop_event.clear()

        self.reset_audio_level()

    def get_queue_stats(self):
        return self.audio_queue.stats()

    def reset_audio_level(self):
        with self.level_lock:
            self.audio_level = 0.0
            self.audio_level_time = 0.0

    def get_audio_level(self):
        with self.level_lock:
            # Do not display a stale level after device loss or silence
            # when the audio callback is no longer running.
            if monotonic() - self.audio_level_time > 0.5:
                return 0.0
            return self.audio_level

    def measure_audio_level(self, data, channels):
        # Measure the same mono PCM signal used by speech detection,
        # directly in the capture callback, not the recognition queue.
        if not data:
            return
        samples = np.frombuffer(data, dtype=np.int16).astype(np.float32)
        if channels > 1:
            samples = samples.reshape(-1, channels).mean(axis=1)
        if not samples.size:
            return
        samples /= 32768.0
        level = float(np.sqrt(np.mean(samples ** 2)))
        with self.level_lock:
            self.audio_level = level
            self.audio_level_time = monotonic()

    # ==================================================
    # ПРИНУДИТЕЛЬНОЕ ЗАВЕРШЕНИЕ ФРАЗЫ
    # ==================================================

    def finish_phrase(self):

        with self.queue_lock:

            if (
                self.isRunning()
                and not self.stop_event.is_set()
            ):

                self.audio_queue.put_control(SPLIT)

    # ==================================================
    # ОСТАНОВКА
    # ==================================================

    def stop(self):

        with self.queue_lock:

            if not self.stop_event.is_set():

                self.stop_event.set()

                self.audio_queue.put_control(STOP)

    # ==================================================
    # ЗАГРУЗКА МОДЕЛИ
    # ==================================================

    def startup_stage(self, step, title, percent=-1, detail=""):
        self.startup_progress.emit(step, title, percent, detail)

    def check_environment(self):
        self.startup_stage(1, "Проверка драйвера NVIDIA", 0, "nvcuda.dll")
        self.status.emit("Проверка драйвера NVIDIA и CUDA...")

        # Keep loaded DLLs alive for the lifetime of the worker.
        self.cuda_handles = []
        try:
            self.cuda_handles.append(ctypes.WinDLL("nvcuda.dll"))
        except OSError as e:
            raise RuntimeError(
                "Не удалось загрузить драйвер NVIDIA (nvcuda.dll).\n"
                "Установите или обновите драйвер NVIDIA:\n"
                "https://www.nvidia.com/Download/index.aspx\n\n"
                f"Подробности: {e}"
            ) from e

        self.startup_stage(1, "Проверка драйвера NVIDIA", 100, "Драйвер найден")
        self.status.emit("Проверка библиотек CUDA и cuDNN...")

        for index, dll in enumerate((
            "cublas64_12.dll",
            "cublasLt64_12.dll",
            "cudnn64_9.dll",
        )):
            self.startup_stage(2, "Проверка библиотек CUDA и cuDNN",
                               index * 100 // 3, dll)
            bundled = cuda_dir / dll
            try:
                self.cuda_handles.append(
                    ctypes.WinDLL(str(bundled) if bundled.is_file() else dll)
                )
            except OSError as e:
                raise RuntimeError(
                    f"Не удалось загрузить {dll} или её зависимость.\n\n"
                    "Распакуйте весь архив приложения, включая папку cuda. "
                    "Требуются совместимые cuBLAS для CUDA 12 и cuDNN 9.\n\n"
                    f"Подробности: {e}"
                ) from e

        self.startup_stage(2, "Проверка библиотек CUDA и cuDNN", 100,
                           "3 из 3 библиотек")
        self.startup_stage(3, "Проверка GPU", -1, "Определение доступных режимов CUDA")
        try:
            count = ctranslate2.get_cuda_device_count()
            if count < 1:
                raise RuntimeError(
                    "Совместимая видеокарта NVIDIA не обнаружена."
                )
            compute_types = ctranslate2.get_supported_compute_types("cuda")
        except Exception as e:
            raise RuntimeError(
                "CUDA недоступна. Проверьте видеокарту и драйвер NVIDIA.\n"
                "https://www.nvidia.com/Download/index.aspx\n\n"
                f"Подробности: {e}"
            ) from e

        for compute_type in ("float16", "int8_float16", "int8", "float32"):
            if compute_type in compute_types:
                self.startup_stage(3, "Проверка GPU", 100,
                                   f"CUDA · {count} GPU · {compute_type}")
                return compute_type

        raise RuntimeError(
            "Видеокарта не поддерживает необходимые режимы вычислений."
        )

    def load_model(self):
        if self.model is not None:
            self.startup_stage(7, "Whisper готов", 100, "Модель уже загружена в GPU")
            return

        compute_type = self.check_environment()
        if self.stop_event.is_set():
            return

        model_name = "large-v3-turbo"
        self.startup_stage(4, "Поиск локальной модели", -1, "Проверка кэша Hugging Face")
        self.status.emit("Поиск локальной модели...")
        model_path = None
        try:
            cached_path = download_model(model_name, local_files_only=True)
            if model_complete(cached_path):
                model_path = cached_path
        except Exception:
            # A missing or incomplete cache requires a download.
            pass

        if self.stop_event.is_set():
            return

        self.startup_stage(4, "Поиск локальной модели", 100,
                           "Модель найдена" if model_path else "Требуется загрузка")

        if model_path is None:
            self.status.emit(
                "Скачивание Whisper Large V3 Turbo (около 1,6 ГБ)..."
            )
            try:
                model_path = download_with_progress(
                    lambda percent, detail: self.startup_stage(
                        5, "Скачивание Whisper Large V3 Turbo", percent, detail
                    ),
                    self.stop_event,
                )
                if self.stop_event.is_set():
                    return
                if not model_path or not model_complete(model_path):
                    raise RuntimeError("Не все файлы модели были скачаны.")
            except Exception as e:
                if self.stop_event.is_set():
                    return
                raise RuntimeError(
                    "Не удалось скачать модель Whisper.\n\n"
                    "Проверьте подключение к интернету, доступ к Hugging Face "
                    "и свободное место на диске. Затем повторите запуск.\n\n"
                    f"Подробности: {e}"
                ) from e

        else:
            self.startup_stage(5, "Скачивание модели", 100, "Пропущено: модель в кэше")

        if self.stop_event.is_set():
            return

        self.startup_stage(6, "Загрузка модели в GPU", -1,
                           f"Large V3 Turbo · {compute_type}")
        self.status.emit(f"Загрузка модели в GPU ({compute_type})...")
        try:
            model = WhisperModel(
                model_path,
                device="cuda",
                compute_type=compute_type,
                local_files_only=True,
            )

            if self.stop_event.is_set():
                return

            # Consume the generator to exercise actual GPU inference,
            # not just model construction. No audio is recorded or sent.
            self.startup_stage(6, "Загрузка модели в GPU", 100, "Веса загружены")
            self.startup_stage(7, "Тестирование Whisper", -1, "Проверка распознавания на GPU")
            self.status.emit("Тестирование Whisper...")
            segments, _ = model.transcribe(
                np.zeros(16000, dtype=np.float32),
                language="en",
                beam_size=1,
                vad_filter=False,
                without_timestamps=True,
            )
            list(segments)
            self.model = model
            self.startup_stage(7, "Тестирование Whisper", 100, "Проверка пройдена")
        except Exception as e:
            self.model = None
            if self.stop_event.is_set():
                return
            raise RuntimeError(
                "Не удалось запустить Whisper на GPU.\n\n"
                "Проверьте драйвер NVIDIA, библиотеки CUDA и cuDNN "
                "и доступную видеопамять.\n\n"
                f"Подробности: {e}"
            ) from e

        self.status.emit("Whisper готов к работе")

    # ==================================================
    # РАСПОЗНАВАНИЕ
    # ==================================================

    def recognize(
        self,
        chunks,
        rate,
        partial=False
    ):

        if not chunks:

            if not partial:
                self.preview.emit("")

            return

        audio = np.concatenate(chunks)

        if len(audio) < rate * 0.4:

            if not partial:
                self.preview.emit("")

            return

        # Преобразование частоты в 16000 Гц

        if rate != 16000:

            divisor = gcd(rate, 16000)

            audio = resample_poly(
                audio,
                16000 // divisor,
                rate // divisor
            ).astype(np.float32)

        if not partial:

            self.status.emit(
                "Завершение фразы..."
            )

        segments, _ = self.model.transcribe(

            audio,

            language=self.language,

            beam_size=1,

            temperature=0,

            vad_filter=not partial,

            condition_on_previous_text=False,

            without_timestamps=True
        )

        text = " ".join(
            segment.text.strip()
            for segment in segments
        ).strip()

        if partial:

            if text:
                self.preview.emit(text)

        else:

            # Сначала завершаем существующую карточку.
            # Затем очищаем предварительный текст.

            if text:
                self.message.emit(text)

            self.preview.emit("")

        if (
            not partial
            and not self.stop_event.is_set()
        ):

            self.status.emit(
                "Прослушивание..."
            )

    # ==================================================
    # ОСНОВНОЙ ПОТОК
    # ==================================================

    def run(self):

        pa = None
        stream = None

        try:

            self.load_model()

            if self.stop_event.is_set():
                return

            self.startup_stage(8, "Подключение аудиоустройства", -1,
                               "Системный звук" if self.source == "system" else "Микрофон")
            pa = pyaudio.PyAudio()

            if self.source == "system":

                device = (
                    pa.get_default_wasapi_loopback()
                )

            else:

                device = (
                    pa.get_default_input_device_info()
                )

            rate = int(
                device["defaultSampleRate"]
            )

            channels = int(
                device["maxInputChannels"]
            )

            block_duration = 0.1

            block_size = int(
                rate * block_duration
            )

            # Захват звука продолжается независимо
            # от работы Whisper.

            def callback(
                data,
                frame_count,
                time_info,
                flags
            ):

                with self.queue_lock:

                    if self.stop_event.is_set():

                        return (
                            None,
                            pyaudio.paComplete
                        )

                    self.audio_queue.put_audio(data, frame_count / rate)

                self.measure_audio_level(data, channels)

                return (
                    None,
                    pyaudio.paContinue
                )

            stream = pa.open(

                format=pyaudio.paInt16,

                channels=channels,

                rate=rate,

                input=True,

                input_device_index=int(
                    device["index"]
                ),

                frames_per_buffer=block_size,

                stream_callback=callback,

                start=False
            )

            stream.start_stream()
            self.startup_stage(8, "Готово к работе", 100, "Захват звука запущен")

            self.status.emit(
                "Прослушивание..."
            )

            # Запас звука перед началом речи

            pre_roll = deque(maxlen=3)

            phrase = []

            recording = False

            silence = 0.0
            duration = 0.0
            last_preview = 0.0
            expected_sequence = 0

            # Завершение текущей фразы и сброс
            # накопленного состояния.

            def finalize_phrase():

                nonlocal phrase
                nonlocal recording
                nonlocal silence
                nonlocal duration
                nonlocal last_preview

                if phrase:

                    self.recognize(
                        phrase,
                        rate
                    )

                else:

                    self.preview.emit("")

                phrase = []

                recording = False

                silence = 0.0
                duration = 0.0
                last_preview = 0.0

                pre_roll.clear()

            # Основной цикл обработки

            while True:

                try:

                    raw = self.audio_queue.get(
                        timeout=self.pause
                    )

                except Empty:

                    if recording:
                        finalize_phrase()

                    if self.stop_event.is_set():
                        break

                    continue

                # ------------------------------------------
                # Принудительное разделение
                # ------------------------------------------

                if raw is SPLIT:

                    finalize_phrase()

                    continue

                # ------------------------------------------
                # Полная остановка записи
                # ------------------------------------------

                if raw is STOP:

                    finalize_phrase()

                    break

                # ------------------------------------------
                # Преобразование аудиоданных
                # ------------------------------------------

                # Finalize the previous phrase before crossing an audio gap.
                if raw.sequence != expected_sequence:
                    finalize_phrase()
                expected_sequence = raw.sequence + 1

                audio = np.frombuffer(
                    raw.data,
                    dtype=np.int16
                ).astype(np.float32)

                if channels > 1:

                    audio = audio.reshape(
                        -1,
                        channels
                    ).mean(axis=1)

                audio /= 32768.0

                if len(audio) == 0:
                    continue

                rms = float(
                    np.sqrt(
                        np.mean(audio ** 2)
                    )
                )

                is_speech = (
                    rms >= self.threshold
                )

                dt = len(audio) / rate

                # ------------------------------------------
                # Начало новой фразы
                # ------------------------------------------

                if is_speech and not recording:

                    phrase = list(pre_roll)

                    pre_roll.clear()

                    recording = True

                    silence = 0.0

                    duration = (
                        sum(len(c) for c in phrase)
                        / rate
                    )

                    last_preview = 0.0

                # ------------------------------------------
                # Накопление текущей фразы
                # ------------------------------------------

                if recording:

                    phrase.append(audio)

                    duration += dt

                    if is_speech:
                        silence = 0.0
                    else:
                        silence += dt

                    pending_seconds, _ = self.audio_queue.stats()
                    preview_interval = adaptive_preview_interval(
                        self.preview_interval, pending_seconds
                    )

                    # Автоматическое завершение

                    if (
                        silence >= self.pause
                        or duration >= 18
                    ):

                        finalize_phrase()

                    # Распознавание в реальном времени

                    elif (

                        self.realtime

                        and is_speech

                        and preview_interval is not None

                        and duration - last_preview >= preview_interval

                        and not self.stop_event.is_set()

                    ):

                        last_preview = duration

                        self.recognize(
                            phrase,
                            rate,
                            partial=True
                        )

                else:

                    pre_roll.append(audio)

        except Exception as e:

            self.error.emit(str(e))

        finally:

            if stream is not None:

                try:
                    stream.stop_stream()
                except Exception:
                    pass

                try:
                    stream.close()
                except Exception:
                    pass

            if pa is not None:

                pa.terminate()

            self.audio_queue.clear_pending()
            self.reset_audio_level()
            self.preview.emit("")

            self.status.emit(
                "Остановлено"
            )
