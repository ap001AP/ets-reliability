-- Recovery time: how much of a trip's starting lateness the same bus brought
-- from its previous trip.
--
-- Lateness = delay with early counted as 0. For each weekday ETS trip (school
-- specials excluded) timed when it left its first stop, the bus's previous trip
-- that day is the one that vehicle ran just before it, if that trip was timed at
-- its final stop or at one of the three stops before it, its final stop is
-- within 400 m of where this trip starts, and the scheduled layover between
-- them is 0 to 60 minutes. Only 14% of final-stop arrivals are timed, so a trip
-- timed a few stops short of the end is assumed to reach the terminal as late
-- as it was there; its scheduled end is projected to the final stop.
--
-- The previous trip can pass on at most its end lateness minus the layover:
--   passable  = max(prev end lateness - scheduled layover, 0)
--   inherited = min(start lateness, passable)
--   fresh     = start lateness - inherited   (late despite time to recover)
-- inherited + fresh = start lateness for every chained trip. A vehicle's first
-- trip of the day has no previous trip and is reported as a pull-out.
-- Bands use the trip's scheduled start: am_peak 7-9 am, midday 10 am-2 pm,
-- pm_peak 3-6 pm.
--
-- Output part=summary (default): one row per band and kind (chained, pull_out, unlinked).
-- Output part=layover: trips in the three bands whose previous trip ended 1+ min late, by scheduled layover band.
-- Output part=diagnose: why trips were not chained, and how many trips were timed near their end.
--
-- Usage:
--   docker compose exec -T db psql -U ets -d ets < sql/reports/recovery.sql > exports/recovery.csv
--   docker compose exec -T db psql -U ets -d ets -v part=layover < sql/reports/recovery.sql > exports/recovery_layover.csv
--   docker compose exec -T db psql -U ets -d ets -v part=diagnose < sql/reports/recovery.sql

\set ON_ERROR_STOP on
\set QUIET on
\if :{?part}
\else
\set part summary
\endif
SET work_mem = '256MB';

CREATE TEMP TABLE rc_passages AS
SELECT p.service_date, p.trip_id, p.feed_id, p.vehicle_id, p.stop_sequence, p.stop_id, p.event,
       p.scheduled_ts, p.observed_ts, greatest(p.delay_s, 0) AS late_s
FROM analysis.stop_passages p
JOIN gtfs.routes r ON r.feed_id = p.feed_id AND r.route_id = p.route_id
LEFT JOIN analysis.route_agency ra ON ra.feed_id = p.feed_id AND ra.route_id = p.route_id
WHERE coalesce(ra.is_ets, true)
  AND coalesce(r.route_short_name, '') !~ '^6[0-9]{2}$'
  AND p.window_s <= 120
  AND p.delay_s IS NOT NULL
  AND abs(p.delay_s) <= 3 * 3600
  AND extract(isodow FROM coalesce(p.schedule_date, p.service_date)) BETWEEN 1 AND 5;

CREATE TEMP TABLE rc_stop_times AS
SELECT st.feed_id, st.trip_id, st.stop_sequence, st.stop_id,
       coalesce(st.arrival_s, st.departure_s)   AS arrival_s,
       coalesce(st.departure_s, st.arrival_s)   AS departure_s,
       row_number() OVER (PARTITION BY st.feed_id, st.trip_id ORDER BY st.stop_sequence)      AS from_start,
       row_number() OVER (PARTITION BY st.feed_id, st.trip_id ORDER BY st.stop_sequence DESC) AS from_end
FROM gtfs.stop_times st
JOIN (SELECT DISTINCT feed_id, trip_id FROM rc_passages) t USING (feed_id, trip_id);

CREATE TEMP TABLE rc_ends AS
WITH last_timed AS (
    SELECT DISTINCT ON (service_date, trip_id) service_date, trip_id, feed_id, stop_sequence, event,
           scheduled_ts, observed_ts, late_s
    FROM rc_passages
    ORDER BY service_date, trip_id, stop_sequence DESC, (event = 'arrival') DESC
)
SELECT lt.service_date, lt.trip_id, lt.feed_id,
       fin.stop_id                                       AS end_stop,
       lt.scheduled_ts + make_interval(secs => fin.arrival_s
           - CASE WHEN lt.event = 'arrival' THEN at.arrival_s ELSE at.departure_s END) AS end_sched,
       lt.observed_ts                                    AS end_obs,
       lt.late_s                                         AS end_late_s,
       at.from_end <= 4                                  AS near_end,
       lt.event = 'arrival'                              AS exact_end
