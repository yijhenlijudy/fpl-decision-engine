from __future__ import annotations

import json

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import ElementType, Player, RawEntryPicks, Team, UserChipState, UserEntryHistory, UserPick, UsersFplEntry
from app.services.chips import derive_chip_state
from app.services.preferences import get_preferences


def _player_photo_url(player: Player | None) -> str | None:
    if player is None or player.code is None:
        return None
    return f"https://resources.premierleague.com/premierleague/photos/players/250x250/p{player.code}.png"


def _load_latest_context(session: Session, entry_id: int) -> tuple[UsersFplEntry, int]:
    entry = session.get(UsersFplEntry, entry_id)
    if entry is None:
        raise ValueError(f"Entry {entry_id} has not been synced yet.")

    latest_event = session.scalar(
        select(UserPick.event).where(UserPick.entry_id == entry_id).order_by(desc(UserPick.event)).limit(1)
    )
    if latest_event is None:
        raise ValueError(f"Entry {entry_id} has no synced picks.")
    return entry, latest_event


def build_enriched_team_state(session: Session, entry_id: int) -> dict[str, object | None]:
    entry, latest_event = _load_latest_context(session, entry_id)

    picks = list(
        session.scalars(
            select(UserPick)
            .where(UserPick.entry_id == entry_id, UserPick.event == latest_event)
            .order_by(desc(UserPick.multiplier), UserPick.position)
        ).all()
    )
    player_map = {player.id: player for player in session.scalars(select(Player)).all()}
    team_map = {team.id: team for team in session.scalars(select(Team)).all()}
    element_type_map = {element_type.id: element_type for element_type in session.scalars(select(ElementType)).all()}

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
    raw_active_chip = None
    if raw_picks is not None:
        raw_payload = json.loads(raw_picks.payload_json)
        transfers_payload = raw_payload.get("transfers") or {}
        free_transfers = transfers_payload.get("limit") or raw_payload.get("entry_history", {}).get("free_transfers")
        raw_active_chip = raw_payload.get("active_chip")

    chip_rows = list(
        session.scalars(
            select(UserChipState).where(UserChipState.entry_id == entry_id).order_by(desc(UserChipState.event))
        ).all()
    )
    chip_payload_rows = [
        {
            "chip_name": chip.chip_name,
            "event": chip.event,
            "status": chip.status,
            "played_time": chip.played_time,
            "stop_event": chip.stop_event,
        }
        for chip in chip_rows
    ]
    derived_chip_state = derive_chip_state(
        current_event=latest_event,
        chip_rows=chip_payload_rows,
        raw_active_chip=raw_active_chip,
    )

    club_counts: dict[str, int] = {}
    position_counts: dict[str, int] = {}
    missing_data_flags: set[str] = set()
    squad = []

    for pick in picks:
        player = player_map.get(pick.element)
        team = team_map.get(player.team_id) if player and player.team_id is not None else None
        element_type = element_type_map.get(player.element_type_id) if player and player.element_type_id is not None else None

        if player is None:
            missing_data_flags.add(f"missing_player:{pick.element}")
        if team is None and player is not None:
            missing_data_flags.add(f"missing_team:{player.team_id}")
        if element_type is None and player is not None:
            missing_data_flags.add(f"missing_position:{player.element_type_id}")

        club_key = team.short_name if team and team.short_name else (team.name if team else "UNKNOWN")
        position_key = element_type.singular_name_short if element_type and element_type.singular_name_short else "UNK"
        club_counts[club_key] = club_counts.get(club_key, 0) + 1
        position_counts[position_key] = position_counts.get(position_key, 0) + 1

        full_name = None
        if player and (player.first_name or player.second_name):
            full_name = " ".join(part for part in [player.first_name, player.second_name] if part)

        squad.append(
            {
                "player_id": pick.element,
                "player_name": player.web_name if player and player.web_name else f"Player {pick.element}",
                "photo_code": player.code if player else None,
                "photo_url": _player_photo_url(player),
                "web_name": player.web_name if player and player.web_name else f"Player {pick.element}",
                "full_name": full_name,
                "position": position_key,
                "club": club_key,
                "team_id": team.id if team else None,
                "team_name": team.name if team else None,
                "team_short_name": team.short_name if team else None,
                "multiplier": pick.multiplier,
                "is_captain": pick.is_captain,
                "is_vice_captain": pick.is_vice_captain,
                "purchase_price": pick.purchase_price,
                "selling_price": pick.selling_price,
                "current_price": player.now_cost if player else None,
                "status": player.status if player else None,
                "chance_of_playing_this_round": player.chance_of_playing_this_round if player else None,
                "chance_of_playing_next_round": player.chance_of_playing_next_round if player else None,
                "selected_by_percent": player.selected_by_percent if player else None,
            }
        )

    preferences = get_preferences(session, entry_id)
    manager_name = " ".join(part for part in [entry.player_first_name, entry.player_last_name] if part) or None

    return {
        "entry_id": entry_id,
        "entry_name": entry.name,
        "manager_name": manager_name,
        "current_squad": squad,
        "bank": current_history.bank if current_history else None,
        "free_transfers": free_transfers,
        "chip_state": [derived_chip_state["active_chip_display"]] if derived_chip_state["active_chip_display"] else [],
        "chip_history": derived_chip_state["chip_history"],
        "used_chip_history": derived_chip_state["used_chip_history"],
        "remaining_chips": derived_chip_state["remaining_chips"],
        "active_chip": derived_chip_state["active_chip"],
        "club_counts": club_counts,
        "position_counts": position_counts,
        "missing_data_flags": sorted(missing_data_flags),
        "last_synced_at": entry.last_synced_at,
        "preferences": preferences,
    }


