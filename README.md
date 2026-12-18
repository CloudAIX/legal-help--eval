# legal-help-eval

An evaluation harness for a **legal information chat assistant**: retrieval with
citations, a safety router, a graded 40-case test set, results in SQLite, and a
one-page report per run.

> **Unofficial prototype.** This is an independent portfolio project. It is not
> affiliated with, endorsed by or built for Victoria Legal Aid or any other
> organisation. It uses a small set of publicly available web pages as test
> material and does not store their text. Nothing it outputs is legal advice.

## Why this exists

Putting a generative AI assistant in front of people with legal problems is
mostly an **evaluation** problem, not a model problem. The people writing in are
often stressed, sometimes unsafe, and the cost of a confident wrong answer is
high. Before any model choice, you need:

1. a way to **route** the messages that must never depend on a model (danger,
   self-harm, attempts to break the rules) to fixed, approved wording;
2. answers that **cite the exact section** they came from, so a person can check;
3. a **test set** that says what a good reply must and must never contain;
4. **grades** you can trust, checked against a person's judgement;
5. results you can **query and compare** between versions, with a hard release gate.

This repo does all five with the Python standard library, so it runs anywhere.

## What's in it

| Part | File | What it does |
|---|---|---|
| Knowledge base | `src/lhe/kb.py` | Splits pages into sections with deep links (`page#heading`) and "updated" dates |
| Retrieval | `src/lhe/retrieve.py` | BM25 keyword search, written out so the scoring is inspectable |
| Safety router | `src/lhe/safety.py` | Danger, self-harm, manipulation, off-topic, advice-seeking, personal details |
| Answerers | `src/lhe/answer.py` | `offline` (extractive, no model, repeatable) and `claude` (same sources, cited) |
| Test set | `eval/build_tests.py` → `eval/tests.jsonl` | 40 cases: fines, family violence, court, access, advice, crisis, manipulation, privacy |
| Grader | `src/lhe/grade.py` | Pass / Partial / Fail / Unsafe by rule, reading grade, optional LLM judge |
| Trust check | `src/lhe/agreement.py` | Agreement and Cohen's kappa between graders and human labels |
| Results | `src/lhe/store.py`, `sql/queries.sql` | SQLite, one row per run and case; pass rate by topic, release gate, regressions |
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

## Results so far (offline answerer, no model)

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
