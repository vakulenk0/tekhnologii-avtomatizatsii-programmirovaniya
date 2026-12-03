#!/usr/bin/env python3
"""Собрать готовые отчёты ЛР и экспортировать остальные Markdown-файлы в DOCX.

Поддерживаются заголовки, абзацы, цитаты, списки, таблицы, блоки кода,
выделение и ссылки в виде читаемого текста. В готовых отчётах снимки и оформление сохраняются без изменений.
Структура OOXML: https://learn.microsoft.com/en-us/office/open-xml/word/structure-of-a-wordprocessingml-document
"""

import argparse
import io
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
PACKAGE_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CONTENT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
ET.register_namespace("w", WORD_NS)
CONTENT_WIDTH = 9638  # A4 11906; margins 1134 on either side.
HEADER = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})([^\n]*)$")
ITEM = re.compile(r"^(\s*)([-+*]|\d+[.)])\s+(.+)$")
HORIZONTAL = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
UNSAFE_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
INLINE = re.compile(
    r"(?P<code>`[^`]+`)"
    r"|(?P<link>!?\[[^\]\n]+\]\([^)\n]+\))"
    r"|(?P<strong>\*\*[^\n]+?\*\*|__[^\n]+?__)"
    r"|(?P<em>\*[^*\n]+\*|(?<!\w)_[^_\n]+_(?!\w))"
)


def w(name):
    return f"{{{WORD_NS}}}{name}"


def add(parent, tag, **attrs):
    return ET.SubElement(parent, w(tag), {w(k): str(v) for k, v in attrs.items()})


def xml(element):
    return ET.tostring(element, encoding="utf-8", xml_declaration=True)


def write_run(parent, text, *, bold=False, italic=False, code=False, link=False):
    if not text:
        return
    run = add(parent, "r")
    if bold or italic or code or link:
        props = add(run, "rPr")
        if code:
            add(props, "rFonts", ascii="Consolas", hAnsi="Consolas")
        if bold:
            add(props, "b")
        if italic:
            add(props, "i")
        if code or link:
            add(props, "color", val="00517B" if link else "374151")
    for index, part in enumerate(UNSAFE_XML.sub("", text).split("\t")):
        if index:
            add(run, "tab")
        if part:
            value = add(run, "t")
            value.set(XML_SPACE, "preserve")
            value.text = part


def inline(parent, text, *, bold=False, italic=False):
    cursor = 0
    for match in INLINE.finditer(text):
        write_run(parent, text[cursor : match.start()], bold=bold, italic=italic)
        token = match.group()
        if match.lastgroup == "code":
            write_run(parent, token[1:-1], bold=bold, italic=italic, code=True)
        elif match.lastgroup == "strong":
            inline(parent, token[2:-2], bold=True, italic=italic)
        elif match.lastgroup == "em":
            inline(parent, token[1:-1], bold=bold, italic=True)
        else:
            image = token.startswith("!")
            label, target = token[2 if image else 1 : -1].split("](", maxsplit=1)
            if image:
                label = "Иллюстрация: " + label
            write_run(parent, label, bold=bold, italic=italic, link=True)
            write_run(parent, f" ({target})", bold=bold, italic=italic)
        cursor = match.end()
    write_run(parent, text[cursor:], bold=bold, italic=italic)


def paragraph(parent, text, *, style="Normal", prefix=None, level=0, bold=False):
    element = add(parent, "p")
    props = add(element, "pPr")
    add(props, "pStyle", val=style)
    if prefix is not None:
        left = 380 + 300 * level
        add(add(props, "tabs"), "tab", val="left", pos=left)
        add(props, "ind", left=left, hanging=300)
        write_run(element, prefix + "\t")
    if style == "Code":
        write_run(element, text or " ", code=True)
    else:
        inline(element, text, bold=bold)
    return element


