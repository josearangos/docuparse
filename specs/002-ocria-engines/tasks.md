---
description: "Task list for OCRia-1 Engines"
---

# Tasks: OCRia-1 Engines

**Input**: Design documents from `/specs/002-ocria-engines/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/engine-selection.md, contracts/response-schema-delta.md, quickstart.md

**Tests**: Included, because FR-014 requires them: contract and mapping tests run without models; real-engine tests on the Spanish samples are opt-in (`DOCUPARSE_E2E=1`).

**Organization**: Grouped by user story so each can be implemented and tested independently. US1 and US2 each add one engine; US3 covers selection, failure behavior and comparison.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 to US3, matching the user stories in spec.md

## Phase 1: Setup

**Purpose**: Dependencies and governance. Nothing else starts before T002.

- [X] T001 **Gate for all implementation tasks.** Ask the user to approve, then amend `.specify/memory/constitution.md` (run `/speckit-constitution`): reword Principle I from "MUST use PaddleOCR-VL-1.6" to "PaddleOCR-VL-1.6 is the default engine; other engines may be selectable if they return the same neutral contract"; update the flow in Principle V so it names the selected engine instead of only PaddleOCR-VL-1.6; adjust Principle III; reword the Technical Constraints line "Model replacement or upgrade MUST NOT require changes to the public API contract" to allow backward-compatible relaxations (for example a nullable `bbox`) that are recorded in a contract delta; add the Sync Impact Report and bump the version from 1.0.0 to 1.1.0 with today's date. Do not edit the file without the user's approval, and do not start T004 or T008 until it is done
- [X] T002 Update `pyproject.toml`: move `paddlepaddle>=3.2` and `paddleocr[doc-parser]>=3.3` out of base dependencies into an extra `paddle`; add extra `ocria` = `transformers>=5.3`, `accelerate`, `torch`, `torchvision`, `pypdfium2`; add extra `nano` = `liteparse`; keep extra `fast` as is. Then run `uv sync --extra paddle --extra fast --extra ocria --extra nano` and commit the updated `uv.lock`
- [X] T003 [P] Add model directories to `.gitignore` (`models/`) so downloaded weights are never committed

**Checkpoint**: `uv run pytest` still passes with all extras installed.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The three shared changes every story needs: nullable `bbox`, the shared table parser, and the engine registry.

- [X] T004 Requires T001. Make `bbox` nullable in `src/docuparse/schemas.py`: change `Element.bbox` to `BoundingBox | None` with no default, so the key is still always present. Constraint from data-model.md: "`bbox` | BoundingBox or null, still always present". Keep `reading_order` `Field(ge=1)` and `confidence` `float | None` with `ge=0, le=1`. `Table` inherits the change
- [X] T005 [P] Update `specs/001-document-ocr-api/contracts/openapi.yaml` (schema `Element`, `bbox` becomes `nullable: true` with `allOf` of `BoundingBox`, as written in `specs/002-ocria-engines/contracts/response-schema-delta.md`) and the Element table row for `bbox` in `specs/001-document-ocr-api/data-model.md`
- [X] T006 [P] Move `_TableParser`, `_span` and `parse_table` from `src/docuparse/engine/paddle_vl.py` into a new `src/docuparse/engine/_html_table.py` without changing behavior, and import `parse_table` from there in `paddle_vl.py`. `tests/unit/test_mapping.py` must pass unchanged
- [X] T007 Add a null-box case to the tests: in `tests/conftest.py` give `FakeEngine` a `null_bbox` flag that makes `_page` return elements with `bbox=None`, and add `test_null_bbox_is_valid` in `tests/contract/test_ocr_contract.py` that asserts a `200`, `bbox` is present and `null` on every element and table, and the response validates against `OcrResponse`
- [X] T008 Requires T001. Create `src/docuparse/engine/registry.py`: `ENGINE_NAMES = ("paddle_vl", "rapidocr", "ocria", "ocria_nano")`, and `build_engine(name: str)` that lazily imports and returns `PaddleVLEngine`, `RapidOcrEngine`, `OcriaEngine` (module `docuparse.engine.ocria`) or `OcriaNanoEngine` (module `docuparse.engine.ocria_nano`). An unknown name raises `ValueError` whose message names the bad value and lists the four valid names. An `ImportError` is re-raised as `RuntimeError` naming the extra to install (`paddle`, `fast`, `ocria` or `nano`). Import only the selected engine's module
- [X] T009 Update `src/docuparse/main.py`: `_build_engine` reads `DOCUPARSE_ENGINE` (default `paddle_vl`) and returns `registry.build_engine(name)`; remove the old if/else so an unknown value stops startup instead of falling back to `paddle_vl`
- [X] T010 Add `tests/unit/test_registry.py`: valid names are the four in `ENGINE_NAMES`; `build_engine("foo")` raises `ValueError` listing all four names; `build_engine("rapidocr")` returns an object with `load`, `is_ready` and `parse`; selecting one engine does not import the modules of the others (check `sys.modules`)

**Checkpoint**: `uv run pytest` passes, `paddle_vl` and `rapidocr` still start, and an unknown `DOCUPARSE_ENGINE` fails at startup.

---

## Phase 3: User Story 1 - OCRia-1 engine (Priority: P1) 🎯 MVP

**Goal**: An operator starts the service with `DOCUPARSE_ENGINE=ocria` and gets the standard JSON for Spanish documents, with tables as cell grids.

**Independent Test**: Start with `ocria`, send `tests/samples/factura.png` and `tests/samples/informe.pdf`; the response validates, the invoice table is rows of cells with spans, no native markup appears.

### Spike first (answers research R1 and R4; record results in `specs/002-ocria-engines/research.md`)

- [ ] T011 [US1] Spike on the target machine: run the OCRia-1 quickstart snippet from the model card by hand on `tests/samples/factura.png` and `tests/samples/formulas_graficos.png` (Transformers 5.3 or later, `AutoModelForImageTextToText`, system prompt from `prompt.txt` unchanged, `enable_thinking=False`, `do_sample=False`). Record in research.md: device used (CUDA, MPS or CPU), memory used, seconds per page, the raw output, and whether the chart output has any marker that tells it apart from a table. If the model does not run on this machine, say so and stop; US1 is blocked until a machine that can run it is chosen
- [X] T012 [P] [US1] Create `scripts/fetch_models.py` with an `ocria` target: download the `llamaindex/OCRia-1` weights and `prompt.txt` into the directory from `DOCUPARSE_OCRIA_MODEL` (default `models/ocria-1`), print the license notice and link, accept `--from DIR` to copy from a local directory instead of downloading. This is the only networked step

### Tests for User Story 1

- [X] T013 [P] [US1] Add `tests/unit/test_ocria_mapping.py` with canned OCRia-1 output strings (including the ```` ```markdown ```` fence, an HTML table with `colspan` and `rowspan`, a `$$ x^2 $$` display formula, an inline `$a$`, a mermaid block, `![logo: Acme]`, `<page_header>`, `<page_footer>`, `<page_number>`, `<watermark>`, `**bold**`, `~~ old ~~`, Spanish text with `ñ` and accents). Assert: tables become `Table.rows` with spans; the display formula is a `formula` element with the LaTeX in `text`; the mermaid block and image reference are `other` elements; page furniture is absent from `elements`; no `text` contains `**`, `<table`, `<u>`, `<mark` or the fence; `reading_order` is 1, 2, 3 in document order; every `bbox` and `confidence` is `None`; a malformed table does not raise
- [ ] T014 [P] [US1] Add an `ocria` case to `tests/integration/test_samples_e2e.py` (opt-in, `DOCUPARSE_E2E=1` and `DOCUPARSE_ENGINE=ocria`): invoice has `Muñoz` and `Medellín` in the page text and one table with 4 rows; every element `bbox` is `null`; no response contains `ocria`, `OCRia`, `markdown`, `<table`
- [ ] T036 [P] [US1] Add a merged-cell sample and check it (covers SC-003; this closes the open item T033 of spec 001): extend `tests/samples/make_samples.py` to create `tests/samples/tabla_combinada.png` with a Spanish table that has one header cell with `colspan=2` and one cell with `rowspan=2`, add it to `tests/unit/test_ocria_mapping.py` as an HTML canned case asserting `col_span == 2` and `row_span == 2` on those cells, and add an opt-in case to `tests/integration/test_samples_e2e.py` asserting the `ocria` response keeps those spans

