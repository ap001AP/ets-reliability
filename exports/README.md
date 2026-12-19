# Tableau extracts

Generated 2026-12-18 02:00 by `python -m analysis.export` for service dates 2026-11-20 to 2026-12-01. Figures cover ETS buses only unless the file says otherwise. Percentages are included for convenience; when combining rows in Tableau, sum the counts and divide (for example SUM(n_on_time) / SUM(events)) so busy routes and quiet routes are weighted correctly.

## network_summary.csv

One row for the whole export period for ETS; feeds the headline cards. 1 rows.

| column | meaning |
|---|---|
| date_from | First service date in the export. |
| date_to | Last service date in the export. |
| events | Departures counted toward on-time performance. |
| n_on_time | Departures 1 minute early to 5 minutes late. |
| n_early | Departures more than 1 minute early. |
| n_late | Departures more than 5 minutes late. |
| pct_on_time | n_on_time / events, as a percentage. Recompute from counts when aggregating. |
| pct_early | n_early / events. |
| pct_late | n_late / events. |
| median_delay_s | Median departure delay in seconds (negative = early). |
| ets_departures | Timepoint departures judged under ETS's 2009 standard. |
| ets_n_on_time | Timepoint departures 0 to 3 minutes late (2009 standard). |
| ets_n_early | Timepoint departures before the scheduled time. |
| ets_n_on_time_allowing_30s | Timepoint departures 30 s early to 3.5 minutes late (allows for measurement error). |
| ets_pct_on_time | ets_n_on_time / ets_departures; the 2009 target was 90%. |
| ets_pct_on_time_allowing_30s | ets_n_on_time_allowing_30s / ets_departures. |
| headway_events | Observed gaps between consecutive buses on frequent service (scheduled every 15 min or better). |
| n_bunched | Gaps under 25% of the scheduled gap. |
| n_gap | Gaps over 150% of the scheduled gap. |
| pct_bunched | n_bunched / headway_events. |
| pct_gap | n_gap / headway_events. |
| excess_wait_s | Extra average wait in seconds caused by uneven spacing (actual minus scheduled expected wait). |
| trips_judged | Scheduled trips the collector could judge (excludes collector outages and routes not in the feed). |
| trips_delivered | Trips observed at one or more stops. |
| trips_missing | Trips never seen in the live feed and never announced as cancelled. |
| trips_cancelled | Trips announced as cancelled in the trip-update feed. |
| pct_missing | trips_missing / trips_judged. |

## network_daily.csv

One row per service day for ETS: on-time, ETS-standard, bunching and trip delivery. 12 rows.

| column | meaning |
|---|---|
| service_date | Service day the trip belongs to (after-midnight trips count toward the previous day). |
| day_name | Day of week. |
| day_type | Weekday or Weekend. |
| first_event_local | First observed departure that day (Edmonton time); shows partial collection days. |
| last_event_local | Last observed departure that day (Edmonton time). |
| events | Departures counted toward on-time performance. |
| n_on_time | Departures 1 minute early to 5 minutes late. |
| n_early | Departures more than 1 minute early. |
| n_late | Departures more than 5 minutes late. |
| pct_on_time | n_on_time / events, as a percentage. Recompute from counts when aggregating. |
| pct_early | n_early / events. |
| pct_late | n_late / events. |
| median_delay_s | Median departure delay in seconds (negative = early). |
| ets_departures | Timepoint departures judged under ETS's 2009 standard. |
| ets_n_on_time | Timepoint departures 0 to 3 minutes late (2009 standard). |
| ets_n_early | Timepoint departures before the scheduled time. |
| ets_n_on_time_allowing_30s | Timepoint departures 30 s early to 3.5 minutes late (allows for measurement error). |
| ets_pct_on_time | ets_n_on_time / ets_departures; the 2009 target was 90%. |
| ets_pct_on_time_allowing_30s | ets_n_on_time_allowing_30s / ets_departures. |
| headway_events | Observed gaps between consecutive buses on frequent service (scheduled every 15 min or better). |
| n_bunched | Gaps under 25% of the scheduled gap. |
| n_gap | Gaps over 150% of the scheduled gap. |
| pct_bunched | n_bunched / headway_events. |
| pct_gap | n_gap / headway_events. |
| excess_wait_s | Extra average wait in seconds caused by uneven spacing (actual minus scheduled expected wait). |
| trips_judged | Scheduled trips the collector could judge (excludes collector outages and routes not in the feed). |
| trips_delivered | Trips observed at one or more stops. |
| trips_missing | Trips never seen in the live feed and never announced as cancelled. |
| trips_cancelled | Trips announced as cancelled in the trip-update feed. |
| pct_missing | trips_missing / trips_judged. |

