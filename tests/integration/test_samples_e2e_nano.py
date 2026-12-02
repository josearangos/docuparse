"""Opt-in: DOCUPARSE_E2E=1 DOCUPARSE_ENGINE=ocria_nano uv run pytest -k e2e_nano."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from docuparse.main import create_app

SAMPLES = Path(__file__).parents[1] / "samples"

pytestmark = pytest.mark.skipif(
    not (os.environ.get("DOCUPARSE_E2E") and os.environ.get("DOCUPARSE_ENGINE") == "ocria_nano"),
    reason="set DOCUPARSE_E2E=1 DOCUPARSE_ENGINE=ocria_nano",
)


@pytest.fixture(scope="module")
def real_client():
    with TestClient(create_app()) as c:
        yield c


def _post(client, name):
    r = client.post("/ocr", files={"file": (name, (SAMPLES / name).read_bytes())})
    assert r.status_code == 200, r.text
    lowered = r.text.lower()
    for leak in ("ocria", "liteparse", "merged_table", "<table"):
        assert leak not in lowered
    return r.json()


def test_report_has_table_boxes_and_spanish(real_client):
    page = _post(real_client, "informe.pdf")["pages"][0]
    assert page["tables"] and len(page["tables"][0]["rows"]) >= 5
    assert all(e["bbox"] for e in page["elements"])
    assert "Región" in page["text"] and "Medellín" in page["text"]


def test_invoice(real_client):
    page = _post(real_client, "factura.png")["pages"][0]
    assert "Muñoz" in page["text"]  # accents can be missed on this sample (research.md R2)
    assert len(page["tables"]) == 1 and len(page["tables"][0]["rows"]) == 4
    assert (page["width"], page["height"]) == (1240, 1600)


@pytest.mark.parametrize(
    "name", ["contrato.pdf", "contrato.png", "escaneado.pdf", "formulas_graficos.png", "en_blanco.png"]
)
def test_other_samples(real_client, name):
    _post(real_client, name)
