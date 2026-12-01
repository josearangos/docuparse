# Contract: Engine selection

This is the operator-facing contract. It does not touch the HTTP API.

## Startup setting

`DOCUPARSE_ENGINE` is read once when the service starts.

| Value | Engine | Install | Model files |
|-------|--------|---------|-------------|
| `paddle_vl` (default) | PaddleOCR-VL-1.6 | `uv sync --extra paddle` | fetched by the library |
| `rapidocr` | RapidOCR, PP-OCRv6 | `uv sync --extra fast` | bundled by the library |
| `ocria` | OCRia-1 | `uv sync --extra ocria` | `scripts/fetch_models.py ocria` |
| `ocria_nano` | OCRia-nano-1 | `uv sync --extra nano` | `scripts/fetch_models.py ocria_nano` |

## Behavior

| Situation | Result |
|-----------|--------|
| Value is not in the table | Startup stops. The message names the bad value and lists the four valid ones. |
| Selected engine's package is not installed | Startup stops with a message naming the extra to install. |
| Selected engine's model files are missing | The engine does not load. `GET /health` returns `503 not_ready` and `POST /ocr` returns `503 service_not_ready`. Nothing is downloaded. |
| `ocria_nano` selected but the nano model is not installed | Same as above. It never falls back to another OCR backend. |
| Engine loaded | `GET /health` returns `200 healthy`. |

Only the selected engine's module is imported. The other engines' packages need not be installed.

## Model fetch step

`uv run python scripts/fetch_models.py ocria|ocria_nano [--from DIR]` is the only step that uses the
network. `--from DIR` installs from a local copy, for offline machines. After it finishes, the service
makes no outbound connection while processing documents.

## Optional tuning

| Variable | Default | Purpose |
|----------|---------|---------|
| `DOCUPARSE_OCRIA_MODEL` | `models/ocria-1` | local directory for the OCRia-1 weights and prompt |
| `DOCUPARSE_OCRIA_MAX_TOKENS` | `24576` | generation cap per page |
| `DOCUPARSE_TIMEOUT_SECONDS` | `120` | existing per-document timeout; raise it for `ocria` on slow hardware |

## Benchmark

`uv run python scripts/benchmark.py rapidocr paddle_vl ocria ocria_nano [--truth DIR]` loads each
engine through the same registry the service uses. Running servers can still be passed as URLs.
