"""Heart domain producer: awake range, workouts, sessions, curve, and dropped profile fields."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from oura_lab.brief.heart_hub import HEART_ZONE, heart_domain, load_heart_extras
from oura_lab.brief.snapshot import build_snapshot
from oura_lab.endpoints import ENDPOINTS
from oura_lab.storage import connect, create_schema, upsert
from oura_lab.validate import validate_snapshot

DAY = date(2024, 6, 10)
ZONE = HEART_ZONE


def _warehouse(path: Path) -> None:
    connection = connect(path)
    create_schema(connection)
    connection.execute(
        """
        INSERT INTO heartrate (id, "timestamp", bpm, source) VALUES
        ('a', '2024-06-10T10:00:00-06:00', 60, 'awake'),
        ('b', '2024-06-10T14:00:00-06:00', 80, 'awake'),
        ('c', '2024-06-10T18:00:00-06:00', 70, 'awake'),
        ('d', '2024-06-10T02:00:00-06:00', 50, 'sleep'),
        ('e', '2024-06-10T17:10:00-06:00', 130, 'workout')
        """
    )
    connection.execute(
        """
        INSERT INTO workout (
            id, activity, calories, day, intensity, start_datetime, end_datetime
        ) VALUES (
            'w1', 'walking', 200.0, '2024-06-10', 'moderate',
            '2024-06-10T17:00:00-06:00', '2024-06-10T17:40:00-06:00'
        )
        """
    )
    connection.execute(
        """
        INSERT INTO session (id, day, type, start_datetime, end_datetime)
        VALUES (
            's1', '2024-06-10', 'relaxation',
            '2024-06-10T21:10:00-06:00', '2024-06-10T21:22:00-06:00'
        )
        """
    )
    connection.close()


def test_awake_range_ignores_sleep_and_workout_samples(tmp_path: Path) -> None:
    """The daily range uses awake samples only. Sleep and workout stay out of min, max and mean."""
    path = tmp_path / "heart.duckdb"
    _warehouse(path)
    connection = connect(path)
    extras = load_heart_extras(connection, DAY, ZONE)
    connection.close()
    domain = heart_domain(extras, DAY, ZONE)
    assert domain is not None
    assert domain["hr_min_bpm"] == [60]
    assert domain["hr_max_bpm"] == [80]
    assert domain["hr_avg_awake_bpm"] == [70]
    assert domain["n"] == 1
    assert domain["early"] is True
    workouts = domain["workouts"]
    assert isinstance(workouts, list)
    assert workouts[0]["activity"] == "walking"
    assert workouts[0]["duration_min"] == 40.0
    sessions = domain["sessions"]
    assert isinstance(sessions, list)
    assert sessions[0]["session_type"] == "relaxation"
    curve = domain["hr_5_min"]
    assert isinstance(curve, list)
    day_curve = curve[0]
    assert isinstance(day_curve, list)
    assert day_curve[2 * 12] is None
    assert day_curve[10 * 12] == 60
    assert day_curve[17 * 12 + 2] == 130


def test_a_missing_table_leaves_the_domain_out(tmp_path: Path) -> None:
    """No heart rate, workout or session: the domain is absent."""
    path = tmp_path / "empty.duckdb"
    connection = connect(path)
    create_schema(connection)
    extras = load_heart_extras(connection, DAY, ZONE)
    connection.close()
    assert heart_domain(extras, DAY, ZONE) is None


def test_personal_info_keeps_only_weight(tmp_path: Path) -> None:
    """Age, height, biological sex and email never land in storage."""
    path = tmp_path / "person.duckdb"
    connection = connect(path)
    create_schema(connection)
    endpoint = next(item for item in ENDPOINTS if item.name == "personal_info")
    upsert(
        connection,
        endpoint,
        [
            {
                "id": "person-1",
                "age": 40,
                "weight": 70.5,
                "height": 1.7,
                "biological_sex": "dropped",
                "email": "dropped",
            }
        ],
        synced_at=datetime(2024, 6, 10, 12, tzinfo=ZONE),
    )
    row = connection.execute(
        "SELECT weight, age, height, biological_sex, email, raw FROM personal_info"
    ).fetchone()
    connection.close()
    assert row is not None
    assert row[0] == 70.5
    assert row[1] is None
    assert row[2] is None
    assert row[3] is None
    assert row[4] is None
    raw = str(row[5])
    for needle in ("age", "height", "biological_sex", "email", "dropped"):
        assert needle not in raw


def test_snapshot_heart_domain_validates_and_drops_profile_fields(tmp_path: Path) -> None:
    """A warehouse with nights and heart rows builds a valid heart domain and a profile weight."""
    from tests.backend.warehouse_support import FIRST_NIGHT, clock_after, write_warehouse

    path = tmp_path / "full.duckdb"
    last = write_warehouse(path, 20, weights=1)
    connection = connect(path)
    connection.execute(
        """
        UPDATE personal_info
        SET age = 40, height = 1.7, biological_sex = 'dropped', email = 'dropped'
        """
    )
    connection.close()
    now = datetime.fromtimestamp(clock_after(last), tz=UTC)
    document = build_snapshot(path, ZoneInfo("UTC"), now=now)
    result = validate_snapshot(document)
    assert result.ok, [issue.message for issue in result.issues]
    heart = document["domains"]["heart"]
    assert heart["id"] == "heart"
    encoded = str(document)
    for needle in ("biological_sex", "dropped"):
        assert needle not in encoded
    weight = next(block for block in document["blocks"] if block["id"] == "weight")
    assert weight["source"] == "Oura profile"
    assert FIRST_NIGHT + timedelta(days=19) == last
