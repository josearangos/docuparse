# Feature Specification: OCRia-1 Engines

**Feature Branch**: `002-ocria-engines`

**Created**: 2026-12-01

**Status**: Draft

**Input**: User description: "Add the LlamaIndex OCRia-1 parsing models (https://huggingface.co/collections/llamaindex/ocria-1-parsing-models) as a new selectable OCR engine in DocuParse, alongside the existing paddle_vl and rapidocr engines. It must be chosen at startup via DOCUPARSE_ENGINE and keep the same engine-neutral /ocr response contract."

## Clarifications

### Session 2026-12-01

- Q: ¿OCRia-1 debe correr siempre en el hardware del operador, o también puede enviar los documentos a un servicio remoto? → A: Solo local: el modelo se carga y corre en el hardware del operador; ningún documento sale de la máquina.
- Q: ¿Qué debe hacer DocuParse con las cajas de posición cuando OCRia-1 no las entrega? → A: Cajas en `null` para OCRia-1; se documenta como limitación del engine.
- Q: ¿Los dos engines nuevos entran juntos en esta funcionalidad? → A: Sí, ambos (OCRia-1 y OCRia-nano-1), porque el objetivo es luego experimentar y comparar cuál de todos los engines es mejor.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Run DocuParse with the full-quality OCRia-1 engine (Priority: P1)

An operator wants higher-quality parsing of Spanish documents (tables with merged cells, formulas,
charts) than the current engines give. They start the service with the OCRia-1 engine selected and
send a PDF or image to `POST /ocr`. They get the same structured JSON as before: pages, typed
elements, table grids, formulas, charts, and reading order.

**Why this priority**: This is the core of the request. The OCRia-1 model is the richest model in the
collection and the main reason to add it.

**Independent Test**: Start the service with the OCRia-1 engine, send a Spanish invoice with a table
and a Spanish PDF, and check that the response validates against the existing response contract and
contains the table as a cell grid.

**Acceptance Scenarios**:

1. **Given** the service started with the OCRia-1 engine, **When** a client sends a Spanish invoice
   image to `/ocr`, **Then** the response is `200` with the same fields as with other engines, and
   the invoice's table is returned as rows of cells with spans.
2. **Given** the service started with the OCRia-1 engine, **When** a client sends a multi-page PDF,
   **Then** each page is returned in order with its own elements and reading order starting at 1.
3. **Given** the service started with the OCRia-1 engine, **When** a page contains a formula,
   **Then** the formula text appears in the neutral `formulas` result. A chart is returned as a table
   of its data in `tables`, unless a reliable way to tell a chart from a table is found; in that case it
   appears in `charts`. Either way the chart's data is not lost.
4. **Given** the service started with the OCRia-1 engine, **When** any response is returned, **Then**
   it contains no engine name, native markup, or native field.

---

### User Story 2 - Run DocuParse with the lightweight OCRia-nano-1 engine on CPU (Priority: P2)

An operator without a GPU wants a fast engine that still understands tables and layout, which the
current fast engine (text only) does not. They start the service with the OCRia-nano-1 engine on a
CPU-only machine and send documents to `/ocr`.

**Why this priority**: It covers the CPU-only deployment case and gives a middle option between
RapidOCR (text only) and the large engines (slow on CPU). It depends on the same neutral mapping as
Story 1, so it follows it.

**Independent Test**: On a machine without a GPU, start the service with the OCRia-nano-1 engine,
send a Spanish PDF with a table, and check that the response validates and that the table appears as
a cell grid.

**Acceptance Scenarios**:

1. **Given** the service started with the OCRia-nano-1 engine on a CPU-only machine, **When** a client
   sends a one-page scanned Spanish document, **Then** the response is `200` in the standard contract.
2. **Given** the same setup, **When** the page has a table, **Then** the table is returned as a cell
   grid, not as text only.
3. **Given** the same setup, **When** a response is returned, **Then** headers, footers, and page
   numbers do not appear mixed into the body elements in a way that changes the reading order.

