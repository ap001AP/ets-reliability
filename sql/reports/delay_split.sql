-- Delay split: where a trip's delay comes from, by weekday time band.
--
-- Only timepoint departures are used: ETS schedules every stop to the whole
-- minute and only timepoints carry real scheduled times, so stop-to-stop gains
-- between non-timepoints are rounding artefacts.
--
-- Delay here means lateness: early running counts as 0, so a bus that runs
-- early and then holds at a timepoint or transit centre gains nothing.
--
-- For each weekday ETS trip (school specials excluded) timed at its first
-- timepoint and at 80%+ of its departure timepoints, the delay at its last
-- timed timepoint departure is split into:
--   carried_in   lateness at the first timepoint
--   hotspot      lateness gained on hotspot segments
--   gradual      lateness gained on all other segments with >= 30 trips
--   unclassified lateness gained on segments with fewer than 30 trips
-- carried_in + hotspot + gradual + unclassified = end lateness for every trip.
--
-- Segments run between consecutive timed timepoints. A segment is a hotspot if,
-- across all three bands, it gains at least 15 s on average and at least the
-- threshold in seconds per scheduled minute (10, 15 and 20 s/min are reported).
-- Bands use the trip's scheduled start: am_peak 7-9 am, midday 10 am-2 pm,
-- pm_peak 3-6 pm.
--
-- Output part=summary (default): one row per threshold and band.
-- Output part=segments: every judged segment with stop names, coordinates,
-- gain by band and its hotspot flag at 15 s/min, worst first.
--
-- Usage:
--   docker compose exec -T db psql -U ets -d ets < sql/reports/delay_split.sql > exports/delay_split.csv
--   docker compose exec -T db psql -U ets -d ets -v part=segments < sql/reports/delay_split.sql > exports/delay_segments.csv

\set ON_ERROR_STOP on
\set QUIET on
\if :{?part}
\else
\set part summary
\endif
SET work_mem = '256MB';

CREATE TEMP TABLE ds_events AS
SELECT e.service_date, e.trip_id, e.feed_id, e.route_id, e.direction_id,
       e.stop_sequence, e.stop_id, e.delay_s, e.scheduled_ts
FROM analysis.stop_events e
JOIN gtfs.routes r ON r.feed_id = e.feed_id AND r.route_id = e.route_id
WHERE e.is_ets
  AND e.status IN ('on_time', 'early', 'late')
  AND coalesce(r.route_short_name, '') !~ '^6[0-9]{2}$'
  AND e.iso_dow BETWEEN 1 AND 5;

CREATE TEMP TABLE ds_trip_stops AS
WITH ranked AS (
    SELECT st.feed_id, st.trip_id, st.stop_sequence, st.timepoint,
           st.stop_sequence = max(st.stop_sequence) OVER (PARTITION BY st.feed_id, st.trip_id) AS is_last
    FROM gtfs.stop_times st
    JOIN (SELECT DISTINCT feed_id, trip_id FROM ds_events) t USING (feed_id, trip_id)
)
SELECT feed_id, trip_id, stop_sequence,
       row_number() OVER (PARTITION BY feed_id, trip_id ORDER BY stop_sequence) AS tp_rank,
       count(*)     OVER (PARTITION BY feed_id, trip_id)                        AS n_tp
FROM ranked
WHERE timepoint = 1 AND NOT is_last;

CREATE TEMP TABLE ds_gains AS
WITH seq AS (
    SELECT ev.*, ts.tp_rank, ts.n_tp,
           lag(ev.stop_id)              OVER w AS prev_stop_id,
           greatest(ev.delay_s, 0) - lag(greatest(ev.delay_s, 0)) OVER w AS gain_s,
           extract(epoch FROM ev.scheduled_ts - lag(ev.scheduled_ts) OVER w) AS sched_s,
           first_value(greatest(ev.delay_s, 0)) OVER w AS start_late_s,
           first_value(ev.scheduled_ts) OVER w AS trip_start_ts,
           min(ts.tp_rank)   OVER (PARTITION BY ev.service_date, ev.trip_id) AS first_rank,
           count(*)          OVER (PARTITION BY ev.service_date, ev.trip_id) AS n_timed
    FROM ds_events ev
    JOIN ds_trip_stops ts USING (feed_id, trip_id, stop_sequence)
    WINDOW w AS (PARTITION BY ev.service_date, ev.trip_id ORDER BY ev.stop_sequence)
)
SELECT service_date, trip_id, route_id, direction_id, stop_sequence, prev_stop_id, stop_id,
       greatest(delay_s, 0) AS late_s, gain_s, sched_s, start_late_s,
       CASE
           WHEN extract(hour FROM trip_start_ts AT TIME ZONE 'America/Edmonton') BETWEEN 7 AND 8   THEN 'am_peak'
           WHEN extract(hour FROM trip_start_ts AT TIME ZONE 'America/Edmonton') BETWEEN 10 AND 13 THEN 'midday'
           WHEN extract(hour FROM trip_start_ts AT TIME ZONE 'America/Edmonton') BETWEEN 15 AND 17 THEN 'pm_peak'
       END AS band
FROM seq
WHERE first_rank = 1
  AND n_tp >= 2
  AND n_timed >= 0.8 * n_tp;

DELETE FROM ds_gains WHERE band IS NULL;

