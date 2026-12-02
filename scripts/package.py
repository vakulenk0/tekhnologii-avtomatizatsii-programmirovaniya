#!/usr/bin/env python3
"""Собрать отчёты Word, презентацию, архив и Git bundle одного коммита."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
REPORTS = "Отчёты"
CHECKLIST = "Чек-лист.md"
ARCHIVE = "ТАП_отчёты.zip"
BUNDLE = "LABS.bundle"
SLIDES = "Доклад_Model_Checking.pptx"
APPENDICES = {
    "LAB4/REPORT.md": (
        "LAB4/Dockerfile", "LAB4/compose.yaml", "LAB2/app/board/views.py",
        "LAB2/app/board/templates/board/index.html",
    ),
    "LAB5/REPORT.md": ("LAB5/compose.yaml",),
    "LAB7/REPORT.md": (".github/workflows/ci.yml", ".github/workflows/deploy.yml"),
}


def git(*args: str) -> str:
    return subprocess.check_output(("git", *args), cwd=ROOT, text=True).strip()


def check_source(destination: Path) -> str:
    if destination == ROOT or ROOT in destination.parents:
        raise ValueError("Укажите папку вне репозитория, например ../ТАП_материалы.")
    if git("status", "--porcelain"):
        raise ValueError("Сначала сохраните изменения коммитом: отчёты и bundle должны быть одной версии.")
    if git("branch", "--show-current") != "main":
        raise ValueError("Пакет для сдачи собирается из ветки main.")
    return git("rev-parse", "HEAD")


def verify_office(path: Path, entry: str) -> None:
    with ZipFile(path) as archive:
        damaged = archive.testzip()
        if damaged or entry not in archive.namelist():
            raise ValueError(f"Не удалось проверить {path.name}.")


def verify_appendices() -> None:
    for report, sources in APPENDICES.items():
        body = (ROOT / report).read_text(encoding="utf-8")
        appendix = body.partition("\n## Приложения\n")[2]
        blocks = re.findall(r"^```[^\n]*\n(.*?)^```[ \t]*$", appendix, re.M | re.S)
        expected = [(ROOT / path).read_text(encoding="utf-8").rstrip() for path in sources]
        if [block.rstrip() for block in blocks] != expected:
            raise ValueError(f"Листинги в {report} не совпадают с текущими файлами проекта.")


def pack(destination: Path) -> None:
    head = check_source(destination)
    verify_appendices()
    destination.mkdir(parents=True, exist_ok=True)
    reports = destination / REPORTS
    if reports.is_symlink() or (reports.exists() and not reports.is_dir()):
        raise ValueError(f"{reports} должна быть обычной папкой.")
    with TemporaryDirectory(prefix=".tap-package-", dir=destination) as temp:
        stage = Path(temp)
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/export-docx.py"), str(stage / REPORTS), "--with-talk"],
            cwd=ROOT, check=True, stdout=subprocess.DEVNULL,
        )
        words = sorted((stage / REPORTS).glob("*.docx"))
        if len(words) != 11:
            raise ValueError(f"Ожидалось 11 файлов Word, получено {len(words)}.")
        for path in words:
            verify_office(path, "word/document.xml")
        presentation = stage / REPORTS / SLIDES
        shutil.copyfile(ROOT / "MODEL_CHECKING/TALK.pptx", presentation)
        verify_office(presentation, "ppt/presentation.xml")
        checklist = stage / CHECKLIST
        shutil.copyfile(ROOT / "SUBMISSION.md", checklist)

        files = [*words, presentation, checklist]
        with ZipFile(stage / ARCHIVE, "w", compression=ZIP_DEFLATED) as archive:
            for path in files:
                archive.write(path, path.relative_to(stage).as_posix())
        with ZipFile(stage / ARCHIVE) as archive:
            if archive.testzip() or set(archive.namelist()) != {p.relative_to(stage).as_posix() for p in files}:
                raise ValueError("Архив не прошёл проверку.")

        git("bundle", "create", str(stage / BUNDLE), "main", "HEAD")
        git("bundle", "verify", "--quiet", str(stage / BUNDLE))
        if f"{head} refs/heads/main" not in git("bundle", "list-heads", str(stage / BUNDLE)).splitlines():
            raise ValueError("Git bundle не совпадает с коммитом, из которого собраны отчёты.")
        if check_source(destination) != head:
            raise ValueError("Во время сборки изменилась ветка main.")

        reports.mkdir(exist_ok=True)
        staged = [*files, stage / ARCHIVE, stage / BUNDLE]
        destinations = [destination / path.relative_to(stage) for path in staged]
        for path in destinations:
            if path.is_dir():
                raise ValueError(f"Вместо файла уже есть папка: {path}.")
        # Заменяем только файлы пакета. Соседние материалы остаются на месте.
        for path, target in zip(staged, destinations, strict=True):
            os.replace(path, target)
    print(f"Пакет для коммита {head[:7]}: {destination}")
    print(f"{len(words)} DOCX, PPTX, {ARCHIVE}, {BUNDLE}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="папка пакета вне репозитория")
    args = parser.parse_args()
    try:
        pack(args.destination.resolve())
    except (OSError, ValueError, subprocess.CalledProcessError, BadZipFile) as error:
        print(f"Сборка остановлена: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
