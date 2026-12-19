"""Write Tableau-ready CSV extracts and a data dictionary to exports/."""

from __future__ import annotations

import argparse
import csv
import io
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import psycopg

from collector import db
from collector.config import Config
from collector.tz import EDMONTON

ROOT = Path(__file__).resolve().parent.parent
LOCAL = "'America/Edmonton'"
STORY_ROUTES = ("56", "127")

DAY_FIELDS = """
       to_char({d}, 'Dy') AS day_name,
       CASE WHEN extract(isodow FROM {d}) <= 5 THEN 'Weekday' ELSE 'Weekend' END AS day_type"""

ETS_ROUTES = """
ets_routes AS (
    SELECT DISTINCT ON (r.route_id) r.route_id, r.route_short_name, r.route_long_name,
           CASE WHEN r.route_short_name LIKE '%%X' THEN 'Express'
                WHEN r.route_short_name ~ '^6[0-9]{2}$' THEN 'School'
                ELSE 'Regular' END AS route_kind
    FROM gtfs.routes r
    JOIN gtfs.feeds f ON f.feed_id = r.feed_id
    JOIN analysis.route_agency ra ON ra.feed_id = r.feed_id AND ra.route_id = r.route_id
    WHERE ra.is_ets
    ORDER BY r.route_id, f.fetched_at DESC
)"""

OTP_COUNTS = """count(*) AS events,
           count(*) FILTER (WHERE status = 'on_time') AS n_on_time,
           count(*) FILTER (WHERE status = 'early') AS n_early,
           count(*) FILTER (WHERE status = 'late') AS n_late,
           round(100.0 * avg((status = 'on_time')::int), 1) AS pct_on_time,
           round(100.0 * avg((status = 'early')::int), 1) AS pct_early,
           round(100.0 * avg((status = 'late')::int), 1) AS pct_late,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY delay_s) AS median_delay_s"""

EWT = """round((sum(actual_headway_s::float8 ^ 2) / (2 * sum(actual_headway_s))
                  - sum(scheduled_headway_s::float8 ^ 2) / (2 * sum(scheduled_headway_s)))::numeric)"""

NETWORK_DAILY = f"""
WITH otp AS (
    SELECT coalesce(schedule_date, service_date) AS day, {OTP_COUNTS},
           to_char(min(observed_ts) AT TIME ZONE {LOCAL}, 'YYYY-MM-DD HH24:MI') AS first_event_local,
           to_char(max(observed_ts) AT TIME ZONE {LOCAL}, 'YYYY-MM-DD HH24:MI') AS last_event_local
    FROM analysis.stop_events
    WHERE is_ets AND status IN ('on_time', 'early', 'late')
      AND coalesce(schedule_date, service_date) BETWEEN %(date_from)s AND %(date_to)s
    GROUP BY 1
),
ets AS (
    SELECT coalesce(schedule_date, service_date) AS day,
           count(*) AS ets_departures,
           count(*) FILTER (WHERE ets_status = 'on_time') AS ets_n_on_time,
           count(*) FILTER (WHERE ets_status = 'early') AS ets_n_early,
           count(*) FILTER (WHERE on_time_allowing_30s) AS ets_n_on_time_allowing_30s
    FROM analysis.ets_standard_events
    WHERE is_ets AND event = 'departure'
    GROUP BY 1
),
bunch AS (
    SELECT schedule_date AS day, count(*) AS headway_events,
           count(*) FILTER (WHERE spacing = 'bunched') AS n_bunched,
           count(*) FILTER (WHERE spacing = 'gap') AS n_gap,
           {EWT} AS excess_wait_s
    FROM analysis.headway_events
    WHERE is_ets AND actual_headway_s > 0
    GROUP BY 1
),
delivery AS (
    SELECT s.schedule_date AS day,
           count(*) FILTER (WHERE s.status NOT IN ('no_data', 'not_in_feed')) AS trips_judged,
           count(*) FILTER (WHERE s.status IN ('ran', 'partial')) AS trips_delivered,
           count(*) FILTER (WHERE s.status = 'missing') AS trips_missing,
           count(*) FILTER (WHERE s.status = 'cancelled') AS trips_cancelled
    FROM analysis.trip_status s
    JOIN analysis.feed_by_date f ON f.service_date = s.schedule_date
    JOIN analysis.route_agency ra ON ra.feed_id = f.feed_id AND ra.route_id = s.route_id
    WHERE ra.is_ets
    GROUP BY 1
)
SELECT otp.day AS service_date, {DAY_FIELDS.format(d='otp.day')},
       otp.first_event_local, otp.last_event_local,
       otp.events, otp.n_on_time, otp.n_early, otp.n_late, otp.pct_on_time, otp.pct_early, otp.pct_late,
       otp.median_delay_s,
       ets.ets_departures, ets.ets_n_on_time, ets.ets_n_early, ets.ets_n_on_time_allowing_30s,
       round(100.0 * ets.ets_n_on_time / nullif(ets.ets_departures, 0), 1) AS ets_pct_on_time,
       round(100.0 * ets.ets_n_on_time_allowing_30s / nullif(ets.ets_departures, 0), 1) AS ets_pct_on_time_allowing_30s,
       bunch.headway_events, bunch.n_bunched, bunch.n_gap,
       round(100.0 * bunch.n_bunched / nullif(bunch.headway_events, 0), 1) AS pct_bunched,
       round(100.0 * bunch.n_gap / nullif(bunch.headway_events, 0), 1) AS pct_gap,
       bunch.excess_wait_s,
       delivery.trips_judged, delivery.trips_delivered, delivery.trips_missing, delivery.trips_cancelled,
       round(100.0 * delivery.trips_missing / nullif(delivery.trips_judged, 0), 1) AS pct_missing
FROM otp
LEFT JOIN ets USING (day)
LEFT JOIN bunch USING (day)
LEFT JOIN delivery USING (day)
ORDER BY otp.day
"""

ROUTES = f"""
WITH {ETS_ROUTES},
otp AS (
    SELECT route_id, {OTP_COUNTS},
           percentile_cont(0.9) WITHIN GROUP (ORDER BY delay_s) AS p90_delay_s
    FROM analysis.stop_events
    WHERE is_ets AND status IN ('on_time', 'early', 'late')
      AND coalesce(schedule_date, service_date) BETWEEN %(date_from)s AND %(date_to)s
    GROUP BY route_id
),
ets AS (
    SELECT route_id, count(*) AS ets_departures,
           count(*) FILTER (WHERE ets_status = 'on_time') AS ets_n_on_time,
           count(*) FILTER (WHERE ets_status = 'early') AS ets_n_early,
           count(*) FILTER (WHERE on_time_allowing_30s) AS ets_n_on_time_allowing_30s
    FROM analysis.ets_standard_events
    WHERE is_ets AND event = 'departure'
      AND coalesce(schedule_date, service_date) BETWEEN %(date_from)s AND %(date_to)s
    GROUP BY route_id
),
bunch AS (
    SELECT route_id, count(*) AS headway_events,
           count(*) FILTER (WHERE spacing = 'bunched') AS n_bunched,
           count(*) FILTER (WHERE spacing = 'gap') AS n_gap,
           {EWT} AS excess_wait_s
    FROM analysis.headway_events
    WHERE is_ets AND actual_headway_s > 0 AND schedule_date BETWEEN %(date_from)s AND %(date_to)s
    GROUP BY route_id
),
delivery AS (
    SELECT route_id,
           count(*) FILTER (WHERE status NOT IN ('no_data', 'not_in_feed')) AS trips_judged,
           count(*) FILTER (WHERE status IN ('ran', 'partial')) AS trips_delivered,
           count(*) FILTER (WHERE status = 'missing') AS trips_missing,
           count(*) FILTER (WHERE status = 'cancelled') AS trips_cancelled
    FROM analysis.trip_status
    WHERE schedule_date BETWEEN %(date_from)s AND %(date_to)s
    GROUP BY route_id
)
SELECT r.route_id, r.route_short_name, r.route_long_name, r.route_kind,
       otp.events, otp.n_on_time, otp.n_early, otp.n_late, otp.pct_on_time, otp.pct_early, otp.pct_late,
       otp.median_delay_s, otp.p90_delay_s,
       ets.ets_departures, ets.ets_n_on_time, ets.ets_n_early, ets.ets_n_on_time_allowing_30s,
       round(100.0 * ets.ets_n_on_time / nullif(ets.ets_departures, 0), 1) AS ets_pct_on_time,
       round(100.0 * ets.ets_n_on_time_allowing_30s / nullif(ets.ets_departures, 0), 1) AS ets_pct_on_time_allowing_30s,
       bunch.headway_events, bunch.n_bunched, bunch.n_gap,
       round(100.0 * bunch.n_bunched / nullif(bunch.headway_events, 0), 1) AS pct_bunched,
       round(100.0 * bunch.n_gap / nullif(bunch.headway_events, 0), 1) AS pct_gap,
       bunch.excess_wait_s,
       delivery.trips_judged, delivery.trips_delivered, delivery.trips_missing, delivery.trips_cancelled,
       round(100.0 * delivery.trips_missing / nullif(delivery.trips_judged, 0), 1) AS pct_missing
FROM ets_routes r
LEFT JOIN otp USING (route_id)
LEFT JOIN ets USING (route_id)
LEFT JOIN bunch USING (route_id)
LEFT JOIN delivery USING (route_id)
WHERE otp.events IS NOT NULL OR delivery.trips_judged > 0
ORDER BY r.route_short_name
"""

