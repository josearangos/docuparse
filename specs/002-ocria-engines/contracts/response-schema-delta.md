# Contract delta: `bbox` is nullable

Change to `specs/001-document-ocr-api/contracts/openapi.yaml`, schema `Element` (and so `Table`).

```yaml
    Element:
      type: object
      required: [type, bbox, reading_order, text, confidence]
      properties:
        type: { type: string, enum: [text, table, formula, chart, other] }
        bbox:
          nullable: true
          allOf:
            - $ref: '#/components/schemas/BoundingBox'
        reading_order: { type: integer, minimum: 1 }
        text: { type: string, nullable: true }
        confidence: { type: number, minimum: 0, maximum: 1, nullable: true }
```

- `bbox` stays a required key. It is `null` when the engine gives no position, and an object with
  `left`, `top`, `right`, `bottom` in pixels otherwise.
- Which engines give a box: `paddle_vl`, `rapidocr` and `ocria_nano` always; `ocria` never. Clients must
  not infer anything else from a null box.
- Code change: `Element.bbox: BoundingBox | None` in `src/docuparse/schemas.py`. The service does not
  read `bbox`, so nothing else changes.
- Client impact: readers that draw or crop by box need one null check. Nothing else in the response
  changes, and requests are unchanged.
- Tests: contract test with an engine that returns null boxes validates the response against this
  schema; existing tests keep passing.
- Update `specs/001-document-ocr-api/data-model.md` (Element table) and the Postman collection
  description when this is implemented.
