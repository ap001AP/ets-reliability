# ETS Reliability

How reliable is Edmonton's bus service, really? This project collects Edmonton Transit Service's live GTFS Realtime feeds every 30 seconds, times every bus at every stop from its GPS positions, and measures on-time performance, bus bunching and missed trips against the published schedule and against Edmonton's own service standard.

**[View the dashboard on Tableau Public →](https://public.tableau.com/app/profile/abhi.patel2820/viz/ETSBusReliability/Overview)**

![Overview page](docs/img/overview.png)

## Findings

Twelve days of ETS bus service, Friday Nov 20 to Tuesday Dec 1, 2026: 3.2 million timed departures across ETS's bus network.

| Measure | Result |
|---|---|
| On time (1 min early to 5 min late) | **72.6%** of departures; 14.0% early, 13.4% late |
| ETS 2009 service standard (timepoints, 0 to +3 min, 90% target) | **51.0%**; 69.9% allowing 30 s for measurement error |
| Bunched buses on frequent service | **4.1%** of departures; riders wait **71 s** longer on average than the schedule implies |
| Scheduled trips that never appeared and were not announced as cancelled | **2.1%** |

- **Early running is as big a problem as lateness.** Buses left early about as often as they ran late, and a bus that leaves early strands riders who arrive on time. On the least reliable routes, mostly express routes, early departures are often the larger share.
- **Weekday afternoons are the weak spot.** On-time performance drops through 3 to 6 pm on weekdays; weekends are steadier.
- **Delay carries from trip to trip.** On route 127, the afternoon buses left their first stop already late on every trip: the delay came from the trip before, and with no slack at the end of the line it never cleared.
- **Most afternoon lateness is there before the trip starts.** Weekday trips starting 3 to 6 pm finish about 2 minutes later than midday trips. 57% of that gap is already there at the first timepoint; 32% builds gradually along the route; only 11% comes from 22 hotspot stretches, though the worst of those (route 051 west of Westmount, 009 into Northgate) lose several minutes more in the afternoon.
- **Short layovers pass delay on.** When a bus arrives late with under 5 minutes before its next trip, 76% of that lateness carries into the next trip; with 10 to 15 minutes, 34% does. About half of the lateness afternoon trips start with comes from the previous trip; the other half is added at the terminal.
- **Bunching is concentrated.** Network-wide it is rare, but on the most bunched trunk routes about one bus in ten leaves on the tail of the one in front.

The measurement was checked against ETS's own records: across 1.71 million departures, the GPS-inferred times sit a median of **8.8 s** from the departure times ETS reports, and 71.8% are within 60 s.

### Coverage

Reliability only matters if a bus stops near you. A stop counts as **frequent** if it has at least 4 ETS departures in every hour from 7 am to 7 pm on a weekday (all routes combined; school specials excluded).

| Measure | Result |
|---|---|
| Residents within 400 m (about a 5-minute walk) of a frequent stop | **42%** (425,000 of 1.01 million) |
| Residents within 400 m of any stop | **91%** |

- **Frequent service is a central-city and corridor story.** Coverage is high around downtown, the university and the LRT and crosstown corridors, and falls away in the outer suburbs.
- **Some large neighbourhoods have none.** Summerside (16,760 residents), McConachie, Hollick-Kenyon, The Orchards and Ellerslie have no frequent stop within 400 m, although most residents there are near *some* stop.
- **A few new suburbs have no fixed-route stop at all.** Cameron Heights, Trumpeter, Starling and Goodridge Corners; some are served by ETS On Demand, which has no fixed stops.

![Coverage page](docs/img/coverage.png)

### Why afternoons run late

Each weekday trip's lateness at its last timepoint is split into delay it **carried in** (late at its first timepoint), delay gained on **hotspot** stretches, and delay that builds **gradually** elsewhere along the route. The split adds up exactly for every trip.

| Weekday trips starting | End lateness | Carried in | Hotspots | Gradual |
|---|---|---|---|---|
| Midday (10 am to 2 pm) | 116 s | 64 s | 9 s | 43 s |
| PM peak (3 to 6 pm) | 231 s | 129 s | 22 s | 80 s |
| AM peak (7 to 9 am) | 215 s | 103 s | 15 s | 95 s |

The afternoon finishes 115 s later than midday: 65 s (57%) carried in, 37 s (32%) gradual and 13 s (11%) at hotspots. The order holds whether a hotspot is defined as 10, 15 or 20 s gained per scheduled minute (`sql/reports/delay_split.sql` reports all three). That points first to recovery time at the end of the line and afternoon running times, and only then to fixes at specific places.

![Why page](docs/img/why.png)

### How much recovery time helps

Carried-in lateness can be traced further by linking each trip to the same bus's previous trip that day. About 3 in 4 weekday trips link (29,186): the previous trip ended within 400 m of where this one starts, 0 to 60 minutes earlier by schedule.

| Scheduled layover after a late arrival | Late arrivals | Lateness carried into the next trip |
|---|---|---|
| Under 5 min | 4,053 | 76% |
| 5 to 10 min | 5,113 | 52% |
| 10 to 15 min | 2,186 | 34% |
| 15 to 30 min | 956 | 21% |

Of the lateness weekday afternoon trips start with, 47% comes **from the previous trip** (what its lateness could still pass on after the layover) and 53% is **added at the terminal**: the bus had time to recover but still left late. Longer layovers absorb delay, but they cost buses and operators, and they address only about half of starting lateness; the rest points to terminal operations (driver changes, holds, late pull-outs), which GPS data cannot separate.

![Recovery page](docs/img/recovery.png)

## Dashboard

Nine pages; six are on the route-line navigation bar, and Why, Recovery and Coverage are linked from the When, Why and Where pages:

| Page | Question |
|---|---|
| Overview | How reliable was service overall, day by day, and which routes are worst? |
| Routes | How does every route rank, and is a route late, unevenly spaced, or both? |
| When | At what hours and on which days does reliability break down? |
| Where | Where along a route does delay start and build? (stop-level delay map) |
| Stories | Route 56 bunching at Century Park; route 127's carried-over delay |
| Why | Where does afternoon lateness come from: the trip before, specific stretches, or the whole route? |
| Recovery | How much layover it takes to absorb a late arrival, and how much starting lateness comes from the previous trip |
| Coverage | Which neighbourhoods are within a 5-minute walk of frequent service? |
| About | How the numbers were measured and validated, feed uptime, and every data issue found |

Picking a route on one page carries it to the others, including the Why page's split, map and answer text.

| | |
|---|---|
| ![Routes page](docs/img/routes.png) | ![Where page](docs/img/where.png) |
| ![When page](docs/img/when.png) | ![Stories page](docs/img/stories.png) |

## Limitations

- **A short window in late November.** Enough to demonstrate the method and find patterns; not enough to describe seasonal performance or winter storms. The collector is built to run indefinitely.
- **Measured, not reported, times.** Departures are inferred from GPS pings every 30 s, so individual times carry measurement error (see the validation above). ETS's own on-time figures come from its internal vehicle-tracking system and may differ.
- **Bus service only.** ETS's LRT lines and some regional routes are not in the live vehicle feed.
- **No ridership.** The analysis shows when and where service is unreliable, not how many riders were affected or why (traffic, dwell time or schedule design).
- **Coverage is by area, not address.** Residents are estimated from 2021 census neighbourhood counts, assuming an even spread within each neighbourhood, and the 400 m buffers are straight-line distance rather than walking distance. Frequency comes from one weekday's schedule, not from measured service.
- **School specials** (600-series routes) run to bell times rather than a timetable; they are labelled separately and kept out of route rankings.

## How it works

```
ETS GTFS-RT feeds ──► collector (every 30 s) ──► PostgreSQL ◄── static GTFS schedule
                                                    │
                          GPS-to-shape matching, stop passages, headways, trip status
                                                    │
                              data-quality report ──┴──► CSV extracts ──► Tableau Public
                                                                                 ▲
                         stop frequency ──► QGIS coverage ───────────────────────┘
```

**Stack:** Python (requests, protobuf, numpy, psycopg 3), PostgreSQL 16 in Docker, pytest, QGIS, Tableau Public.

### Stage 1: Collector

A Python poller reads three ETS feeds and archives the static schedule:

| Feed | Interval | Stored as |
|---|---|---|
| Vehicle positions | 30 s | `rt.vehicle_positions` (one row per new vehicle ping) |
| Trip updates | 30 s | `rt.trip_updates` (per trip: last passed stop + next stop; stored only when a prediction changes) |
| Service alerts | 5 min | `rt.alerts` (first and last seen) |
| Static GTFS zip | 6 h | `archive/static/` (only when the file changes) |

Every poll, including failures and unchanged ("stale") feeds, is written to `rt.poll_log`, so data gaps can be measured, not guessed.

```bash
docker compose up -d --build
docker compose logs -f collector
```

Check what the live feed actually populates:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m collector.inspect_feed
```

### Stage 2: Schedule and analysis

The static GTFS zip archived by the collector is loaded into a versioned `gtfs` schema (one `feed_id` per snapshot, so schedule changes during the collection window are kept apart). `gtfs.service_days` expands the service calendar with holiday exceptions, and `gtfs.service_ts()` turns GTFS times (including times past 24:00) into real timestamps.

```bash
python -m gtfs_static.load --all --check
```

`--check` prints row counts, the service-date range, and how many realtime trip, route and stop IDs match the schedule.

**Scope:** the schedule and live feed include ETS's regional partners (Strathcona County, St. Albert, Spruce Grove, Fort Saskatchewan, Leduc and Beaumont). Routes are tagged by agency from `agency.txt`; headline figures cover ETS buses only, and partner agencies are reported separately.

#### Stop passages

Stop passage times come from GPS positions matched to each trip's route shape, not from the feed's stop-sequence field. That field proved unreliable: while a bus is between stops, ETS often reports the trip's final stop as the next stop, then snaps back at the next real stop (see `sql/diagnostics/passage_bias.sql`).

1. Shapes and stops are projected to metres. Each stop is placed on the shape in trip order, so loop routes that pass the same corner twice stay in sequence.
2. Each ping is placed on the shape within a window set by the previous ping and a 30 m/s speed limit. Pings more than 100 m from the route (deadheading, detours) are dropped, and small backwards GPS jitter is clamped. If three pings in a row are on the route but behind the current position (a bus laying over at the end of a loop before starting its trip), the match restarts.
3. A stop's departure time is when the bus crosses 30 m past the stop, interpolated between the two pings on either side. A bus first seen waiting up to 300 m past its first stop departs when it pulls away. The final stop records an arrival instead, used for trip delivery and spacing but not for on-time performance.

Passages are joined to the schedule to get delay. Only crossings with pings 120 s apart or less count toward on-time performance (on time = 1 min early to 5 min late).

```bash
python -m analysis.build --check
```

`--check` reports the share of pings matched to the route, and compares inferred passage times with the departure times ETS itself reports for stops already passed.

#### ETS's own standard

Alongside the industry-style window, `analysis.ets_standard_events` applies Edmonton's 2009 Transit Service Standards (policy C539): departures from timepoints 0 to 3 minutes late with no early departures, and final-stop arrivals 5 minutes early to 1 minute late, each against a 90% target. Because inferred times carry measurement error, every figure is also reported allowing 30 seconds either side. The current policy (C539A) does not define on-time performance, so this is the most recent published definition rather than ETS's present internal one.

#### Bus bunching

For every observed bus at every stop, `analysis.headways` compares the actual gap to the previous bus (same route, direction and stop) with that trip's scheduled gap. On frequent service (scheduled every 15 minutes or better), a bus is **bunched** if it arrives within 25% of the scheduled gap and leaves a **gap** if it arrives more than 150% of it later. Routes are also scored on headway variability and **excess wait time**: the extra average wait riders face because buses are unevenly spaced.

If a tracked bus has no recorded passage at a stop, the pair around it is dropped rather than counted as a false gap. Trips that never appeared at all stay in, because riders did wait through those gaps.

#### Ghost buses

`analysis.trip_status` gives every scheduled trip one status: **ran** (observed at half its stops or more), **partial**, **cancelled** (announced in the trip-update feed), **tracked_not_matched** (in the vehicle feed but never matched to stops on its route), **missing** (scheduled, never seen, never announced), **not_in_feed** (a route that never appears in the live feed), or **no_data**. A trip is only judged if the collector received at least 80% of expected vehicle polls during its scheduled time, so collector downtime and ETS feed outages are never counted as ghost buses.

#### Delay split

Only timepoints are used: ETS schedules every stop to the whole minute and only timepoints carry real scheduled times, so stop-to-stop changes between other stops are rounding. Delay is measured as lateness (early counts as 0), so a bus that runs early and then holds at a timepoint or transit centre is not counted as gaining delay. A weekday trip counts if it was timed at its first timepoint and at 80% or more of its departure timepoints; it is banded by its scheduled start. A stretch between consecutive timepoints is a **hotspot** if, over 30 or more trips, it gains at least 15 s on average and at least 15 s per scheduled minute; stretches with fewer trips are reported separately as unclassified. Judging per scheduled minute matters: by total seconds alone, long express stretches look like hotspots just for being long.

#### Recovery time

Each weekday trip timed leaving its first stop is linked to the previous trip run by the same vehicle that day. The previous trip's end lateness is taken at its final stop, or at its last timed stop within three stops of the end (only 15% of final arrivals are timed); its scheduled end is projected to the final stop. From the previous trip = min(start lateness, max(previous end lateness minus scheduled layover, 0)); added at the terminal = the rest. A vehicle's first trip of the day is reported separately as leaving the garage. `sql/reports/recovery.sql` reports the same split with a breakdown of why trips were not linked.

### Stage 3: Tableau extracts

```bash
python -m analysis.export --to YYYY-MM-DD
```

Writes ETS-only CSVs to `exports/` (network summary and by day, routes, route × weekday × hour, stop delays with coordinates, route lines, a two-layer map table, bus spacing at timepoints and transit centres, every scheduled trip's delivery status, stop-by-stop passages for the story routes, the delay split by route and time band with its timepoint-to-timepoint segments drawn along the route lines, and the recovery split and layover carry-over by route and time band), plus a partner-agency summary and a generated data dictionary in `exports/README.md`. Routes are labelled Regular, Express (number ends in X) or School (600-series specials). Each file carries counts alongside percentages so Tableau can aggregate correctly. The CSVs are regenerated rather than committed.

### Stage 4: Dashboard

`dashboard/` holds the Tableau theme: `make_backgrounds.py` draws the nine page backgrounds (1400 × 1000, City of Edmonton blue, route-line navigation), `LAYOUT.md` gives the position of every chart and control, and `Preferences.tps` adds the colour palettes to Tableau.

```bash
python dashboard/make_backgrounds.py
```

### Stage 5: Coverage

`sql/reports/stop_frequency.sql` counts each stop's scheduled ETS departures on one weekday and labels it **frequent** (4+ departures in every hour, 7 am to 7 pm), **regular** (24+ departures in that window) or **basic**:

```bash
docker compose exec -T db psql -U ets -d ets -v day=2026-11-25 < sql/reports/stop_frequency.sql > exports/stop_frequency.csv
```

The rest is done in QGIS (project in `coverage/coverage.qgz`), in EPSG:3776 (NAD83 / Alberta 3TM) so distances are in metres:

1. Join 2021 census population to the City's neighbourhood boundaries.
2. Buffer frequent stops, and all stops, by 400 m and dissolve each into one layer.
3. Overlap analysis: the share of each neighbourhood's area inside each buffer.
4. Residents covered = neighbourhood population × share covered.

The result, `coverage/neighbourhood_coverage.geojson`, feeds the Coverage page.

![QGIS coverage map](docs/img/coverage_qgis.png)

## Data quality

[`docs/data_quality.md`](docs/data_quality.md) covers feed availability and every outage, field completeness, schedule consistency, validation of the passage method against ETS's own departure times, and each data issue found with how it was handled. Regenerate it with:

```bash
python -m analysis.quality
```

## Tests

```bash
pytest                                   # unit tests
docker compose exec db createdb -U ets ets_test
TEST_DATABASE_URL=postgresql://ets:ets@localhost:5432/ets_test pytest   # + database tests
```

Database tests drop and recreate schema `rt`, so never point `TEST_DATABASE_URL` at the `ets` database.

## Repository layout

```
collector/      live-feed poller, database writes, raw archive
gtfs_static/    versioned schedule loader
analysis/       GPS-to-shape matching, build, data-quality report, CSV export
sql/            schemas, staged analysis queries, diagnostics, reports
dashboard/      Tableau backgrounds, layout guide, colour palettes
coverage/       QGIS project and neighbourhood coverage layer
tests/          unit and database tests
docs/           data-quality report and dashboard screenshots
```

## Data source

ETS GTFS and GTFS Realtime feeds, and the 2021 Federal Census neighbourhood boundaries and population, all from City of Edmonton Open Data, used under the City's open data licence. This is an independent analysis and is not affiliated with the City of Edmonton or Edmonton Transit Service.