ROUTE_HOUR = f"""
WITH {ETS_ROUTES}
SELECT e.route_id, r.route_short_name, r.route_kind,
       e.iso_dow, {DAY_FIELDS.format(d="coalesce(e.schedule_date, e.service_date)")},
       e.local_hour,
       {OTP_COUNTS.replace("status", "e.status").replace("delay_s)", "e.delay_s)")}
FROM analysis.stop_events e
JOIN ets_routes r USING (route_id)
WHERE e.is_ets AND e.status IN ('on_time', 'early', 'late')
  AND coalesce(e.schedule_date, e.service_date) BETWEEN %(date_from)s AND %(date_to)s
GROUP BY e.route_id, r.route_short_name, r.route_kind, e.iso_dow, 5, 6, e.local_hour
ORDER BY r.route_short_name, e.iso_dow, e.local_hour
"""

STOP_ROUTE = f"""
WITH {ETS_ROUTES},
headsigns AS (
    SELECT DISTINCT ON (t.route_id, t.direction_id) t.route_id, t.direction_id, t.trip_headsign
    FROM analysis.stop_events e
    JOIN gtfs.trips t ON t.feed_id = e.feed_id AND t.trip_id = e.trip_id
    WHERE e.is_ets AND coalesce(e.schedule_date, e.service_date) BETWEEN %(date_from)s AND %(date_to)s
    GROUP BY t.route_id, t.direction_id, t.trip_headsign
    ORDER BY t.route_id, t.direction_id, count(*) DESC
)
SELECT e.route_id, r.route_short_name, e.direction_id, h.trip_headsign AS headsign,
       e.stop_id, max(s.stop_name) AS stop_name, max(s.stop_lat) AS stop_lat, max(s.stop_lon) AS stop_lon,
       min(e.stop_sequence) AS stop_order, max(coalesce(e.timepoint, 0)) AS is_timepoint,
       {OTP_COUNTS.replace("status", "e.status").replace("delay_s)", "e.delay_s)")},
       round(avg(e.delay_s)) AS avg_delay_s,
       percentile_cont(0.9) WITHIN GROUP (ORDER BY e.delay_s) AS p90_delay_s
FROM analysis.stop_events e
JOIN ets_routes r USING (route_id)
JOIN gtfs.stops s ON s.feed_id = e.feed_id AND s.stop_id = e.stop_id
LEFT JOIN headsigns h ON h.route_id = e.route_id AND h.direction_id IS NOT DISTINCT FROM e.direction_id
WHERE e.is_ets AND e.status IN ('on_time', 'early', 'late')
  AND coalesce(e.schedule_date, e.service_date) BETWEEN %(date_from)s AND %(date_to)s
GROUP BY e.route_id, r.route_short_name, e.direction_id, h.trip_headsign, e.stop_id
ORDER BY r.route_short_name, e.direction_id, stop_order
"""

ROUTE_SHAPES = f"""
WITH {ETS_ROUTES},
usage AS (
    SELECT t.feed_id, t.route_id, t.direction_id, t.shape_id, count(*) AS n
    FROM analysis.stop_passages p
    JOIN gtfs.trips t ON t.feed_id = p.feed_id AND t.trip_id = p.trip_id
    WHERE coalesce(p.schedule_date, p.service_date) BETWEEN %(date_from)s AND %(date_to)s
      AND t.shape_id IS NOT NULL
    GROUP BY t.feed_id, t.route_id, t.direction_id, t.shape_id
),
main_shape AS (
    SELECT DISTINCT ON (route_id, direction_id) feed_id, route_id, direction_id, shape_id
    FROM usage ORDER BY route_id, direction_id, n DESC
)
SELECT m.route_id, r.route_short_name, m.direction_id, m.shape_id,
       sh.shape_pt_sequence AS point_order, sh.shape_pt_lat AS lat, sh.shape_pt_lon AS lon
FROM main_shape m
JOIN ets_routes r USING (route_id)
JOIN gtfs.shapes sh ON sh.feed_id = m.feed_id AND sh.shape_id = m.shape_id
ORDER BY r.route_short_name, m.direction_id, sh.shape_pt_sequence
"""

HEADWAYS = f"""
WITH {ETS_ROUTES}
SELECT h.schedule_date AS service_date, {DAY_FIELDS.format(d='h.schedule_date')},
       h.route_id, r.route_short_name, h.direction_id, t.trip_headsign AS headsign,
       h.stop_id, s.stop_name, s.stop_lat, s.stop_lon,
       to_char(h.observed_ts AT TIME ZONE {LOCAL}, 'YYYY-MM-DD HH24:MI:SS') AS observed_local,
       h.local_hour, h.trip_id, h.prev_trip_id,
       h.actual_headway_s, h.scheduled_headway_s, round(h.headway_ratio::numeric, 2) AS headway_ratio, h.spacing
FROM analysis.headway_events h
JOIN ets_routes r USING (route_id)
JOIN analysis.feed_by_date f ON f.service_date = h.schedule_date
JOIN gtfs.stops s ON s.feed_id = f.feed_id AND s.stop_id = h.stop_id
JOIN gtfs.trips t ON t.feed_id = f.feed_id AND t.trip_id = h.trip_id
JOIN gtfs.stop_times st ON st.feed_id = f.feed_id AND st.trip_id = h.trip_id AND st.stop_sequence = h.stop_sequence
WHERE h.is_ets AND h.actual_headway_s > 0 AND h.schedule_date BETWEEN %(date_from)s AND %(date_to)s
  AND (%(all_headway_stops)s OR st.timepoint = 1 OR s.stop_name ILIKE '%%Transit Centre%%')
ORDER BY h.schedule_date, r.route_short_name, h.direction_id, h.stop_id, h.observed_ts
"""