---

### User Story 3 - Choose and compare engines at startup (Priority: P3)

An operator picks an engine by setting `DOCUPARSE_ENGINE` to a new value for each OCRia engine, can
run two engines on different ports, and can compare all of them with the existing benchmark script.

**Why this priority**: The selection mechanism already exists. This story only extends it and keeps
the comparison workflow working, so it adds the least new value.

**Independent Test**: Start the service with each of the four engine values in turn and check that
`GET /health` reports healthy; run the benchmark script with all four names.

**Acceptance Scenarios**:

1. **Given** `DOCUPARSE_ENGINE` is set to an OCRia engine value, **When** the service starts, **Then**
   only that engine is loaded and `GET /health` returns healthy once it is ready.
2. **Given** `DOCUPARSE_ENGINE` is set to an unknown value, **When** the service starts, **Then** it
   fails to start with a clear message that lists the valid values.
3. **Given** the benchmark script is run with the names of all engines, **When** it finishes, **Then**
   it reports timing and results for each engine on the same documents.

---

### Edge Cases

- The engine's model files are missing or cannot be downloaded at startup: the service reports
  `503 service_not_ready` on `/ocr` and `/health`, with no internal details in the response.
- OCRia-1 is selected on a machine without enough GPU capacity: startup fails or `/health` reports
  not ready, with a message that says the hardware requirement is not met.
- A page produces output that cannot be mapped (for example, a malformed table): that page is
  reported as failed or degraded under the existing per-page rules, and the other pages still return.
- A blank or very low-quality page: the existing `low_quality_page` warning still applies.
- The engine takes longer than the existing processing timeout: the existing `504 processing_timeout`
  applies.
- A table has merged cells (row spans and column spans): spans are preserved in the cell grid.
- Native output includes markup the neutral contract does not allow (HTML, Markdown fences, diagram
  code): none of it is passed through.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST offer two new engines from the OCRia-1 collection, a full-quality one
  (OCRia-1) and a lightweight CPU one (OCRia-nano-1), as selectable choices next to `paddle_vl` and
  `rapidocr`.
- **FR-002**: The engine MUST be selected at startup with `DOCUPARSE_ENGINE`, not per request, and the
  default MUST stay `paddle_vl`.
- **FR-001a**: Both new engines MUST run entirely on the operator's own hardware. The system MUST NOT
  send any document, page image, or extracted content to an external or hosted service when an OCRia
  engine is selected.
- **FR-003**: The system MUST load only the selected engine, and MUST NOT require the dependencies of
  the other engines to be installed in order to run an OCRia engine.
- **FR-004**: Each new engine MUST return the same engine-neutral `/ocr` response as the existing
  engines, with no change to the public contract, error codes, limits, or `/health` behavior. The one
  allowed exception is that an element's position box may be null (FR-007), which relaxes the existing
  contract for engines that give no positions.
- **FR-005**: Text, tables, formulas, and charts recognized by an OCRia engine MUST be mapped into the
  neutral element types, with tables as cell grids with spans, never as HTML or Markdown. OCRia-1
  returns a chart as a table of its data, so it appears under `tables` unless it can be reliably told
  apart from a table; the documentation MUST state this as a limitation of that engine.
- **FR-006**: Reading order MUST start at 1 on each page, and page width and height MUST be reported in
  pixels, as with the other engines.
- **FR-007**: Where an engine does not provide bounding boxes or confidence values, the response MUST
  carry null for them, consistent with the existing contract, and MUST NOT invent them. OCRia-1 MUST
  return null bounding boxes, with no extra layout-detection step added in this feature, and the
  documentation MUST state this as a limitation of that engine.
- **FR-008**: No response MUST contain an engine name, model name, native output format, or native
  error text.
- **FR-009**: An unknown `DOCUPARSE_ENGINE` value MUST stop startup with a message listing the valid
  values.
