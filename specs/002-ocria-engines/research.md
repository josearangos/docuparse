# Research: OCRia-1 Engines

Sources: the OCRia-1 and OCRia-nano-1 model cards, both LICENSE files, and the LiteParse repository
and Python README (read 2026-12-01). Items the pages do not state are listed as spikes; nothing below
was run yet.

## R1. How to run OCRia-1 locally

- **Decision**: In process with Transformers (`AutoModelForImageTextToText`, `AutoProcessor`), bfloat16,
  `device_map="auto"`, thinking off, greedy decoding, `max_new_tokens=24576` (override with
  `DOCUPARSE_OCRIA_MAX_TOKENS`). The system message is the model's own `prompt.txt`, unchanged; the
  user message is the page image only. One page per generation.
- **Rationale**: it is the only option where the model runs inside the service, matches the existing
  load-once and warm-up pattern, and needs no second process. The card requires Transformers 5.3 or
  later.
- **Alternatives considered**: a local vLLM server (needs CUDA and a second process, and the spec's
  "loads and runs on the operator's hardware" reads as in process); GGUF builds on llama.cpp or Ollama
  (the only documented macOS route, but a separate server and a different output path; a good follow-up
  if Transformers is too slow on a Mac); the hosted LlamaParse service (rejected in clarification Q1).
- **Spikes**: the card states no VRAM or RAM figure and does not say MPS or CPU work for generation
  (the 10.35 GB bf16 weights are from a summary). First task is to load it on the target machine and
  record memory and seconds per page. The sidebar snippet on the card (different class, no system
  prompt, thinking on) contradicts the quickstart; follow the quickstart.

## R2. How to run OCRia-nano-1 locally

- **Decision**: Use the `liteparse` Python package with `ocr_backend="ocria-nano"`, `extract_blocks=True`,
  and JSON output so tables and boxes come from blocks, not from rendered Markdown. At load time, verify
  the model is installed (`models.list()`) and fail startup if not.
- **Rationale**: the card says nano is not a standalone model; it runs inside LiteParse (about 75 MB,
  CPU, runs locally). The failure check matters because LiteParse silently falls back to Tesseract when
  the nano model is not pulled, which would make a benchmark compare the wrong engine.
- **Alternatives considered**: LiteParse Markdown output only (loses boxes and gives tables as text);
  calling the `lit` CLI (extra process per page).
- **Spikes**: (a) Spanish: the card describes script routing and a Latin recognizer but never names
  Spanish or lists its characters; test accents and `ñ` on `tests/samples` before accepting the engine
  (Principle II). (b) The text-item JSON field names are not documented; read them from a real result.
  (c) Table cells expose `text` and `bbox`; span fields are not documented, so spans may be 1 for nano
  (SC-003 is stated for OCRia-1 only). (d) Python version requirement is not stated. (e) Confirm no
  network use at parse time (the card says "everything runs locally" but gives no guarantee).
  (f) Block `bbox` is `x, y, width, height` in 72-DPI space; scale by dpi/72 to pixels and convert to
  left/top/right/bottom.

## R3. No outbound traffic at run time (FR-001a, SC-005a)

- **Decision**: all downloads happen in `scripts/fetch_models.py` (OCRia-1 weights and `prompt.txt`;
  `models.pull("ocria-nano")`). The engines load with `local_files_only=True` and a fixed local model
  directory, so a missing file fails startup instead of downloading. The check for SC-005a is a test
  that blocks sockets while the engine processes a sample.
- **Rationale**: it turns "local" from a promise into something the code cannot violate by accident.
- **Alternatives considered**: download on first start (convenient, but hides a network call and breaks
  offline machines).

## R4. Mapping OCRia-1 Markdown to the neutral result

- **Decision**: strip the ```` ```markdown ```` fence (the card gives the regex), then split into blocks:
  - HTML `<table>` → `Table` with rows and spans via the shared `parse_table` (moved from
    `paddle_vl.py` unchanged, so all three engines parse tables the same way).
  - `$$ ... $$` display math → `formula` element with the LaTeX in `text`. Inline `$...$` stays in the
    surrounding `text` element.
  - ```` ```mermaid ```` blocks → `other` element with the diagram source in `text`.
  - `![label: description]` → `other` element with the description in `text`.
  - Page furniture (`<page_header>`, `<page_footer>`, `<page_number>`, `<watermark>`) → omitted from
    `elements`, because the service builds the page `text` from every element's text and furniture would
    pollute it; this matches the nano default of removing headers and footers.
  - Everything else → `text` elements, one per paragraph or list item, with emphasis markers
    (`**`, `*`, `~~`, `<u>`, `<mark>`) stripped so the plain text is comparable across engines.
  - `reading_order` counts from 1 in document order, `bbox` and `confidence` are null (FR-007).
  - Page `width` and `height` are the rendered image size in pixels.