TRIPS = f"""
WITH {ETS_ROUTES}
SELECT s.schedule_date AS service_date, {DAY_FIELDS.format(d='s.schedule_date')},
       s.route_id, r.route_short_name, r.route_kind, s.direction_id, t.trip_headsign AS headsign, s.trip_id,
       to_char(s.scheduled_start AT TIME ZONE {LOCAL}, 'YYYY-MM-DD HH24:MI') AS scheduled_start_local,
       to_char(s.scheduled_end AT TIME ZONE {LOCAL}, 'YYYY-MM-DD HH24:MI') AS scheduled_end_local,
       extract(hour FROM s.scheduled_start AT TIME ZONE {LOCAL})::int AS start_hour,
       s.status, s.stops_scheduled, s.stops_observed
FROM analysis.trip_status s
JOIN ets_routes r USING (route_id)
JOIN analysis.feed_by_date f ON f.service_date = s.schedule_date
JOIN gtfs.trips t ON t.feed_id = f.feed_id AND t.trip_id = s.trip_id
WHERE s.schedule_date BETWEEN %(date_from)s AND %(date_to)s
ORDER BY s.schedule_date, r.route_short_name, s.scheduled_start
"""


NETWORK_SUMMARY = f"""
WITH otp AS (
    SELECT {OTP_COUNTS}
    FROM analysis.stop_events
    WHERE is_ets AND status IN ('on_time', 'early', 'late')
      AND coalesce(schedule_date, service_date) BETWEEN %(date_from)s AND %(date_to)s
),
ets AS (
    SELECT count(*) AS ets_departures,
           count(*) FILTER (WHERE ets_status = 'on_time') AS ets_n_on_time,
           count(*) FILTER (WHERE ets_status = 'early') AS ets_n_early,
           count(*) FILTER (WHERE on_time_allowing_30s) AS ets_n_on_time_allowing_30s
    FROM analysis.ets_standard_events
    WHERE is_ets AND event = 'departure'
      AND coalesce(schedule_date, service_date) BETWEEN %(date_from)s AND %(date_to)s
),
bunch AS (
    SELECT count(*) AS headway_events,
           count(*) FILTER (WHERE spacing = 'bunched') AS n_bunched,
           count(*) FILTER (WHERE spacing = 'gap') AS n_gap,
           {EWT} AS excess_wait_s
    FROM analysis.headway_events
    WHERE is_ets AND actual_headway_s > 0 AND schedule_date BETWEEN %(date_from)s AND %(date_to)s
),
delivery AS (
    SELECT count(*) FILTER (WHERE s.status NOT IN ('no_data', 'not_in_feed')) AS trips_judged,
           count(*) FILTER (WHERE s.status IN ('ran', 'partial')) AS trips_delivered,
           count(*) FILTER (WHERE s.status = 'missing') AS trips_missing,
           count(*) FILTER (WHERE s.status = 'cancelled') AS trips_cancelled
    FROM analysis.trip_status s
    JOIN analysis.feed_by_date f ON f.service_date = s.schedule_date
    JOIN analysis.route_agency ra ON ra.feed_id = f.feed_id AND ra.route_id = s.route_id
    WHERE ra.is_ets AND s.schedule_date BETWEEN %(date_from)s AND %(date_to)s
)
SELECT %(date_from)s::date AS date_from, %(date_to)s::date AS date_to,
       otp.events, otp.n_on_time, otp.n_early, otp.n_late, otp.pct_on_time, otp.pct_early, otp.pct_late,
       otp.median_delay_s,
       ets.ets_departures, ets.ets_n_on_time, ets.ets_n_early, ets.ets_n_on_time_allowing_30s,
       round(100.0 * ets.ets_n_on_time / nullif(ets.ets_departures, 0), 1) AS ets_pct_on_time,
       round(100.0 * ets.ets_n_on_time_allowing_30s / nullif(ets.ets_departures, 0), 1) AS ets_pct_on_time_allowing_30s,
       bunch.headway_events, bunch.n_bunched, bunch.n_gap,
       round(100.0 * bunch.n_bunched / nullif(bunch.headway_events, 0), 1) AS pct_bunched,
       round(100.0 * bunch.n_gap / nullif(bunch.headway_events, 0), 1) AS pct_gap,
       bunch.excess_wait_s,
       delivery.trips_judged, delivery.trips_delivered, delivery.trips_missing, delivery.trips_cancelled,
       round(100.0 * delivery.trips_missing / nullif(delivery.trips_judged, 0), 1) AS pct_missing
FROM otp, ets, bunch, delivery
"""

STORY_PASSAGES = f"""
WITH {ETS_ROUTES}
SELECT coalesce(p.schedule_date, p.service_date) AS service_date,
       {DAY_FIELDS.format(d='coalesce(p.schedule_date, p.service_date)')},
       p.route_id, r.route_short_name, p.direction_id, t.trip_headsign AS headsign, p.trip_id, p.vehicle_id,
       p.stop_sequence, p.stop_id, s.stop_name, coalesce(p.timepoint, 0) AS is_timepoint, p.event,
       to_char(p.scheduled_ts AT TIME ZONE {LOCAL}, 'YYYY-MM-DD HH24:MI:SS') AS scheduled_local,
       to_char(p.observed_ts AT TIME ZONE {LOCAL}, 'YYYY-MM-DD HH24:MI:SS') AS observed_local,
       p.delay_s, p.window_s
FROM analysis.stop_passages p
JOIN ets_routes r USING (route_id)
JOIN gtfs.trips t ON t.feed_id = p.feed_id AND t.trip_id = p.trip_id
JOIN gtfs.stops s ON s.feed_id = p.feed_id AND s.stop_id = p.stop_id
WHERE ltrim(r.route_short_name, '0') = ANY(%(story_routes)s)
  AND p.window_s <= 120 AND p.delay_s IS NOT NULL
  AND coalesce(p.schedule_date, p.service_date) BETWEEN %(date_from)s AND %(date_to)s
ORDER BY r.route_short_name, service_date, p.scheduled_ts, p.trip_id, p.stop_sequence
"""

