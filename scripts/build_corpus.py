"""Génère les PDF du corpus synthétique à partir des sources Markdown."""

from __future__ import annotations

import json
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from corpus_content import DOCUMENTS

ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = ROOT / "corpus"
SRC_DIR = ROOT / "corpus" / "src"

PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 18 * mm
AVAILABLE_WIDTH = PAGE_WIDTH - 2 * MARGIN

BASE = getSampleStyleSheet()
STYLE_NOTE = ParagraphStyle("DocNote", parent=BASE["BodyText"], fontSize=8, leading=10, textColor=colors.HexColor("#6b4f00"), spaceAfter=8)
STYLE_TITLE = ParagraphStyle("DocTitle", parent=BASE["Title"], fontSize=16, leading=20, spaceAfter=10)
STYLE_H1 = ParagraphStyle("DocH1", parent=BASE["Heading1"], fontSize=12.5, leading=16, spaceBefore=10, spaceAfter=5)
STYLE_H2 = ParagraphStyle("DocH2", parent=BASE["Heading2"], fontSize=10.5, leading=13, spaceBefore=7, spaceAfter=3)
STYLE_BODY = ParagraphStyle("DocBody", parent=BASE["BodyText"], fontSize=9.2, leading=12.6, spaceAfter=4)
STYLE_BULLET = ParagraphStyle("DocBullet", parent=STYLE_BODY, spaceAfter=1)
STYLE_CELL = ParagraphStyle("DocCell", parent=STYLE_BODY, fontSize=7.8, leading=9.6, spaceAfter=0)
STYLE_CELL_HEAD = ParagraphStyle("DocCellHead", parent=STYLE_CELL, fontName="Helvetica-Bold")


def inline(text: str) -> str:
    safe = escape(text)
    safe = re.sub(r"`([^`]+)`", r'<font face="Courier">\1</font>', safe)
    safe = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", safe)
    safe = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", safe)
    return safe


def split_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def is_separator(line: str) -> bool:
    return bool(re.fullmatch(r"\|[\s:\-|]+\|", line.strip()))


def markdown_to_flowables(markdown: str) -> list:
    flowables = []
    lines = markdown.splitlines()
    index = 0
    while index < len(lines):
        raw = lines[index].rstrip()
        line = raw.strip()
        if not line:
            index += 1
            continue

        if line.startswith("|"):
            rows = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append(lines[index].strip())
                index += 1
            if len(rows) >= 2 and is_separator(rows[1]):
                header = split_row(rows[0])
                body = [split_row(row) for row in rows[2:]]
            else:
                header = split_row(rows[0])
                body = [split_row(row) for row in rows[1:]]
            width = AVAILABLE_WIDTH / len(header)
            data = [[Paragraph(inline(cell), STYLE_CELL_HEAD) for cell in header]]
            data += [[Paragraph(inline(cell), STYLE_CELL) for cell in row] for row in body]
            table = Table(data, colWidths=[width] * len(header), repeatRows=1, hAlign="LEFT")
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f7")),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9aa5b1")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 4),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                        ("TOPPADDING", (0, 0), (-1, -1), 3),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )
            flowables.extend([table, Spacer(1, 5)])
            continue

        if line.startswith("# "):
            flowables.append(Paragraph(inline(line[2:]), STYLE_TITLE))
        elif line.startswith("## "):
            flowables.append(Paragraph(inline(line[3:]), STYLE_H1))
        elif line.startswith("### "):
            flowables.append(Paragraph(inline(line[4:]), STYLE_H2))
        elif line.startswith("- "):
            items = []
            while index < len(lines) and lines[index].strip().startswith("- "):
                items.append(ListItem(Paragraph(inline(lines[index].strip()[2:]), STYLE_BULLET)))
                index += 1
            flowables.append(ListFlowable(items, bulletType="bullet", start="•", leftIndent=12))
            flowables.append(Spacer(1, 3))
            continue
        elif line.startswith("Document pédagogique synthétique, non officiel"):
            flowables.append(Paragraph(inline(line), STYLE_NOTE))
        else:
            flowables.append(Paragraph(inline(line), STYLE_BODY))
        index += 1
    return flowables


def write_readme() -> None:
    lines = [
        "# Corpus synthétique — SafeAnnonce",
        "",
        "Tous les documents sont **pédagogiques, synthétiques et non officiels**. Aucun texte de loi, chiffre officiel, statistique ou nom d'organisme n'est cité. Les noms, numéros et comptes sont fictifs.",
        "",
        "Les fichiers PDF sont générés depuis `corpus/src/*.md` par `python scripts/build_corpus.py`. Les PDF contiennent du texte sélectionnable.",
        "",
        "| document_id | Objet | Catégorie | Type d'arnaque | Niveau d'accès |",
        "|---|---|---|---|---|",
    ]
    for doc in DOCUMENTS:
        access = ", ".join(doc["groupes_acces_autorises"])
        lines.append(
            "| `{document_id}` | {objet} | {categorie} | {type_arnaque} | {access} |".format(
                document_id=doc["document_id"],
                objet=doc["objet"],
                categorie=doc["categorie"],
                type_arnaque=doc["type_arnaque"],
                access=access,
            )
        )
    lines += [
        "",
        "Les deux derniers documents sont réservés au rôle `moderator` : ils servent à vérifier que le filtre d'accès est appliqué avant la récupération et revérifié avant l'affichage.",
        "",
    ]
    (PDF_DIR / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    for doc in DOCUMENTS:
        document_id = doc["document_id"]
        markdown = doc["markdown"].strip() + "\n"
        (SRC_DIR / f"{document_id}.md").write_text(markdown, encoding="utf-8")
        pdf_path = PDF_DIR / f"{document_id}.pdf"
        SimpleDocTemplate(
            str(pdf_path),
            pagesize=A4,
            leftMargin=MARGIN,
            rightMargin=MARGIN,
            topMargin=MARGIN,
            bottomMargin=MARGIN,
            title=doc["title"],
            author="SafeAnnonce — corpus synthétique",
            invariant=1,
        ).build(markdown_to_flowables(markdown))
        print(f"{document_id}.pdf")
    write_readme()
    metadata = [
        {
            key: doc[key]
            for key in (
                "document_id",
                "title",
                "objet",
                "categorie",
                "type_arnaque",
                "groupes_acces_autorises",
            )
        }
        for doc in DOCUMENTS
    ]
    (PDF_DIR / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"documents={len(DOCUMENTS)}")


if __name__ == "__main__":
    main()
