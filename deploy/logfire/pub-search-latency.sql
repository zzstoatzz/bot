WITH searches AS (
  SELECT coalesce(attributes->>'mode', 'unknown') AS mode, start_timestamp AS at, duration, trace_id
  FROM records WHERE service_name = 'leaflet-search' AND span_name = 'http.search' AND duration IS NOT NULL
), modes AS (
  SELECT mode, count(*) AS n, approx_percentile_cont(duration, 0.95) AS p95,
         count(*) FILTER (WHERE duration > 3) AS slow,
         min(duration) AS fastest,
         max(at) FILTER (WHERE duration <= 3) AS last_fast,
         max(at) FILTER (WHERE duration > 3) AS last_slow,
         max(duration) AS worst, (array_agg(trace_id ORDER BY duration DESC, at DESC))[1] AS worst_trace
  FROM searches GROUP BY mode
), stages AS (
  SELECT trace_id, (array_agg(span_name ORDER BY duration DESC))[1] AS stage, max(duration) AS elapsed
  FROM records WHERE service_name = 'leaflet-search' AND span_name LIKE 'search.iterate.%' AND duration IS NOT NULL
  GROUP BY trace_id
)
SELECT concat(mode,' ',round(p95,1),'s / ',n) AS "Mode · p95 / samples",
       slow AS "Over 3s", last_slow AS "Last slow UTC", last_fast AS "Last <=3s UTC", round(fastest,2) AS "Fastest s",
       round(worst,2) AS "Slowest s", stage AS "Slowest request step", round(elapsed,2) AS "Step s"
FROM modes LEFT JOIN stages ON stages.trace_id = modes.worst_trace
WHERE p95 > 3 AND n >= 5 ORDER BY p95 DESC