## routes.csv

One row per ETS route over the export period, with every metric. 181 rows.

| column | meaning |
|---|---|
| route_id | GTFS route ID. |
| route_short_name | Public route number. |
| route_long_name | Route name. |
| route_kind | Express (route number ends in X), School (600-series school specials) or Regular. |
| events | Departures counted toward on-time performance. |
| n_on_time | Departures 1 minute early to 5 minutes late. |
| n_early | Departures more than 1 minute early. |
| n_late | Departures more than 5 minutes late. |
| pct_on_time | n_on_time / events, as a percentage. Recompute from counts when aggregating. |
| pct_early | n_early / events. |
| pct_late | n_late / events. |
| median_delay_s | Median departure delay in seconds (negative = early). |
| p90_delay_s | 90th percentile departure delay in seconds. |
| ets_departures | Timepoint departures judged under ETS's 2009 standard. |
| ets_n_on_time | Timepoint departures 0 to 3 minutes late (2009 standard). |
| ets_n_early | Timepoint departures before the scheduled time. |
| ets_n_on_time_allowing_30s | Timepoint departures 30 s early to 3.5 minutes late (allows for measurement error). |
| ets_pct_on_time | ets_n_on_time / ets_departures; the 2009 target was 90%. |
| ets_pct_on_time_allowing_30s | ets_n_on_time_allowing_30s / ets_departures. |
| headway_events | Observed gaps between consecutive buses on frequent service (scheduled every 15 min or better). |
| n_bunched | Gaps under 25% of the scheduled gap. |
| n_gap | Gaps over 150% of the scheduled gap. |
| pct_bunched | n_bunched / headway_events. |
| pct_gap | n_gap / headway_events. |
| excess_wait_s | Extra average wait in seconds caused by uneven spacing (actual minus scheduled expected wait). |
| trips_judged | Scheduled trips the collector could judge (excludes collector outages and routes not in the feed). |
| trips_delivered | Trips observed at one or more stops. |
| trips_missing | Trips never seen in the live feed and never announced as cancelled. |
| trips_cancelled | Trips announced as cancelled in the trip-update feed. |
| pct_missing | trips_missing / trips_judged. |

## route_hour.csv

On-time counts by ETS route, day of week and hour, for heatmaps. 14,577 rows.

| column | meaning |
|---|---|
| route_id | GTFS route ID. |
| route_short_name | Public route number. |
| route_kind | Express (route number ends in X), School (600-series school specials) or Regular. |
| iso_dow | Day of week number, Monday = 1. |
| day_name | Day of week. |
| day_type | Weekday or Weekend. |
| local_hour | Hour of the event in Edmonton time. |
| events | Departures counted toward on-time performance. |
| n_on_time | Departures 1 minute early to 5 minutes late. |
| n_early | Departures more than 1 minute early. |
| n_late | Departures more than 5 minutes late. |
| pct_on_time | n_on_time / events, as a percentage. Recompute from counts when aggregating. |
| pct_early | n_early / events. |
| pct_late | n_late / events. |
| median_delay_s | Median departure delay in seconds (negative = early). |

## stop_route.csv

On-time counts and delay by ETS route, direction and stop, with coordinates. 10,422 rows.

