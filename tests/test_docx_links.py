"""Word hyperlinks should survive conversion in their original position."""

import pytest

from format_converter import cli

docx = pytest.importorskip("docx")
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT


def add_link(paragraph, *labels, url=None, anchor=None, missing=False):
    link = OxmlElement("w:hyperlink")
    if url:
        link.set(qn("r:id"), paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True))
    if missing:
        link.set(qn("r:id"), "rIdMissing")
    if anchor:
        link.set(qn("w:anchor"), anchor)
    for label in labels:
        link.append(paragraph.add_run(label)._r)
    paragraph._p.append(link)


def convert(tmp_path, doc):
    source = tmp_path / "source.docx"
    doc.save(source)
    assert cli.main(["convert", str(source), "--to", "md"]) == 0
    return source.with_suffix(".md").read_text(encoding="utf-8").strip()


def test_markdown_word_round_trip_preserves_links_and_surrounding_format(tmp_path):
    source = tmp_path / "a.md"
    text = "请看 **新版** [教程](https://example.org/guide) 和 [示例](https://example.org/demo)。"
    source.write_text(text, encoding="utf-8")
    assert cli.main(["convert", str(source), "--to", "docx"]) == 0
    # The Word writer inserts the source file name as a separate title.
    back = tmp_path / "back.md"
    assert cli.main(["convert", str(source.with_suffix(".docx")), "--to", "md", "-o", str(back)]) == 0
    assert text in back.read_text(encoding="utf-8").splitlines()


def test_split_label_and_fragment_form_a_single_link(tmp_path):
    doc = docx.Document()
    add_link(doc.add_paragraph(), "使用", "说明[一]", url="https://example.org/a (b)", anchor="top")
    assert convert(tmp_path, doc) == r"[使用说明\[一\]](https://example.org/a%20%28b%29#top)"


def test_heading_keeps_literal_markers_in_the_label(tmp_path):
    doc = docx.Document()
    p = doc.add_heading("", level=2)
    p.add_run("查看 ").bold = True
    add_link(p, "**示例**", url="https://example.org")
    assert convert(tmp_path, doc) == r"## 查看 [\*\*示例\*\*](https://example.org)"


def test_bookmark_and_missing_relationship_keep_visible_text(tmp_path):
    doc = docx.Document()
    p = doc.add_paragraph("参见")
    add_link(p, "目录", anchor="toc")
    p.add_run("和")
    add_link(p, "附录", missing=True)
    assert convert(tmp_path, doc) == "参见[目录](#toc)和附录"


def test_link_next_to_inline_code_and_link_in_table(tmp_path):
    doc = docx.Document()
    p = doc.add_paragraph()
    p.add_run("GET").font.name = "Consolas"
    add_link(p, "说明", url="https://example.org/doc")
    table = doc.add_table(rows=2, cols=1)
    table.cell(0, 0).text = "链接"
    add_link(table.cell(1, 0).paragraphs[0], "甲|乙", url="https://example.org")
    md = convert(tmp_path, doc)
    assert "`GET`[说明](https://example.org/doc)" in md
    assert r"| [甲\|乙](https://example.org) |" in md
