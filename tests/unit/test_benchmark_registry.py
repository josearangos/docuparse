import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / "scripts" / "benchmark.py"


def _load():
    spec = importlib.util.spec_from_file_location("benchmark", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_unknown_engine_exits_with_valid_names():
    with pytest.raises(SystemExit) as exc:
        _load().load_engine("foo")
    message = str(exc.value)
    assert all(n in message for n in ("paddle_vl", "rapidocr", "ocria", "ocria_nano"))


def test_ocria_names_resolve_through_registry(monkeypatch):
    import docuparse.engine.registry as registry

    seen = []

    class Dummy:
        def load(self):
            pass

    monkeypatch.setattr(registry, "build_engine", lambda n: seen.append(n) or Dummy())
    module = _load()
    for name in ("ocria", "ocria_nano"):
        module.load_engine(name)
    assert seen == ["ocria", "ocria_nano"]