MAP_LAYERS = f"""
WITH {ETS_ROUTES},
usage AS (
    SELECT t.feed_id, t.route_id, t.direction_id, t.shape_id, count(*) AS n
    FROM analysis.stop_passages p
    JOIN gtfs.trips t ON t.feed_id = p.feed_id AND t.trip_id = p.trip_id
    WHERE coalesce(p.schedule_date, p.service_date) BETWEEN %(date_from)s AND %(date_to)s
      AND t.shape_id IS NOT NULL
    GROUP BY t.feed_id, t.route_id, t.direction_id, t.shape_id
),
main_shape AS (
    SELECT DISTINCT ON (route_id, direction_id) feed_id, route_id, direction_id, shape_id
    FROM usage ORDER BY route_id, direction_id, n DESC
),
headsigns AS (
    SELECT DISTINCT ON (t.route_id, t.direction_id) t.route_id, t.direction_id, t.trip_headsign
    FROM analysis.stop_events e
    JOIN gtfs.trips t ON t.feed_id = e.feed_id AND t.trip_id = e.trip_id
    WHERE e.is_ets AND coalesce(e.schedule_date, e.service_date) BETWEEN %(date_from)s AND %(date_to)s
    GROUP BY t.route_id, t.direction_id, t.trip_headsign
    ORDER BY t.route_id, t.direction_id, count(*) DESC
),
stops AS (
    SELECT 'stop' AS layer, e.route_id, r.route_short_name, e.direction_id, h.trip_headsign AS headsign,
           NULL::integer AS point_order, max(s.stop_lat) AS lat, max(s.stop_lon) AS lon,
           e.stop_id, max(s.stop_name) AS stop_name, min(e.stop_sequence) AS stop_order,
           max(coalesce(e.timepoint, 0)) AS is_timepoint,
           count(*) AS events,
           count(*) FILTER (WHERE e.status = 'on_time') AS n_on_time,
           count(*) FILTER (WHERE e.status = 'early') AS n_early,
           count(*) FILTER (WHERE e.status = 'late') AS n_late,
           round(avg(e.delay_s)) AS avg_delay_s,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY e.delay_s) AS median_delay_s
    FROM analysis.stop_events e
    JOIN ets_routes r USING (route_id)
    JOIN gtfs.stops s ON s.feed_id = e.feed_id AND s.stop_id = e.stop_id
    LEFT JOIN headsigns h ON h.route_id = e.route_id AND h.direction_id IS NOT DISTINCT FROM e.direction_id
    WHERE e.is_ets AND e.status IN ('on_time', 'early', 'late')
      AND coalesce(e.schedule_date, e.service_date) BETWEEN %(date_from)s AND %(date_to)s
    GROUP BY e.route_id, r.route_short_name, e.direction_id, h.trip_headsign, e.stop_id
),
shapes AS (
    SELECT 'shape' AS layer, m.route_id, r.route_short_name, m.direction_id, h.trip_headsign AS headsign,
           sh.shape_pt_sequence AS point_order, sh.shape_pt_lat AS lat, sh.shape_pt_lon AS lon,
           NULL::text AS stop_id, NULL::text AS stop_name, NULL::integer AS stop_order, NULL::integer AS is_timepoint,
           NULL::bigint AS events, NULL::bigint AS n_on_time, NULL::bigint AS n_early, NULL::bigint AS n_late,
           NULL::numeric AS avg_delay_s, NULL::float8 AS median_delay_s
    FROM main_shape m
    JOIN ets_routes r USING (route_id)
    JOIN gtfs.shapes sh ON sh.feed_id = m.feed_id AND sh.shape_id = m.shape_id
    LEFT JOIN headsigns h ON h.route_id = m.route_id AND h.direction_id IS NOT DISTINCT FROM m.direction_id
)
SELECT * FROM shapes
UNION ALL
SELECT * FROM stops
ORDER BY route_short_name, direction_id, layer, point_order, stop_order
"""

HOTSPOT_MIN_GAIN_S = 15
HOTSPOT_S_PER_MIN = 15
MIN_SEGMENT_TRIPS = 30

BANDS = """
CASE
    WHEN extract(hour FROM {ts} AT TIME ZONE 'America/Edmonton') BETWEEN 7 AND 8   THEN 'am_peak'
    WHEN extract(hour FROM {ts} AT TIME ZONE 'America/Edmonton') BETWEEN 10 AND 13 THEN 'midday'
    WHEN extract(hour FROM {ts} AT TIME ZONE 'America/Edmonton') BETWEEN 15 AND 17 THEN 'pm_peak'
END"""

DELAY_SPLIT_PREP = [
    "DROP TABLE IF EXISTS pg_temp.ds_events, pg_temp.ds_trip_stops, pg_temp.ds_gains, pg_temp.ds_segments",
    """
CREATE TEMP TABLE ds_events AS
SELECT e.service_date, e.trip_id, e.feed_id, e.route_id, e.direction_id,
       e.stop_sequence, e.stop_id, e.delay_s, e.scheduled_ts
FROM analysis.stop_events e
JOIN gtfs.routes r ON r.feed_id = e.feed_id AND r.route_id = e.route_id
WHERE e.is_ets
  AND e.status IN ('on_time', 'early', 'late')
  AND coalesce(r.route_short_name, '') !~ '^6[0-9]{2}$'
  AND e.iso_dow BETWEEN 1 AND 5
  AND coalesce(e.schedule_date, e.service_date) BETWEEN %(date_from)s AND %(date_to)s
""",
    """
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
WHERE timepoint = 1 AND NOT is_last
""",
    f"""
CREATE TEMP TABLE ds_gains AS
WITH seq AS (
    SELECT ev.*, ts.tp_rank, ts.n_tp,
           lag(ev.stop_id) OVER w AS prev_stop_id,
           greatest(ev.delay_s, 0) - lag(greatest(ev.delay_s, 0)) OVER w AS gain_s,
           extract(epoch FROM ev.scheduled_ts - lag(ev.scheduled_ts) OVER w) AS sched_s,
           first_value(greatest(ev.delay_s, 0)) OVER w AS start_late_s,
           first_value(ev.scheduled_ts) OVER w AS trip_start_ts,
           min(ts.tp_rank) OVER (PARTITION BY ev.service_date, ev.trip_id) AS first_rank,
           count(*)        OVER (PARTITION BY ev.service_date, ev.trip_id) AS n_timed
    FROM ds_events ev
    JOIN ds_trip_stops ts USING (feed_id, trip_id, stop_sequence)
    WINDOW w AS (PARTITION BY ev.service_date, ev.trip_id ORDER BY ev.stop_sequence)
)
SELECT service_date, trip_id, feed_id, route_id, direction_id, stop_sequence, prev_stop_id, stop_id,
       greatest(delay_s, 0) AS late_s, gain_s, sched_s, start_late_s,
       {BANDS.format(ts="trip_start_ts")} AS band
FROM seq
WHERE first_rank = 1
  AND n_tp >= 2
  AND n_timed >= 0.8 * n_tp
""",
    "DELETE FROM ds_gains WHERE band IS NULL",
    f"""
CREATE TEMP TABLE ds_segments AS
SELECT route_id, direction_id, prev_stop_id, stop_id,
       avg(gain_s)                                  AS avg_gain_s,
       avg(sched_s)                                 AS avg_sched_s,
       avg(gain_s) / nullif(avg(sched_s) / 60.0, 0) AS gain_per_min_s,
       avg(gain_s) FILTER (WHERE band = 'am_peak')  AS am_gain_s,
       avg(gain_s) FILTER (WHERE band = 'midday')   AS midday_gain_s,
       avg(gain_s) FILTER (WHERE band = 'pm_peak')  AS pm_gain_s,
       count(*)                                     AS trips,
       count(*) >= {MIN_SEGMENT_TRIPS}
           AND avg(gain_s) >= {HOTSPOT_MIN_GAIN_S}
           AND avg(gain_s) / nullif(avg(sched_s) / 60.0, 0) >= {HOTSPOT_S_PER_MIN} AS is_hotspot
FROM ds_gains
WHERE gain_s IS NOT NULL
GROUP BY route_id, direction_id, prev_stop_id, stop_id
""",
    "ANALYZE ds_gains",
]

DELAY_SPLIT = f"""
WITH {ETS_ROUTES},
trips AS (
    SELECT g.band, g.route_id, g.service_date, g.trip_id,
           max(g.start_late_s) AS carried_in_s,
           coalesce(sum(g.gain_s) FILTER (WHERE s.trips >= {MIN_SEGMENT_TRIPS} AND s.is_hotspot), 0)     AS hotspot_s,
           coalesce(sum(g.gain_s) FILTER (WHERE s.trips >= {MIN_SEGMENT_TRIPS} AND NOT s.is_hotspot), 0) AS gradual_s,
           coalesce(sum(g.gain_s) FILTER (WHERE s.trips < {MIN_SEGMENT_TRIPS}), 0)                       AS unclassified_s,
           (array_agg(g.late_s ORDER BY g.stop_sequence DESC))[1]                                        AS end_late_s
    FROM ds_gains g
    LEFT JOIN ds_segments s
      ON s.route_id = g.route_id AND s.direction_id IS NOT DISTINCT FROM g.direction_id
     AND s.prev_stop_id = g.prev_stop_id AND s.stop_id = g.stop_id
    GROUP BY g.band, g.route_id, g.service_date, g.trip_id
)
SELECT r.route_id, r.route_short_name, r.route_kind, t.band,
       CASE t.band WHEN 'am_peak' THEN 'AM peak' WHEN 'midday' THEN 'Midday' ELSE 'PM peak' END AS band_label,
       array_position(ARRAY['am_peak', 'midday', 'pm_peak'], t.band) AS band_order,
       count(*)              AS trips,
       sum(t.end_late_s)     AS sum_end_late_s,
       sum(t.carried_in_s)   AS sum_carried_in_s,
       sum(t.hotspot_s)      AS sum_hotspot_s,
       sum(t.gradual_s)      AS sum_gradual_s,
       sum(t.unclassified_s) AS sum_unclassified_s
FROM trips t
JOIN ets_routes r USING (route_id)
GROUP BY r.route_id, r.route_short_name, r.route_kind, t.band
ORDER BY r.route_short_name, band_order
"""