| column | meaning |
|---|---|
| route_id | GTFS route ID. |
| route_short_name | Public route number. |
| direction_id | GTFS direction (0 or 1). |
| headsign | Destination sign for the direction. |
| stop_id | GTFS stop ID. |
| stop_name | Stop name. |
| stop_lat | Stop latitude. |
| stop_lon | Stop longitude. |
| stop_order | Position of the stop along the route (lowest stop sequence seen). |
| is_timepoint | 1 if the stop is a scheduled timepoint. |
| events | Departures counted toward on-time performance. |
| n_on_time | Departures 1 minute early to 5 minutes late. |
| n_early | Departures more than 1 minute early. |
| n_late | Departures more than 5 minutes late. |
| pct_on_time | n_on_time / events, as a percentage. Recompute from counts when aggregating. |
| pct_early | n_early / events. |
| pct_late | n_late / events. |
| median_delay_s | Median departure delay in seconds (negative = early). |
| avg_delay_s | Mean departure delay in seconds. |
| p90_delay_s | 90th percentile departure delay in seconds. |

## route_shapes.csv

Most-used route line per ETS route and direction, as ordered points. 131,387 rows.

| column | meaning |
|---|---|
| route_id | GTFS route ID. |
| route_short_name | Public route number. |
| direction_id | GTFS direction (0 or 1). |
| shape_id | GTFS shape ID of the most-used route line. |
| point_order | Order of the point along the route line; use as the Path in Tableau. |
| lat | Point latitude. |
| lon | Point longitude. |

## headways.csv

Observed gaps between consecutive buses on frequent ETS service, at timepoints and transit centres (every stop with --all-headway-stops). 89,691 rows.

| column | meaning |
|---|---|
| service_date | Service day the trip belongs to (after-midnight trips count toward the previous day). |
| day_name | Day of week. |
| day_type | Weekday or Weekend. |
| route_id | GTFS route ID. |
| route_short_name | Public route number. |
| direction_id | GTFS direction (0 or 1). |
| headsign | Destination sign for the direction. |
| stop_id | GTFS stop ID. |
| stop_name | Stop name. |
| stop_lat | Stop latitude. |
| stop_lon | Stop longitude. |
| observed_local | When the bus departed the stop (Edmonton time). |
| local_hour | Hour of the event in Edmonton time. |
| trip_id | GTFS trip ID. |
| prev_trip_id | Trip ID of the bus before it at the same stop. |
| actual_headway_s | Seconds since the previous bus departed the stop. |
| scheduled_headway_s | Scheduled seconds between this trip and the one before it. |
| headway_ratio | actual_headway_s / scheduled_headway_s. |
| spacing | bunched, gap or regular. |

## map_layers.csv

Route lines and stop delays for ETS routes in one table, for a two-layer map. 141,809 rows.

| column | meaning |
|---|---|
| layer | shape for route-line points, stop for stops. |
| route_id | GTFS route ID. |
| route_short_name | Public route number. |
| direction_id | GTFS direction (0 or 1). |
| headsign | Destination sign for the direction. |
| point_order | Order of the point along the route line; use as the Path in Tableau. |
| lat | Point latitude. |
| lon | Point longitude. |
| stop_id | GTFS stop ID. |
| stop_name | Stop name. |
| stop_order | Position of the stop along the route (lowest stop sequence seen). |
| is_timepoint | 1 if the stop is a scheduled timepoint. |
| events | Departures counted toward on-time performance. |
| n_on_time | Departures 1 minute early to 5 minutes late. |
| n_early | Departures more than 1 minute early. |
| n_late | Departures more than 5 minutes late. |
| avg_delay_s | Mean departure delay in seconds. |
| median_delay_s | Median departure delay in seconds (negative = early). |

## trips.csv

Delivery status of every scheduled ETS trip. 115,220 rows.

