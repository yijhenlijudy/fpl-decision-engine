from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models import (
    ElementType,
    Event,
    Player,
    RawBootstrapStatic,
    RawEntryHistory,
    RawEntryPicks,
    RawFixtures,
    RawPlayerSummary,
    Team,
    UserChipState,
    UserEntryHistory,
    UserPick,
    UsersFplEntry,
)
from app.services.fpl_client import FplClient
from app.services.helpers import create_sync_run, finish_sync_run, json_dumps, split_known_fields, upsert_rows
from app.services.ingest_bootstrap import sync_bootstrap
from app.services.ingest_fixtures import sync_fixtures
from app.services.ingest_player_summaries import sync_player_summaries


ENTRY_TOP_LEVEL_KEYS = {
    "id",
    "player_first_name",
    "player_last_name",
    "player_region_id",
    "player_region_name",
    "player_region_short_iso",
    "name",
    "summary_overall_points",
    "summary_overall_rank",
    "summary_event_points",
    "current_event",
}
ENTRY_HISTORY_KEYS = {
    "event",
    "points",
    "total_points",
    "rank",
    "rank_sort",
    "overall_rank",
    "bank",
    "value",
    "event_transfers",
    "event_transfers_cost",
    "points_on_bench",
}
USER_PICK_KEYS = {
    "element",
    "position",
    "multiplier",
    "is_captain",
    "is_vice_captain",
    "purchase_price",
    "selling_price",
}
CHIP_KEYS = {
    "name",
    "event",
    "time",
    "chip_name",
    "played_time",
    "status",
    "stop_event",
}


def determine_latest_event(session: Session, entry_history_payload: dict[str, Any]) -> int | None:
    current_event = session.scalar(select(Event.id).where(Event.is_current.is_(True)).limit(1))
    if current_event is not None:
        return current_event

    next_event = session.scalar(select(Event.id).where(Event.is_next.is_(True)).limit(1))
    if next_event is not None and next_event > 1:
        return next_event - 1

    history_items = entry_history_payload.get("current", [])
    if history_items:
        return max(item.get("event", 0) for item in history_items)
    return None


async def ensure_full_sync(session: Session, client: FplClient) -> dict[str, dict[str, int]]:
    team_count = session.scalar(select(func.count()).select_from(Team)) or 0
    player_count = session.scalar(select(func.count()).select_from(Player)) or 0
    event_count = session.scalar(select(func.count()).select_from(Event)) or 0
    fixture_count = session.scalar(select(func.count()).select_from(RawFixtures)) or 0
    bootstrap_raw_count = session.scalar(select(func.count()).select_from(RawBootstrapStatic)) or 0
    summarized_player_count = session.scalar(select(func.count(func.distinct(RawPlayerSummary.player_id)))) or 0

    # Team sync should stay responsive in the UI. We only run the heavy upstream refreshes
    # when foundational tables are missing or obviously incomplete.
    if team_count > 0 and player_count > 0 and event_count > 0 and bootstrap_raw_count > 0:
        bootstrap_counts = {"skipped": 1}
    else:
        bootstrap_counts = await sync_bootstrap(session, client)

    if fixture_count > 0:
        fixtures_counts = {"skipped": 1}
    else:
        fixtures_counts = await sync_fixtures(session, client)

    if player_count > 0 and summarized_player_count >= player_count:
        player_summary_counts = {"skipped": 1}
    else:
        player_summary_counts = await sync_player_summaries(session, client)

    return {
        "bootstrap": bootstrap_counts,
        "fixtures": fixtures_counts,
        "player_summaries": player_summary_counts,
    }


