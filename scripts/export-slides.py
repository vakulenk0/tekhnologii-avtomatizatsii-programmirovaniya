#!/usr/bin/env python3
"""Экспорт простого Markdown (# название, ## слайды) в PowerPoint 16:9."""

from __future__ import annotations

import argparse
import re
import textwrap
from dataclasses import dataclass
from pathlib import Path

FONT = "Arial"
CANVAS_W, CANVAS_H = 13 + 1 / 3, 7.5
NAVY = "11213A"
INK = "172B46"
TEXT = "243B55"
MUTED = "496480"
AQUA = "48D5CC"
TEAL = "087D77"
PALE = "F0F5F9"
WHITE = "FFFFFF"
LINE = "CEDCE8"


@dataclass(frozen=True)
class TextItem:
    text: str
    bullet: bool


@dataclass
class Slide:
    title: str
    items: list[TextItem]


def clean_inline(text: str) -> str:
    # Keep URL data if a reference has a different visible label.
    text = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)",
                  lambda m: m[1] if m[1] == m[2] else f"{m[1]} — {m[2]}", text)
    text = re.sub(r"<(https?://[^>]+)>", r"\1", text)
    text = re.sub(r"`([^`]+)`|\*\*(.+?)\*\*|__(.+?)__",
                  lambda m: next(part for part in m.groups() if part is not None), text)
    return text.strip()


def read_slides(source: Path) -> list[Slide]:
    data = re.sub(r"<!--.*?-->", "", source.read_text(encoding="utf-8-sig"), flags=re.S)
    slides = []
    for line_number, raw in enumerate(data.splitlines(), start=1):
        line = raw.strip()
        if not line or re.fullmatch(r"[-*_]{3,}", line):
            continue
        if line.startswith("# "):
            if slides:
                raise ValueError(f"строка {line_number}: второй заголовок первого уровня")
            slides.append(Slide(clean_inline(line[2:]), []))
        elif line.startswith("## "):
            if not slides:
                raise ValueError(f"строка {line_number}: нужен заголовок первого уровня")
            slides.append(Slide(clean_inline(line[3:]), []))
        elif not slides:
            raise ValueError(f"строка {line_number}: файл должен начинаться с заголовка первого уровня")
        else:
            marker = re.match(r"(?:[-*+]\s+|\d+[.)]\s+)", line)
            body = clean_inline(line[marker.end():] if marker else line.removeprefix("> "))
            if body:
                slides[-1].items.append(TextItem(body, marker is not None))
    if len(slides) < 2 or any(not slide.title for slide in slides):
        raise ValueError("нужны непустой заголовок и хотя бы один раздел второго уровня")
    return slides


def wrapping_count(text: str, inches: float, size: float) -> int:
    # Conservative estimate for Arial with mixed Cyrillic/Latin prose.
    columns = max(12, int(inches * 72 / (size * 0.60)))
    return len(textwrap.wrap(text, width=columns)) or 1


def item_heights(items: list[TextItem], width: float, pt: int) -> list[float]:
    return [0.09 + wrapping_count(item.text, width, pt) * pt * 1.22 / 72 for item in items]


