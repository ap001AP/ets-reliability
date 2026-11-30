# Data quality

Generated 2026-11-29 23:27 CST by `python -m analysis.quality` from the collected data. Rerun it to refresh every figure.

## Feed availability

Polls run every 30 s. Availability is successful polls over expected polls between the first and last poll; feed age is how old the feed's own timestamp was when polled.

| feed | first poll | last poll | expected polls | successful | failed | availability % | stale % | median feed age s | p90 feed age s |
|---|---|---|---|---|---|---|---|---|---|
| trip_updates | Fri Nov 20 14:51 | Sun Nov 29 23:27 | 26,952 | 26,747 | 203 | 99.2 | 0.0 | 15.6 | 27.3 |
| vehicle_positions | Fri Nov 20 14:51 | Sun Nov 29 23:27 | 26,952 | 26,935 | 14 | 99.9 | 0.0 | 15.2 | 27.0 |

### Gaps longer than 90 s

| feed | last good poll | next good poll | gap (min) | cause |
|---|---|---|---|---|
| trip_updates | Sat Nov 21 01:32 | Sat Nov 21 01:35 | 3.0 | HTTP 404, HTTP 500 |
| vehicle_positions | Sat Nov 21 12:14 | Sat Nov 21 12:16 | 1.5 | connection dropped |
| trip_updates | Sat Nov 21 16:36 | Sat Nov 21 16:42 | 6.0 | HTTP 404, HTTP 500 |
| trip_updates | Sun Nov 22 11:44 | Sun Nov 22 11:52 | 8.0 | HTTP 404, HTTP 500 |
| trip_updates | Mon Nov 23 03:42 | Mon Nov 23 03:49 | 7.0 | HTTP 404, HTTP 500 |
| trip_updates | Mon Nov 23 21:28 | Mon Nov 23 21:30 | 1.5 | HTTP 500 |
| trip_updates | Mon Nov 23 21:31 | Mon Nov 23 21:33 | 2.0 | HTTP 404, HTTP 500 |
| trip_updates | Tue Nov 24 14:23 | Tue Nov 24 14:30 | 6.5 | HTTP 404, HTTP 500 |
| trip_updates | Wed Nov 25 07:20 | Wed Nov 25 07:21 | 1.5 | HTTP 500 |
| trip_updates | Wed Nov 25 07:22 | Wed Nov 25 07:23 | 1.5 | HTTP 500 |
| trip_updates | Wed Nov 25 07:23 | Wed Nov 25 07:26 | 3.0 | HTTP 500 |
| trip_updates | Wed Nov 25 07:26 | Wed Nov 25 07:37 | 10.5 | HTTP 404, HTTP 500 |
| trip_updates | Wed Nov 25 07:37 | Wed Nov 25 07:39 | 2.0 | HTTP 404, HTTP 500 |
| vehicle_positions | Wed Nov 25 07:54 | Wed Nov 25 07:56 | 2.0 | HTTP 500 |
| trip_updates | Thu Nov 26 00:51 | Thu Nov 26 00:55 | 3.5 | HTTP 404, HTTP 500 |
| trip_updates | Thu Nov 26 18:49 | Thu Nov 26 18:54 | 5.5 | HTTP 404, HTTP 500 |
| trip_updates | Fri Nov 27 11:10 | Fri Nov 27 11:12 | 2.0 | HTTP 500 |
| trip_updates | Fri Nov 27 11:13 | Fri Nov 27 11:22 | 9.0 | HTTP 404, HTTP 500 |
| trip_updates | Sat Nov 28 04:31 | Sat Nov 28 04:33 | 2.0 | HTTP 500 |
| trip_updates | Sat Nov 28 04:33 | Sat Nov 28 04:35 | 1.5 | HTTP 500 |
| trip_updates | Sat Nov 28 04:35 | Sat Nov 28 04:43 | 8.0 | HTTP 404, HTTP 500 |
| trip_updates | Sat Nov 28 21:27 | Sat Nov 28 21:29 | 1.5 | HTTP 500 |
| trip_updates | Sat Nov 28 21:29 | Sat Nov 28 21:31 | 2.0 | HTTP 404, HTTP 500 |
| trip_updates | Sun Nov 29 14:43 | Sun Nov 29 14:47 | 3.5 | HTTP 404, HTTP 500 |