def style_part():
    styles = ET.Element(w("styles"))
    normal = add(styles, "style", type="paragraph", default="1", styleId="Normal")
    add(normal, "name", val="Normal")
    add(normal, "qFormat")
    add(add(normal, "pPr"), "spacing", after=130, line=288, lineRule="auto")
    rp = add(normal, "rPr")
    add(rp, "rFonts", ascii="Calibri", hAnsi="Calibri", cs="Calibri")
    add(rp, "sz", val=22)
    add(rp, "lang", val="ru-RU")

    for i, size in enumerate((36, 29, 25, 23, 22, 22), start=1):
        style = add(styles, "style", type="paragraph", styleId=f"Heading{i}")
        add(style, "name", val=f"heading {i}")
        add(style, "basedOn", val="Normal")
        add(style, "next", val="Normal")
        add(style, "qFormat")
        pp = add(style, "pPr")
        add(pp, "keepNext")
        add(pp, "keepLines")
        add(pp, "spacing", before=220, after=100)
        add(pp, "outlineLvl", val=i - 1)
        rp = add(style, "rPr")
        add(rp, "b")
        add(rp, "color", val="143A52")
        add(rp, "sz", val=size)

    for style_id in ("ListItem", "Quote", "Code", "TableBody"):
        style = add(styles, "style", type="paragraph", styleId=style_id)
        add(style, "name", val=style_id)
        add(style, "basedOn", val="Normal")
        pp = add(style, "pPr")
        add(pp, "spacing", after=65 if style_id != "Code" else 0, line=260, lineRule="auto")
        if style_id == "Quote":
            add(pp, "ind", left=390)
        if style_id in ("Quote", "Code", "TableBody"):
            rp = add(style, "rPr")
            if style_id == "Quote":
                add(rp, "i")
            add(rp, "sz", val=18 if style_id == "Code" else 20)
    return styles


def cells(line):
    line = line.strip().removeprefix("|").removesuffix("|")
    return [value.strip().replace(r"\|", "|") for value in re.split(r"(?<!\\)\|", line)]


def is_table(lines, i):
    if i + 1 == len(lines) or "|" not in lines[i]:
        return False
    header = cells(lines[i])
    separator = cells(lines[i + 1])
    return (
        len(header) > 1
        and len(header) == len(separator)
        and all(re.fullmatch(r":?-{3,}:?", cell) for cell in separator)
    )


