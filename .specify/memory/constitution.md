<!--
Sync Impact Report
- Version change: 1.0.0 → 1.1.0 (MINOR: principles materially expanded; no principle removed)
- Modified principles:
  - I. "PaddleOCR-VL-1.6 as the Document AI Engine" → "PaddleOCR-VL-1.6 as the Default Document AI Engine"
  - III. "Model Isolation Behind the Processing Layer" → "Engine Isolation Behind the Processing Layer"
  - V. Defined Processing Flow (flow now names the selected engine)
- Unchanged principles: II. Spanish First, IV. Structured JSON Output
- Modified sections: Technical Constraints (contract-change rule), Development Workflow (leakage check)
- Added sections: none
- Removed sections: none
- Deferred items: none
- Rationale: specs/002-ocria-engines adds the ocria and ocria_nano engines so four engines can be
  compared; amendment approved by the user on 2026-12-01.
- Follow-up: Principle IV still names PaddleOCR's native output and requires text, tables, formulas,
  charts and layout from every successful document; engines with narrower output (rapidocr, ocria_nano)
  are covered by the nullable and empty fields of the neutral schema. Review wording in a later amendment.
-->
# DocuParse Constitution

## Core Principles

### I. PaddleOCR-VL-1.6 as the Default Document AI Engine
**PaddleOCR-VL-1.6** (0.9B parameters) is the default engine of DocuParse and the reference for
document parsing and structured information extraction. The service MUST handle more than plain text
OCR: text, tables, formulas, charts and other visual elements, and complex document layouts.

Other engines (RapidOCR, OCRia-1, OCRia-nano-1) MAY be selectable at startup through
`DOCUPARSE_ENGINE`, provided each returns the same engine-neutral contract. When `DOCUPARSE_ENGINE` is
not set, the service MUST use PaddleOCR-VL-1.6.

Rationale: the project requires structured document understanding, not only text recognition, and
needs to compare engines without changing clients.

### II. Spanish First
Spanish (`es`) is the primary and required language of the initial version. Design, optimization,
and testing MUST target Spanish documents, including Colombian invoices, contracts, financial and
administrative documents, business reports, scanned Spanish documents, and documents with Spanish
tables. Equal coverage of other languages MUST NOT be pursued in the initial version.

Rationale: focusing on one language yields better quality for the intended users.

### III. Engine Isolation Behind the Processing Layer
Every engine MUST remain isolated behind the Document Processing Service, and each engine library MUST
be imported only inside its own adapter. The REST API MUST NOT expose engine-specific details (engine
or model names, native output formats, parameters, errors) to API consumers. The public API contract
MUST be expressible without reference to any underlying engine.

Rationale: engines must be replaceable, upgradable and comparable without changing the public API
contract.

### IV. Structured JSON Output
Every successfully processed document MUST yield structured JSON representing the extracted Spanish
text, tables, formulas, charts, and document layout. The JSON schema is part of the public API
contract and MUST be defined independently of PaddleOCR's native output.

### V. Defined Processing Flow
The processing flow MUST be: PDF / Image → FastAPI → Document Processing Service → selected engine
(PaddleOCR-VL-1.6 by default) → Structured JSON. API handlers MUST NOT call an engine directly; all
engine access goes through the Document Processing Service.

## Technical Constraints

- Inputs: PDF and image files.
- API: REST, implemented with FastAPI.
- Tests and sample documents MUST primarily use Spanish-language documents, including scanned ones
  and ones containing tables.
- Engine replacement, addition or upgrade MUST NOT require changes to the public API contract, except
  for backward-compatible relaxations (for example a nullable field). Each such relaxation MUST be
  recorded in a contract delta in the feature's `contracts/` folder and in the OpenAPI document.

## Development Workflow

- Specs, plans, and tasks MUST be checked against the principles above.
- Changes to the public API or JSON schema MUST be reviewed for leakage of engine-specific details
  (names, native formats, native fields) of any engine.
- Any proposal that departs from a principle MUST document the justification in the plan.

## Governance

This constitution supersedes other project practices. Amendments MUST be made by editing this file
with a documented rationale, and MUST update the version according to semantic versioning: MAJOR for
backward-incompatible removals or redefinitions of principles, MINOR for new or materially expanded
principles or sections, PATCH for clarifications and wording fixes. All plans and reviews MUST
verify compliance with the principles; deviations MUST be justified in writing.

**Version**: 1.1.0 | **Ratified**: 2026-10-05 | **Last Amended**: 2026-12-01
