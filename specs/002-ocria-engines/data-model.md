# Data Model: OCRia-1 Engines

The public response model is unchanged except for one field. No data is stored.

## Change to the public model

| Entity | Field | Before | After |
|--------|-------|--------|-------|
| Element (and Table, which extends it) | `bbox` | BoundingBox, required | BoundingBox or null, still always present |

Rules: `bbox` is null only when the engine gives no position. No engine is allowed to fill it with a
placeholder box. Existing engines (`paddle_vl`, `rapidocr`) always give a box, so their output does
not change. See [contracts/response-schema-delta.md](contracts/response-schema-delta.md).

## Engine choice (configuration, not stored)

| Name | Values | Notes |
|------|--------|-------|
| `DOCUPARSE_ENGINE` | `paddle_vl` (default), `rapidocr`, `ocria`, `ocria_nano` | read once at startup; any other value stops startup |
| `DOCUPARSE_OCRIA_MODEL` | local directory | where `ocria` and its `prompt.txt` are loaded from; no download at run time |
| `DOCUPARSE_OCRIA_MAX_TOKENS` | integer, default 24576 | upper bound on generated tokens per page |

## Engine profile (documentation only)

| Engine | Text | Tables | Formulas | Charts | Boxes | Confidence | Hardware |
|--------|------|--------|----------|--------|-------|------------|----------|
| `paddle_vl` | yes | grid with spans | yes | yes | yes | when provided | slow on CPU |
| `rapidocr` | yes | no | no | no | yes | yes | CPU |
| `ocria` | yes | grid with spans | display formulas | see research R4 | no (null) | no (null) | GPU or large memory |
| `ocria_nano` | yes | grid, spans best effort | no | no | yes | if exposed | CPU |

## Mapping rules (native → neutral)

| Source | Neutral | Rule |
|--------|---------|------|
| `ocria`: HTML table | Table | rows and spans from the shared table parser |
| `ocria`: `$$…$$` | Element `formula` | LaTeX string in `text` |
| `ocria`: mermaid block, image reference | Element `other` | source or description in `text` |
| `ocria`: header, footer, page number, watermark | omitted | would pollute page `text` |
| `ocria`: other paragraphs and list items | Element `text` | emphasis markers stripped |
| `ocria_nano`: heading, paragraph, list item, code, grid fallback | Element `text` | |
| `ocria_nano`: table | Table | from block rows |
| `ocria_nano`: figure | Element `other` | |
| `ocria_nano`: rule | omitted | |

Every page: `reading_order` from 1, `width` and `height` in pixels, `confidence` null when not given.
A page that fails mapping becomes an `EnginePage` with `error` set, as today.

## State

Service: `not_ready` → `healthy` once the selected engine has loaded. For `ocria_nano` the engine is
not loaded if the nano model is not installed. For `ocria` it is not loaded if the weights or
`prompt.txt` are missing locally.