def table(parent, rows):
    columns = len(rows[0])
    # Give long description columns space, but retain minimum width for scores.
    weights = [max(10, min(70, max(len(row[i]) for row in rows))) for i in range(columns)]
    floor = min(740, CONTENT_WIDTH // columns)
    widths = [floor + (CONTENT_WIDTH - columns * floor) * n // sum(weights) for n in weights]
    widths[-1] += CONTENT_WIDTH - sum(widths)
    tb = add(parent, "tbl")
    props = add(tb, "tblPr")
    add(props, "tblW", w=CONTENT_WIDTH, type="dxa")
    borders = add(props, "tblBorders")
    for border in ("top", "left", "bottom", "right", "insideH", "insideV"):
        add(borders, border, val="single", sz=4, color="B7C7D2")
    add(props, "tblLayout", type="fixed")
    margins = add(props, "tblCellMar")
    for side in ("top", "left", "bottom", "right"):
        add(margins, side, w=75, type="dxa")
    grid = add(tb, "tblGrid")
    for width in widths:
        add(grid, "gridCol", w=width)
    for row_number, row in enumerate(rows):
        tr = add(tb, "tr")
        trp = add(tr, "trPr")
        add(trp, "cantSplit")
        if row_number == 0:
            add(trp, "tblHeader")
        for value, width in zip(row, widths):
            tc = add(tr, "tc")
            tcp = add(tc, "tcPr")
            add(tcp, "tcW", w=width, type="dxa")
            if row_number == 0:
                add(tcp, "shd", val="clear", fill="DCE8F3")
            paragraph(tc, value, style="TableBody", bold=row_number == 0)


def document(markdown):
    root = ET.Element(w("document"))
    body = add(root, "body")
    lines = markdown.splitlines()

    def starts_block(j):
        line = lines[j]
        return (
            not line.strip() or HEADER.match(line) or FENCE.match(line)
            or ITEM.match(line) or HORIZONTAL.match(line)
            or line.lstrip().startswith(">") or is_table(lines, j)
        )

    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        heading = HEADER.match(line)
        fence = FENCE.match(line)
        item = ITEM.match(line)
        if heading:
            paragraph(body, heading[2], style=f"Heading{len(heading[1])}")
        elif fence:
            delim = fence[1][0]
            closing = re.compile(rf"^\s{{0,3}}{delim}{{{len(fence[1])},}}\s*$")
            i += 1
            while i < len(lines) and not closing.match(lines[i]):
                paragraph(body, lines[i], style="Code")
                i += 1
        elif HORIZONTAL.match(line):
            paragraph(body, "")
        elif is_table(lines, i):
            header = cells(line)
            rows = [header]
            i += 2
            while i < len(lines) and "|" in lines[i] and len(cells(lines[i])) == len(header):
                rows.append(cells(lines[i]))
                i += 1
            table(body, rows)
            continue
        elif item:
            indent = len(item[1].expandtabs(4)) // 2
            prefix = "•" if item[2] in "-+*" else item[2]
            paragraph(body, item[3], style="ListItem", prefix=prefix, level=min(indent, 8))
        elif line.lstrip().startswith(">"):
            paragraph(body, line.lstrip()[1:].strip(), style="Quote")
        else:
            block = [line.strip()]
            while i + 1 < len(lines) and not starts_block(i + 1):
                i += 1
                block.append(lines[i].strip())
            paragraph(body, " ".join(block))
        i += 1

    section = add(body, "sectPr")
    add(section, "pgSz", w=11906, h=16838)
    add(section, "pgMar", top=1134, right=1134, bottom=1134, left=1134, header=568, footer=568, gutter=0)
    return root


def relationships(kind, target):
    part = ET.Element("Relationships", xmlns=PACKAGE_NS)
    ET.SubElement(part, "Relationship", Id="rId1", Type=f"{REL_NS}/{kind}", Target=target)
    return part


def content_types():
    types = ET.Element("Types", xmlns=CONTENT_NS)
    ET.SubElement(types, "Default", Extension="rels", ContentType="application/vnd.openxmlformats-package.relationships+xml")
    ET.SubElement(types, "Default", Extension="xml", ContentType="application/xml")
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml"
    ET.SubElement(types, "Override", PartName="/word/document.xml", ContentType=f"{mime}.document.main+xml")
    ET.SubElement(types, "Override", PartName="/word/styles.xml", ContentType=f"{mime}.styles+xml")
    return types


def verify_docx(source):
    with ZipFile(source) as package:
        bad = package.testzip()
        if bad is not None:
            raise ValueError(f"CRC check failed: {bad}")
        main = ET.fromstring(package.read("word/document.xml"))
        if main.tag != w("document") or not any((node.text or "").strip() for node in main.iter(w("t"))):
            raise ValueError("DOCX не содержит текста документа")


def create_docx(markdown):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as package:
        for name, content in {
            "[Content_Types].xml": content_types(),
            "_rels/.rels": relationships("officeDocument", "word/document.xml"),
            "word/document.xml": document(markdown),
            "word/styles.xml": style_part(),
            "word/_rels/document.xml.rels": relationships("styles", "styles.xml"),
        }.items():
            package.writestr(name, xml(content))
    verify_docx(buffer)
    return buffer.getvalue()


def candidate_files(with_talk):
    files = [(f"LAB{i}/REPORT.docx", f"ЛР{i:02}_Отчёт.docx") for i in range(1, 8)]
    files += [
        ("PRACTICE/REPORT.md", "ПР_Отчёт.docx"),
        ("MODEL_CHECKING/REPORT.md", "Model_Checking_Индивидуальный_отчёт.docx"),
    ]
    if with_talk:
        files += [
            ("MODEL_CHECKING/TALK.md", "Model_Checking_Доклад.docx"),
            ("MODEL_CHECKING/SPEAKER_NOTES.md", "Model_Checking_Заметки_к_выступлению.docx"),
        ]
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path, help="папка для DOCX")
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[1], help="корень LABS")
    parser.add_argument("--with-talk", action="store_true", help="также экспортировать доклад и заметки")
    parser.add_argument("--overwrite", action="store_true", help="явно разрешить замену существующих DOCX")
    args = parser.parse_args()
    files = [(args.source_root / src, args.output_dir / dst) for src, dst in candidate_files(args.with_talk)]

    missing = [str(src) for src, _ in files if not src.is_file()]
    if missing:
        parser.error("не найдены источники: " + ", ".join(missing))
    if not args.overwrite:
        existing = [str(dst) for _, dst in files if dst.exists()]
        if existing:
            parser.error("уже существуют (для замены используйте --overwrite): " + ", ".join(existing))

    prepared = []
    for src, dst in files:
        if src.suffix == ".docx":
            content = src.read_bytes()
            verify_docx(io.BytesIO(content))
        else:
            content = create_docx(src.read_text(encoding="utf-8-sig"))
        prepared.append((dst, content))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for dst, content in prepared:
        with NamedTemporaryFile(dir=args.output_dir, suffix=".docx", delete=False) as temp:
            tmp = Path(temp.name)
            try:
                temp.write(content)
                temp.close()
                verify_docx(tmp)
                if args.overwrite:
                    tmp.replace(dst)
                else:
                    # Atomic no-clobber link if another process creates this file meanwhile.
                    dst.hardlink_to(tmp)
            finally:
                tmp.unlink(missing_ok=True)
        print(f"OK DOCX: {dst.resolve()}")


if __name__ == "__main__":
    main()
