-- DuckDB, run from the source cache containing reference_results/ and data/.
-- This route never reads the Python-generated table.
CREATE TEMP VIEW entries AS
SELECT json_extract_string(a.value, '$.label') AS agent, t.key AS course,
       json_extract_string(t.value,'$.passed_with') AS accepted
FROM read_text('reference_results/results.json') r,
     json_each(r.content,'$.agents') a, json_each(a.value,'$.tasks') t;

CREATE TEMP VIEW selected AS
SELECT e.agent, e.course, f.obstacle, f.level, f.real_pass, f.design, f.sim_id,
       f.task, f.robot_id
FROM entries e JOIN read_parquet('data/final_designs.parquet') f
  ON e.agent=f.agent AND e.course=f.obstacle || '_' || f.level
 AND f.task=CASE e.accepted WHEN 'cross' THEN 'Cross' WHEN 'print' THEN 'Cross+Print' END
JOIN read_parquet('data/simulations.parquet') s
  ON f.sim_id=s.sim_id AND f.robot_id=s.robot_id AND f.agent=s.agent
 AND f.task=s.task AND f.level=s.level AND f.obstacle=s.obstacle
WHERE f.used_in='benchmark' AND s.used_in='benchmark' AND s.crossed AND f.crossed;

CREATE TEMP VIEW ledger AS
SELECT d.agent, d.course, d.level, d.design, d.real_pass,
       count(v.video_id)::INTEGER AS recorded,
       count(DISTINCT v."try")::INTEGER AS numbered,
       count(DISTINCT v.video)::INTEGER AS linked,
       count(*) FILTER (v.verdict='pass')::INTEGER AS wins,
       count(*) FILTER (v.verdict='fail')::INTEGER AS losses,
       count(*) FILTER (v."try" IN (0,1,2))::INTEGER AS regular,
       count(*) FILTER (v."try"=0 AND v.verdict='pass')::INTEGER AS zero_pass,
       count(*) FILTER (v."try"=0 AND v.verdict='fail')::INTEGER AS zero_fail,
       string_agg(CAST(v."try" AS VARCHAR) || CASE v.verdict WHEN 'pass' THEN 'P' ELSE 'F' END,
                  ',' ORDER BY v."try") AS marks
FROM selected d
LEFT JOIN read_parquet('data/real_videos.parquet') v
  ON d.agent=v.agent AND d.level=v.level AND d.obstacle=v.obstacle
 AND d.design=v.design AND d.sim_id=v.paired_sim_id AND v.used_in='benchmark'
GROUP BY d.agent,d.course,d.level,d.design,d.real_pass;

CREATE TEMP VIEW cohorts AS
WITH scoped AS (
    SELECT *, count(*) OVER w AS agents,
           min(recorded) OVER w AS shortest, min(regular) OVER w AS prefix
    FROM ledger WHERE level IN ('L1','L2')
    WINDOW w AS (PARTITION BY course)
)
SELECT 'all' AS cohort,* FROM scoped
UNION ALL SELECT 'shared',* FROM scoped WHERE agents=4
UNION ALL SELECT 'complete',* FROM scoped WHERE agents=4 AND shortest=3
UNION ALL SELECT 'consecutive_ids',* FROM scoped WHERE agents=4 AND prefix=3;

CREATE TEMP VIEW policy_view AS
SELECT cohort,agent,course,k,recorded,wins,losses,marks,
       IF(wins>=k,'met',IF(losses>3-k,'ruled_out','open')) AS state
FROM cohorts CROSS JOIN range(1,4) AS rules(k);

-- Run these two queries after the views to inspect both denominators.
SELECT cohort,k,state,count(*) AS designs,sum(recorded) AS observations
FROM policy_view GROUP BY ALL ORDER BY cohort,k,state;
SELECT cohort,agent,k,count(*) AS designs,
    count(*) FILTER (state='met') AS yes,
    count(*) FILTER (state='open') AS unresolved
FROM policy_view GROUP BY ALL ORDER BY cohort,agent,k;