- **Open point**: the card says a chart becomes an HTML `<table>`, which looks the same as a real table.
  Without a marker we cannot tell them apart from the output alone. Charts will therefore appear as
  `table` elements for `ocria` and `charts` stays empty unless the spike on `formulas_graficos.png` shows a
  reliable signal (for example an image reference just before the table). Record the result in the
  README as an engine limitation. This is the main risk to FR-005 for charts.
- **Alternatives considered**: keeping Markdown in `text` (leaks native markup, FR-008); a Markdown
  library (a new dependency for a small, fixed set of constructs).

## R5. Mapping OCRia-nano-1 blocks to the neutral result

- **Decision**: blocks of kind `heading`, `paragraph`, `list_item`, `code`, `grid_fallback` → `text`;
  `table` → `Table` from `rows`; `figure` → `other`; `rule` → skipped. Headers and footers stay removed
  (LiteParse default). Boxes are scaled to pixels. `confidence` is null unless the text items expose a
  usable score (spike R2b). Page size is the viewport size times dpi/72.
- **Rationale**: uses the structure LiteParse already computes; no text re-parsing.

## R6. Dependencies and installation

- **Decision**: extras `ocria` (`transformers>=5.3`, `accelerate`, `torch`, `torchvision`, `pypdfium2`)
  and `nano` (`liteparse`); move `paddlepaddle` and `paddleocr[doc-parser]` into a `paddle` extra; keep
  `fast`. PDFs are rendered with `pypdfium2` (already used by `rapid.py`) at 300 DPI, resized to the
  card's roughly 4.1 megapixel budget. The card suggests pymupdf; it is not used.
- **Rationale**: FR-003. `pypdfium2` is already a dependency of another engine, so no new renderer.
- **Alternatives considered**: keep all engines in base dependencies (violates FR-003, multi-GB
  install); one extra for both new engines (nano users would pull torch for no reason).
- **Spike**: torch and transformers versions that work together with Python 3.12 on arm64 macOS.

## R7. Engine selection

- **Decision**: `engine/registry.py` holds `{"paddle_vl", "rapidocr", "ocria", "ocria_nano"}` mapped to
  lazily imported classes. `build_engine(name)` raises a `ValueError` that lists the valid names, which
  stops startup (FR-009). `main._build_engine` and `scripts/benchmark.py` both call it, replacing the
  two copies of the if/else. Default stays `paddle_vl`.
- **Note**: today `main.py` treats any unknown value as `paddle_vl` silently; the registry changes that
  to a startup error, as the spec requires.

## R8. Licenses (FR-012)

- Both models use a license based on AI Pubs Open RAIL-M. Commercial use is restricted above two
  million US dollars of prior-year revenue or total funding, and for a "Competing Service" whatever the
  revenue, except for Research Purposes. A Competing Service is a product that offers document parsing,
  OCR, or extraction and competes with LlamaParse or LlamaCloud.
- Other conditions: attribution (credit, link to the model, copy of the license, note of changes),
  keep notices, share-a-like for the model and derivatives, and outputs may not be used to build a
  derivative of the model except for research. The publisher claims no rights in the output. OCRia-1's
  `ocria_grounding` code is not open source. LiteParse is Apache-2.0 and separate.
- **Consequence**: DocuParse is itself a document-parsing API. For a personal or research experiment
  this is fine; before any commercial deployment the operator must check the "Competing Service"
  clause with counsel or the publisher (contact is in the license). The README gets a short notice and
  links to both licenses. The plan does not try to enforce any of this in code.
- Not stated in either license: any explicit rule for self-hosted internal use beyond the Research
  Purposes definition.

## R2 spike results (T018, 2026-12-02, Apple M2 Pro, 16 GB, CPU)

- Python 3.12.11, `liteparse` 2.21.5. Model package `ocria-nano@1.0.0`, 75 MB, installed in
  `~/.cache/liteparse/models/ocria-nano`. API: `from liteparse import models; models.pull("ocria-nano")`
  (`models` is a submodule; `import liteparse` alone does not expose it).
- `LiteParse(ocr_backend="ocria-nano", extract_blocks=True)` returns objects: `page.width`, `page.height`,
  `page.blocks[]` (`kind`, `text`, `rows`, `lines`, `bbox{x,y,width,height}`), `page.text_items[]` with `confidence`.
  Blocks themselves carry no confidence.
- Table blocks appear as kind `merged_table` (not in the documented list). Cells have `text` and `bbox`,
  **no row or column spans**. A synthetic merged-cell image came back as a one-cell header row and lost
  the rowspan column text.
- Units: PDF pages are in points; images are reported at pixels * 72/150.
- Time per page: 0.07 s to 0.4 s for images and the scanned PDF; 3.6 s for the first parse (informe.pdf).
- Offline: parsing `factura.png` succeeds with network denied by `sandbox-exec`.
- Spanish: `ñ` and most accents survive. Misses on `factura.png`: `Medellín` read as `Medellin`,
  `N°` read as `N`. `Medellín` is correct in `informe.pdf`.
- Chart in `formulas_graficos.png` comes back as a mostly empty table of axis labels.
