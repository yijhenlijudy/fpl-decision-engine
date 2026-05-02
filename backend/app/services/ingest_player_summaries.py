from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import Player, PlayerGwHistory, PlayerPastSeasonHistory, PlayerUpcomingFixture, RawPlayerSummary
from app.services.fpl_client import FplClient
from app.services.helpers import create_sync_run, finish_sync_run, json_dumps, split_known_fields, upsert_rows


HISTORY_KEYS = {
    "element",
    "fixture",
    "opponent_team",
    "round",
    "total_points",
    "value",
    "minutes",
    "goals_scored",
    "assists",
    "clean_sheets",
    "goals_conceded",
    "own_goals",
    "penalties_saved",
    "penalties_missed",
    "yellow_cards",
    "red_cards",
    "saves",
    "bonus",
    "bps",
    "influence",
    "creativity",
    "threat",
    "ict_index",
    "expected_goals",
    "expected_assists",
    "expected_goal_involvements",
    "expected_goals_conceded",
    "kickoff_time",
    "was_home",
    "team_h_score",
    "team_a_score",
    "transfers_balance",
    "selected",
    "transfers_in",
    "transfers_out",
}
FUTURE_KEYS = {
    "event",
    "opponent_team",
    "is_home",
    "difficulty",
    "kickoff_time",
    "team_h",
    "team_a",
    "code",
}
PAST_KEYS = {
    "season_name",
    "start_cost",
    "end_cost",
    "total_points",
    "minutes",
    "goals_scored",
    "assists",
    "clean_sheets",
    "bonus",
    "bps",
    "influence",
    "creativity",
    "threat",
    "ict_index",
}


async def sync_player_summaries(
    session: Session, client: FplClient, force_refresh: bool = False
) -> dict[str, int]:
    now = datetime.utcnow()
    player_count = session.scalar(select(func.count()).select_from(Player)) or 0
    summarized_player_count = session.scalar(select(func.count(func.distinct(RawPlayerSummary.player_id)))) or 0
    latest_summary_sync_at = session.scalar(select(func.max(RawPlayerSummary.synced_at)))
    if not force_refresh and player_count > 0 and summarized_player_count >= player_count:
        return {
            "skipped": 1,
            "players_in_db": player_count,
        }
    if (
        not force_refresh
        and latest_summary_sync_at is not None
        and latest_summary_sync_at >= now - timedelta(hours=6)
        and summarized_player_count > 0
    ):
        return {
            "skipped": 1,
            "players_in_db": player_count,
            "covered_players": summarized_player_count,
        }

    sync_run = create_sync_run(session, "player_summaries")
    player_ids = list(session.scalars(select(Player.id)).all())
    payloads = await client.get_all_player_summaries(player_ids)

    raw_rows = []
    history_rows = []
    future_rows = []
    past_rows = []
    for player_id, payload in payloads.items():
        raw_rows.append(RawPlayerSummary(player_id=player_id, synced_at=now, payload_json=json_dumps(payload)))
        for history in payload.get("history", []):
            history_rows.append(
                {
                    "player_id": player_id,
                    **{key: history.get(key) for key in HISTORY_KEYS if key in history},
                    "extra_data": split_known_fields(history, HISTORY_KEYS),
                }
            )
        for future in payload.get("fixtures", []):
            fixture_id = future.get("fixture")
            if fixture_id is None:
                fixture_id = future.get("id")
            future_rows.append(
                {
                    "player_id": player_id,
                    "fixture": fixture_id,
                    **{key: future.get(key) for key in FUTURE_KEYS if key in future},
                    "extra_data": split_known_fields(future, FUTURE_KEYS | {"id"}),
                }
            )
        for past in payload.get("history_past", []):
            season_name = past.get("season_name")
            if not season_name:
                continue
            past_rows.append(
                {
                    "player_id": player_id,
                    **{key: past.get(key) for key in PAST_KEYS if key in past},
                    "extra_data": split_known_fields(past, PAST_KEYS),
                }
            )

    session.add_all(raw_rows)
    session.commit()

    # Replace future fixtures wholesale for the fetched players so stale or malformed
    # rows from earlier sync bugs cannot survive and distort next-event counts.
    session.execute(
        delete(PlayerUpcomingFixture).where(PlayerUpcomingFixture.player_id.in_(player_ids))
    )
    session.commit()

    counts = {
        "raw_player_summaries": len(raw_rows),
        "player_gw_history": upsert_rows(
            session,
            PlayerGwHistory,
            history_rows,
            ["player_id", "round", "fixture"],
        ),
        "player_upcoming_fixtures": upsert_rows(
            session,
            PlayerUpcomingFixture,
            future_rows,
            ["player_id", "fixture"],
        ),
        "player_past_season_history": upsert_rows(
            session,
            PlayerPastSeasonHistory,
            past_rows,
            ["player_id", "season_name"],
        ),
    }
    session.commit()
    finish_sync_run(session, sync_run, "success", counts)
    return counts
