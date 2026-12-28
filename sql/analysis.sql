USE energyiq;

-- 1. When is demand highest on average?
SELECT HOUR(ts) AS clock_hour, COUNT(*) AS hours_seen, ROUND(AVG(kwh),3) AS avg_kwh
FROM readings GROUP BY HOUR(ts) ORDER BY avg_kwh DESC;

-- 2. Rank complete days only. Tied totals share a rank.
WITH daily AS (
  SELECT DATE(ts) AS day_seen, SUM(kwh) AS total
  FROM readings GROUP BY DATE(ts) HAVING COUNT(*) = 24
)
SELECT day_seen, ROUND(total,2) AS day_kwh,
       RANK() OVER (ORDER BY total DESC) AS usage_rank,
       DENSE_RANK() OVER (ORDER BY ROUND(total) DESC) AS rounded_rank
FROM daily ORDER BY usage_rank LIMIT 10;

-- 3. Compare mean hourly usage to avoid confusing missing hours with savings.
WITH months AS (
  SELECT DATE_FORMAT(ts,'%Y-%m') AS month_seen, COUNT(*) AS hours_seen,
         SUM(kwh) AS total, AVG(kwh) AS hourly
  FROM readings GROUP BY DATE_FORMAT(ts,'%Y-%m')
), comparison AS (
  SELECT *, LAG(hourly) OVER (ORDER BY month_seen) AS previous_avg FROM months
)
SELECT month_seen, hours_seen, ROUND(total,2) AS observed_kwh,
       ROUND(100*(hourly-previous_avg)/NULLIF(previous_avg,0),2) AS pct_change
FROM comparison ORDER BY month_seen;

-- 4. How often is each profile flagged on unseen hours?
SELECT profile_id, COUNT(*) AS hours_seen, ROUND(AVG(kwh),3) AS avg_kwh,
       SUM(flag) AS reviews, ROUND(100*AVG(flag),2) AS flag_pct
FROM readings JOIN predictions USING(ts)
WHERE sample_name='test' GROUP BY profile_id ORDER BY profile_id;

-- 5. Look at immediate neighbors before filtering to flagged hours.
WITH nearby AS (
  SELECT ts,kwh,flag,score,LAG(ts) OVER w AS t0, LEAD(ts) OVER w AS t2,
         LAG(kwh) OVER w AS before_kwh, LEAD(kwh) OVER w AS after_kwh
  FROM readings JOIN predictions USING(ts) WINDOW w AS (ORDER BY ts)
)
SELECT ts, IF(TIMESTAMPDIFF(HOUR,t0,ts)=1,before_kwh,NULL) AS prior_hour,
       kwh, IF(TIMESTAMPDIFF(HOUR,ts,t2)=1,after_kwh,NULL) AS next_hour, score
FROM nearby WHERE flag=1 ORDER BY score DESC LIMIT 20;

-- 6. Which meter contributes most during above-average consumption?
SELECT ROUND(100*SUM(kitchen)/SUM(kwh),2) AS kitchen_pct,
       ROUND(100*SUM(laundry)/SUM(kwh),2) AS laundry_pct,
       ROUND(100*SUM(water_ac)/SUM(kwh),2) AS water_ac_pct
FROM readings WHERE kwh > (SELECT AVG(kwh) FROM readings);

-- 7. A trailing average only when all 24 hours are present.
WITH history AS (
 SELECT ts,kwh,LAG(ts,24) OVER (ORDER BY ts) AS start_ts,
 AVG(kwh) OVER (ORDER BY ts ROWS BETWEEN 24 PRECEDING AND 1 PRECEDING) AS prior_avg
 FROM readings
)
SELECT ts,kwh,prior_avg FROM history WHERE TIMESTAMPDIFF(HOUR,start_ts,ts)=24
ORDER BY ts LIMIT 25;
