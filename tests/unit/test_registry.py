import sys

import pytest

from docuparse.engine.registry import ENGINE_NAMES, build_engine


def test_valid_names():
    assert ENGINE_NAMES == ("paddle_vl", "rapidocr", "ocria", "ocria_nano")


def test_unknown_name_lists_valid_names():
    with pytest.raises(ValueError) as exc:
        build_engine("foo")
    message = str(exc.value)
    assert "foo" in message
    assert all(name in message for name in ENGINE_NAMES)


def test_rapidocr_has_engine_interface_and_isolated_imports():
    pytest.importorskip("rapidocr")
    for mod in ("docuparse.engine.ocria", "docuparse.engine.ocria_nano", "docuparse.engine.paddle_vl"):
        sys.modules.pop(mod, None)
    engine = build_engine("rapidocr")
    assert all(hasattr(engine, m) for m in ("load", "is_ready", "parse"))
    for mod in ("docuparse.engine.ocria", "docuparse.engine.ocria_nano", "docuparse.engine.paddle_vl"):
        assert mod not in sys.modules