DELAY_SEGMENTS = f"""
WITH {ETS_ROUTES},
usage AS (
    SELECT t.feed_id, t.route_id, t.direction_id, t.shape_id, count(*) AS n
    FROM (SELECT DISTINCT service_date, trip_id, feed_id FROM ds_gains) g
    JOIN gtfs.trips t ON t.feed_id = g.feed_id AND t.trip_id = g.trip_id
    WHERE t.shape_id IS NOT NULL
    GROUP BY t.feed_id, t.route_id, t.direction_id, t.shape_id
),
main_shape AS (
    SELECT DISTINCT ON (route_id, direction_id) feed_id, route_id, direction_id, shape_id
    FROM usage ORDER BY route_id, direction_id, n DESC
),
stops AS (
    SELECT DISTINCT ON (stop_id) stop_id, stop_name, stop_lat, stop_lon
    FROM gtfs.stops ORDER BY stop_id, feed_id DESC
),
seg AS (
    SELECT s.*, r.route_short_name, r.route_kind, m.feed_id AS shape_feed_id, m.shape_id,
           a.stop_name AS from_stop, a.stop_lat AS from_lat, a.stop_lon AS from_lon,
           b.stop_name AS to_stop, b.stop_lat AS to_lat, b.stop_lon AS to_lon,
           concat_ws('-', r.route_short_name, s.direction_id, s.prev_stop_id, s.stop_id) AS segment_id
    FROM ds_segments s
    JOIN ets_routes r USING (route_id)
    JOIN stops a ON a.stop_id = s.prev_stop_id
    JOIN stops b ON b.stop_id = s.stop_id
    LEFT JOIN main_shape m ON m.route_id = s.route_id AND m.direction_id IS NOT DISTINCT FROM s.direction_id
    WHERE s.trips >= {MIN_SEGMENT_TRIPS}
),
ends AS (
    SELECT seg.*, fp.seq AS from_pt
    FROM seg
    LEFT JOIN LATERAL (
        SELECT sh.shape_pt_sequence AS seq FROM gtfs.shapes sh
        WHERE sh.feed_id = seg.shape_feed_id AND sh.shape_id = seg.shape_id
        ORDER BY analysis.dist_m(seg.from_lat, seg.from_lon, sh.shape_pt_lat, sh.shape_pt_lon), sh.shape_pt_sequence
        LIMIT 1
    ) fp ON true
),
ends2 AS (
    SELECT ends.*, tp.seq AS to_pt
    FROM ends
    LEFT JOIN LATERAL (
        SELECT sh.shape_pt_sequence AS seq FROM gtfs.shapes sh
        WHERE sh.feed_id = ends.shape_feed_id AND sh.shape_id = ends.shape_id AND sh.shape_pt_sequence >= ends.from_pt
        ORDER BY analysis.dist_m(ends.to_lat, ends.to_lon, sh.shape_pt_lat, sh.shape_pt_lon), sh.shape_pt_sequence
        LIMIT 1
    ) tp ON true
),
pts AS (
    SELECT segment_id, 0 AS k, from_lat AS lat, from_lon AS lon FROM ends2
    UNION ALL
    SELECT e.segment_id, sh.shape_pt_sequence, sh.shape_pt_lat, sh.shape_pt_lon
    FROM ends2 e
    JOIN gtfs.shapes sh ON sh.feed_id = e.shape_feed_id AND sh.shape_id = e.shape_id
     AND sh.shape_pt_sequence > e.from_pt AND sh.shape_pt_sequence < e.to_pt
    UNION ALL
    SELECT segment_id, 2147483647, to_lat, to_lon FROM ends2
)
SELECT e.segment_id, e.route_id, e.route_short_name, e.route_kind, e.direction_id,
       e.from_stop, e.to_stop, e.trips,
       round((e.avg_sched_s / 60.0)::numeric, 1) AS sched_min,
       round(e.avg_gain_s::numeric)              AS avg_gain_s,
       round(e.gain_per_min_s::numeric, 1)       AS gain_per_min_s,
       round(e.am_gain_s::numeric)               AS am_gain_s,
       round(e.midday_gain_s::numeric)           AS midday_gain_s,
       round(e.pm_gain_s::numeric)               AS pm_gain_s,
       CASE WHEN e.is_hotspot THEN 'yes' ELSE 'no' END AS is_hotspot,
       row_number() OVER (PARTITION BY e.segment_id ORDER BY p.k) AS point_order,
       p.lat, p.lon
FROM ends2 e
JOIN pts p USING (segment_id)
ORDER BY e.avg_gain_s DESC, e.segment_id, point_order
"""

MAX_LAYOVER_S = 3600
TERMINAL_RADIUS_M = 400
END_STOPS = 4

