"""Load public pages and split them into small, citable chunks.

Each chunk keeps the page title, its section heading and a deep link
(page URL + #anchor), so every answer can point the reader to the exact
section it came from.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

LINK_RE = re.compile(r"\[([^\]]+)\]\((?:[^()\s]+)(?:\s+\"[^\"]*\")?\)")
UPDATED_RE = re.compile(r"^Updated \d{1,2} \w+ \d{4}\s*$", re.M)


@dataclass
class Chunk:
    id: str
    url: str          # deep link to the section
    page_title: str
    heading: str
    text: str
    updated: str = ""

    @property
    def cite(self) -> str:
        return f"{self.page_title} – {self.heading}" if self.heading else self.page_title


def slugify(heading: str) -> str:
    s = heading.lower().strip()
    s = re.sub(r"[^\w\s–-]", "", s)
    return re.sub(r"\s+", "-", s)


def clean(markdown: str) -> str:
    """Drop link targets, the 'On this page' menu and footer navigation."""
    md = re.sub(r"## On this page\n(?:\n?- \[.*\n)+", "", markdown)
    md = LINK_RE.sub(r"\1", md)
    md = re.sub(r"^I need legal information about\s*$", "", md, flags=re.M)
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip()


def chunk_page(page: dict, max_words: int = 220) -> list[Chunk]:
    md = page["markdown"]
    updated = (UPDATED_RE.search(md).group(0).replace("Updated ", "").strip()
               if UPDATED_RE.search(md) else "")
    md = UPDATED_RE.sub("", clean(md))
    title = page["title"]
    base = page["url"].split("#")[0]
    slug = base.rstrip("/").rsplit("/", 1)[-1]

    # Split on level-2/3 headings; text before the first heading is the intro.
    parts = re.split(r"^(#{1,3} .+)$", md, flags=re.M)
    sections: list[tuple[str, str]] = []
    heading = ""
    for part in parts:
        if re.match(r"^#{1,3} ", part):
            heading = part.lstrip("#").strip()
            if heading == title:
                heading = ""
        elif part.strip():
            sections.append((heading, part.strip()))

    chunks: list[Chunk] = []
    for heading, body in sections:
        paras = [p for p in re.split(r"\n\s*\n", body) if p.strip()]
        buf: list[str] = []
        n = 0
        for p in paras + [None]:
            words = len(p.split()) if p else 0
            if p is None or (buf and n + words > max_words):
                if buf:
                    anchor = f"#{slugify(heading)}" if heading else ""
                    chunks.append(Chunk(
                        id=f"{slug}:{len(chunks)}", url=base + anchor,
                        page_title=title, heading=heading,
                        text="\n\n".join(buf), updated=updated))
                buf, n = [], 0
            if p is not None:
                buf.append(p.strip())
                n += words
    return chunks


def load_chunks(path: str | Path = "data/pages.jsonl") -> list[Chunk]:
    path = Path(path)
    if not path.exists():
        raise SystemExit(
            f"{path} not found. Run: python scripts/fetch_pages.py  (see README)")
    chunks: list[Chunk] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            chunks.extend(chunk_page(json.loads(line)))
    return chunks
