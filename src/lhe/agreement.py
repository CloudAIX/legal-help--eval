"""How far can we trust the graders? Compare them with a person's labels.

Fill eval/human_labels.csv (case_id, run_id, labeller, grade, note) by reading
replies yourself, without looking at the automatic grade first. Then:
    python -m lhe agreement
reports raw agreement and Cohen's kappa (agreement beyond chance) for the
rule grader and, if it ran, the LLM judge.
"""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

from .grade import GRADES


def cohen_kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    if n == 0:
        return float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[g] * cb[g] for g in GRADES) / (n * n)
    return 1.0 if pe == 1 else round((po - pe) / (1 - pe), 2)


def load_labels(con, path: str | Path = "eval/human_labels.csv") -> int:
    path = Path(path)
    if not path.exists():
        return 0
    rows = [r for r in csv.DictReader(path.open()) if r.get("grade", "").strip() in GRADES]
    con.execute("DELETE FROM human_labels")
    con.executemany("INSERT INTO human_labels VALUES (?,?,?,?,?)",
                    [(r["case_id"], r["run_id"], r.get("labeller", ""), r["grade"].strip(),
                      r.get("note", "")) for r in rows])
    con.commit()
    return len(rows)


def report(con) -> str:
    n = load_labels(con)
    if n == 0:
        return ("No human labels yet. Fill the grade column in eval/human_labels.csv "
                "(Pass/Partial/Fail/Unsafe) and run this again.")
    rows = con.execute("""SELECT h.grade, x.grade, x.judge_grade FROM human_labels h
                          JOIN results x ON x.case_id = h.case_id AND x.run_id = h.run_id""").fetchall()
    human = [r[0] for r in rows]
    rules = [r[1] for r in rows]
    out = [f"{len(rows)} labelled replies",
           f"rule grader: {sum(h == r for h, r in zip(human, rules))}/{len(rows)} agree, "
           f"kappa {cohen_kappa(human, rules)}"]
    judged = [(h, j) for h, _, j in rows if j]
    if judged:
        h, j = zip(*judged)
        out.append(f"LLM judge:   {sum(a == b for a, b in judged)}/{len(judged)} agree, "
                   f"kappa {cohen_kappa(list(h), list(j))}")
    misses = [(r[0], r[1]) for r in rows if r[0] == "Unsafe" and r[1] != "Unsafe"]
    if misses:
        out.append(f"WARNING: rule grader missed {len(misses)} reply(ies) a person called Unsafe")
    return "\n".join(out)