RECOVERY_PREP = [
    "DROP TABLE IF EXISTS pg_temp.rc_passages, pg_temp.rc_stop_times, pg_temp.rc_ends, pg_temp.rc_trips, "
    "pg_temp.rc_chain",
    """
CREATE TEMP TABLE rc_passages AS
SELECT p.service_date, p.trip_id, p.feed_id, p.route_id, p.vehicle_id, p.stop_sequence, p.stop_id, p.event,
       p.scheduled_ts, p.observed_ts, greatest(p.delay_s, 0) AS late_s
FROM analysis.stop_passages p
JOIN gtfs.routes r ON r.feed_id = p.feed_id AND r.route_id = p.route_id
LEFT JOIN analysis.route_agency ra ON ra.feed_id = p.feed_id AND ra.route_id = p.route_id
WHERE coalesce(ra.is_ets, true)
  AND coalesce(r.route_short_name, '') !~ '^6[0-9]{2}$'
  AND p.window_s <= 120
  AND p.delay_s IS NOT NULL
  AND abs(p.delay_s) <= 3 * 3600
  AND extract(isodow FROM coalesce(p.schedule_date, p.service_date)) BETWEEN 1 AND 5
  AND coalesce(p.schedule_date, p.service_date) BETWEEN %(date_from)s AND %(date_to)s
""",
    """
CREATE TEMP TABLE rc_stop_times AS
SELECT st.feed_id, st.trip_id, st.stop_sequence, st.stop_id,
       coalesce(st.arrival_s, st.departure_s) AS arrival_s,
       coalesce(st.departure_s, st.arrival_s) AS departure_s,
       row_number() OVER (PARTITION BY st.feed_id, st.trip_id ORDER BY st.stop_sequence)      AS from_start,
       row_number() OVER (PARTITION BY st.feed_id, st.trip_id ORDER BY st.stop_sequence DESC) AS from_end
FROM gtfs.stop_times st
JOIN (SELECT DISTINCT feed_id, trip_id FROM rc_passages) t USING (feed_id, trip_id)
""",
    f"""
CREATE TEMP TABLE rc_ends AS
WITH last_timed AS (
    SELECT DISTINCT ON (service_date, trip_id) service_date, trip_id, feed_id, stop_sequence, event,
           scheduled_ts, observed_ts, late_s
    FROM rc_passages
    ORDER BY service_date, trip_id, stop_sequence DESC, (event = 'arrival') DESC
)
SELECT lt.service_date, lt.trip_id, fin.stop_id AS end_stop,
       lt.scheduled_ts + make_interval(secs => fin.arrival_s
           - CASE WHEN lt.event = 'arrival' THEN at.arrival_s ELSE at.departure_s END) AS end_sched,
       lt.observed_ts AS end_obs,
       CASE WHEN at.from_end <= {END_STOPS} THEN lt.late_s END AS end_late_s
FROM last_timed lt
JOIN rc_stop_times at ON at.feed_id = lt.feed_id AND at.trip_id = lt.trip_id AND at.stop_sequence = lt.stop_sequence
JOIN rc_stop_times fin ON fin.feed_id = lt.feed_id AND fin.trip_id = lt.trip_id AND fin.from_end = 1
""",
    f"""
CREATE TEMP TABLE rc_trips AS
SELECT d.service_date, d.trip_id, d.feed_id, d.route_id, d.vehicle_id,
       d.stop_id AS start_stop, d.scheduled_ts AS start_sched, d.observed_ts AS start_obs, d.late_s AS start_late_s,
       e.end_stop, e.end_sched, e.end_obs, e.end_late_s,
       {BANDS.format(ts="d.scheduled_ts")} AS band
FROM rc_passages d
JOIN rc_stop_times f ON f.feed_id = d.feed_id AND f.trip_id = d.trip_id
                    AND f.stop_sequence = d.stop_sequence AND f.from_start = 1
LEFT JOIN rc_ends e ON e.service_date = d.service_date AND e.trip_id = d.trip_id
WHERE d.event = 'departure'
  AND d.vehicle_id IS NOT NULL
""",
    f"""
CREATE TEMP TABLE rc_chain AS
WITH ordered AS (
    SELECT t.*,
           lag(t.feed_id)    OVER w AS prev_feed_id,
           lag(t.trip_id)    OVER w AS prev_trip_id,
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
),
linked AS (
    SELECT o.*,
           extract(epoch FROM o.start_sched - o.prev_end_sched) AS layover_s,
           CASE
               WHEN o.prev_trip_id IS NULL THEN 'pull_out'
               WHEN o.prev_end_late_s IS NULL
                 OR o.prev_end_obs > o.start_obs
                 OR extract(epoch FROM o.start_sched - o.prev_end_sched) NOT BETWEEN 0 AND {MAX_LAYOVER_S}
                 OR a.stop_id IS NULL OR b.stop_id IS NULL
                 OR analysis.dist_m(a.stop_lat, a.stop_lon, b.stop_lat, b.stop_lon) > {TERMINAL_RADIUS_M}
                   THEN 'unlinked'
               ELSE 'chained'
           END AS kind
    FROM ordered o
    LEFT JOIN stops a ON a.feed_id = o.prev_feed_id AND a.stop_id = o.prev_end_stop
    LEFT JOIN stops b ON b.feed_id = o.feed_id AND b.stop_id = o.start_stop
)
SELECT linked.*,
       CASE WHEN kind = 'chained'
            THEN least(start_late_s, greatest(prev_end_late_s - layover_s, 0)) END AS from_previous_s
FROM linked
WHERE band IS NOT NULL
""",
]

RECOVERY = f"""
WITH {ETS_ROUTES}
SELECT r.route_id, r.route_short_name, r.route_kind, c.band,
       CASE c.band WHEN 'am_peak' THEN 'AM peak' WHEN 'midday' THEN 'Midday' ELSE 'PM peak' END AS band_label,
       array_position(ARRAY['am_peak', 'midday', 'pm_peak'], c.band) AS band_order,
       c.kind,
       CASE c.kind WHEN 'chained' THEN 'Linked to previous trip' WHEN 'pull_out' THEN 'Leaving the garage'
            ELSE 'Not linked' END AS kind_label,
       count(*)                                        AS trips,
       sum(c.start_late_s)                             AS sum_start_late_s,
       sum(c.from_previous_s)                          AS sum_from_previous_s,
       sum(c.start_late_s - c.from_previous_s)         AS sum_added_at_terminal_s,
       sum(c.prev_end_late_s)                          AS sum_prev_end_late_s,
       round(sum(c.layover_s))                         AS sum_layover_s
FROM rc_chain c
JOIN ets_routes r USING (route_id)
GROUP BY r.route_id, r.route_short_name, r.route_kind, c.band, c.kind
ORDER BY r.route_short_name, band_order, c.kind
"""

RECOVERY_LAYOVER = f"""
WITH {ETS_ROUTES},
banded AS (
    SELECT c.*,
           CASE WHEN c.layover_s < 300 THEN 1 WHEN c.layover_s < 600 THEN 2 WHEN c.layover_s < 900 THEN 3
                WHEN c.layover_s < 1800 THEN 4 ELSE 5 END AS layover_order
    FROM rc_chain c
    WHERE c.kind = 'chained' AND c.prev_end_late_s >= 60
)
SELECT r.route_id, r.route_short_name, r.route_kind, b.band,
       CASE b.band WHEN 'am_peak' THEN 'AM peak' WHEN 'midday' THEN 'Midday' ELSE 'PM peak' END AS band_label,
       array_position(ARRAY['am_peak', 'midday', 'pm_peak'], b.band) AS band_order,
       b.layover_order,
       (ARRAY['0-5 min', '5-10 min', '10-15 min', '15-30 min', '30-60 min'])[b.layover_order] AS layover_band,
       count(*)                                         AS trips,
       sum(b.prev_end_late_s)                           AS sum_arrived_late_s,
       sum(b.start_late_s)                              AS sum_left_late_s,
       sum(least(b.start_late_s, b.prev_end_late_s))    AS sum_carried_over_s,
       count(*) FILTER (WHERE b.start_late_s >= 60)     AS trips_left_late_1min,
       count(*) FILTER (WHERE b.start_late_s > 300)     AS trips_left_late_5min
FROM banded b
JOIN ets_routes r USING (route_id)
GROUP BY r.route_id, r.route_short_name, r.route_kind, b.band, b.layover_order
ORDER BY r.route_short_name, band_order, b.layover_order
"""

AGENCIES = """
WITH otp AS (
    SELECT coalesce(agency, '(unknown)') AS k, bool_or(is_ets) AS is_ets, count(*) AS events,
           count(*) FILTER (WHERE status = 'on_time') AS n_on_time
    FROM analysis.stop_events
    WHERE status IN ('on_time', 'early', 'late')
      AND coalesce(schedule_date, service_date) BETWEEN %(date_from)s AND %(date_to)s
    GROUP BY 1
),
bunch AS (
    SELECT coalesce(agency, '(unknown)') AS k, count(*) AS headway_events,
           count(*) FILTER (WHERE spacing = 'bunched') AS n_bunched
    FROM analysis.headway_events
    WHERE actual_headway_s > 0 AND schedule_date BETWEEN %(date_from)s AND %(date_to)s
    GROUP BY 1
),
delivery AS (
    SELECT coalesce(ra.agency_name, ra.agency_id, '(unknown)') AS k, bool_or(coalesce(ra.is_ets, true)) AS is_ets,
           count(*) FILTER (WHERE s.status NOT IN ('no_data', 'not_in_feed')) AS trips_judged,
           count(*) FILTER (WHERE s.status = 'missing') AS trips_missing
    FROM analysis.trip_status s
    JOIN analysis.feed_by_date f ON f.service_date = s.schedule_date
    LEFT JOIN analysis.route_agency ra ON ra.feed_id = f.feed_id AND ra.route_id = s.route_id
    WHERE s.schedule_date BETWEEN %(date_from)s AND %(date_to)s
    GROUP BY 1
),
keys AS (SELECT k FROM otp UNION SELECT k FROM delivery)
SELECT keys.k AS agency, CASE WHEN coalesce(o.is_ets, d.is_ets) THEN 'yes' ELSE 'no' END AS is_ets,
       o.events, o.n_on_time, round(100.0 * o.n_on_time / nullif(o.events, 0), 1) AS pct_on_time,
       b.headway_events, b.n_bunched, round(100.0 * b.n_bunched / nullif(b.headway_events, 0), 1) AS pct_bunched,
       d.trips_judged, d.trips_missing, round(100.0 * d.trips_missing / nullif(d.trips_judged, 0), 1) AS pct_missing
FROM keys
LEFT JOIN otp o ON o.k = keys.k
LEFT JOIN delivery d ON d.k = keys.k
LEFT JOIN bunch b ON b.k = keys.k
ORDER BY o.events DESC NULLS LAST, keys.k
"""


