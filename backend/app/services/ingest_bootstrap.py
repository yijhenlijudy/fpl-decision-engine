from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models import ElementType, Event, Player, RawBootstrapStatic, Team
from app.services.fpl_client import FplClient
from app.services.helpers import create_sync_run, finish_sync_run, json_dumps, split_known_fields, upsert_rows


TEAM_KEYS = {
    "id",
    "code",
    "name",
    "short_name",
    "pulse_id",
    "position",
    "played",
    "win",
    "draw",
    "loss",
    "points",
    "form",
    "strength",
    "strength_overall_home",
    "strength_overall_away",
    "strength_attack_home",
    "strength_attack_away",
    "strength_defence_home",
    "strength_defence_away",
}
ELEMENT_TYPE_KEYS = {
    "id",
    "plural_name",
    "plural_name_short",
    "singular_name",
    "singular_name_short",
    "squad_select",
    "squad_min_play",
    "squad_max_play",
    "ui_shirt_specific",
    "sub_positions_locked",
    "element_count",
}
EVENT_KEYS = {
    "id",
    "name",
    "deadline_time",
    "release_time",
    "average_entry_score",
    "finished",
    "data_checked",
    "highest_scoring_entry",
    "deadline_time_epoch",
    "deadline_time_game_offset",
    "highest_score",
    "is_previous",
    "is_current",
    "is_next",
    "cup_leagues_created",
    "h2h_ko_matches_created",
    "can_enter",
    "can_manage",
    "released",
    "ranked_count",
    "most_selected",
    "most_transferred_in",
    "top_element",
    "top_element_info",
    "chip_plays",
}
PLAYER_KEYS = {
    "id",
    "code",
    "team",
    "element_type",
    "first_name",
    "second_name",
    "web_name",
    "status",
    "now_cost",
    "cost_change_start",
    "cost_change_event",
    "selected_by_percent",
    "minutes",
    "total_points",
    "points_per_game",
    "form",
    "ict_index",
    "influence",
    "creativity",
    "threat",
    "ep_next",
    "ep_this",
    "chance_of_playing_next_round",
    "chance_of_playing_this_round",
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
    "starts",
    "expected_goals",
    "expected_assists",
    "expected_goal_involvements",
    "expected_goals_conceded",
    "influence_rank",
    "influence_rank_type",
    "creativity_rank",
    "creativity_rank_type",
    "threat_rank",
    "threat_rank_type",
    "ict_index_rank",
    "ict_index_rank_type",
    "direct_freekicks_order",
    "corners_and_indirect_freekicks_order",
    "penalties_order",
    "news",
    "news_added",
}


async def sync_bootstrap(session: Session, client: FplClient) -> dict[str, int]:
    sync_run = create_sync_run(session, "bootstrap")
    payload = await client.get_bootstrap_static()
    now = datetime.utcnow()

    session.add(RawBootstrapStatic(synced_at=now, payload_json=json_dumps(payload)))
    session.commit()

    team_rows = [
        {**{key: team.get(key) for key in TEAM_KEYS if key in team}, "extra_data": split_known_fields(team, TEAM_KEYS)}
        for team in payload.get("teams", [])
    ]
    player_rows = [
        {
            "id": player.get("id"),
            "code": player.get("code"),
            "team_id": player.get("team"),
            "element_type_id": player.get("element_type"),
            "first_name": player.get("first_name"),
            "second_name": player.get("second_name"),
            "web_name": player.get("web_name"),
            "status": player.get("status"),
            "now_cost": player.get("now_cost"),
            "cost_change_start": player.get("cost_change_start"),
            "cost_change_event": player.get("cost_change_event"),
            "selected_by_percent": player.get("selected_by_percent"),
            "minutes": player.get("minutes"),
            "total_points": player.get("total_points"),
            "points_per_game": player.get("points_per_game"),
            "form": player.get("form"),
            "ict_index": player.get("ict_index"),
            "influence": player.get("influence"),
            "creativity": player.get("creativity"),
            "threat": player.get("threat"),
            "ep_next": player.get("ep_next"),
            "ep_this": player.get("ep_this"),
            "chance_of_playing_next_round": player.get("chance_of_playing_next_round"),
            "chance_of_playing_this_round": player.get("chance_of_playing_this_round"),
            "goals_scored": player.get("goals_scored"),
            "assists": player.get("assists"),
            "clean_sheets": player.get("clean_sheets"),
            "goals_conceded": player.get("goals_conceded"),
            "own_goals": player.get("own_goals"),
            "penalties_saved": player.get("penalties_saved"),
            "penalties_missed": player.get("penalties_missed"),
            "yellow_cards": player.get("yellow_cards"),
            "red_cards": player.get("red_cards"),
            "saves": player.get("saves"),
            "bonus": player.get("bonus"),
            "bps": player.get("bps"),
            "starts": player.get("starts"),
            "expected_goals": player.get("expected_goals"),
            "expected_assists": player.get("expected_assists"),
            "expected_goal_involvements": player.get("expected_goal_involvements"),
            "expected_goals_conceded": player.get("expected_goals_conceded"),
            "influence_rank": player.get("influence_rank"),
            "influence_rank_type": player.get("influence_rank_type"),
            "creativity_rank": player.get("creativity_rank"),
            "creativity_rank_type": player.get("creativity_rank_type"),
            "threat_rank": player.get("threat_rank"),
            "threat_rank_type": player.get("threat_rank_type"),
            "ict_index_rank": player.get("ict_index_rank"),
            "ict_index_rank_type": player.get("ict_index_rank_type"),
            "direct_freekicks_order": player.get("direct_freekicks_order"),
            "corners_and_indirect_freekicks_order": player.get("corners_and_indirect_freekicks_order"),
            "penalties_order": player.get("penalties_order"),
            "news": player.get("news"),
            "news_added": player.get("news_added"),
            "extra_data": split_known_fields(player, PLAYER_KEYS),
        }
        for player in payload.get("elements", [])
        if player.get("id") is not None
    ]
    event_rows = [
        {
            **{key: event.get(key) for key in EVENT_KEYS if key not in {"top_element_info", "chip_plays"} and key in event},
            "top_element_info": json_dumps(event.get("top_element_info")) if event.get("top_element_info") is not None else None,
            "chip_plays": json_dumps(event.get("chip_plays")) if event.get("chip_plays") is not None else None,
            "extra_data": split_known_fields(event, EVENT_KEYS),
        }
        for event in payload.get("events", [])
        if event.get("id") is not None
    ]
    element_type_rows = [
        {
            **{key: element_type.get(key) for key in ELEMENT_TYPE_KEYS if key not in {"sub_positions_locked"} and key in element_type},
            "sub_positions_locked": json_dumps(element_type.get("sub_positions_locked"))
            if element_type.get("sub_positions_locked") is not None
            else None,
            "extra_data": split_known_fields(element_type, ELEMENT_TYPE_KEYS),
        }
        for element_type in payload.get("element_types", [])
        if element_type.get("id") is not None
    ]

    counts = {
        "raw_bootstrap_static": 1,
        "teams": upsert_rows(session, Team, team_rows, ["id"]),
        "players": upsert_rows(session, Player, player_rows, ["id"]),
        "events": upsert_rows(session, Event, event_rows, ["id"]),
        "element_types": upsert_rows(session, ElementType, element_type_rows, ["id"]),
    }
    session.commit()
    finish_sync_run(session, sync_run, "success", counts)
    return counts