## Field completeness

### Vehicle positions

7,145,756 vehicle pings stored.

| field | % filled |
|---|---|
| trip_id | 100.0 |
| route_id | 100.0 |
| direction_id | 70.9 |
| start_date | 100.0 |
| latitude | 100.0 |
| bearing | 89.8 |
| speed_mps | 61.9 |
| current_stop_sequence | 100.0 |
| stop_id | 100.0 |
| current_status | 2.7 |
| occupancy_status | 41.7 |

### Trip updates and alerts

| measure | value |
|---|---|
| trip-update rows stored (changes only) | 8,665,444 |
| % rows with no trip_id | 13.6 |
| % rows with an arrival time | 3.9 |
| % rows with a departure time | 96.2 |
| % rows with a departure delay | 93.2 |
| trips announced as cancelled | 98 |
| skipped-stop predictions | 29,091 |
| distinct service alerts | 140 |
| alerts with no real end date (year 3000 placeholder) | 11 |
| alert effects seen | DETOUR, MODIFIED_SERVICE, NO_SERVICE, STOP_MOVED |

## Schedule and live feed consistency

| check | distinct IDs seen | found in schedule | % |
|---|---|---|---|
| vehicle trip_ids in schedule | 30,208 | 30,166 | 99.9 |
| vehicle route_ids in schedule | 238 | 234 | 98.3 |
| vehicle stop_ids in schedule | 2,591 | 2,587 | 99.8 |
| trip-update trip_ids in schedule | 30,354 | 30,312 | 99.9 |

The schedule covers ETS and its regional partners. Headline figures in the analysis use ETS routes only; partner agencies are reported separately.

| agency | counted as ETS | routes |
|---|---|---|
| Edmonton Transit Service | yes | 184 |
| Strathcona County Transit | no | 26 |
| St. Albert Transit | no | 24 |
| Fort Saskatchewan Transit | no | 2 |
| Leduc Transit | no | 2 |
| Beaumont Transit | no | 1 |
| Spruce Grove Transit | no | 1 |

Scheduled routes that never appear in the live vehicle feed:

| route | name | scheduled trips excluded |
|---|---|---|
| Valley | Valley Line | 2,368 |
| Capital | Capital Line | 1,963 |
| Metro | Metro Line | 1,384 |
| 10 | Leduc - Nisku - EIA | 171 |
| 540 | Beaumont to Edmonton | 168 |
| 1 | Leduc - Nisku - Edmonton | 132 |
| 10 | Leduc - Nisku - Eia | 58 |
| 540 | Beaumont To Edmonton | 44 |
| 671 | Alex Janvier - Wem | 2 |
| 628 | Steele Heights - Cy Becker | 1 |
| 440S | SCHOOL SPECIAL | 1 |

## Method validation

Inferred stop passage times compared with the departure times ETS reports for stops already passed (seconds, ours minus ETS):

| compared | median | p10 | p90 | % within 60 s |
|---|---|---|---|---|
| 1,274,696 | 8.9 | -57.2 | 94.8 | 71.9 |

The same comparison split by group. A group whose median sits far from the others would point to a bias in the method for that kind of stop or service:

| split | group | compared | median | p10 | p90 | % within 60 s |
|---|---|---|---|---|---|---|
| period | other times | 832,153 | 6.7 | -57.5 | 82.4 | 74.7 |
| period | weekday peak | 442,543 | 14.2 | -56.6 | 118.7 | 66.8 |
| position | first stop | 36,728 | -26.0 | -101.3 | 7.8 | 74.7 |
| position | other stops | 1,237,968 | 10.2 | -55.2 | 95.9 | 71.9 |
| route type | express | 34,069 | 2.0 | -146.5 | 170.0 | 51.2 |
| route type | regular | 1,240,627 | 9.0 | -55.5 | 93.4 | 72.5 |
| timepoint | not a timepoint | 1,192,518 | 10.0 | -55.7 | 95.4 | 72.0 |
| timepoint | timepoint | 82,178 | 0.1 | -79.6 | 83.8 | 71.7 |

