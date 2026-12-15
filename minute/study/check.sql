-- SPDX-License-Identifier: Apache-2.0
-- Independent recount on the pinned release with DuckDB. Only a, b use Parquet data.
-- Supply view 'source_rows' with all fields plus the extra column 'robot'.
CREATE TEMP TABLE duels AS
SELECT a.robot r, a.policy x, b.policy y, a.comparison_id cid,
       greatest(a.created_at::timestamptz,b.created_at::timestamptz) made,
       CASE a.result WHEN 'win' THEN 1 WHEN 'loss' THEN -1 WHEN 'tie' THEN 0 END vote,
       a.success::int sx, b.success::int sy, a.capture_span_s tx, b.capture_span_s ty,
       a.frames fx,b.frames fy, a.started_at::timestamptz as start_x, b.started_at::timestamptz as start_y,
       a.ended_at::timestamptz as stop_x,b.ended_at::timestamptz as stop_y
FROM source_rows a JOIN source_rows b
 ON a.robot=b.robot AND a.comparison_id=b.comparison_id
 AND a.policy<b.policy AND a.side<>b.side AND a.preference=b.preference
 AND a.opponent_episode_index=b.episode_index AND b.opponent_episode_index=a.episode_index
 AND a.scene=b.scene AND a.site=b.site AND a.evaluator_id=b.evaluator_id AND a.instruction=b.instruction
WHERE a.success IS NOT NULL AND b.success IS NOT NULL
  AND a.capture_span_s>0 AND b.capture_span_s>0;

CREATE TEMP TABLE cohorts AS
WITH sequenced AS (
 SELECT *,row_number() over (partition by r order by made, cid) AS position_in_robot,
          count(*) over (partition by r) AS total
 FROM duels WHERE made IS NOT NULL
), cut AS (
 SELECT r, made AS start_later FROM sequenced WHERE position_in_robot=floor(2*total/3)+1
)
SELECT s.*,made<start_later AS early
FROM sequenced s JOIN cut USING (r);

CREATE TEMP TABLE variants AS
SELECT *,sx*(tx<=budget)::int AS qx,sy*(ty<=budget)::int AS qy
FROM cohorts CROSS JOIN (VALUES (60),(30),(90),(120),(1e30::double)) f(budget);

CREATE TEMP TABLE decisions AS
SELECT r,x,y,budget,
 count(*) FILTER (early) n1,count(*) FILTER (NOT early) n2,
 sign(sum(vote) FILTER (early)) pref_choice,
 sign(sum(qx-qy) FILTER (early)) qualify_choice,
 sign(sum(sx-sy) FILTER (early)) full_choice,
 sum(qx) FILTER (NOT early) later_x,sum(qy) FILTER (NOT early) later_y,
 countif(vote=1 AND early) wins_x, countif(vote=-1 AND early) wins_y,
 sum(qx) FILTER (early) earlier_x,sum(qy) FILTER (early) earlier_y
FROM variants
GROUP BY r,x,y,budget
HAVING n1>=40 AND n2>=20;

CREATE TEMP TABLE scores AS
SELECT budget,count(*) AS matchups,sum(n2) AS n,
       countif(pref_choice!=qualify_choice) AS different,
       sum((later_x+later_y+pref_choice*(later_x-later_y))/2) AS h,
       sum((later_x+later_y+qualify_choice*(later_x-later_y))/2) AS q,
       sum((later_x+later_y+full_choice*(later_x-later_y))/2) AS f,
       sum((later_x+later_y)/2) AS coin
FROM decisions GROUP BY budget;
