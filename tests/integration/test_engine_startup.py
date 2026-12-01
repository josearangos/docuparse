import pytest
from fastapi.testclient import TestClient

from docuparse import main
from docuparse.main import create_app


class BrokenEngine:
    def load(self):
        raise FileNotFoundError("/secret/models/ocria-1/config.json")

    def is_ready(self):
        return False

    def parse(self, path):
        raise AssertionError("never called")


def test_unknown_engine_stops_startup(monkeypatch):
    monkeypatch.setenv("DOCUPARSE_ENGINE", "foo")
    with pytest.raises(ValueError) as exc:
        with TestClient(create_app()):
            pass
    assert "paddle_vl, rapidocr, ocria, ocria_nano" in str(exc.value)


def test_missing_model_files_leave_service_not_ready(monkeypatch):
    monkeypatch.setattr(main, "_build_engine", lambda: BrokenEngine())
    with TestClient(create_app(), raise_server_exceptions=False) as client:
        health = client.get("/health")
        assert health.status_code == 503 and health.json()["status"] == "not_ready"
        r = client.post("/ocr", files={"file": ("f.png", b"x", "image/png")})
        assert r.status_code == 503 and r.json()["error"]["code"] == "service_not_ready"
        for body in (health.text, r.text):
            assert "secret" not in body and "ocria" not in body.lower() and "Traceback" not in body
