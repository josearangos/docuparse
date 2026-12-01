from docuparse.engine.ocria import map_markdown

TABLE = (
    "<table><tr><th colspan=\"2\">Concepto</th><th>Total</th></tr>"
    "<tr><td rowspan=\"2\">Servicio</td><td>Mes</td><td>$1.250</td></tr>"
    "<tr><td>Año</td><td>$15.000</td></tr></table>"
)

SAMPLE = f"""```markdown
<page_header>Acme S.A.</page_header>

# Factura **N° 001**

Señor Muñoz, Medellín. ~~viejo~~ <u>subrayado</u> <mark class="x">marca</mark> con $a$ en línea.

- primer ítem
* segundo ítem

{TABLE}

$$ x^2 + y^2 $$

```mermaid
graph TD; A-->B
```

![logo: Acme]

<watermark>BORRADOR</watermark>
<page_footer>Pie</page_footer>
<page_number>1</page_number>
```"""


def test_mapping():
    page = map_markdown(1, 800, 1000, SAMPLE)
    types = [e.type for e in page.elements]
    assert types == ["text", "text", "text", "text", "table", "formula", "other", "other"]
    assert [e.reading_order for e in page.elements] == list(range(1, len(page.elements) + 1))
    assert all(e.bbox is None and e.confidence is None for e in page.elements)
    assert len(page.tables) == 1
    rows = page.tables[0].rows
    assert rows[0][0].col_span == 2 and rows[1][0].row_span == 2
    assert [e for e in page.elements if e.type == "formula"][0].text == "x^2 + y^2"
    assert len([e for e in page.elements if e.type == "other"]) == 2
    joined = " ".join(e.text or "" for e in page.elements if e.type == "text")
    assert "Muñoz" in joined and "Medellín" in joined and "$a$" in joined
    for bad in ("**", "<table", "<u>", "<mark", "```", "~~", "Acme S.A.", "BORRADOR", "Pie"):
        assert bad not in " ".join(e.text or "" for e in page.elements if e.type in ("text", "formula")), bad
    assert page.width == 800 and page.height == 1000


def test_malformed_table_does_not_raise():
    page = map_markdown(1, 10, 10, "<table><tr><td>a</td><tr><td colspan='x'>b</table>")
    assert page.tables


def test_empty_output():
    assert map_markdown(1, 10, 10, "").elements == []