On-time performance of ETS routes under Edmonton's 2009 Transit Service Standards (policy C539): departures from timepoints 0 to 3 minutes late with no early departures, and arrivals 5 minutes early to 1 minute late, each against a 90% target. The current policy (C539A) does not define on-time performance. Because inferred times carry measurement error, the last column allows 30 s either side.

| measure | events | % on time | % early | % late | % on time allowing 30 s |
|---|---|---|---|---|---|
| all timepoint departures (0 to +3 min) | 184,014 | 51.7 | 30.2 | 18.1 | 70.8 |
| first-stop departures (0 to +3 min) | 65,770 | 61.1 | 27.9 | 11.0 | 81.2 |
| other timepoint departures (0 to +3 min) | 118,244 | 46.5 | 31.5 | 22.0 | 65.0 |
| final-stop arrivals (-5 to +1 min) | 10,033 | 52.5 | 6.8 | 40.7 | 58.7 |

2,575,194 stop passages inferred; 98.9% fall within a crossing window of 120 s or less and count toward on-time performance.

Scheduled trips by delivery status:

| status | trips |
|---|---|
| ran | 80,165 |
| no_data | 6,822 |
| not_in_feed | 6,292 |
| missing | 1,707 |
| tracked_not_matched | 1,254 |
| partial | 1,093 |
| cancelled | 61 |

## Issues found and how they were handled

**Stop-sequence field jumps ahead.** While a bus is between stops, `current_stop_sequence` often reports the trip's final stop, then snaps back at the next real stop. A method built on that field had a median bias of -287 s against ETS's own departure times. *Handled:* Stop passages are timed from GPS positions matched to each trip's route shape; the field is no longer used.

**After-midnight trips labelled with the next day.** GTFS keeps late-night trips on the previous service day (times like 24:30:00), but the live feed labels them with the calendar date, so they were compared with a schedule 24 hours away. *Handled:* Each passage is compared with whichever of the labelled date or the day before fits the schedule (`schedule_date`).

**Outdated time zone data in the database image.** The stock Postgres image placed Edmonton at UTC-7 while the live data and the host were at UTC-6, which would have shifted every schedule comparison by an hour. *Handled:* The database image now installs current tzdata, and the schedule loader checks Postgres against Python on every run. Python environments differ too (a fresh environment still placed Edmonton at UTC-7), so Python code and tests load the zone from the pinned `tzdata` package instead of the host's database.

**Server closing idle connections.** ETS's server occasionally closes kept-alive connections; the next request failed instantly on both feeds. *Handled:* The collector retries connection errors (not HTTP errors) on a fresh connection.

**Trip-update volume.** The trip-update feed repeats about 2,200 trips' predictions every 30 s, including trips that have not started, which projected to over 20 GB in two weeks. *Handled:* A prediction is stored only when it changes (unique index with `NULLS NOT DISTINCT`).

**Loop routes locked to the end of the route.** On loop routes the bus lays over at the bay where the route shape ends. The first ping matched the end of the shape, and because matching only moves forward, every later ping was rejected. About 400 trips on routes such as 517, 509A/B, 512, 514 and 109 were tracked but never matched. *Handled:* If three consecutive pings sit on the route but behind the current position, the match is treated as a wrong lock: those placements are discarded and matching restarts from the next ping.

**First and last stops not timed.** Departures are timed when a bus passes 30 m beyond a stop, so a bus that waits at a bay further past its first stop never registered a terminal departure, and final stops were never timed at all. Two-stop express trips such as 700X showed as tracked but not matched. *Handled:* A bus first seen standing within 300 m past its first stop is timed from when it pulls away, and the final stop records an arrival against the scheduled arrival. On-time performance still uses departures only.

**Routes absent from the live feed.** LRT lines and some regional routes are in the static schedule but never appear in the live vehicle feed. *Handled:* Their trips are classified `not_in_feed` and excluded from delivery figures; the analysis covers bus service.

**Queries that stalled at full scale.** Two analysis queries ran in seconds on test data but stalled on the real database because of stale table statistics and missing indexes. *Handled:* Tables are analyzed after each rebuild, join columns are indexed, and the trip-status query runs in timed, analyzed stages.