def build_current_team_response(session: Session, entry_id: int) -> dict[str, object | None]:
    team_state = build_enriched_team_state(session, entry_id)
    return {
        "entry_id": team_state["entry_id"],
        "entry_name": team_state["entry_name"],
        "manager_name": team_state["manager_name"],
        "current_squad": [
            {
                "player_id": player["player_id"],
                "player_name": player["player_name"],
                "photo_code": player["photo_code"],
                "photo_url": player["photo_url"],
                "position": player["position"],
                "club": player["club"],
                "multiplier": player["multiplier"],
                "is_captain": player["is_captain"],
                "is_vice_captain": player["is_vice_captain"],
                "purchase_price": player["purchase_price"],
                "selling_price": player["selling_price"],
                "current_price": player["current_price"],
            }
            for player in team_state["current_squad"]
        ],
        "bank": team_state["bank"],
        "free_transfers": team_state["free_transfers"],
        "chip_state": team_state["chip_state"],
        "chip_history": team_state["chip_history"],
        "used_chip_history": team_state["used_chip_history"],
        "remaining_chips": team_state["remaining_chips"],
        "active_chip": team_state["active_chip"],
        "last_synced_at": team_state["last_synced_at"],
    }


def build_optimizer_input(session: Session, entry_id: int) -> dict[str, object | None]:
    team_state = build_enriched_team_state(session, entry_id)
    preferences = team_state["preferences"]
    constraints = {
        "excluded_player_ids": preferences["excluded_player_ids"],
        "locked_player_ids": preferences["locked_player_ids"],
        "preferred_team_ids": preferences["preferred_team_ids"],
        "banned_team_ids": preferences["banned_team_ids"],
        "max_hit": preferences["max_hit"],
        "allow_chip_usage": preferences["allow_chip_usage"],
        "allow_hits": preferences["allow_hits"],
        "notes": preferences["notes"],
    }
    return {
        "entry_id": entry_id,
        "synced_team_state": team_state,
        "constraints": constraints,
        "bank": team_state["bank"],
        "free_transfers": team_state["free_transfers"],
        "chips": {
            "remaining_chips": team_state["remaining_chips"],
            "chip_history": team_state["chip_history"],
            "used_chip_history": team_state["used_chip_history"],
            "active_chip": team_state["active_chip"],
        },
        "planning_horizon_gws": preferences["planning_horizon_gws"],
    }