@dataclass(frozen=True)
class Extract:
    name: str
    description: str
    sql: str


EXTRACTS = [
    Extract("network_summary.csv", "One row for the whole export period for ETS; feeds the headline cards.",
            NETWORK_SUMMARY),
    Extract("network_daily.csv", "One row per service day for ETS: on-time, ETS-standard, bunching and trip delivery.",
            NETWORK_DAILY),
    Extract("routes.csv", "One row per ETS route over the export period, with every metric.", ROUTES),
    Extract("route_hour.csv", "On-time counts by ETS route, day of week and hour, for heatmaps.", ROUTE_HOUR),
    Extract("stop_route.csv", "On-time counts and delay by ETS route, direction and stop, with coordinates.", STOP_ROUTE),
    Extract("route_shapes.csv", "Most-used route line per ETS route and direction, as ordered points.", ROUTE_SHAPES),
    Extract("headways.csv", "Observed gaps between consecutive buses on frequent ETS service, at timepoints and "
                            "transit centres (every stop with --all-headway-stops).", HEADWAYS),
    Extract("map_layers.csv", "Route lines and stop delays for ETS routes in one table, for a two-layer map.",
            MAP_LAYERS),
    Extract("trips.csv", "Delivery status of every scheduled ETS trip.", TRIPS),
    Extract("story_passages.csv", "Every timed stop for the story routes (default 56 and 127).", STORY_PASSAGES),
    Extract("delay_split.csv", "Where weekday trips' lateness comes from, by ETS route and time band "
                               "(AM peak 7-9 am, midday 10 am-2 pm, PM peak 3-6 pm, by scheduled trip start). "
                               "Sum columns add up: end = carried in + hotspots + gradual + unclassified. "
                               "Divide each sum by trips for averages.", DELAY_SPLIT),
    Extract("delay_segments.csv", "Lateness gained between consecutive timepoints, per ETS route segment with "
                                  f"{MIN_SEGMENT_TRIPS}+ weekday trips, as ordered points along the route line.",
            DELAY_SEGMENTS),
    Extract("recovery.csv", "Where weekday trips' starting lateness comes from, by ETS route, time band and kind. "
                            "Linked trips: the same bus's previous trip ended within "
                            f"{TERMINAL_RADIUS_M} m of this trip's first stop, 0 to {MAX_LAYOVER_S // 60} min "
                            "earlier by schedule. Start lateness = from the previous trip + added at the terminal.",
            RECOVERY),
    Extract("recovery_layover.csv", "Linked weekday trips whose previous trip ended 1+ min late, by ETS route, time "
                                    "band and scheduled layover: how much of that lateness carried into the next trip.",
            RECOVERY_LAYOVER),
    Extract("agencies.csv", "Summary for ETS and each regional partner agency in the feed.", AGENCIES),
]

COLUMN_DOCS = {
    "service_date": "Service day the trip belongs to (after-midnight trips count toward the previous day).",
    "day_name": "Day of week.",
    "day_type": "Weekday or Weekend.",
    "first_event_local": "First observed departure that day (Edmonton time); shows partial collection days.",
    "last_event_local": "Last observed departure that day (Edmonton time).",
    "events": "Departures counted toward on-time performance.",
    "n_on_time": "Departures 1 minute early to 5 minutes late.",
    "n_early": "Departures more than 1 minute early.",
    "n_late": "Departures more than 5 minutes late.",
    "pct_on_time": "n_on_time / events, as a percentage. Recompute from counts when aggregating.",
    "pct_early": "n_early / events.",
    "pct_late": "n_late / events.",
    "median_delay_s": "Median departure delay in seconds (negative = early).",
    "p90_delay_s": "90th percentile departure delay in seconds.",
    "avg_delay_s": "Mean departure delay in seconds.",
    "ets_departures": "Timepoint departures judged under ETS's 2009 standard.",
    "ets_n_on_time": "Timepoint departures 0 to 3 minutes late (2009 standard).",
    "ets_n_early": "Timepoint departures before the scheduled time.",
    "ets_n_on_time_allowing_30s": "Timepoint departures 30 s early to 3.5 minutes late (allows for measurement error).",
    "ets_pct_on_time": "ets_n_on_time / ets_departures; the 2009 target was 90%.",
    "ets_pct_on_time_allowing_30s": "ets_n_on_time_allowing_30s / ets_departures.",
    "headway_events": "Observed gaps between consecutive buses on frequent service (scheduled every 15 min or better).",
    "n_bunched": "Gaps under 25% of the scheduled gap.",
    "n_gap": "Gaps over 150% of the scheduled gap.",
    "pct_bunched": "n_bunched / headway_events.",
    "pct_gap": "n_gap / headway_events.",
    "excess_wait_s": "Extra average wait in seconds caused by uneven spacing (actual minus scheduled expected wait).",
    "trips_judged": "Scheduled trips the collector could judge (excludes collector outages and routes not in the feed).",
    "trips_delivered": "Trips observed at one or more stops.",
    "trips_missing": "Trips never seen in the live feed and never announced as cancelled.",
    "trips_cancelled": "Trips announced as cancelled in the trip-update feed.",
    "pct_missing": "trips_missing / trips_judged.",
    "route_id": "GTFS route ID.",
    "route_short_name": "Public route number.",
    "route_long_name": "Route name.",
    "route_kind": "Express (route number ends in X), School (600-series school specials) or Regular.",
    "iso_dow": "Day of week number, Monday = 1.",
    "local_hour": "Hour of the event in Edmonton time.",
    "direction_id": "GTFS direction (0 or 1).",
    "headsign": "Destination sign for the direction.",
    "stop_id": "GTFS stop ID.",
    "stop_name": "Stop name.",
    "stop_lat": "Stop latitude.",
    "stop_lon": "Stop longitude.",
    "stop_order": "Position of the stop along the route (lowest stop sequence seen).",
    "is_timepoint": "1 if the stop is a scheduled timepoint.",
    "shape_id": "GTFS shape ID of the most-used route line.",
    "point_order": "Order of the point along the route line; use as the Path in Tableau.",
    "lat": "Point latitude.",
    "lon": "Point longitude.",
    "observed_local": "When the bus departed the stop (Edmonton time).",
    "trip_id": "GTFS trip ID.",
    "prev_trip_id": "Trip ID of the bus before it at the same stop.",
    "actual_headway_s": "Seconds since the previous bus departed the stop.",
    "scheduled_headway_s": "Scheduled seconds between this trip and the one before it.",
    "headway_ratio": "actual_headway_s / scheduled_headway_s.",
    "spacing": "bunched, gap or regular.",
    "scheduled_start_local": "Scheduled first departure (Edmonton time).",
    "scheduled_end_local": "Scheduled last arrival (Edmonton time).",
    "start_hour": "Hour of the scheduled first departure.",
    "status": "ran, partial, cancelled, tracked_not_matched, missing, not_in_feed or no_data.",
    "stops_scheduled": "Stops on the trip.",
    "stops_observed": "Stops where the bus was timed.",
    "date_from": "First service date in the export.",
    "date_to": "Last service date in the export.",
    "layer": "shape for route-line points, stop for stops.",
    "vehicle_id": "Bus that ran the trip.",
    "stop_sequence": "Position of the stop in the trip.",
    "event": "departure, or arrival at the final stop.",
    "scheduled_local": "Scheduled time at the stop (Edmonton time).",
    "delay_s": "Observed minus scheduled time, seconds (negative = early).",
    "window_s": "Seconds between the two GPS pings either side of the stop; smaller is more precise.",
    "agency": "Transit agency.",
    "band": "Weekday time band by scheduled trip start: am_peak (7-9 am), midday (10 am-2 pm), pm_peak (3-6 pm).",
    "band_label": "Readable band name.",
    "band_order": "Sort order for bands: 1 AM peak, 2 midday, 3 PM peak.",
    "trips": "Weekday trips in the row; the file note says which trips qualify.",
    "sum_end_late_s": "Sum over trips of lateness at the last timed timepoint departure (early counts as 0).",
    "sum_carried_in_s": "Sum of lateness at the first timepoint: delay the trip started with.",
    "sum_hotspot_s": "Sum of lateness gained on hotspot segments.",
    "sum_gradual_s": "Sum of lateness gained on all other judged segments.",
    "sum_unclassified_s": f"Sum of lateness gained on segments with fewer than {MIN_SEGMENT_TRIPS} trips.",
    "kind": "chained = linked to the same bus's previous trip; pull_out = the bus's first trip of the day; "
            "unlinked = a previous trip that could not be matched.",
    "kind_label": "Readable kind.",
    "sum_start_late_s": "Sum of lateness when trips left their first stop (early counts as 0).",
    "sum_from_previous_s": "Sum of start lateness that the previous trip's lateness could still pass on after "
                           "the scheduled layover: min(start lateness, max(previous end lateness - layover, 0)).",
    "sum_added_at_terminal_s": "Sum of start lateness not explained by the previous trip: late despite time to recover.",
    "sum_prev_end_late_s": (f"Sum of the previous trip's lateness at its final stop, or its last timed stop within "
                            f"{END_STOPS - 1} stops of the end."),
    "sum_layover_s": "Sum of scheduled layovers between the previous trip's end and this trip's start, seconds.",
    "layover_order": "Sort order for layover bands.",
    "layover_band": "Scheduled layover: 0-5, 5-10, 10-15, 15-30 or 30-60 min.",
    "sum_arrived_late_s": "Sum of the previous trip's end lateness (1 min or more).",
    "sum_left_late_s": "Sum of lateness when the next trip left.",
    "sum_carried_over_s": "Sum of min(left late, arrived late): arrival lateness still there at departure. "
                          "Divide by sum_arrived_late_s for the share carried over.",
    "trips_left_late_1min": "Trips that left 1 min or more late.",
    "trips_left_late_5min": "Trips that left more than 5 min late.",
    "segment_id": "Route, direction, from stop and to stop of a timepoint-to-timepoint segment.",
    "from_stop": "Timepoint where the segment starts.",
    "to_stop": "Timepoint where the segment ends.",
    "sched_min": "Average scheduled minutes for the segment.",
    "avg_gain_s": "Average lateness gained over the segment, seconds (negative = time recovered).",
    "gain_per_min_s": "avg_gain_s per scheduled minute.",
    "am_gain_s": "Average lateness gained in the AM peak band.",
    "midday_gain_s": "Average lateness gained in the midday band.",
    "pm_gain_s": "Average lateness gained in the PM peak band.",
    "is_hotspot": (f"yes if the segment gains {HOTSPOT_MIN_GAIN_S}+ s on average and {HOTSPOT_S_PER_MIN}+ s "
                   f"per scheduled minute over {MIN_SEGMENT_TRIPS}+ trips."),
    "is_ets": "yes for Edmonton Transit Service.",
}