FROM last_timed lt
JOIN rc_stop_times at ON at.feed_id = lt.feed_id AND at.trip_id = lt.trip_id AND at.stop_sequence = lt.stop_sequence
JOIN rc_stop_times fin ON fin.feed_id = lt.feed_id AND fin.trip_id = lt.trip_id AND fin.from_end = 1;

CREATE TEMP TABLE rc_trips AS
SELECT d.service_date, d.trip_id, d.feed_id, d.vehicle_id,
       d.stop_id AS start_stop, d.scheduled_ts AS start_sched, d.observed_ts AS start_obs, d.late_s AS start_late_s,
       e.end_stop, e.end_sched, e.end_obs,
       CASE WHEN e.near_end THEN e.end_late_s END AS end_late_s,
       e.exact_end,
       CASE
           WHEN extract(hour FROM d.scheduled_ts AT TIME ZONE 'America/Edmonton') BETWEEN 7 AND 8   THEN 'am_peak'
           WHEN extract(hour FROM d.scheduled_ts AT TIME ZONE 'America/Edmonton') BETWEEN 10 AND 13 THEN 'midday'
           WHEN extract(hour FROM d.scheduled_ts AT TIME ZONE 'America/Edmonton') BETWEEN 15 AND 17 THEN 'pm_peak'
       END AS band
FROM rc_passages d
JOIN rc_stop_times f ON f.feed_id = d.feed_id AND f.trip_id = d.trip_id
                    AND f.stop_sequence = d.stop_sequence AND f.from_start = 1
LEFT JOIN rc_ends e ON e.service_date = d.service_date AND e.trip_id = d.trip_id
WHERE d.event = 'departure'
  AND d.vehicle_id IS NOT NULL;

CREATE TEMP TABLE rc_chain AS
WITH ordered AS (
    SELECT t.*,
           lag(t.trip_id)    OVER w AS prev_trip_id,
           lag(t.feed_id)    OVER w AS prev_feed_id,
           lag(t.end_stop)   OVER w AS prev_end_stop,
           lag(t.end_sched)  OVER w AS prev_end_sched,
           lag(t.end_obs)    OVER w AS prev_end_obs,
           lag(t.end_late_s) OVER w AS prev_end_late_s
    FROM rc_trips t
    WINDOW w AS (PARTITION BY t.service_date, t.vehicle_id ORDER BY t.start_sched)
),
stops AS (
    SELECT DISTINCT ON (feed_id, stop_id) feed_id, stop_id, stop_lat, stop_lon
    FROM gtfs.stops
    ORDER BY feed_id, stop_id
)
SELECT o.*,
       extract(epoch FROM o.start_sched - o.prev_end_sched) AS layover_s,
       analysis.dist_m(a.stop_lat, a.stop_lon, b.stop_lat, b.stop_lon) AS gap_m,
       CASE
           WHEN o.prev_trip_id IS NULL THEN 'pull_out'
           WHEN o.prev_end_late_s IS NULL
             OR o.prev_end_obs > o.start_obs
             OR extract(epoch FROM o.start_sched - o.prev_end_sched) NOT BETWEEN 0 AND 3600
             OR analysis.dist_m(a.stop_lat, a.stop_lon, b.stop_lat, b.stop_lon) > 400
             OR a.stop_id IS NULL OR b.stop_id IS NULL THEN 'unlinked'
           ELSE 'chained'
       END AS kind
FROM ordered o
LEFT JOIN stops a ON a.feed_id = o.prev_feed_id AND a.stop_id = o.prev_end_stop
LEFT JOIN stops b ON b.feed_id = o.feed_id AND b.stop_id = o.start_stop;

