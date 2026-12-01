"""HTML table to rows of cells with spans. Shared by the engine adapters."""

from html.parser import HTMLParser

from docuparse.schemas import Cell


class _TableParser(HTMLParser):
    """Turns an HTML table into rows of cells with spans."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[Cell]] = []
        self._row: list[Cell] | None = None
        self._cell: dict | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th"):
            a = dict(attrs)
            self._cell = {
                "text": "",
                "row_span": _span(a.get("rowspan")),
                "col_span": _span(a.get("colspan")),
            }

    def handle_data(self, data):
        if self._cell is not None:
            self._cell["text"] += data

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._cell["text"] = " ".join(self._cell["text"].split())
            self._row.append(Cell(**self._cell))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None


def _span(value) -> int:
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return 1


def parse_table(content: str) -> list[list[Cell]]:
    parser = _TableParser()
    parser.feed(content or "")
    return parser.rows
