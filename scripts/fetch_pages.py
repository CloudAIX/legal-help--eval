"""Fetch the public pages in sources.txt into data/pages.jsonl.

Page text is not stored in this repository: fetch it yourself so you always
work from the live pages. Two ways:
  * default: plain HTTP + a small HTML-to-text converter (standard library only)
  * FIRECRAWL_API_KEY set: Firecrawl's scrape API, which returns cleaner Markdown
Be polite: one request at a time with a pause between them.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "legal-help-eval/0.1 (research prototype; contact via repository)"


class MainText(HTMLParser):
    """Keep headings, paragraphs and list items from <main>; drop nav, scripts and footers."""
    BLOCK = {"h1": "# ", "h2": "## ", "h3": "### ", "h4": "#### ", "li": "- ", "p": ""}
    SKIP = {"script", "style", "nav", "footer", "header", "form", "noscript", "svg"}

    def __init__(self):
        super().__init__()
        self.in_main = 0
        self.skip = 0
        self.lines: list[str] = []
        self.buf: list[str] = []
        self.prefix = ""
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._in_title = True
        if tag == "main":
            self.in_main += 1
        if tag in self.SKIP:
            self.skip += 1
        if tag in self.BLOCK:
            self.flush()
            self.prefix = self.BLOCK[tag]

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag in self.BLOCK:
            self.flush()
        if tag == "main" and self.in_main:
            self.in_main -= 1

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self.in_main and not self.skip:
            self.buf.append(data)

    def flush(self):
        text = " ".join("".join(self.buf).split())
        if text:
            self.lines.append(self.prefix + text)
        self.buf, self.prefix = [], ""


def fetch_plain(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    p = MainText()
    p.feed(html)
    p.flush()
    title = p.title.split("|")[0].strip()
    return {"url": url, "title": title, "markdown": "\n\n".join(p.lines)}


def fetch_firecrawl(url: str, key: str) -> dict:
    body = json.dumps({"url": url, "formats": ["markdown"], "onlyMainContent": True}).encode()
    req = urllib.request.Request("https://api.firecrawl.dev/v2/scrape", data=body, headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    data = json.load(urllib.request.urlopen(req, timeout=90))["data"]
    title = (data.get("metadata", {}).get("title") or url).split("|")[0].strip()
    return {"url": url, "title": title, "markdown": data["markdown"]}


def main():
    urls = [l.strip() for l in (ROOT / "sources.txt").read_text().splitlines()
            if l.strip() and not l.startswith("#")]
    key = os.environ.get("FIRECRAWL_API_KEY")
    out = ROOT / "data" / "pages.jsonl"
    out.parent.mkdir(exist_ok=True)
    pages = []
    for url in urls:
        try:
            page = fetch_firecrawl(url, key) if key else fetch_plain(url)
            pages.append(page)
            print(f"ok   {url} ({len(page['markdown'])} chars)")
        except Exception as e:  # keep going; report at the end
            print(f"FAIL {url}: {e}", file=sys.stderr)
        time.sleep(1.0)
    out.write_text("".join(json.dumps(p) + "\n" for p in pages), encoding="utf-8")
    print(f"\n{len(pages)}/{len(urls)} pages written to {out}")


if __name__ == "__main__":
    main()