async def sync_user_team(session: Session, client: FplClient, entry_id: int) -> dict[str, Any]:
    prerequisite_counts = await ensure_full_sync(session, client)
    sync_run = create_sync_run(session, "team", entry_id=entry_id)

    entry_history_payload = await client.get_entry_history(entry_id)
    latest_event = determine_latest_event(session, entry_history_payload)
    if latest_event is None:
        finish_sync_run(session, sync_run, "failed", {"reason": "Unable to determine latest event"})
        raise ValueError("Unable to determine latest event for entry")

    picks_payload = await client.get_entry_picks(entry_id, latest_event)
    now = datetime.utcnow()

    session.add(RawEntryHistory(entry_id=entry_id, synced_at=now, payload_json=json_dumps(entry_history_payload)))
    session.add(RawEntryPicks(entry_id=entry_id, event=latest_event, synced_at=now, payload_json=json_dumps(picks_payload)))
    session.commit()

    entry_row = {
        "id": entry_history_payload.get("entry", entry_id),
        "player_first_name": entry_history_payload.get("player_first_name"),
        "player_last_name": entry_history_payload.get("player_last_name"),
        "player_region_id": entry_history_payload.get("player_region_id"),
        "player_region_name": entry_history_payload.get("player_region_name"),
        "player_region_short_iso": entry_history_payload.get("player_region_short_iso"),
        "name": entry_history_payload.get("name"),
        "summary_overall_points": entry_history_payload.get("summary_overall_points"),
        "summary_overall_rank": entry_history_payload.get("summary_overall_rank"),
        "summary_event_points": entry_history_payload.get("summary_event_points"),
        "current_event": latest_event,
        "last_synced_at": now,
        "extra_data": split_known_fields(entry_history_payload, ENTRY_TOP_LEVEL_KEYS),
    }
    upsert_rows(session, UsersFplEntry, [entry_row], ["id"])

    history_rows = [
        {
            "entry_id": entry_id,
            **{key: item.get(key) for key in ENTRY_HISTORY_KEYS if key in item},
            "extra_data": split_known_fields(item, ENTRY_HISTORY_KEYS),
        }
        for item in entry_history_payload.get("current", [])
        if item.get("event") is not None
    ]
    latest_entry_history = picks_payload.get("entry_history", {})
    if latest_entry_history.get("event") is None:
        latest_entry_history["event"] = latest_event
    if latest_entry_history:
        history_rows.append(
            {
                "entry_id": entry_id,
                **{key: latest_entry_history.get(key) for key in ENTRY_HISTORY_KEYS if key in latest_entry_history},
                "extra_data": split_known_fields(latest_entry_history, ENTRY_HISTORY_KEYS),
            }
        )
    pick_rows = [
        {
            "entry_id": entry_id,
            "event": latest_event,
            **{key: pick.get(key) for key in USER_PICK_KEYS if key in pick},
            "extra_data": split_known_fields(pick, USER_PICK_KEYS),
        }
        for pick in picks_payload.get("picks", [])
        if pick.get("element") is not None
    ]

    chip_rows: list[dict[str, Any]] = []
    for chip in entry_history_payload.get("chips", []):
        chip_name = chip.get("name") or chip.get("chip_name")
        event = chip.get("event")
        if chip_name is None or event is None:
            continue
        chip_rows.append(
            {
                "entry_id": entry_id,
                "event": event,
                "chip_name": chip_name,
                "status": chip.get("status") or "played",
                "played_time": chip.get("time") or chip.get("played_time"),
                "stop_event": chip.get("stop_event"),
                "extra_data": split_known_fields(chip, CHIP_KEYS),
            }
        )

    active_chip = picks_payload.get("active_chip")
    if active_chip:
        chip_rows.append(
            {
                "entry_id": entry_id,
                "event": latest_event,
                "chip_name": active_chip,
                "status": "active",
                "played_time": None,
                "stop_event": latest_event,
                "extra_data": None,
            }
        )

    counts = {
        "raw_entry_history": 1,
        "raw_entry_picks": 1,
        "users_fpl_entries": 1,
        "user_entry_history": upsert_rows(session, UserEntryHistory, history_rows, ["entry_id", "event"]),
        "user_picks": upsert_rows(session, UserPick, pick_rows, ["entry_id", "event", "element"]),
        "user_chip_state": upsert_rows(session, UserChipState, chip_rows, ["entry_id", "event", "chip_name"]),
    }
    session.commit()

    detail = {
        "latest_event": latest_event,
        "counts": counts,
        "prerequisite_counts": prerequisite_counts,
    }
    finish_sync_run(session, sync_run, "success", detail)
    return detail


def get_current_team(session: Session, entry_id: int) -> dict[str, Any]:
    entry = session.get(UsersFplEntry, entry_id)
    if entry is None:
        raise ValueError(f"Entry {entry_id} has not been synced yet.")

    latest_event = session.scalar(
        select(UserPick.event).where(UserPick.entry_id == entry_id).order_by(desc(UserPick.event)).limit(1)
    )
    if latest_event is None:
        raise ValueError(f"Entry {entry_id} has no synced picks.")

    picks = list(
        session.execute(
            select(UserPick).where(UserPick.entry_id == entry_id, UserPick.event == latest_event)
        ).all()
    )

    player_map = {
        player.id: player
        for player in session.execute(select(Player)).scalars()
    }
    team_map = {
        team.id: team
        for team in session.execute(select(Team)).scalars()
    }
    element_type_map = {
        element_type.id: element_type
        for element_type in session.execute(select(ElementType)).scalars()
    }

    current_history = session.execute(
        select(UserEntryHistory).where(UserEntryHistory.entry_id == entry_id, UserEntryHistory.event == latest_event)
    ).scalar_one_or_none()
    raw_picks = session.execute(
        select(RawEntryPicks)
        .where(RawEntryPicks.entry_id == entry_id, RawEntryPicks.event == latest_event)
        .order_by(desc(RawEntryPicks.synced_at))
        .limit(1)
    ).scalar_one_or_none()
    free_transfers = None
    if raw_picks is not None:
        raw_payload = json.loads(raw_picks.payload_json)
        transfers_payload = raw_payload.get("transfers") or {}
        free_transfers = transfers_payload.get("limit") or raw_payload.get("entry_history", {}).get("free_transfers")
    chip_rows = list(
        session.execute(
            select(UserChipState)
            .where(UserChipState.entry_id == entry_id)
            .order_by(desc(UserChipState.event), UserChipState.chip_name)
        ).scalars()
    )

    squad = []
    for pick in picks:
        pick = pick[0]
        player = player_map.get(pick.element)
        team = team_map.get(player.team_id) if player and player.team_id is not None else None
        element_type = element_type_map.get(player.element_type_id) if player else None
        position = element_type.singular_name_short if element_type else None
        squad.append(
            {
                "player_id": pick.element,
                "player_name": player.web_name if player and player.web_name else f"Player {pick.element}",
                "position": position,
                "club": team.short_name if team and team.short_name else (team.name if team else None),
                "multiplier": pick.multiplier,
                "is_captain": pick.is_captain,
                "is_vice_captain": pick.is_vice_captain,
                "purchase_price": pick.purchase_price,
                "selling_price": pick.selling_price,
                "current_price": player.now_cost if player else None,
            }
        )

    return {
        "entry_id": entry_id,
        "current_squad": sorted(squad, key=lambda item: item["multiplier"] or 0, reverse=True),
        "bank": current_history.bank if current_history else None,
        "free_transfers": free_transfers,
        "chip_state": [
            {
                "chip_name": chip.chip_name,
                "event": chip.event,
                "status": chip.status,
                "played_time": chip.played_time,
                "stop_event": chip.stop_event,
            }
            for chip in chip_rows
        ],
        "last_synced_at": entry.last_synced_at,
    }
