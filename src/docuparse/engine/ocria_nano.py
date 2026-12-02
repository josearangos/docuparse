"""OCRia-nano-1 adapter (CPU), run through LiteParse. The only module that imports `liteparse`.

`map_blocks` turns one parsed page into the neutral result and is pure, so it is tested without
the model. Table cells carry no spans in LiteParse output, so every span is 1.
"""

import logging
import os
import tempfile

from docuparse.engine.base import EnginePage
from docuparse.schemas import BoundingBox, Cell, Element, Table

log = logging.getLogger("docuparse.engine")

MODEL = "ocria-nano"
DPI = 150  # pixel space reported for PDF pages


def _bbox(box, scale: float) -> BoundingBox | None:
    if box is None:
        return None
    return BoundingBox(
        left=box.x * scale,
        top=box.y * scale,
        right=(box.x + box.width) * scale,
        bottom=(box.y + box.height) * scale,
    )


def map_blocks(page_number: int, page, dpi: float) -> EnginePage:
    """Convert one LiteParse page (boxes in 72-DPI units) into the neutral page result."""
    scale = dpi / 72
    result = EnginePage(
        page_number=page_number,
        width=round(page.width * scale),
        height=round(page.height * scale),
    )
    for block in getattr(page, "blocks", None) or []:
        kind = block.kind
        if kind == "rule":
            continue
        order = len(result.elements) + 1
        bbox = _bbox(block.bbox, scale)
        rows = getattr(block, "rows", None)
        if kind.endswith("table") and rows:
            header = getattr(block, "header", None)
            all_rows = ([header] if header else []) + list(rows)
            cells = [[Cell(text=c.text or "") for c in row] for row in all_rows]
            text = "\n".join(" | ".join(c.text for c in row) for row in cells)
            table = Table(bbox=bbox, reading_order=order, text=text, rows=cells)
            result.tables.append(table)
            result.elements.append(table)
            continue
        if kind == "figure":
            result.elements.append(
                Element(type="other", bbox=bbox, reading_order=order, text=block.text or None)
            )
            continue
        text = block.text or "\n".join(getattr(block, "lines", None) or [])
        if text.strip():
            result.elements.append(
                Element(type="text", bbox=bbox, reading_order=order, text=text)
            )
    return result


class OcriaNanoEngine:
    def __init__(self) -> None:
        self._parser = None

    def load(self) -> None:
        from liteparse import LiteParse, models

        # without this check LiteParse silently falls back to Tesseract
        if not any(m.name == MODEL and m.complete for m in models.list()):
            raise FileNotFoundError("the OCR model package is not installed")
        parser = LiteParse(
            ocr_backend=MODEL,
            extract_blocks=True,
            continue_on_page_error=True,
            ocr_failure_fatal=True,
            quiet=True,
        )
        self._warm_up(parser)
        self._parser = parser

    @staticmethod
    def _warm_up(parser) -> None:
        from PIL import Image, ImageDraw

        img = Image.new("RGB", (400, 120), "white")
        ImageDraw.Draw(img).text((20, 40), "Hola mundo", fill="black")
        fd, path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        try:
            img.save(path)
            parser.parse(path)
        except Exception as exc:  # a failed warm-up must not stop the service
            log.warning("warm-up failed: %s", exc)
        finally:
            os.remove(path)

    def is_ready(self) -> bool:
        return self._parser is not None

    @staticmethod
    def _image_width(path: str) -> int | None:
        """Pixel width for image inputs, None for PDFs."""
        from PIL import Image

        with open(path, "rb") as f:
            if f.read(5).startswith(b"%PDF"):
                return None
        with Image.open(path) as img:
            return img.width

    def parse(self, path: str) -> list[EnginePage]:
        width = self._image_width(path)
        parsed = self._parser.parse(path)
        pages: dict[int, EnginePage] = {}
        for page in parsed.pages:
            number = page.page_num
            try:
                dpi = width * 72 / page.width if width else DPI
                pages[number] = map_blocks(number, page, dpi)
            except Exception as exc:  # one bad page must not fail the document
                log.warning("page %s mapping failed: %s", number, exc)
                pages[number] = EnginePage(page_number=number, error="engine_failed")
        for failed in parsed.page_errors:
            number = failed.page_num
            pages[number] = EnginePage(page_number=number, error="engine_failed")
        return [pages[n] for n in sorted(pages)]