### Implementation for User Story 1

- [X] T015 [US1] Create `src/docuparse/engine/ocria.py` with the pure function `map_markdown(page_number, width, height, markdown) -> EnginePage` following research R4 and data-model.md "Mapping rules": strip the fence with `r"```markdown\n(.*?)(?:\n```|$)"` (`re.S`); HTML tables via `parse_table` from `engine/_html_table.py`; `$$…$$` to `formula`; mermaid and `![label: description]` to `other`; omit `<page_header>`, `<page_footer>`, `<page_number>`, `<watermark>`; other paragraphs and list items to `text` with `**`, `*`, `~~`, `<u>`, `<mark …>` stripped; `reading_order` from 1; `bbox=None` and `confidence=None` on every element; `Table.text` is its rows joined as in `paddle_vl._table_text`. A chart arrives as an HTML table and stays a `table`; do not mark any table as a chart unless T011 found a reliable signal, as stated in FR-005
- [X] T016 [US1] In `src/docuparse/engine/ocria.py` add `OcriaEngine` (`load`, `is_ready`, `parse`): `load` reads `DOCUPARSE_OCRIA_MODEL`, loads processor and model with `local_files_only=True`, `dtype=torch.bfloat16`, `device_map="auto"`, reads `prompt.txt` from that directory, and runs one small warm-up page; a missing file raises and leaves `is_ready()` false. `parse` renders PDFs with `pypdfium2` at 300 DPI (images are opened with Pillow), downscales to about 4.1 megapixels, sends the system prompt plus the page image only, `enable_thinking=False`, `do_sample=False`, `max_new_tokens` from `DOCUPARSE_OCRIA_MAX_TOKENS` (default 24576), and calls `map_markdown` with the rendered width and height. A page that raises becomes `EnginePage(page_number=n, error="engine_failed")` so one bad page does not fail the document. This is the only module that imports `transformers` or `torch`
- [ ] T017 [US1] Run the opt-in end-to-end tests (T014) and the quickstart scenario 5 for `ocria` on real samples; fix `map_markdown` where the real output differs from the canned strings in T013 (add the real case to the unit test). Record seconds per page and the chart result in `README.md` under the engines table

**Checkpoint**: `DOCUPARSE_ENGINE=ocria` serves `/ocr`; unit tests pass without the model.

---

## Phase 4: User Story 2 - OCRia-nano-1 on CPU (Priority: P2)

**Goal**: An operator without a GPU starts `DOCUPARSE_ENGINE=ocria_nano` and gets text, tables and boxes from a CPU-only machine.

**Independent Test**: Start with `ocria_nano` on a CPU-only run, send `tests/samples/informe.pdf`; the response validates, the table is a cell grid, boxes are pixel values, accents and `ñ` are preserved.

### Spike first (answers research R2; record results in `specs/002-ocria-engines/research.md`)

- [ ] T018 [US2] Spike: install `liteparse`, run `models.pull("ocria-nano")`, then parse `tests/samples/informe.pdf` and `tests/samples/factura.png` with `LiteParse(ocr_backend="ocria-nano", output_format="json", extract_blocks=True)`. Record in research.md: the Python version that works, the real JSON field names (page size, text items, confidence if any), whether table cells carry spans, whether Spanish accents and `ñ` survive, seconds per page on CPU, and whether any network connection is opened while parsing. If accents are lost, stop and report: Principle II makes this a blocker for the engine
- [X] T019 [P] [US2] Extend `scripts/fetch_models.py` with an `ocria_nano` target: call `models.pull("ocria-nano")` (or the `--from DIR` form for offline machines), print the license notice and link

### Tests for User Story 2

- [ ] T020 [P] [US2] Add `tests/unit/test_ocria_nano_mapping.py` with a canned LiteParse result built from the shapes recorded in T018. Assert: `heading`, `paragraph`, `list_item`, `code` and `grid_fallback` blocks become `text` elements; a `table` block becomes a `Table` with rows from the block; a `figure` becomes `other`; a `rule` is skipped; boxes are converted from `x, y, width, height` in 72-DPI space to pixel `left, top, right, bottom` by scaling `dpi / 72`; `reading_order` starts at 1; `confidence` is `None` unless T018 found a score field
- [ ] T021 [P] [US2] Add an `ocria_nano` case to `tests/integration/test_samples_e2e.py` (opt-in): the PDF report returns a table with rows, boxes are non-null, Spanish accents and `ñ` appear in `text`, and no response contains `ocria`, `liteparse` or `OCRia`

### Implementation for User Story 2

- [ ] T022 [US2] Create `src/docuparse/engine/ocria_nano.py` with the pure function `map_blocks(page_number, page, dpi) -> EnginePage` following research R5 and data-model.md "Mapping rules", using the field names recorded in T018
- [ ] T023 [US2] In `src/docuparse/engine/ocria_nano.py` add `OcriaNanoEngine` (`load`, `is_ready`, `parse`): `load` checks `models.list()` for `ocria-nano` and raises if it is missing (never fall back to the Tesseract backend), then builds `LiteParse(ocr_backend="ocria-nano", output_format="json", extract_blocks=True)` and runs one small warm-up parse; `parse` calls it on the file path and maps each page with `map_blocks`; a page that raises becomes `EnginePage(page_number=n, error="engine_failed")`. This is the only module that imports `liteparse`
- [ ] T024 [US2] Run the opt-in end-to-end tests (T021) and quickstart scenario 5 for `ocria_nano`; fix `map_blocks` where the real output differs from the canned input (add the real case to the unit test). Record seconds per page on CPU in `README.md` and check it against SC-004 (under 10 s for a one-page scan); if it misses, record the measured value and tell the user

**Checkpoint**: `DOCUPARSE_ENGINE=ocria_nano` serves `/ocr` on CPU; unit tests pass without the model.

---

## Phase 5: User Story 3 - Choose and compare engines (Priority: P3)

**Goal**: The operator picks any of the four engines at startup, gets clear behavior when an engine cannot start, and compares all four with one command.

**Independent Test**: Start with each of the four values and check `/health`; run the benchmark with all four names.

### Tests for User Story 3

- [X] T025 [P] [US3] Add `tests/integration/test_engine_startup.py`: with `DOCUPARSE_ENGINE=foo`, `create_app()` startup raises and the message lists `paddle_vl, rapidocr, ocria, ocria_nano`; with an engine whose `load` raises, `/health` returns `503` with `status` `not_ready` and `/ocr` returns `503 service_not_ready`, and neither body contains a path, a model name or a stack trace
- [X] T026 [P] [US3] Add `tests/unit/test_benchmark_registry.py`: `scripts/benchmark.py` accepts `ocria` and `ocria_nano` as engine names and resolves them through `docuparse.engine.registry`; an unknown name exits with the list of valid names

### Implementation for User Story 3

- [X] T027 [US3] Make startup failures leave the app up but not ready, as in `specs/002-ocria-engines/contracts/engine-selection.md`: in `src/docuparse/main.py` catch an engine `load()` failure caused by missing model files, log it without document content, keep `app.state.service` with a not-ready engine so `/health` is `503 not_ready` and `/ocr` is `503 service_not_ready`; an unknown engine name or a missing package (`ValueError`, `RuntimeError` from the registry) still stops startup
- [X] T028 [US3] Update `scripts/benchmark.py`: replace `load_engine`'s if/elif with `registry.build_engine(name)`, keep the URL mode, and update the module docstring examples to include `ocria` and `ocria_nano`. Keep the CER method unchanged so results stay comparable across engines (FR-011)
- [X] T029 [US3] Add an `engines` section to the Postman collection in `docuparse.postman_collection.json` (repository root): folders for ports 8002 (`ocria`) and 8003 (`ocria_nano`) with `GET /health` and `POST /ocr`, following the existing per-engine folders

**Checkpoint**: all four engines start and report health; the benchmark runs them side by side.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [ ] T030 [P] Update `README.md`: extend the Engines table with `ocria` and `ocria_nano` (what each extracts, hardware, measured timings from T017 and T024, null boxes for `ocria`, chart limitation from T011); new install commands per extra (`uv sync --extra paddle|fast|ocria|nano`) and the default `paddle_vl` command; the model fetch step; a License section that links both licenses, states the "Competing Service" restriction and the attribution requirement (credit, link to the model, copy of the license, note of changes), and tells operators to check it before any commercial use
- [ ] T031 [P] Add `tests/integration/test_no_network.py` (opt-in, `DOCUPARSE_E2E=1`): with socket creation to non-loopback addresses blocked, process `tests/samples/factura.png` with each of `ocria` and `ocria_nano` and assert it succeeds (SC-005a, FR-001a)
- [ ] T032 [P] Add the documented-limitation check for SC-005 to the opt-in e2e tests: for every sample and each new engine, assert no response contains an engine or model name, native tag, fence, or HTML (extend `tests/integration/test_samples_e2e.py`)
- [ ] T033 Run the benchmark on all four engines with `uv run python scripts/benchmark.py rapidocr paddle_vl ocria ocria_nano --runs 1 --out docs/benchmark-results.md` on the Spanish samples; if `--truth` files are available use them. This produces the comparison the user wants for the later experiments
- [ ] T034 Run `quickstart.md` scenarios 1 to 7 end to end and record the status codes and timings in `specs/002-ocria-engines/quickstart.md`; list any scenario that could not run and why
- [ ] T035 Run `uv run pytest` with no extras beyond `dev` plus `fast` to confirm the new engines do not need the other engines' packages (FR-003), then run it with all extras

---

## Dependencies & Execution Order

- **Setup (Phase 1)**: T001 (constitution amendment, needs the user's approval) blocks T004 and T008 and therefore every story; T002 can run in parallel with it; T003 anytime.
- **Foundational (Phase 2)**: depends on T002. Order: T001 → T004 → T007; T005 and T006 in parallel after T004; T001 → T008 → T009 → T010.
- **US1 (Phase 3)**: depends on Phase 2. T011 (spike) before T015 and T016; T012 and T013 in parallel; T015 → T016 → T017.
- **US2 (Phase 4)**: depends on Phase 2 and on T012 (shares `scripts/fetch_models.py`). T018 before T020, T022, T023; T022 → T023 → T024. US1 and US2 can run in parallel if two people work on them, apart from the shared fetch script.
- **US3 (Phase 5)**: T025 and T026 can start after Phase 2; T027 and T028 need at least one of US1 or US2 for a real check, but not to be written.
- **Polish (Phase 6)**: after the stories it documents; T033 needs both engines working.

### Parallel Opportunities

- Phase 2: T005 and T006 together after T004; T007 after T004.
- US1: T012, T013 and T036 together; T014 anytime after the spike.
- US2: T019, T020 and T021 together after T018.
- US3: T025 and T026 together.
- Polish: T030, T031 and T032 together.

## Implementation Strategy

1. **MVP = Phase 1 + Phase 2 + US1.** That delivers `ocria` with the neutral contract and the nullable `bbox`. Stop and validate with quickstart scenario 5.
2. Add US2 (`ocria_nano`) and check it against SC-004 and the Spanish gate.
3. Add US3 and the polish tasks, then run the benchmark (T033) to start the engine comparison.

Risks to watch while implementing: the two spikes (T011, T018) can block an engine; charts for `ocria` may stay empty; and T001 changes a governance file, so it waits for the user.
