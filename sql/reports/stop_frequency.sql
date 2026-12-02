-- Scheduled ETS service at every stop on one weekday, for the transit coverage map.
--
-- Counts departures from all ETS routes (bus and LRT) at each stop on the given
-- service day, leaving out 600-series school specials, and classifies the stop:
--   frequent  at least 4 departures in every hour from 7 am to 7 pm
--   regular   at least 24 departures between 7 am and 7 pm (every 30 min on average)
--   basic     any other scheduled service that day
--
-- Usage (writes CSV to stdout):
--   docker compose exec -T db psql -U ets -d ets -v day=2026-11-25 \
--     < sql/reports/stop_frequency.sql > exports/stop_frequency.csv

COPY (
WITH day AS (
    SELECT :'day'::date AS d
),
feed AS (
    SELECT fb.feed_id, day.d
    FROM analysis.feed_by_date fb
    JOIN day ON fb.service_date = day.d
),
services AS (
    SELECT sd.feed_id, sd.service_id
    FROM gtfs.service_days sd
    JOIN feed ON sd.feed_id = feed.feed_id AND sd.service_date = feed.d
),
deps AS (
    SELECT st.feed_id, st.stop_id, r.route_short_name, st.departure_s / 3600 AS hr
    FROM services s
    JOIN gtfs.trips t ON t.feed_id = s.feed_id AND t.service_id = s.service_id
    JOIN analysis.route_agency ra ON ra.feed_id = t.feed_id AND ra.route_id = t.route_id AND ra.is_ets
    JOIN gtfs.routes r ON r.feed_id = t.feed_id AND r.route_id = t.route_id
    JOIN gtfs.stop_times st ON st.feed_id = t.feed_id AND st.trip_id = t.trip_id
    WHERE st.departure_s IS NOT NULL
      AND coalesce(r.route_short_name, '') !~ '^6[0-9]{2}$'
),
per_stop AS (
    SELECT feed_id, stop_id,
           count(*) AS deps_day,
           count(*) FILTER (WHERE hr BETWEEN 7 AND 18) AS deps_7_19,
           string_agg(DISTINCT route_short_name, ' ' ORDER BY route_short_name) AS routes
    FROM deps
    GROUP BY feed_id, stop_id
),
hourly AS (
    SELECT stop_id, hr, count(*) AS n
    FROM deps
    WHERE hr BETWEEN 7 AND 18
    GROUP BY stop_id, hr
),
min_hour AS (
    SELECT p.stop_id, min(coalesce(h.n, 0)) AS min_hourly_7_19
    FROM per_stop p
    CROSS JOIN generate_series(7, 18) AS g(hr)
    LEFT JOIN hourly h ON h.stop_id = p.stop_id AND h.hr = g.hr
    GROUP BY p.stop_id
)
SELECT p.stop_id, s.stop_name, s.stop_lat AS lat, s.stop_lon AS lon,
       p.deps_day, p.deps_7_19, m.min_hourly_7_19,
       CASE WHEN m.min_hourly_7_19 >= 4 THEN 'frequent'
            WHEN p.deps_7_19 >= 24 THEN 'regular'
            ELSE 'basic' END AS tier,
       p.routes
FROM per_stop p
JOIN min_hour m ON m.stop_id = p.stop_id
JOIN gtfs.stops s ON s.feed_id = p.feed_id AND s.stop_id = p.stop_id
WHERE s.stop_lat IS NOT NULL
ORDER BY p.stop_id
) TO STDOUT WITH CSV HEADER;
