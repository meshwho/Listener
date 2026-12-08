
import os
import sys

from pathlib import Path
from queue import Queue, Empty
from collections import deque
from threading import Event, Lock
from math import gcd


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
from faster_whisper import WhisperModel
from PySide6.QtCore import QThread, Signal


# Команды для очереди аудиоданных

SPLIT = object()
STOP = object()


class Transcriber(QThread):

    message = Signal(str)
    preview = Signal(str)
    status = Signal(str)
    error = Signal(str)

    def __init__(self):
        super().__init__()

        self.model = None

        self.stop_event = Event()
        self.queue_lock = Lock()

        self.audio_queue = Queue()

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

            self.audio_queue = Queue()

            self.stop_event.clear()

    # ==================================================
    # ПРИНУДИТЕЛЬНОЕ ЗАВЕРШЕНИЕ ФРАЗЫ
    # ==================================================

    def finish_phrase(self):

        with self.queue_lock:

            if (
                self.isRunning()
                and not self.stop_event.is_set()
            ):

                self.audio_queue.put(SPLIT)

    # ==================================================
    # ОСТАНОВКА
    # ==================================================

    def stop(self):

        with self.queue_lock:

            if not self.stop_event.is_set():

                self.stop_event.set()

                self.audio_queue.put(STOP)

    # ==================================================
    # ЗАГРУЗКА МОДЕЛИ
    # ==================================================

    def load_model(self):

        if self.model is None:

            self.status.emit(
                "Загрузка Whisper..."
            )

            self.model = WhisperModel(
                "large-v3-turbo",
                device="cuda",
                compute_type="float16",
                local_files_only=True
            )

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

                    self.audio_queue.put(data)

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

                audio = np.frombuffer(
                    raw,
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

                        and (
                            duration - last_preview
                            >= self.preview_interval
                        )

                        and self.audio_queue.qsize() <= 3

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

            self.preview.emit("")

            self.status.emit(
                "Остановлено"
            )