ALTER TABLE rc_chain ADD COLUMN inherited_s numeric;
UPDATE rc_chain
SET inherited_s = least(start_late_s, greatest(prev_end_late_s - layover_s, 0))
WHERE kind = 'chained';

SELECT :'part' = 'layover' AS want_layover, :'part' = 'diagnose' AS want_diagnose \gset

\if :want_diagnose
COPY (
WITH reasons AS (
    SELECT CASE
               WHEN kind <> 'unlinked'                   THEN kind
               WHEN prev_end_late_s IS NULL              THEN 'previous trip not timed near its end'
               WHEN layover_s < 0                        THEN 'layover negative'
               WHEN layover_s > 3600                     THEN 'layover over 60 min'
               WHEN prev_end_obs > start_obs             THEN 'previous trip ended after this start'
               WHEN gap_m IS NULL                        THEN 'stop location missing'
               WHEN gap_m > 400                          THEN 'ends over 400 m away'
               ELSE 'other'
           END AS reason,
           layover_s
    FROM rc_chain
    WHERE band IS NOT NULL
)
SELECT reason, count(*) AS trips, round(avg(layover_s) / 60.0, 1) AS avg_layover_min
FROM reasons
GROUP BY reason
UNION ALL
SELECT 'share of banded trips timed within 3 stops of the end', NULL, round(avg((end_late_s IS NOT NULL)::int), 3)
FROM rc_trips
WHERE band IS NOT NULL
UNION ALL
SELECT 'share of those ends that are timed final arrivals', NULL, round(avg(exact_end::int), 3)
FROM rc_trips
WHERE band IS NOT NULL AND end_late_s IS NOT NULL
UNION ALL
SELECT 'banded trips timed at first stop', count(*), NULL
FROM rc_trips
WHERE band IS NOT NULL
) TO STDOUT WITH CSV HEADER;
\elif :want_layover
COPY (
WITH banded AS (
    SELECT c.*,
           CASE
               WHEN layover_s < 300  THEN '0-5 min'
               WHEN layover_s < 600  THEN '5-10 min'
               WHEN layover_s < 900  THEN '10-15 min'
               WHEN layover_s < 1800 THEN '15-30 min'
               ELSE '30-60 min'
           END AS layover_band,
           CASE
               WHEN layover_s < 300  THEN 1
               WHEN layover_s < 600  THEN 2
               WHEN layover_s < 900  THEN 3
               WHEN layover_s < 1800 THEN 4
               ELSE 5
           END AS layover_order
    FROM rc_chain c
    WHERE kind = 'chained' AND prev_end_late_s >= 60 AND band IS NOT NULL
)
SELECT layover_band, layover_order,
       count(*)                                                   AS trips,
       round(avg(prev_end_late_s))                                AS avg_arrived_late_s,
       round(avg(start_late_s))                                   AS avg_left_late_s,
       round(sum(least(start_late_s, prev_end_late_s))::numeric
             / nullif(sum(prev_end_late_s), 0), 3)                AS share_carried_over,
       round(avg((start_late_s >= 60)::int), 3)                   AS share_left_late_1min,
       round(avg((start_late_s > 300)::int), 3)                   AS share_left_late_5min
FROM banded
GROUP BY layover_band, layover_order
ORDER BY layover_order
) TO STDOUT WITH CSV HEADER;
\else
COPY (
SELECT band, kind,
       count(*)                                        AS trips,
       round(avg(start_late_s))                        AS avg_start_late_s,
       round(avg(inherited_s))                         AS avg_inherited_s,
       round(avg(start_late_s - inherited_s))          AS avg_fresh_s,
       round(sum(inherited_s) / nullif(sum(start_late_s), 0), 3) AS share_inherited,
       round(avg(prev_end_late_s))                     AS avg_prev_end_late_s,
       round(avg(layover_s) / 60.0, 1)                 AS avg_layover_min
FROM rc_chain
WHERE band IS NOT NULL
GROUP BY band, kind
ORDER BY array_position(ARRAY['am_peak', 'midday', 'pm_peak'], band),
         array_position(ARRAY['chained', 'pull_out', 'unlinked'], kind)
) TO STDOUT WITH CSV HEADER;
\endif
