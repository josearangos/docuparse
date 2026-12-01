# Quickstart: validating the OCRia-1 engines

Run these after implementation. Contract details are in [contracts/](contracts/); mapping rules are in
[data-model.md](data-model.md).

## Prerequisites

- OCRia-1: a GPU or a machine with enough memory for a 4B model in bfloat16 (record what you used).
- OCRia-nano-1: any CPU.
- Network only for the fetch step.

## 1. Install and fetch models

```sh
uv sync --extra ocria --extra nano
uv run python scripts/fetch_models.py ocria
uv run python scripts/fetch_models.py ocria_nano
```

Expected: both finish; the license notice is printed; the model files are on disk.

## 2. Automated tests (fake engine, no models)

```sh
uv run pytest
```

Expected: all pass, including the registry test, the two mapping tests, and the null-`bbox` contract
test.

## 3. Start each engine and check health

```sh
DOCUPARSE_ENGINE=ocria uv run uvicorn docuparse.main:app --port 8002
DOCUPARSE_ENGINE=ocria_nano uv run uvicorn docuparse.main:app --port 8003
curl -s localhost:8002/health ; curl -s localhost:8003/health
```

Expected: `{"status":"healthy",...}` on both once loaded.

## 4. Startup errors

| Run | Expected |
|-----|----------|
| `DOCUPARSE_ENGINE=foo` | startup stops; message lists `paddle_vl, rapidocr, ocria, ocria_nano` |
| `DOCUPARSE_ENGINE=ocria` with the weights removed | `/health` is `503 not_ready`; no download starts |
| `DOCUPARSE_ENGINE=ocria_nano` with the nano model removed | `/health` is `503 not_ready`; no fallback to another backend |

## 5. Real documents (opt-in end-to-end)

```sh
curl -s -F file=@tests/samples/factura.png localhost:8002/ocr | python -m json.tool
curl -s -F file=@tests/samples/informe.pdf localhost:8003/ocr | python -m json.tool
```

Check, for each engine:

- Response is `200`, same fields as before, no engine name or Markdown/HTML in any `text`.
- `tables` holds the invoice table as rows of cells; merged cells keep their spans (`ocria`).
- `formulas_graficos.png`: formulas appear in `formulas` for `ocria`; record what happens with the chart
  (research R4).
- `ocria` boxes are `null`; `ocria_nano` boxes are pixel values.
- Spanish accents and `ñ` are preserved (gate for `ocria_nano`, research R2).

## 6. No outbound traffic (SC-005a)

Run the sockets-blocked test (`uv run pytest -k no_network`) or watch connections while processing a
sample: no connection leaves the machine.

## 7. Compare all four engines

```sh
uv run python scripts/benchmark.py rapidocr paddle_vl ocria ocria_nano --runs 1 --out docs/benchmark-results.md
```

Expected: one table with seconds per page for every engine on the same samples, and CER when
`--truth DIR` is given. Record the machine in the file header (already done by the script).