def export(slides: list[Slide], destination: Path) -> None:
    try:
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
        from pptx.util import Inches, Pt
    except ImportError as exc:
        raise ValueError("установите зависимость: python -m pip install python-pptx==1.0.2") from exc

    def color(value: str):
        return RGBColor.from_string(value)

    def add_block(slide, x, y, w, h, fill, kind=MSO_SHAPE.RECTANGLE):
        shape = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
        shape.fill.solid()
        shape.fill.fore_color.rgb = color(fill)
        shape.line.fill.background()
        return shape

    def textbox(slide, text, x, y, w, h, pt, tone, *, bold=False, align=PP_ALIGN.LEFT):
        shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        frame = shape.text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = Pt(0)
        frame.margin_top = frame.margin_bottom = Pt(0)
        frame.vertical_anchor = MSO_ANCHOR.TOP
        p = frame.paragraphs[0]
        p.text = text
        p.alignment = align
        p.line_spacing = Pt(pt * 1.16)
        p.space_after = Pt(0)
        p.font.name = FONT
        p.font.size = Pt(pt)
        p.font.bold = bold
        p.font.color.rgb = color(tone)
        return shape

    def background(slide, base):
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = color(base)

    def foot(slide, index, total, dark=False):
        add_block(slide, 0.76, 6.97, 11.81, 0.015, "43617F" if dark else LINE)
        tone = "B5CDE0" if dark else MUTED
        textbox(slide, "ТАП  /  MODEL CHECKING", 0.78, 7.08, 8.8, 0.23, 10, tone, bold=True)
        textbox(slide, f"{index:02d} / {total:02d}", 10.6, 7.08, 1.95, 0.23, 10, tone,
                bold=True, align=PP_ALIGN.RIGHT)

    deck = Presentation()
    deck.slide_width = Inches(CANVAS_W)
    deck.slide_height = Inches(CANVAS_H)
    deck.core_properties.title = slides[0].title
    deck.core_properties.subject = "Технологии автоматизации программирования · Model Checking"
    deck.core_properties.author = ""
    deck.core_properties.comments = ""
    blank = deck.slide_layouts[6]

    for index, spec in enumerate(slides, start=1):
        slide = deck.slides.add_slide(blank)
        if index == 1:
            background(slide, NAVY)
            add_block(slide, 0.8, 1.20, 0.62, 0.07, AQUA)
            textbox(slide, "УЧЕБНЫЙ ДОКЛАД", 0.8, 0.73, 11.7, 0.34, 14, AQUA, bold=True)
            title_size = 43
            while title_size > 28 and wrapping_count(spec.title, 11.6, title_size) > 4:
                title_size -= 1
            title_h = wrapping_count(spec.title, 11.6, title_size) * title_size * 1.2 / 72 + 0.10
            textbox(slide, spec.title, 0.8, 1.46, 11.6, title_h, title_size, WHITE, bold=True)
            y = 1.65 + title_h
            for item, height in zip(spec.items, item_heights(spec.items, 11.6, 18)):
                if y + height > 6.78:
                    raise ValueError("на титульном слайде слишком много текста")
                prefix = "•  " if item.bullet else ""
                textbox(slide, prefix + item.text, 0.8, y, 11.6, height, 18, "C9DAE8")
                y += height
            foot(slide, index, len(slides), dark=True)
            continue

        background(slide, PALE)
        add_block(slide, 0, 0, CANVAS_W, 0.09, TEAL)
        textbox(slide, "MODEL CHECKING", 0.8, 0.40, 11.7, 0.28, 12, TEAL, bold=True)
        title_pt = 34
        while title_pt > 24 and wrapping_count(spec.title, 11.75, title_pt) > 2:
            title_pt -= 1
        title_h = wrapping_count(spec.title, 11.75, title_pt) * title_pt * 1.20 / 72 + 0.10
        textbox(slide, spec.title, 0.8, 0.80, 11.75, title_h, title_pt, INK, bold=True)

        panel_top = 1.04 + title_h
        panel_bottom = 6.75
        panel_height = panel_bottom - panel_top
        if panel_height < 0.6:
            raise ValueError(f"слишком длинный заголовок слайда «{spec.title}»")
        add_block(slide, 0.76, panel_top, 11.81, panel_height, WHITE)

        body_x, body_w, inset = 1.28, 10.88, 0.29
        size = 24
        heights = item_heights(spec.items, body_w, size)
        spacing = 0.13
        while size > 15 and sum(heights) + max(0, len(heights)-1) * spacing > panel_height - inset * 2:
            size -= 1
            heights = item_heights(spec.items, body_w, size)
        if sum(heights) + max(0, len(heights)-1) * spacing > panel_height - inset * 2:
            raise ValueError(f"разбейте на два слайда: «{spec.title}»")

        y = panel_top + inset
        for item, height in zip(spec.items, heights):
            if item.bullet:
                add_block(slide, 1.01, y + size / 72 * 0.48, 0.09, 0.09, TEAL, MSO_SHAPE.OVAL)
            textbox(slide, item.text, body_x, y, body_w, height, size, TEXT)
            y += height + spacing
        foot(slide, index, len(slides))

    destination.parent.mkdir(parents=True, exist_ok=True)
    deck.save(destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="исходный Markdown")
    parser.add_argument("destination", type=Path, help="выходной файл .pptx")
    args = parser.parse_args()
    if args.destination.suffix.lower() != ".pptx":
        parser.error("выходной файл должен оканчиваться на .pptx")
    try:
        slides = read_slides(args.source)
        export(slides, args.destination)
    except (OSError, UnicodeError, ValueError) as exc:
        parser.exit(1, f"Ошибка экспорта: {exc}\n")
    print(f"{args.destination}: {len(slides)} слайдов, 16:9")


if __name__ == "__main__":
    main()