- **FR-010**: If the selected engine cannot be loaded, the service MUST report `503 service_not_ready`
  and `/health` MUST report not ready.
- **FR-011**: The benchmark script MUST accept the new engine names and compare them with the existing
  ones on the same documents, so the operator can run experiments to decide which of the four engines
  is best. Results MUST be comparable across engines: same input documents, same timing method, and
  the same ground-truth comparison when ground truth is supplied.
- **FR-012**: The documentation MUST describe the new engines in the engines table, including the
  hardware each needs, the languages and output types supported, and the license conditions that apply
  to them.
- **FR-013**: The new engines MUST work with Spanish documents, including scanned ones and ones with
  tables, which stay the primary test material.
- **FR-014**: Tests for the new engines MUST use the existing fake-engine approach for contract tests,
  with opt-in end-to-end tests on real Spanish samples.

### Key Entities *(include if feature involves data)*

- **Engine choice**: the startup setting that picks which engine serves `/ocr`. Valid values are the
  four engines. It has no effect on the request or response shape.
- **Neutral page result**: the engine-independent result for one page (elements, table grids,
  formulas, charts, reading order, size). Each engine produces it from its own native output.
- **Engine profile**: for each engine, what it can extract (text, tables, formulas, charts, layout),
  the hardware it needs, and its license conditions. It is used in the documentation and in the
  comparison.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A client can switch between any two engines by changing only the startup setting, with
  no change to its requests or to how it reads responses (zero client changes).
- **SC-002**: 100% of the existing contract and error tests pass with each new engine's fake
  counterpart, and the real-engine run on the Spanish samples returns a valid response for at least
  95% of them.
- **SC-003**: On the Spanish sample set, a table with merged cells is returned as a correct cell grid
  with spans for at least 90% of the tables with the OCRia-1 engine.
- **SC-004**: On a machine without a GPU, the lightweight engine returns a one-page scanned Spanish
  document in under 10 seconds, and the response contains tables, which the text-only engine cannot do.
- **SC-005**: No response from any new engine contains an engine name, native markup, or native field,
  checked on every sample.
- **SC-005a**: With an OCRia engine selected, processing a document produces zero outbound network
  connections after the model files are in place.
- **SC-006**: An operator can start a new engine and get a healthy `/health` by following the
  documentation alone, in under 15 minutes after the model files are available.

## Assumptions

- The purpose of adding both engines together is to run later experiments that compare all four
  engines; choosing a winner is not part of this feature.
- Both models in the collection are in scope: OCRia-1 (a full vision-language model that produces
  structured Markdown with HTML tables, LaTeX formulas, and chart data) and OCRia-nano-1 (a small
  CPU pipeline). The collection's paper is out of scope.
- OCRia-1 needs a GPU for reasonable speed and is meant for operators who have one. CPU-only
  operators use OCRia-nano-1 instead.
- OCRia-1 gives no layout boxes by itself, so bounding boxes are null for it. An optional layout step
  is out of scope and may be a later feature. The nano pipeline can give blocks with boxes.
- Both models are published under their own licenses, based on a responsible-AI license with
  commercial conditions: free for research and personal use, free for small organizations under a
  stated revenue and funding threshold, and a commercial license required above it or for a product
  that competes with the model's publisher. Operators are responsible for checking that their use
  complies. DocuParse documents this and does not enforce it.
- Hosted or remote use of the models (for example, a vendor's parsing cloud) is out of scope.
- The model files are downloaded or provided by the operator before or at first start. Download
  behavior and storage location follow the existing engines.
- The processing limits (10 MB, 20 pages, 120 s timeout, one document at a time) stay as they are.
- Spanish stays the primary language. The models may support other languages, but they are not
  tested or promised in this feature.
- The project constitution names PaddleOCR-VL-1.6 as the engine. This feature adds engines the same
  way RapidOCR was added: the default stays PaddleOCR-VL-1.6 and the neutral contract is unchanged.
  The plan MUST record this as a justified deviation, or propose a constitution amendment.
