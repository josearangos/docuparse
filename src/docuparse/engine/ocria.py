"""OCRia-1 adapter. The only module that imports `transformers` or `torch`.

The model returns Markdown (HTML tables, LaTeX formulas, chart tables). `map_markdown` turns it into
the neutral page result and is pure, so it is tested without the model.
"""

import logging
import os
import re
from pathlib import Path

from docuparse.engine._html_table import parse_table
from docuparse.engine.base import EnginePage
from docuparse.schemas import Cell, Element, Table

log = logging.getLogger("docuparse.engine")

_FURNITURE = ("page_header", "page_footer", "page_number", "watermark")
_FURNITURE_RE = re.compile(
    r"<(%s)\b[^>]*>.*?</\1>|</?(?:%s)\b[^>]*>" % ("|".join(_FURNITURE), "|".join(_FURNITURE)),
    re.S,
)
_TABLE_RE = re.compile(r"<table\b.*?</table>", re.S | re.I)
_DISPLAY_FORMULA_RE = re.compile(r"\$\$(.+?)\$\$", re.S)
_MERMAID_RE = re.compile(r"```mermaid\s*\n.*?(?:\n```|$)", re.S)
_IMAGE_RE = re.compile(r"!\[[^\]]*\](?:\([^)]*\))?")
_TAGS_RE = re.compile(r"</?(?:u|mark|b|i|em|strong|br|span)\b[^>]*>", re.I)

# One token per block, in document order.
_BLOCK_RE = re.compile(
    "|".join(
        [
            r"(?P<table>%s)" % _TABLE_RE.pattern,
            r"(?P<formula>%s)" % _DISPLAY_FORMULA_RE.pattern,
            r"(?P<mermaid>%s)" % _MERMAID_RE.pattern,
            r"(?P<image>%s)" % _IMAGE_RE.pattern,
        ]
    ),
    re.S | re.I,
)


def _strip_fence(markdown: str) -> str:
    text = markdown.strip()
    if text.startswith("```markdown"):
        text = text[len("```markdown") :].lstrip("\n")
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    return text.strip()


def _clean(text: str) -> str:
    text = _TAGS_RE.sub("", text)
    text = text.replace("**", "").replace("~~", "")
    text = re.sub(r"(?<!\*)\*(?=\S)(.+?)(?<=\S)\*(?!\*)", r"\1", text)
    text = re.sub(r"^\s*\*\s+", "- ", text)
    return " ".join(text.split()).strip()


def _table_text(rows: list[list[Cell]]) -> str:
    return "\n".join(" | ".join(c.text for c in row) for row in rows)


def map_markdown(page_number: int, width: int, height: int, markdown: str) -> EnginePage:
    """Convert one page of OCRia-1 Markdown into the neutral page result."""
    page = EnginePage(page_number=page_number, width=width, height=height)
    text = _FURNITURE_RE.sub("", _strip_fence(markdown or ""))
    order = 0

    def add_text(chunk: str) -> None:
        nonlocal order
        for line in chunk.split("\n"):
            line = _clean(line)
            if line:
                order += 1
                page.elements.append(Element(type="text", bbox=None, reading_order=order, text=line))

    pos = 0
    for m in _BLOCK_RE.finditer(text):
        add_text(text[pos : m.start()])
        pos = m.end()
        order += 1
        if m.group("table") is not None:
            try:
                rows = parse_table(m.group("table"))
            except Exception as exc:  # a malformed table must not fail the page
                log.warning("table parse failed: %s", exc)
                rows = []
            table = Table(bbox=None, reading_order=order, text=_table_text(rows) or None, rows=rows)
            page.tables.append(table)
            page.elements.append(table)
        elif m.group("formula") is not None:
            latex = _DISPLAY_FORMULA_RE.match(m.group("formula")).group(1).strip()
            page.elements.append(Element(type="formula", bbox=None, reading_order=order, text=latex))
        else:
            page.elements.append(
                Element(type="other", bbox=None, reading_order=order, text=m.group(0).strip())
            )
    add_text(text[pos:])
    return page


class OcriaEngine:
    def __init__(self) -> None:
        self._model = None
        self._processor = None
        self._prompt = ""

    def load(self) -> None:
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor

        directory = Path(os.environ.get("DOCUPARSE_OCRIA_MODEL", "models/ocria-1"))
        self._prompt = (directory / "prompt.txt").read_text(encoding="utf-8")
        processor = AutoProcessor.from_pretrained(directory, local_files_only=True)
        model = AutoModelForImageTextToText.from_pretrained(
            directory, local_files_only=True, dtype=torch.bfloat16, device_map="auto"
        )
        self._processor, self._model = processor, model
        self._warm_up()

    def _warm_up(self) -> None:
        from PIL import Image, ImageDraw

        img = Image.new("RGB", (400, 120), "white")
        ImageDraw.Draw(img).text((20, 40), "Hola mundo", fill="black")
        try:
            self._infer(img, max_new_tokens=16)
        except Exception as exc:  # a failed warm-up must not stop the service
            log.warning("warm-up failed: %s", exc)

    def is_ready(self) -> bool:
        return self._model is not None

    def _infer(self, image, max_new_tokens: int | None = None) -> str:
        if max_new_tokens is None:
            max_new_tokens = int(os.environ.get("DOCUPARSE_OCRIA_MAX_TOKENS", "24576"))
        messages = [
            {"role": "system", "content": self._prompt},
            {"role": "user", "content": [{"type": "image"}]},
        ]
        inputs = self._processor.apply_chat_template(
            messages,
            images=[image],
            add_generation_prompt=True,
            enable_thinking=False,
            tokenize=True,
            return_dict=True,
            return_tensors="pt",
        ).to(self._model.device)
        output = self._model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False)
        generated = output[:, inputs["input_ids"].shape[1] :]
        return self._processor.batch_decode(generated, skip_special_tokens=True)[0]

    @staticmethod
    def _render(path: str):
        from PIL import Image

        with open(path, "rb") as f:
            is_pdf = f.read(5).startswith(b"%PDF")
        if not is_pdf:
            return [Image.open(path).convert("RGB")]
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(path)
        return [page.render(scale=300 / 72).to_pil().convert("RGB") for page in pdf]

    @staticmethod
    def _downscale(image, max_pixels: int = 4_100_000):
        w, h = image.size
        if w * h <= max_pixels:
            return image
        k = (max_pixels / (w * h)) ** 0.5
        return image.resize((max(1, int(w * k)), max(1, int(h * k))))

    def parse(self, path: str) -> list[EnginePage]:
        pages: list[EnginePage] = []
        for index, image in enumerate(self._render(path), start=1):
            try:
                image = self._downscale(image)
                markdown = self._infer(image)
                pages.append(map_markdown(index, image.width, image.height, markdown))
            except Exception as exc:  # one bad page must not fail the document
                log.warning("page %s failed: %s", index, exc)
                pages.append(EnginePage(page_number=index, error="engine_failed"))
        return pages
