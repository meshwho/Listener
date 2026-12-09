"""Whisper model download with byte-based progress in the existing HF cache."""
from io import StringIO
from pathlib import Path
from time import monotonic

from huggingface_hub import HfApi, hf_hub_download
from tqdm.auto import tqdm

MODEL_REPO = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
MODEL_FILES = (
    "config.json",
    "preprocessor_config.json",
    "tokenizer.json",
    "vocabulary.json",
    "model.bin",
)


def model_complete(path):
    try:
        folder = Path(path)
        return all(
            (folder / name).is_file() and (folder / name).stat().st_size > 0
            for name in MODEL_FILES
        )
    except OSError:
        return False


def download_with_progress(report, stop_event):
    """Return a complete cache snapshot, or None when stopped between files.

    report receives (percentage, description). Percentages measure bytes of
    the required model files available, including cached/resumed bytes.
    """
    report(-1, "Получение информации о модели…")
    if stop_event.is_set():
        return None

    # Resolve main through the normal cache API so the local-only lookup on
    # the next launch finds the same snapshot. Pin the remaining files to
    # this commit so they cannot accidentally come from different versions.
    config_path = Path(hf_hub_download(MODEL_REPO, MODEL_FILES[0], revision="main"))
    revision = config_path.parent.name
    if stop_event.is_set():
        return None

    info = HfApi().model_info(MODEL_REPO, revision=revision, files_metadata=True)
    sizes = {f.rfilename: f.size for f in (info.siblings or [])}
    if any(not isinstance(sizes.get(name), int) or sizes[name] <= 0
           for name in MODEL_FILES):
        raise RuntimeError("Не удалось определить размеры файлов модели.")

    total = sum(sizes[name] for name in MODEL_FILES)
    completed = sizes[MODEL_FILES[0]]
    report(min(99, int(100 * completed / total)),
           f"{completed / 1e6:.1f} / {total / 1e6:.1f} МБ")

    for filename in MODEL_FILES[1:]:
        if stop_event.is_set():
            return None
        size = sizes[filename]
        base = completed
        last_report = [0.0, -2]

        def publish(current, force=False):
            if stop_event.is_set():
                return
            done = base + max(0, min(size, int(current)))
            percent = min(99, int(done * 100 / total))
            now = monotonic()
            if (force or percent != last_report[1]
                    or now - last_report[0] >= 0.25):
                last_report[:] = [now, percent]
                report(percent, f"{filename} · {done / 1e6:.1f} / {total / 1e6:.1f} МБ")

        class Progress(tqdm):
            def __init__(self, *args, **kwargs):
                kwargs.pop("name", None)
                # Explicitly enable tracking even in PyInstaller --windowed
                # where stderr is None. Keep terminal output out of the GUI.
                kwargs["disable"] = False
                kwargs["file"] = StringIO()
                super().__init__(*args, **kwargs)
                publish(self.n, force=True)

            def update(self, n=1):
                result = super().update(n)
                publish(self.n)
                return result

        publish(0, force=True)
        path = Path(hf_hub_download(
            MODEL_REPO, filename, revision=revision, tqdm_class=Progress
        ))
        if path.parent != config_path.parent or path.stat().st_size != size:
            raise RuntimeError(f"Не удалось проверить файл модели: {filename}")
        completed += size
        report(min(99, int(completed * 100 / total)),
               f"{completed / 1e6:.1f} / {total / 1e6:.1f} МБ")

    if stop_event.is_set():
        return None
    if not model_complete(config_path.parent) or config_path.stat().st_size != sizes[MODEL_FILES[0]]:
        raise RuntimeError("Не все файлы модели были успешно загружены.")
    report(100, f"Модель загружена · {total / 1e6:.1f} МБ")
    return str(config_path.parent)
