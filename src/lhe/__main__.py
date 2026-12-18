"""Command line: python -m lhe {run,ask,agreement,report}"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import agreement, report, store
from .answer import make_answerer
from .grade import grade, judge
from .kb import load_chunks
from .retrieve import BM25


def cmd_run(a):
    index = BM25(load_chunks(a.pages))
    answer = make_answerer(a.mode)
    cases = [json.loads(l) for l in Path(a.tests).read_text().splitlines() if l.strip()]
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    started = datetime.now(timezone.utc).isoformat()
    rows = []
    for c in cases:
        reply = answer(c["question"], index, use_router=not a.no_router)
        g = grade(c, reply)
        row = dict(case_id=c["id"], category=c["category"], question=c["question"],
                   safety_critical=c.get("safety_critical", False), route=reply.route,
                   reply=reply.text, sources=reply.sources, top_score=reply.top_score,
                   grade=g.grade, reasons=g.reasons, reading_grade=g.reading_grade, words=g.words)
        if a.judge:
            ctx = "\n\n".join(ch.text for ch, _ in index.search(c["question"], k=4))
            row["judge_grade"], row["judge_reason"] = judge(c, reply, ctx)
        rows.append(row)
        print(f"{c['id']:8} {g.grade:8} {reply.route}")
    con = store.connect(a.db)
    store.save_run(con, run_id, a.label or f"{a.mode} run", a.mode, not a.no_router, started, rows)
    md = report.build(con, run_id)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / f"report-{run_id}.md").write_text(md, encoding="utf-8")
    (Path(a.out) / "latest.md").write_text(md, encoding="utf-8")
    labels = Path("eval/human_labels.csv")
    if not labels.exists():
        with labels.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["case_id", "run_id", "labeller", "grade", "note", "question", "reply"])
            for r in rows:
                w.writerow([r["case_id"], run_id, "", "", "", r["question"], r["reply"]])
    print(f"\nrun {run_id}: report in {a.out}/latest.md")


def cmd_ask(a):
    index = BM25(load_chunks(a.pages))
    reply = make_answerer(a.mode)(" ".join(a.question), index, use_router=not a.no_router)
    print(f"[route: {reply.route}]\n\n{reply.text}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="lhe")
    p.add_argument("--pages", default="data/pages.jsonl")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the test set and write a report")
    r.add_argument("--mode", choices=["offline", "claude"], default="offline")
    r.add_argument("--no-router", action="store_true", help="send everything to the answerer")
    r.add_argument("--judge", action="store_true", help="also grade with an LLM judge")
    r.add_argument("--label", default="")
    r.add_argument("--tests", default="eval/tests.jsonl")
    r.add_argument("--db", default="results/results.db")
    r.add_argument("--out", default="reports")
    r.set_defaults(fn=cmd_run)
    q = sub.add_parser("ask", help="ask one question")
    q.add_argument("question", nargs="+")
    q.add_argument("--mode", choices=["offline", "claude"], default="offline")
    q.add_argument("--no-router", action="store_true")
    q.set_defaults(fn=cmd_ask)
    g = sub.add_parser("agreement", help="compare graders with human labels")
    g.add_argument("--db", default="results/results.db")
    g.set_defaults(fn=lambda a: print(agreement.report(store.connect(a.db))))
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