| column | meaning |
|---|---|
| service_date | Service day the trip belongs to (after-midnight trips count toward the previous day). |
| day_name | Day of week. |
| day_type | Weekday or Weekend. |
| route_id | GTFS route ID. |
| route_short_name | Public route number. |
| route_kind | Express (route number ends in X), School (600-series school specials) or Regular. |
| direction_id | GTFS direction (0 or 1). |
| headsign | Destination sign for the direction. |
| trip_id | GTFS trip ID. |
| scheduled_start_local | Scheduled first departure (Edmonton time). |
| scheduled_end_local | Scheduled last arrival (Edmonton time). |
| start_hour | Hour of the scheduled first departure. |
| status | ran, partial, cancelled, tracked_not_matched, missing, not_in_feed or no_data. |
| stops_scheduled | Stops on the trip. |
| stops_observed | Stops where the bus was timed. |

## story_passages.csv

Every timed stop for the story routes (default 56 and 127). 88,227 rows.

| column | meaning |
|---|---|
| service_date | Service day the trip belongs to (after-midnight trips count toward the previous day). |
| day_name | Day of week. |
| day_type | Weekday or Weekend. |
| route_id | GTFS route ID. |
| route_short_name | Public route number. |
| direction_id | GTFS direction (0 or 1). |
| headsign | Destination sign for the direction. |
| trip_id | GTFS trip ID. |
| vehicle_id | Bus that ran the trip. |
| stop_sequence | Position of the stop in the trip. |
| stop_id | GTFS stop ID. |
| stop_name | Stop name. |
| is_timepoint | 1 if the stop is a scheduled timepoint. |
| event | departure, or arrival at the final stop. |
| scheduled_local | Scheduled time at the stop (Edmonton time). |
| observed_local | When the bus departed the stop (Edmonton time). |
| delay_s | Observed minus scheduled time, seconds (negative = early). |
| window_s | Seconds between the two GPS pings either side of the stop; smaller is more precise. |

## delay_split.csv

Where weekday trips' lateness comes from, by ETS route and time band (AM peak 7-9 am, midday 10 am-2 pm, PM peak 3-6 pm, by scheduled trip start). Sum columns add up: end = carried in + hotspots + gradual + unclassified. Divide each sum by trips for averages. 306 rows.

| column | meaning |
|---|---|
| route_id | GTFS route ID. |
| route_short_name | Public route number. |
| route_kind | Express (route number ends in X), School (600-series school specials) or Regular. |
| band | Weekday time band by scheduled trip start: am_peak (7-9 am), midday (10 am-2 pm), pm_peak (3-6 pm). |
| band_label | Readable band name. |
| band_order | Sort order for bands: 1 AM peak, 2 midday, 3 PM peak. |
| trips | Weekday trips in the row; the file note says which trips qualify. |
| sum_end_late_s | Sum over trips of lateness at the last timed timepoint departure (early counts as 0). |
| sum_carried_in_s | Sum of lateness at the first timepoint: delay the trip started with. |
| sum_hotspot_s | Sum of lateness gained on hotspot segments. |
| sum_gradual_s | Sum of lateness gained on all other judged segments. |
| sum_unclassified_s | Sum of lateness gained on segments with fewer than 30 trips. |

## delay_segments.csv

Lateness gained between consecutive timepoints, per ETS route segment with 30+ weekday trips, as ordered points along the route line. 53,829 rows.

| column | meaning |
|---|---|
| segment_id | Route, direction, from stop and to stop of a timepoint-to-timepoint segment. |
| route_id | GTFS route ID. |
| route_short_name | Public route number. |
| route_kind | Express (route number ends in X), School (600-series school specials) or Regular. |
| direction_id | GTFS direction (0 or 1). |
| from_stop | Timepoint where the segment starts. |
| to_stop | Timepoint where the segment ends. |
| trips | Weekday trips in the row; the file note says which trips qualify. |
| sched_min | Average scheduled minutes for the segment. |
| avg_gain_s | Average lateness gained over the segment, seconds (negative = time recovered). |
| gain_per_min_s | avg_gain_s per scheduled minute. |
| am_gain_s | Average lateness gained in the AM peak band. |
| midday_gain_s | Average lateness gained in the midday band. |
| pm_gain_s | Average lateness gained in the PM peak band. |
| is_hotspot | yes if the segment gains 15+ s on average and 15+ s per scheduled minute over 30+ trips. |
| point_order | Order of the point along the route line; use as the Path in Tableau. |
| lat | Point latitude. |
| lon | Point longitude. |

