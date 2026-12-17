WITH reports AS (
  SELECT attributes->>'friction_key' AS issue, trace_id, start_timestamp,
         service_version, attributes->>'obstacle' AS obstacle,
         attributes->>'workaround' AS workaround
  FROM records
  WHERE service_name = 'phi' AND span_name = 'phi.friction'
)
SELECT issue, count(DISTINCT trace_id) AS traces, max(start_timestamp) AS last_seen,
       (array_agg(obstacle ORDER BY start_timestamp DESC))[1] AS obstacle,
       (array_agg(workaround ORDER BY start_timestamp DESC))[1] AS workaround,
       (array_agg(service_version ORDER BY start_timestamp DESC))[1] AS revision,
       (array_agg(trace_id ORDER BY start_timestamp DESC))[1] AS latest_trace
FROM reports GROUP BY issue ORDER BY traces DESC, last_seen DESC
