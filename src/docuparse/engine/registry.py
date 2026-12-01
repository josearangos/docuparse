"""Engine registry: maps a DOCUPARSE_ENGINE name to its adapter, importing only that one."""

import importlib

ENGINE_NAMES = ("paddle_vl", "rapidocr", "ocria", "ocria_nano")

# name -> (module, class, extra to install)
_ENGINES = {
    "paddle_vl": ("docuparse.engine.paddle_vl", "PaddleVLEngine", "paddle"),
    "rapidocr": ("docuparse.engine.rapid", "RapidOcrEngine", "fast"),
    "ocria": ("docuparse.engine.ocria", "OcriaEngine", "ocria"),
    "ocria_nano": ("docuparse.engine.ocria_nano", "OcriaNanoEngine", "nano"),
}


def build_engine(name: str):
    if name not in _ENGINES:
        raise ValueError(
            f"Unknown engine {name!r}. Valid values: {', '.join(ENGINE_NAMES)}."
        )
    module, cls, extra = _ENGINES[name]
    try:
        return getattr(importlib.import_module(module), cls)()
    except ImportError as exc:
        raise RuntimeError(
            f"Engine {name!r} needs its optional packages: uv sync --extra {extra}"
        ) from exc