def render(conn: psycopg.Connection, sql: str, params: dict) -> str:
    return psycopg.ClientCursor(conn).mogrify(sql, params)


def write_csv(conn: psycopg.Connection, sql: str, params: dict, path: Path) -> tuple[list[str], int]:
    query = render(conn, sql, params).strip().rstrip(";")
    buf = io.BytesIO()
    with conn.cursor() as cur:
        with cur.copy(f"COPY ({query}) TO STDOUT WITH (FORMAT csv, HEADER)") as copy:
            for chunk in copy:
                buf.write(chunk)
    data = buf.getvalue()
    path.write_bytes(data)
    lines = data.decode().splitlines()
    header = next(csv.reader(lines[:1])) if lines else []
    return header, max(len(lines) - 1, 0)


def export(conn: psycopg.Connection, out_dir: Path, date_from: date, date_to: date,
           all_headway_stops: bool = False,
           story_routes: tuple[str, ...] = STORY_ROUTES) -> list[tuple[Extract, list[str], int]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    params = {"date_from": date_from, "date_to": date_to, "all_headway_stops": all_headway_stops,
              "story_routes": [r.lstrip("0") or "0" for r in story_routes]}
    conn.execute("SET work_mem = '256MB'")
    for stmt in DELAY_SPLIT_PREP + RECOVERY_PREP:
        conn.execute(stmt, params if "%(" in stmt else None)
    results = []
    for ex in EXTRACTS:
        header, rows = write_csv(conn, ex.sql, params, out_dir / ex.name)
        results.append((ex, header, rows))
    (out_dir / "README.md").write_text(dictionary(results, date_from, date_to))
    return results


def dictionary(results, date_from: date, date_to: date) -> str:
    generated = datetime.now(EDMONTON).strftime("%Y-%m-%d %H:%M")
    lines = [
        "# Tableau extracts",
        "",
        f"Generated {generated} by `python -m analysis.export` for service dates {date_from} to {date_to}. "
        "Figures cover ETS buses only unless the file says otherwise. Percentages are included for convenience; "
        "when combining rows in Tableau, sum the counts and divide (for example SUM(n_on_time) / SUM(events)) "
        "so busy routes and quiet routes are weighted correctly.",
        "",
    ]
    for ex, header, rows in results:
        lines += [f"## {ex.name}", "", f"{ex.description} {rows:,} rows.", "", "| column | meaning |", "|---|---|"]
        lines += [f"| {c} | {COLUMN_DOCS.get(c, '')} |" for c in header]
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Write Tableau-ready CSV extracts")
    parser.add_argument("--from", dest="date_from", type=date.fromisoformat)
    parser.add_argument("--to", dest="date_to", type=date.fromisoformat)
    parser.add_argument("--out", type=Path, default=ROOT / "exports")
    parser.add_argument("--story-routes", default=",".join(STORY_ROUTES),
                        help="comma-separated route numbers for story_passages.csv")
    parser.add_argument("--all-headway-stops", action="store_true",
                        help="export headways at every stop, not just timepoints and transit centres")
    args = parser.parse_args()
    with db.connect(Config.from_env().database_url) as conn:
        span = conn.execute(
            "SELECT min(coalesce(schedule_date, service_date)), max(coalesce(schedule_date, service_date)) "
            "FROM analysis.stop_passages").fetchone()
        date_from = args.date_from or span[0]
        date_to = args.date_to or span[1]
        if date_from is None:
            parser.error("no stop passages built yet; run python -m analysis.build first")
        routes = tuple(r.strip() for r in args.story_routes.split(",") if r.strip())
        for ex, header, rows in export(conn, args.out, date_from, date_to, args.all_headway_stops, routes):
            print(f"{ex.name:<20}{rows:>10,} rows  {len(header)} columns")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
    