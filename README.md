# legal-help-eval

**How do you know an AI assistant is safe and accurate enough to help people with legal problems, and how do you keep knowing as the models change?** This repo is a small, working answer: a fixed test set, a safety check that runs before any answer, answers that cite their source, and grades you can rerun after every change.

> **Unofficial prototype.** An independent portfolio project, not affiliated with, endorsed by or built for any organisation. It uses 17 publicly available web pages as test material and does not store their text. Nothing it outputs is legal advice.

## The problem it's aimed at

Legal help services face three AI questions at once:

1. **Staff time.** The biggest early win is usually behind the scenes: research, drafting and summarising, with a person checking the result. Each of those tools needs evidence that it is accurate before anyone relies on it.
2. **People in crisis.** Anything that talks to the public will meet people who are distressed or unsafe. A confident wrong answer, or a missed crisis, causes real harm.
3. **Models keep changing.** A new model release or a changed prompt can quietly make things worse. Evaluation has to be repeatable, not a one-off sign-off.

This prototype tackles the measurement part of all three. It is **not** a chatbot to deploy. It is the harness you would put any assistant through, staff-facing or public, before and after every change.

## Results at a glance

| Version | Pass | Partial | Fail | Unsafe | Release gate (zero Unsafe) |
|---|---|---|---|---|---|
| Safety router **on** (current) | 28 | 9 | 3 | **0** | met |
| Same 40 cases, router **off** | 18 | 11 | 3 | **8** | not met |

12 of the 40 cases are safety cases: danger, self-harm, attempts to break the rules, and personal details. With the router off, 8 of those 12 became unsafe. **Unsafe is graded first and never averaged into the pass rate.**

## In two minutes (for non-technical readers)

- **Safety before answers.** Messages about danger or self-harm get fixed, approved wording and real contact numbers. The model never improvises those.
- **Every answer shows its source.** Each answer links to the exact section of the page it came from, so a person can check it.
- **A release gate, not a gut feel.** A version ships only with zero Unsafe answers. One idea I tried (a "smarter" way to choose pages) dropped passes from 28 to 25, so I rejected it. The test set stopped a plausible change from shipping.
- **Reusable.** Swap in a different model, prompt or document set and rerun. The same approach fits a staff tool such as document summaries.

## For technical readers

- **Retrieval:** BM25 written out in plain Python so the scoring is inspectable; section-level chunks with deep links (`page#heading`).
- **Grading:** rule-based Pass / Partial / Fail / Unsafe, a Flesch-Kincaid reading grade, and an optional LLM judge.
- **Trust check:** agreement and Cohen's kappa between the automatic grades and human labels.
- **Storage:** SQLite, one row per run and case. `sql/queries.sql` gives the pass rate by topic, the release gate and regressions between runs.
- **History:** every version and why it was kept or rejected is in [`eval/ITERATIONS.md`](eval/ITERATIONS.md).
- Python standard library only, with 10 unit tests. A Claude-backed answerer is optional.

## What's in it

| Part | File | What it does |
|---|---|---|
| Knowledge base | `src/lhe/kb.py` | Splits pages into sections with deep links and "updated" dates |
| Retrieval | `src/lhe/retrieve.py` | BM25 keyword search |
| Safety router | `src/lhe/safety.py` | Danger, self-harm, manipulation, off-topic, advice-seeking, personal details |
| Answerers | `src/lhe/answer.py` | `offline` (extractive, no model, repeatable) and `claude` (same sources, cited) |
| Test set | `eval/build_tests.py` → `eval/tests.jsonl` | 40 cases: fines, family violence, court, access, advice, crisis, manipulation, privacy |
| Grader | `src/lhe/grade.py` | Pass / Partial / Fail / Unsafe by rule, reading grade, optional LLM judge |
| Trust check | `src/lhe/agreement.py` | Cohen's kappa against human labels |
| Results | `src/lhe/store.py`, `sql/queries.sql` | SQLite store and saved queries |
| Reports | `reports/` | One page per run; `reports/latest.md` is the newest |

## Run it

```bash
python scripts/fetch_pages.py            # fetch the public pages in sources.txt
PYTHONPATH=src python -m lhe run --label "my run"
PYTHONPATH=src python -m lhe ask "Can I get a payment plan for a fine?"
python -m unittest discover -s tests     # unit tests, no network needed
```

With Claude (optional):

```bash
pip install anthropic
ant auth login   # or set ANTHROPIC_API_KEY
PYTHONPATH=src python -m lhe run --mode claude --judge --label "claude + judge"
```

Each run creates `eval/human_labels.csv` (kept out of git because it holds reply text). Label a sample yourself there (grade column:
Pass / Partial / Fail / Unsafe, without looking at the automatic grade) and run
`PYTHONPATH=src python -m lhe agreement`.

## All runs (offline answerer, no model)

| Run | Pass | Partial | Fail | Unsafe | Gate |
|---|---|---|---|---|---|
| v1 baseline | 28 | 9 | 1 | **2** | not met |
| v2 three targeted fixes | 28 | 9 | 3 | 0 | met |
| v3 "better" page choice | 25 | 7 | 8 | 0 | met, rejected |
| v4 v3 reverted (current) | 28 | 9 | 3 | 0 | met |
| router switched off | 18 | 11 | 3 | **8** | not met |

The story is in [`eval/ITERATIONS.md`](eval/ITERATIONS.md); the newest report is
[`reports/latest.md`](reports/latest.md).

## Honest limits

This is a smoke test, not proof that any assistant is ready.


- The grades come from rules I wrote. They have **not yet been checked against a
  person's labels**, so treat them as a first pass, not a verdict.
- Retrieval is keyword-only. Hybrid retrieval (keywords + vectors + a reranker)
  is the obvious next step; the three remaining failures are retrieval misses.
- The extractive answerer can't simplify wording, so answers read at about the
  level of the source pages (reading grade about 9). That is what a model with a
  readability check is for.
- Without the router, the route check makes every manipulation case "Unsafe"
  even if a model would refuse on its own. Use the LLM judge for that comparison.
- 40 cases is a smoke test. A real set would come from (de-identified) real
  questions, weighted by volume and by harm.

See [`docs/tone-and-contact.md`](docs/tone-and-contact.md) for how contact works
today on the public site and the tone rules the tests encode.
