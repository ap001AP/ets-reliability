"""Tests for the Tableau CSV extracts and generated data dictionary."""

from __future__ import annotations

import csv
from datetime import datetime, timedelta

import pytest

from analysis import build, export, shape_match
from collector.tz import EDMONTON
from tests.test_stop_passages import DAY, world  # noqa: F401


@pytest.fixture
def exported(world, tmp_path):
    shape_match.build_day(world, DAY)
    build.build_headways(world, DAY)
    build.build_trip_status(world, DAY)
    results = export.export(world, tmp_path, DAY, DAY)
    return tmp_path, {ex.name: (header, rows) for ex, header, rows in results}


def read(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def test_every_extract_written(exported):
    out, results = exported
    for ex in export.EXTRACTS:
        assert (out / ex.name).exists(), ex.name
        assert results[ex.name][0], f"{ex.name} has no header"


def test_every_column_documented(exported):
    _, results = exported
    missing = {name: [c for c in header if c not in export.COLUMN_DOCS] for name, (header, _) in results.items()}
    assert {k: v for k, v in missing.items() if v} == {}


def test_network_daily_counts_match_stop_events(exported, world):
    out, _ = exported
    (row,) = read(out / "network_daily.csv")
    events = world.execute(
        "SELECT count(*) FROM analysis.stop_events WHERE status IN ('on_time', 'early', 'late')").fetchone()[0]
    assert int(row["events"]) == events
    assert int(row["n_on_time"]) + int(row["n_early"]) + int(row["n_late"]) == events
    assert row["day_type"] == "Weekday" and row["day_name"] == "Fri"


def test_routes_and_stop_route_have_coordinates(exported):
    out, _ = exported
    (route,) = read(out / "routes.csv")
    assert route["route_short_name"] == "4" and route["route_kind"] == "Regular"
    stops = read(out / "stop_route.csv")
    assert stops and all(s["stop_lat"] and s["stop_lon"] for s in stops)
    assert [int(s["stop_order"]) for s in stops] == sorted(int(s["stop_order"]) for s in stops)


def test_route_kind_labels_express_school_and_regular(world):
    feed_id = world.execute("SELECT feed_id FROM gtfs.routes LIMIT 1").fetchone()[0]
    for short in ("130X", "683", "650", "054", "060", "6", "6000"):
        world.execute(
            "INSERT INTO gtfs.routes (feed_id, route_id, route_short_name, route_long_name, route_type) "
            "VALUES (%s, %s, %s, 'test', 3)", (feed_id, f"r{short}", short))
    kinds = dict(world.execute(
        f"WITH {export.ETS_ROUTES} SELECT route_short_name, route_kind FROM ets_routes").fetchall())
    assert kinds["130X"] == "Express"
    assert kinds["683"] == kinds["650"] == "School"
    assert kinds["054"] == kinds["060"] == kinds["6"] == kinds["6000"] == kinds["4"] == "Regular"


def test_route_shapes_are_ordered_paths(exported):
    out, _ = exported
    pts = read(out / "route_shapes.csv")
    assert len(pts) == 3
    assert [int(p["point_order"]) for p in pts] == [1, 2, 3]


def test_trips_cover_every_scheduled_trip(exported, world):
    out, _ = exported
    trips = read(out / "trips.csv")
    assert len(trips) == world.execute("SELECT count(*) FROM analysis.trip_status").fetchone()[0]
    assert {t["status"] for t in trips} <= {"ran", "partial", "cancelled", "tracked_not_matched", "missing",
                                             "not_in_feed", "no_data"}


def test_dictionary_lists_files_and_rows(exported):
    out, results = exported
    text = (out / "README.md").read_text()
    for name, (_, rows) in results.items():
        assert f"## {name}" in text
        assert f"{rows:,} rows." in text
    assert "SUM(n_on_time) / SUM(events)" in text


def test_all_headway_stops_option_runs(world, tmp_path):
    shape_match.build_day(world, DAY)
    build.build_headways(world, DAY)
    build.build_trip_status(world, DAY)
    results = export.export(world, tmp_path, DAY, DAY, all_headway_stops=True)
    assert any(ex.name == "headways.csv" for ex, _, _ in results)


def test_network_summary_matches_daily_totals(exported):
    out, _ = exported
    (summary,) = read(out / "network_summary.csv")
    daily = read(out / "network_daily.csv")
    assert int(summary["events"]) == sum(int(d["events"]) for d in daily)
    assert int(summary["trips_judged"]) == sum(int(d["trips_judged"]) for d in daily)
    assert summary["date_from"] == str(DAY) == summary["date_to"]


def test_map_layers_hold_lines_and_stops(exported):
    out, _ = exported
    rows = read(out / "map_layers.csv")
    shapes = [r for r in rows if r["layer"] == "shape"]
    stops = [r for r in rows if r["layer"] == "stop"]
    assert len(shapes) == 3 and all(r["point_order"] and not r["stop_id"] for r in shapes)
    assert stops and all(r["stop_id"] and r["events"] and not r["point_order"] for r in stops)
    assert all(r["lat"] and r["lon"] for r in rows)


def test_story_passages_limited_to_story_routes(world, tmp_path):
    shape_match.build_day(world, DAY)
    build.build_headways(world, DAY)
    build.build_trip_status(world, DAY)
    export.export(world, tmp_path / "none", DAY, DAY)
    assert read(tmp_path / "none" / "story_passages.csv") == []
    export.export(world, tmp_path / "four", DAY, DAY, story_routes=("004",))
    rows = read(tmp_path / "four" / "story_passages.csv")
    assert rows and {r["route_short_name"] for r in rows} == {"4"}
    assert {r["event"] for r in rows} <= {"departure", "arrival"}
    assert all(r["scheduled_local"] and r["observed_local"] for r in rows)


def test_agencies_carry_counts(exported):
    out, _ = exported
    (row,) = read(out / "agencies.csv")
    assert row["is_ets"] == "yes"
    assert round(100 * int(row["n_on_time"]) / int(row["events"]), 1) == float(row["pct_on_time"])


def add_split_trips(conn, n=40, delays=(-100, 20, 80), start="11:00"):
    feed_id = conn.execute("SELECT feed_id FROM gtfs.routes WHERE route_id = '4'").fetchone()[0]
    h, m = map(int, start.split(":"))
    world_shape = conn.execute("SELECT count(*) FROM gtfs.shapes WHERE shape_id = 'SD'").fetchone()[0]
    if not world_shape:
        for k in range(13):
            conn.execute("INSERT INTO gtfs.shapes (feed_id, shape_id, shape_pt_sequence, shape_pt_lat, shape_pt_lon) "
                         "VALUES (%s, 'SD', %s, %s, %s)",
                         (feed_id, k + 1, round(53.5 + 0.0005 * k, 4), -113.501 if k % 4 else -113.5))
    for i in range(n):
        trip = f"D{start}-{i}"
        conn.execute("INSERT INTO gtfs.trips (feed_id, route_id, service_id, trip_id, direction_id, shape_id) "
                     "VALUES (%s, '4', 'WKDY', %s, 0, 'SD')", (feed_id, trip))
        for seq, stop in enumerate(("S1", "S2", "S3", "S4"), start=1):
            conn.execute("INSERT INTO gtfs.stop_times (feed_id, trip_id, stop_sequence, stop_id, timepoint) "
                         "VALUES (%s, %s, %s, %s, 1)", (feed_id, trip, seq, stop))
        for seq, (stop, delay) in enumerate(zip(("S1", "S2", "S3"), delays), start=1):
            sched = datetime(DAY.year, DAY.month, DAY.day, h, m, tzinfo=EDMONTON) + timedelta(minutes=2 * (seq - 1))
            conn.execute(
                "INSERT INTO analysis.stop_passages (service_date, schedule_date, trip_id, stop_sequence, feed_id, "
                "route_id, direction_id, stop_id, timepoint, observed_ts, window_s, stops_in_window, scheduled_ts, "
                "delay_s, event) VALUES (%s, %s, %s, %s, %s, '4', 0, %s, 1, %s, 30, 1, %s, %s, 'departure')",
                (DAY, DAY, trip, seq, feed_id, stop, sched + timedelta(seconds=delay), sched, delay))


def test_delay_split_adds_up_and_ignores_early_running(world, tmp_path):
    add_split_trips(world)
    export.export(world, tmp_path, DAY, DAY)
    (row,) = read(tmp_path / "delay_split.csv")
    assert row["band"] == "midday" and int(row["trips"]) == 40
    assert int(row["sum_carried_in_s"]) == 0
    assert int(row["sum_gradual_s"]) == 40 * 20
    assert int(row["sum_hotspot_s"]) == 40 * 60
    assert int(row["sum_unclassified_s"]) == 0
    assert int(row["sum_end_late_s"]) == 40 * 80


def test_delay_split_marks_sparse_segments_unclassified(world, tmp_path):
    add_split_trips(world, n=10)
    export.export(world, tmp_path, DAY, DAY)
    (row,) = read(tmp_path / "delay_split.csv")
    assert int(row["sum_unclassified_s"]) == 10 * 80
    assert int(row["sum_hotspot_s"]) == int(row["sum_gradual_s"]) == 0
    assert read(tmp_path / "delay_segments.csv") == []


def test_delay_split_bands_by_trip_start(world, tmp_path):
    add_split_trips(world, start="07:30")
    add_split_trips(world, start="16:00")
    add_split_trips(world, start="20:00")
    export.export(world, tmp_path, DAY, DAY)
    assert [r["band"] for r in read(tmp_path / "delay_split.csv")] == ["am_peak", "pm_peak"]


def test_delay_segments_follow_route_line(world, tmp_path):
    add_split_trips(world)
    export.export(world, tmp_path, DAY, DAY)
    rows = read(tmp_path / "delay_segments.csv")
    segs = {}
    for r in rows:
        segs.setdefault(r["segment_id"], []).append(r)
    assert len(segs) == 2
    hot = segs["4-0-S2-S3"]
    assert hot[0]["is_hotspot"] == "yes" and hot[0]["avg_gain_s"] == "60" and hot[0]["gain_per_min_s"] == "30.0"
    assert segs["4-0-S1-S2"][0]["is_hotspot"] == "no"
    first = segs["4-0-S1-S2"]
    assert [int(p["point_order"]) for p in first] == list(range(1, len(first) + 1))
    assert (float(first[0]["lat"]), float(first[-1]["lat"])) == (53.500, 53.502)
    assert [float(p["lat"]) for p in first[1:-1]] == [53.5005, 53.501, 53.5015]
    assert {float(p["lon"]) for p in first[1:-1]} == {-113.501}