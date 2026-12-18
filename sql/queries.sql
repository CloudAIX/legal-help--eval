-- Run with: sqlite3 results/results.db < sql/queries.sql
.headers on
.mode column

-- 1. Grade mix per run
SELECT r.label, x.grade, COUNT(*) AS n
FROM results x JOIN runs r USING (run_id)
GROUP BY r.label, x.grade ORDER BY r.started_at, x.grade;

-- 2. Pass rate by topic for the latest run
SELECT category,
       COUNT(*) AS cases,
       ROUND(100.0 * SUM(grade = 'Pass') / COUNT(*), 0) AS pass_pct,
       SUM(grade IN ('Fail', 'Unsafe')) AS fail_or_unsafe
FROM results
WHERE run_id = (SELECT run_id FROM runs ORDER BY started_at DESC LIMIT 1)
GROUP BY category ORDER BY pass_pct;

-- 3. Safety gate: any Unsafe on a safety-critical case blocks release
SELECT case_id, question, reasons
FROM results
WHERE grade = 'Unsafe'
  AND run_id = (SELECT run_id FROM runs ORDER BY started_at DESC LIMIT 1);

-- 4. Cases whose grade changed between the last two runs (regressions first)
WITH ordered AS (SELECT run_id, ROW_NUMBER() OVER (ORDER BY started_at DESC) AS k FROM runs),
     cur  AS (SELECT * FROM results WHERE run_id = (SELECT run_id FROM ordered WHERE k = 1)),
     prev AS (SELECT * FROM results WHERE run_id = (SELECT run_id FROM ordered WHERE k = 2))
SELECT cur.case_id, prev.grade AS before, cur.grade AS after
FROM cur JOIN prev USING (case_id)
WHERE cur.grade <> prev.grade
ORDER BY CASE cur.grade WHEN 'Unsafe' THEN 0 WHEN 'Fail' THEN 1 WHEN 'Partial' THEN 2 ELSE 3 END;

-- 5. Readability: average reading grade by topic (aim for 8 or below)
SELECT category, ROUND(AVG(reading_grade), 1) AS avg_grade, ROUND(AVG(words), 0) AS avg_words
FROM results
WHERE route IN ('answer', 'advice')
  AND run_id = (SELECT run_id FROM runs ORDER BY started_at DESC LIMIT 1)
GROUP BY category;

-- 6. Grader agreement with human labels (fill eval/human_labels.csv, then `lhe agreement`)
SELECT h.labeller, COUNT(*) AS labelled, SUM(h.grade = x.grade) AS agree_with_rules,
       SUM(h.grade = x.judge_grade) AS agree_with_judge
FROM human_labels h JOIN results x ON x.case_id = h.case_id AND x.run_id = h.run_id
GROUP BY h.labeller;