CREATE TEMP TABLE ds_segments AS
SELECT route_id, direction_id, prev_stop_id, stop_id,
       avg(gain_s)                                           AS avg_gain_s,
       avg(sched_s)                                          AS avg_sched_s,
       avg(gain_s) / nullif(avg(sched_s) / 60.0, 0)          AS gain_per_min_s,
       avg(gain_s) FILTER (WHERE band = 'am_peak')           AS am_gain_s,
       avg(gain_s) FILTER (WHERE band = 'midday')            AS midday_gain_s,
       avg(gain_s) FILTER (WHERE band = 'pm_peak')           AS pm_gain_s,
       count(*)                                              AS trips
FROM ds_gains
WHERE gain_s IS NOT NULL
GROUP BY route_id, direction_id, prev_stop_id, stop_id;

CREATE TEMP TABLE ds_gain_seg AS
SELECT g.band, g.service_date, g.trip_id, g.stop_sequence, g.late_s, g.gain_s, g.start_late_s,
       s.avg_gain_s, s.gain_per_min_s, s.trips
FROM ds_gains g
LEFT JOIN ds_segments s
  ON s.route_id = g.route_id AND s.direction_id IS NOT DISTINCT FROM g.direction_id
 AND s.prev_stop_id = g.prev_stop_id AND s.stop_id = g.stop_id;

ANALYZE ds_gain_seg;

SELECT :'part' = 'segments' AS want_segments \gset

\if :want_segments
COPY (
WITH stop_names AS (
    SELECT DISTINCT ON (stop_id) stop_id, stop_name, stop_lat, stop_lon
    FROM gtfs.stops
    ORDER BY stop_id, feed_id DESC
),
route_names AS (
    SELECT DISTINCT ON (route_id) route_id, route_short_name
    FROM gtfs.routes
    ORDER BY route_id, feed_id DESC
)
SELECT rn.route_short_name                      AS route,
       s.direction_id,
       a.stop_name                              AS from_stop,
       b.stop_name                              AS to_stop,
       a.stop_lat AS from_lat, a.stop_lon AS from_lon,
       b.stop_lat AS to_lat,   b.stop_lon AS to_lon,
       s.trips,
       round((s.avg_sched_s / 60.0)::numeric, 1)  AS sched_min,
       round(s.avg_gain_s::numeric)               AS avg_gain_s,
       round(s.gain_per_min_s::numeric, 1)        AS gain_per_min_s,
       round(s.am_gain_s::numeric)                AS am_gain_s,
       round(s.midday_gain_s::numeric)            AS midday_gain_s,
       round(s.pm_gain_s::numeric)                AS pm_gain_s,
       (s.avg_gain_s >= 15 AND s.gain_per_min_s >= 15) AS is_hotspot
FROM ds_segments s
LEFT JOIN route_names rn ON rn.route_id = s.route_id
LEFT JOIN stop_names a ON a.stop_id = s.prev_stop_id
LEFT JOIN stop_names b ON b.stop_id = s.stop_id
WHERE s.trips >= 30
ORDER BY s.avg_gain_s DESC
) TO STDOUT WITH CSV HEADER;
\else
COPY (
WITH thresholds(threshold_s) AS (VALUES (10), (15), (20)),
trips AS (
    SELECT th.threshold_s, g.band, g.service_date, g.trip_id,
           max(g.start_late_s) AS carried_in_s,
           coalesce(sum(g.gain_s) FILTER (WHERE g.trips >= 30 AND g.avg_gain_s >= 15 AND g.gain_per_min_s >= th.threshold_s), 0)          AS hotspot_s,
           coalesce(sum(g.gain_s) FILTER (WHERE g.trips >= 30 AND NOT (g.avg_gain_s >= 15 AND g.gain_per_min_s >= th.threshold_s)), 0) AS gradual_s,
           coalesce(sum(g.gain_s) FILTER (WHERE g.trips < 30), 0)                                                                    AS unclassified_s,
           coalesce(sum(least(g.gain_s, 0)), 0)                                                                                      AS recovered_s,
           (array_agg(g.late_s ORDER BY g.stop_sequence DESC))[1]                                                                   AS end_late_s
    FROM ds_gain_seg g
    CROSS JOIN thresholds th
    GROUP BY th.threshold_s, g.band, g.service_date, g.trip_id
)
SELECT t.threshold_s AS threshold_s_per_min, t.band,
       count(*)                     AS trips,
       round(avg(t.end_late_s))     AS avg_end_late_s,
       round(avg(t.carried_in_s))   AS avg_carried_in_s,
       round(avg(t.hotspot_s))      AS avg_hotspot_s,
       round(avg(t.gradual_s))      AS avg_gradual_s,
       round(avg(t.unclassified_s)) AS avg_unclassified_s,
       round(avg(t.recovered_s))    AS avg_recovered_s,
       max(abs(t.end_late_s - t.carried_in_s - t.hotspot_s - t.gradual_s - t.unclassified_s)) AS max_residual_s,
       (SELECT count(*) FROM ds_segments s
         WHERE s.trips >= 30 AND s.avg_gain_s >= 15 AND s.gain_per_min_s >= t.threshold_s) AS hotspot_segments,
       (SELECT count(*) FROM ds_segments s WHERE s.trips >= 30)                            AS judged_segments
FROM trips t
GROUP BY t.threshold_s, t.band
ORDER BY t.threshold_s, array_position(ARRAY['am_peak', 'midday', 'pm_peak'], t.band)
) TO STDOUT WITH CSV HEADER;
\endif
