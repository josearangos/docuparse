from types import SimpleNamespace as NS

import pytest

from docuparse.engine.ocria_nano import map_blocks


def box(x=72, y=72, width=36, height=18):
    return NS(x=x, y=y, width=width, height=height)


def block(kind, text=None, rows=None, lines=None, header=None):
    return NS(kind=kind, text=text, rows=rows, lines=lines, header=header, bbox=box())


def test_mapping():
    cell = lambda t: NS(text=t, bbox=None)
    page = NS(
        width=595.2,
        height=768.0,
        blocks=[
            block("heading", "Factura"),
            block("paragraph", "Señor Muñoz, Bogotá"),
            block("rule"),
            block("list_item", "ítem"),
            block("code", lines=["a = 1", "b = 2"]),
            block("grid_fallback", lines=["x  y"]),
            block("merged_table", rows=[[cell("Café"), cell("10")], [cell(""), cell("20")]]),
            block("figure"),
        ],
    )
    result = map_blocks(1, page, 150)
    assert (result.width, result.height) == (1240, 1600)
    assert [e.type for e in result.elements] == ["text"] * 5 + ["table", "other"]
    assert [e.reading_order for e in result.elements] == list(range(1, 8))
    assert all(e.confidence is None for e in result.elements)
    b = result.elements[0].bbox
    assert (b.left, b.top, b.right, b.bottom) == pytest.approx((150, 150, 225, 187.5))
    assert [[c.text for c in r] for r in result.tables[0].rows] == [["Café", "10"], ["", "20"]]
    assert result.elements[1].text == "Señor Muñoz, Bogotá"


def test_page_without_blocks():
    assert map_blocks(1, NS(width=72, height=72, blocks=None), 72).elements == []
