# Implementation Plan: OCRia-1 Engines

**Branch**: `002-ocria-engines` | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-ocria-engines/spec.md`

## Summary

Add two engines from the LlamaIndex OCRia-1 collection as new `DOCUPARSE_ENGINE` values, next to
`paddle_vl` and `rapidocr`:

- `ocria`: OCRia-1 (4B vision-language model). Run in process with Transformers on the operator's
  hardware. Its Markdown output (HTML tables, LaTeX formulas, chart tables) is mapped to the neutral
  page result.
- `ocria_nano`: OCRia-nano-1 (small CPU pipeline). Run in process through the LiteParse Python
  package, using its block output for tables and layout.

Both load from local files only, so nothing leaves the machine at run time. Engine selection moves to
one registry that `main.py` and the benchmark script share, with lazy imports and a clear error for
unknown values. One small contract change is needed: `bbox` becomes nullable, because OCRia-1 gives
no boxes (see Complexity Tracking).

## Technical Context

**Language/Version**: Python 3.12 (existing `requires-python >=3.12`)

**Primary Dependencies**: existing FastAPI stack. New, as optional extras: `ocria` = `transformers>=5.3`,
`accelerate`, `torch`, `torchvision`, `pypdfium2`; `nano` = `liteparse`. PaddleOCR packages move from
base dependencies to a `paddle` extra (needed for FR-003). See research R6 for the open spike items.

**Storage**: N/A. Model files live in the operator's local model cache; nothing is stored per request.

**Testing**: pytest. Contract and integration tests keep using the fake engine. Unit tests cover the
mapping of canned native output for each new engine. Opt-in end-to-end tests (`DOCUPARSE_E2E=1`) run
the real engines on `tests/samples`.

**Target Platform**: operator's own machine. `ocria` needs a GPU or enough unified memory (Apple
Silicon via MPS is unverified, see R1); `ocria_nano` runs on any CPU, including arm64 macOS.

**Project Type**: web-service (single project, existing `src/docuparse` layout)

**Performance Goals**: `ocria_nano` under 10 s for a one-page scan on CPU (SC-004). `ocria` has no
fixed target; its measured timings are recorded in the README after the first real run, as was done for
`paddle_vl` (spec 001 T030).

**Constraints**: existing limits stay (10 MB, 20 pages, 120 s timeout, one document at a time). No
outbound network connections while processing (SC-005a). No engine names or native fields in any
response (SC-005).

**Scale/Scope**: two new adapter modules, one registry module, a shared table parser, one schema
relaxation, benchmark and docs updates. About 6 source files touched.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. PaddleOCR-VL-1.6 as the Document AI Engine | **Deviation, justified** | The text says DocuParse "MUST use PaddleOCR-VL-1.6". `rapidocr` already deviates in practice. `paddle_vl` stays the default and the reference engine. Resolved by amending the principle (task T001, MINOR bump to 1.1.0). See Complexity Tracking. |
| II. Spanish First | Pass, with a gate | Spanish samples stay the test material. Spanish support of the nano recognizer is not stated by the publisher, so SC-002 on the Spanish samples is the gate (R2). |
| III. Model Isolation Behind the Processing Layer | Pass | Each new library is imported only inside its adapter module. Handlers still go through `DocumentService`. No native field or model name in a response (checked by tests). |
| IV. Structured JSON Output | Pass, with one change | Output stays the neutral schema. The only change is `bbox` nullable, which is defined without reference to any model. |
| V. Defined Processing Flow | Pass | PDF/Image → FastAPI → Document Processing Service → selected engine → JSON. Unchanged. |

Technical Constraints: inputs, REST/FastAPI, Spanish test material and "model replacement must not
change the public contract" hold. The `bbox` change is a relaxation and is the one exception, recorded
below. Post-design re-check: same result, no new violations.

## Project Structure

### Documentation (this feature)

```text
specs/002-ocria-engines/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   ├── engine-selection.md      # DOCUPARSE_ENGINE values, env vars, startup behavior
│   └── response-schema-delta.md # bbox nullable (change to the 001 contract)
└── tasks.md             # Phase 2 output (/speckit-tasks, not created here)
```

### Source Code (repository root)

```text
src/docuparse/
├── engine/
│   ├── base.py            # unchanged protocol (EnginePage already carries tables/elements)
│   ├── registry.py        # NEW: name → lazy adapter, build_engine(name), valid-name list
│   ├── _html_table.py     # NEW: parse_table moved out of paddle_vl.py, shared by 3 adapters
│   ├── paddle_vl.py       # imports parse_table from _html_table
│   ├── rapid.py           # unchanged
│   ├── ocria.py           # NEW: OCRia-1 adapter (+ pure markdown→neutral mapping)
│   └── ocria_nano.py      # NEW: OCRia-nano-1 adapter via LiteParse (+ pure block mapping)
├── schemas.py             # Element.bbox: BoundingBox | None
└── main.py                # _build_engine delegates to registry

scripts/
├── benchmark.py           # uses registry, accepts ocria / ocria_nano
└── fetch_models.py        # NEW: one-time download of model files (the only networked step)

tests/
├── unit/test_ocria_mapping.py, test_ocria_nano_mapping.py, test_registry.py
├── contract/              # add null-bbox case
└── integration/test_samples_e2e.py   # add the two engines (opt-in)

pyproject.toml             # extras: paddle, ocria, nano (fast stays)
README.md                  # engines table, setup, license notice
```

**Structure Decision**: keep the single-project layout. Each engine is one adapter module that owns
its native format; the mapping part of each adapter is a pure function so it is testable without the
model, as `paddle_vl.map_page` and `rapid.map_page` already are.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Principle I names a single engine | The goal is a four-engine comparison; the default stays PaddleOCR-VL-1.6 | Keeping the text as is would leave the project already out of compliance (RapidOCR). Amend the principle to "default engine" instead of ignoring it. |
| Public schema change: `bbox` nullable | OCRia-1 returns no boxes and FR-007 forbids inventing them | Filling `0,0,width,height` invents data and misleads clients that draw boxes. Adding an extra layout-detection model was rejected in clarification Q2. The change is backward-compatible for readers that already handle null (the other nullable fields), but a client that assumes `bbox` is always an object needs a one-line guard. |
| PaddleOCR packages move to an extra | FR-003 says an OCRia engine must not need the other engines' dependencies | Leaving Paddle in base dependencies forces a multi-GB install for operators who only want `ocria_nano`. The cost is that default setup becomes `uv sync --extra paddle` (README and Postman notes updated). |
