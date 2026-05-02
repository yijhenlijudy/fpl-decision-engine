from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Fixture, RawFixtures
from app.services.fpl_client import FplClient
from app.services.helpers import create_sync_run, finish_sync_run, json_dumps, split_known_fields, upsert_rows


FIXTURE_KEYS = {
    "id",
    "code",
    "event",
    "finished",
    "finished_provisional",
    "kickoff_time",
    "minutes",
    "provisional_start_time",
    "started",
    "team_a",
    "team_a_score",
    "team_h",
    "team_h_score",
    "team_h_difficulty",
    "team_a_difficulty",
    "pulse_id",
    "stats",
}


async def sync_fixtures(session: Session, client: FplClient) -> dict[str, int]:
    sync_run = create_sync_run(session, "fixtures")
    payload = await client.get_fixtures()
    now = datetime.utcnow()

    session.add(RawFixtures(synced_at=now, payload_json=json_dumps(payload)))
    session.commit()

    fixture_rows = [
        {
            "id": fixture.get("id"),
            "code": fixture.get("code"),
            "event": fixture.get("event"),
            "finished": fixture.get("finished"),
            "finished_provisional": fixture.get("finished_provisional"),
            "kickoff_time": fixture.get("kickoff_time"),
            "minutes": fixture.get("minutes"),
            "provisional_start_time": fixture.get("provisional_start_time"),
            "started": fixture.get("started"),
            "team_a": fixture.get("team_a"),
            "team_a_score": fixture.get("team_a_score"),
            "team_h": fixture.get("team_h"),
            "team_h_score": fixture.get("team_h_score"),
            "team_h_difficulty": fixture.get("team_h_difficulty"),
            "team_a_difficulty": fixture.get("team_a_difficulty"),
            "pulse_id": fixture.get("pulse_id"),
            "stats_json": json_dumps(fixture.get("stats")) if fixture.get("stats") is not None else None,
            "extra_data": split_known_fields(fixture, FIXTURE_KEYS),
        }
        for fixture in payload
        if fixture.get("id") is not None
    ]

    counts = {
        "raw_fixtures": 1,
        "fixtures": upsert_rows(session, Fixture, fixture_rows, ["id"]),
    }
    session.commit()
    finish_sync_run(session, sync_run, "success", counts)
    return counts