## recovery.csv

Where weekday trips' starting lateness comes from, by ETS route, time band and kind. Linked trips: the same bus's previous trip ended within 400 m of this trip's first stop, 0 to 60 min earlier by schedule. Start lateness = from the previous trip + added at the terminal. 930 rows.

| column | meaning |
|---|---|
| route_id | GTFS route ID. |
| route_short_name | Public route number. |
| route_kind | Express (route number ends in X), School (600-series school specials) or Regular. |
| band | Weekday time band by scheduled trip start: am_peak (7-9 am), midday (10 am-2 pm), pm_peak (3-6 pm). |
| band_label | Readable band name. |
| band_order | Sort order for bands: 1 AM peak, 2 midday, 3 PM peak. |
| kind | chained = linked to the same bus's previous trip; pull_out = the bus's first trip of the day; unlinked = a previous trip that could not be matched. |
| kind_label | Readable kind. |
| trips | Weekday trips in the row; the file note says which trips qualify. |
| sum_start_late_s | Sum of lateness when trips left their first stop (early counts as 0). |
| sum_from_previous_s | Sum of start lateness that the previous trip's lateness could still pass on after the scheduled layover: min(start lateness, max(previous end lateness - layover, 0)). |
| sum_added_at_terminal_s | Sum of start lateness not explained by the previous trip: late despite time to recover. |
| sum_prev_end_late_s | Sum of the previous trip's lateness at its final stop, or its last timed stop within 3 stops of the end. |
| sum_layover_s | Sum of scheduled layovers between the previous trip's end and this trip's start, seconds. |

## recovery_layover.csv

Linked weekday trips whose previous trip ended 1+ min late, by ETS route, time band and scheduled layover: how much of that lateness carried into the next trip. 973 rows.

| column | meaning |
|---|---|
| route_id | GTFS route ID. |
| route_short_name | Public route number. |
| route_kind | Express (route number ends in X), School (600-series school specials) or Regular. |
| band | Weekday time band by scheduled trip start: am_peak (7-9 am), midday (10 am-2 pm), pm_peak (3-6 pm). |
| band_label | Readable band name. |
| band_order | Sort order for bands: 1 AM peak, 2 midday, 3 PM peak. |
| layover_order | Sort order for layover bands. |
| layover_band | Scheduled layover: 0-5, 5-10, 10-15, 15-30 or 30-60 min. |
| trips | Weekday trips in the row; the file note says which trips qualify. |
| sum_arrived_late_s | Sum of the previous trip's end lateness (1 min or more). |
| sum_left_late_s | Sum of lateness when the next trip left. |
| sum_carried_over_s | Sum of min(left late, arrived late): arrival lateness still there at departure. Divide by sum_arrived_late_s for the share carried over. |
| trips_left_late_1min | Trips that left 1 min or more late. |
| trips_left_late_5min | Trips that left more than 5 min late. |

## agencies.csv

Summary for ETS and each regional partner agency in the feed. 7 rows.

| column | meaning |
|---|---|
| agency | Transit agency. |
| is_ets | yes for Edmonton Transit Service. |
| events | Departures counted toward on-time performance. |
| n_on_time | Departures 1 minute early to 5 minutes late. |
| pct_on_time | n_on_time / events, as a percentage. Recompute from counts when aggregating. |
| headway_events | Observed gaps between consecutive buses on frequent service (scheduled every 15 min or better). |
| n_bunched | Gaps under 25% of the scheduled gap. |
| pct_bunched | n_bunched / headway_events. |
| trips_judged | Scheduled trips the collector could judge (excludes collector outages and routes not in the feed). |
| trips_missing | Trips never seen in the live feed and never announced as cancelled. |
| pct_missing | trips_missing / trips_judged. |
