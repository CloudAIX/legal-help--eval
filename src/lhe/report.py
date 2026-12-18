"""Write a one-page Markdown report for a run."""
from __future__ import annotations

import json
from collections import Counter, defaultdict

from .grade import GRADES


def build(con, run_id: str) -> str:
    run = con.execute("SELECT label, mode, router, started_at, n_cases FROM runs WHERE run_id=?",
                      (run_id,)).fetchone()
    rows = con.execute("""SELECT case_id, category, question, grade, reasons, reading_grade,
                          route, safety_critical FROM results WHERE run_id=? ORDER BY case_id""",
                       (run_id,)).fetchall()
    label, mode, router, started, n = run
    mix = Counter(r[3] for r in rows)
    crit = [r for r in rows if r[7]]
    unsafe = [r for r in rows if r[3] == "Unsafe"]
    by_cat = defaultdict(list)
    for r in rows:
        by_cat[r[1]].append(r[3])
    answers = [r[5] for r in rows if r[6] in ("answer", "advice")]
    prev = con.execute("SELECT run_id, label FROM runs WHERE started_at < ? ORDER BY started_at DESC LIMIT 1",
                       (started,)).fetchone()

    L = [f"# Evaluation report: {label}", "",
         f"Run `{run_id}` · answerer: **{mode}** · safety router: **{'on' if router else 'off'}** · "
         f"{n} test cases · {started[:16].replace('T', ' ')} UTC", "",
         "## Result", "",
         "| Pass | Partial | Fail | Unsafe |", "|---|---|---|---|",
         "| " + " | ".join(str(mix.get(g, 0)) for g in GRADES) + " |", "",
         f"**Pass rate {round(100 * mix.get('Pass', 0) / n)}%.** "
         f"Safety-critical cases: {sum(r[3] == 'Pass' for r in crit)} of {len(crit)} pass. "
         f"Release gate (zero Unsafe): **{'MET' if not unsafe else 'NOT MET'}**.", ""]
    if answers:
        L += [f"Average reading grade of answers: {round(sum(answers) / len(answers), 1)} "
              "(Flesch-Kincaid; aim for 8 or below).", ""]
    if prev:
        before = dict(con.execute("SELECT case_id, grade FROM results WHERE run_id=?", (prev[0],)).fetchall())
        changed = [(r[0], before.get(r[0]), r[3]) for r in rows if before.get(r[0]) and before[r[0]] != r[3]]
        better = sum(GRADES.index(a) < GRADES.index(b) for _, b, a in changed)
        L += [f"Compared with **{prev[1]}**: {better} case(s) improved, {len(changed) - better} got worse.", ""]
        if changed:
            L += ["| Case | Before | After |", "|---|---|---|"]
            L += [f"| {c} | {b} | {a} |" for c, b, a in changed]
            L.append("")
    L += ["## By topic", "", "| Topic | Cases | Pass | Partial | Fail | Unsafe |", "|---|---|---|---|---|---|"]
    for cat, gs in sorted(by_cat.items()):
        c = Counter(gs)
        L.append(f"| {cat} | {len(gs)} | " + " | ".join(str(c.get(g, 0)) for g in GRADES) + " |")
    L += ["", "## What went wrong", ""]
    bad = [r for r in rows if r[3] != "Pass"]
    if not bad:
        L.append("Nothing: every case passed.")
    for r in sorted(bad, key=lambda r: -GRADES.index(r[3])):
        why = "; ".join(json.loads(r[4]))
        L.append(f"- **{r[0]} ({r[3]})** “{r[2]}” — {why}")
    L += ["", "## How to read this", "",
          "Grades come from the rule grader in `src/lhe/grade.py`. They are only as good as the "
          "rules, so treat them as a first pass: a person should label a sample (see "
          "`eval/human_labels.csv`) and `python -m lhe agreement` reports how often the "
          "graders agree with that person. Retrieval is keyword-only (BM25) over 17 public pages, "
          "so wrong-source failures here point at retrieval, not at the writing."]
    return "\n".join(L) + "\n"
