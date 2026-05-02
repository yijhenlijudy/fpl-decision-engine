from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models import (
    ElementType,
    Player,
    PlayerFeatureSnapshot,
    PlayerGwHistory,
    PlayerProjection,
    PlayerUpcomingFixture,
    ProjectionRun,
    Team,
)
from app.services.features import (
    availability_multiplier,
    compute_feature_snapshots,
)
from app.services.projection_profiles import resolve_projection_profile
from app.services.team_state import build_enriched_team_state


MODEL_VERSION = "v1_weighted_rules"
PROJECTION_HORIZONS = [1, 3, 5]


def run_projection_generation(
    session: Session,
    entry_id: int | None = None,
    profile_override: dict[str, object] | None = None,
) -> dict[str, object]:
    source_event, feature_payloads = compute_feature_snapshots(session)
    profile = resolve_projection_profile(session, entry_id, profile_override)
    projection_run = ProjectionRun(
        model_version=MODEL_VERSION,
        notes=f"Deterministic weighted-rules projection built from local SQLite state only. Profile={profile['profile_name']}.",
        source_event=source_event,
        projection_horizons_available=json.dumps(PROJECTION_HORIZONS),
    )
    session.add(projection_run)
    session.flush()

    snapshots: list[PlayerFeatureSnapshot] = []
    projections: list[PlayerProjection] = []

    for payload in feature_payloads:
        try:
            snapshots.append(
                PlayerFeatureSnapshot(
                    projection_run_id=projection_run.id,
                    **payload.to_snapshot_dict(),
                )
            )
            projection_values = _project_player(payload, profile)
            projections.append(
                PlayerProjection(
                    projection_run_id=projection_run.id,
                    player_id=payload.player_id,
                    projected_points_next_1=projection_values["projected_points_next_1"],
                    projected_points_next_3=projection_values["projected_points_next_3"],
                    projected_points_next_5=projection_values["projected_points_next_5"],
                    confidence_label=projection_values["confidence_label"],
                    availability_flag=projection_values["availability_flag"],
                )
            )
        except Exception:
            # Individual player failures should not prevent the rest of the deterministic batch from completing.
            continue

    session.add_all(snapshots)
    session.add_all(projections)
    session.commit()
    session.refresh(projection_run)

    return {
        "run_id": projection_run.id,
        "model_version": projection_run.model_version,
        "source_event": projection_run.source_event,
        "projection_horizons_available": PROJECTION_HORIZONS,
        "snapshot_count": len(snapshots),
        "projection_count": len(projections),
        "created_at": projection_run.created_at,
        "notes": projection_run.notes,
    }


def preview_projection_generation(
    session: Session,
    entry_id: int,
    profile_override: dict[str, object] | None = None,
) -> dict[str, object]:
    source_event, feature_payloads = compute_feature_snapshots(session)
    profile = resolve_projection_profile(session, entry_id, profile_override)
    projections: dict[int, dict[str, object]] = {}

    for payload in feature_payloads:
        try:
            projections[payload.player_id] = _project_player(payload, profile)
        except Exception:
            continue

    return {
        "projection_run": {
            "run_id": 0,
            "model_version": MODEL_VERSION,
            "source_event": source_event,
            "projection_horizons_available": PROJECTION_HORIZONS,
            "snapshot_count": len(feature_payloads),
            "projection_count": len(projections),
            "created_at": datetime.utcnow(),
            "notes": f"Temporary preview using profile {profile['profile_name']}.",
        },
        "profile": profile,
        "projection_map": projections,
    }


def get_latest_projection_summary(session: Session) -> dict[str, object]:
    latest_run = _get_latest_run(session)
    snapshot_count = session.scalar(
        select(func.count()).select_from(PlayerFeatureSnapshot).where(PlayerFeatureSnapshot.projection_run_id == latest_run.id)
    ) or 0
    projection_count = session.scalar(
        select(func.count()).select_from(PlayerProjection).where(PlayerProjection.projection_run_id == latest_run.id)
    ) or 0
    top_projections = list(
        session.scalars(
            select(PlayerProjection)
            .where(PlayerProjection.projection_run_id == latest_run.id)
            .order_by(desc(PlayerProjection.projected_points_next_1), PlayerProjection.player_id)
            .limit(15)
        ).all()
    )

    players = {player.id: player for player in session.scalars(select(Player)).all()}
    teams = {team.id: team for team in session.scalars(select(Team)).all()}
    element_types = {row.id: row for row in session.scalars(select(ElementType)).all()}

    return {
        "projection_run": _serialize_run(latest_run, snapshot_count, projection_count),
        "top_projected_players": [
            _serialize_top_projected_player(projection, players.get(projection.player_id), teams, element_types)
            for projection in top_projections
        ],
    }


def get_latest_player_projection_detail(session: Session, player_id: int) -> dict[str, object]:
    latest_run = _get_latest_run(session)
    snapshot_count = session.scalar(
        select(func.count()).select_from(PlayerFeatureSnapshot).where(PlayerFeatureSnapshot.projection_run_id == latest_run.id)
    ) or 0
    projection_count = session.scalar(
        select(func.count()).select_from(PlayerProjection).where(PlayerProjection.projection_run_id == latest_run.id)
    ) or 0
    projection = session.scalar(
        select(PlayerProjection).where(
            PlayerProjection.projection_run_id == latest_run.id,
            PlayerProjection.player_id == player_id,
        )
    )
    snapshot = session.scalar(
        select(PlayerFeatureSnapshot).where(
            PlayerFeatureSnapshot.projection_run_id == latest_run.id,
            PlayerFeatureSnapshot.player_id == player_id,
        )
    )
    if projection is None or snapshot is None:
        raise ValueError(f"No projection found for player {player_id} in the latest run.")

    player = session.get(Player, player_id)
    teams = {team.id: team for team in session.scalars(select(Team)).all()}
    element_types = {row.id: row for row in session.scalars(select(ElementType)).all()}

    return {
        "projection_run": _serialize_run(latest_run, snapshot_count, projection_count),
        "player": _serialize_top_projected_player(projection, player, teams, element_types),
        "feature_snapshot": {
            "player_id": snapshot.player_id,
            "current_event": snapshot.current_event,
            "price": snapshot.price,
            "selected_by_percent": snapshot.selected_by_percent,
            "form": snapshot.form,
            "points_per_game": snapshot.points_per_game,
            "influence": snapshot.influence,
            "creativity": snapshot.creativity,
            "threat": snapshot.threat,
            "ict_index": snapshot.ict_index,
            "total_points_last_3": snapshot.total_points_last_3,
            "total_points_last_5": snapshot.total_points_last_5,
            "total_points_last_8": snapshot.total_points_last_8,
            "avg_minutes_last_3": snapshot.avg_minutes_last_3,
            "avg_minutes_last_5": snapshot.avg_minutes_last_5,
            "avg_minutes_last_8": snapshot.avg_minutes_last_8,
            "starts_last_3": snapshot.starts_last_3,
            "starts_last_5": snapshot.starts_last_5,
            "starts_last_8": snapshot.starts_last_8,
            "next_fixture_is_home": snapshot.next_fixture_is_home,
            "next_fixture_difficulty": snapshot.next_fixture_difficulty,
            "next_3_fixture_difficulty_avg": snapshot.next_3_fixture_difficulty_avg,
            "next_5_fixture_difficulty_avg": snapshot.next_5_fixture_difficulty_avg,
            "status": snapshot.status,
            "chance_of_playing_next_round": snapshot.chance_of_playing_next_round,
            "chance_of_playing_this_round": snapshot.chance_of_playing_this_round,
            "team_id": snapshot.team_id,
            "element_type_id": snapshot.element_type_id,
            "created_at": snapshot.created_at,
        },
        "projection": {
            "player_id": projection.player_id,
            "projected_points_next_1": projection.projected_points_next_1,
            "projected_points_next_3": projection.projected_points_next_3,
            "projected_points_next_5": projection.projected_points_next_5,
            "confidence_label": projection.confidence_label,
            "availability_flag": projection.availability_flag,
            "created_at": projection.created_at,
        },
    }


def build_projected_squad(session: Session, entry_id: int) -> dict[str, object]:
    latest_run = _get_latest_run(session)
    team_state = build_enriched_team_state(session, entry_id)
    snapshot_count = session.scalar(
        select(func.count()).select_from(PlayerFeatureSnapshot).where(PlayerFeatureSnapshot.projection_run_id == latest_run.id)
    ) or 0
    projection_rows = list(
        session.scalars(
            select(PlayerProjection).where(PlayerProjection.projection_run_id == latest_run.id)
        ).all()
    )
    projection_map = {row.player_id: row for row in projection_rows}

    projected_squad = []
    for player in team_state["current_squad"]:
        projection = projection_map.get(player["player_id"])
        projected_squad.append(
            {
                **player,
                "projected_points_next_1": projection.projected_points_next_1 if projection else None,
                "projected_points_next_3": projection.projected_points_next_3 if projection else None,
                "projected_points_next_5": projection.projected_points_next_5 if projection else None,
                "confidence_label": projection.confidence_label if projection else "low",
                "availability_flag": projection.availability_flag if projection else "unknown",
            }
        )

    return {
        "entry_id": entry_id,
        "projection_run": _serialize_run(latest_run, snapshot_count, len(projection_rows)),
        "current_squad": projected_squad,
        "bank": team_state["bank"],
        "free_transfers": team_state["free_transfers"],
        "chip_state": team_state["chip_state"],
        "chip_history": team_state["chip_history"],
        "used_chip_history": team_state["used_chip_history"],
        "remaining_chips": team_state["remaining_chips"],
        "active_chip": team_state["active_chip"],
        "club_counts": team_state["club_counts"],
        "position_counts": team_state["position_counts"],
        "missing_data_flags": team_state["missing_data_flags"],
        "last_synced_at": team_state["last_synced_at"],
        "preferences": team_state["preferences"],
        "synced_team_state": team_state,
    }


def build_planner_players(session: Session, entry_id: int) -> dict[str, object]:
    latest_run = _get_latest_run(session)
    snapshot_count = session.scalar(
        select(func.count()).select_from(PlayerFeatureSnapshot).where(PlayerFeatureSnapshot.projection_run_id == latest_run.id)
    ) or 0
    projection_rows = list(
        session.scalars(select(PlayerProjection).where(PlayerProjection.projection_run_id == latest_run.id)).all()
    )
    snapshot_rows = list(
        session.scalars(select(PlayerFeatureSnapshot).where(PlayerFeatureSnapshot.projection_run_id == latest_run.id)).all()
    )
    projection_map = {row.player_id: row for row in projection_rows}
    snapshot_map = {row.player_id: row for row in snapshot_rows}
    players = {player.id: player for player in session.scalars(select(Player)).all()}
    teams = {team.id: team for team in session.scalars(select(Team)).all()}
    element_types = {row.id: row for row in session.scalars(select(ElementType)).all()}
    team_state = build_enriched_team_state(session, entry_id)

    squad_ids = {int(player["player_id"]) for player in team_state["current_squad"]}
    excluded_ids = set(team_state["preferences"]["excluded_player_ids"])
    locked_ids = set(team_state["preferences"]["locked_player_ids"])

    upcoming_fixture_rows = list(
        session.scalars(
            select(PlayerUpcomingFixture).order_by(
                PlayerUpcomingFixture.player_id,
                PlayerUpcomingFixture.event,
                PlayerUpcomingFixture.id,
            )
        ).all()
    )
    upcoming_fixture_map: dict[int, list[dict[str, object | None]]] = {}
    for fixture in upcoming_fixture_rows:
        bucket = upcoming_fixture_map.setdefault(fixture.player_id, [])
        if len(bucket) >= 3:
            continue
        opponent = teams.get(fixture.opponent_team)
        bucket.append(
            {
                "event": fixture.event,
                "opponent_team_short_name": opponent.short_name if opponent else None,
                "is_home": fixture.is_home,
                "difficulty": fixture.difficulty,
                "kickoff_time": fixture.kickoff_time,
            }
        )

    history_rows = list(
        session.scalars(
            select(PlayerGwHistory).order_by(
                PlayerGwHistory.player_id,
                desc(PlayerGwHistory.round),
                desc(PlayerGwHistory.id),
            )
        ).all()
    )
    latest_event_points: dict[int, int | None] = {}
    recent_history_map: dict[int, list[dict[str, object | None]]] = {}
    for history in history_rows:
        if history.player_id not in latest_event_points:
            latest_event_points[history.player_id] = history.total_points
        bucket = recent_history_map.setdefault(history.player_id, [])
        if len(bucket) >= 3:
            continue
        opponent = teams.get(history.opponent_team)
        bucket.append(
            {
                "round": history.round,
                "opponent_team_short_name": opponent.short_name if opponent else None,
                "was_home": history.was_home,
                "total_points": history.total_points,
                "bonus": history.bonus,
            }
        )

    rows = []
    for projection in projection_rows:
        player = players.get(projection.player_id)
        if player is None:
            continue
        snapshot = snapshot_map.get(projection.player_id)
        team = teams.get(player.team_id) if player.team_id is not None else None
        element_type = element_types.get(player.element_type_id) if player.element_type_id is not None else None
        full_name = " ".join(part for part in [player.first_name, player.second_name] if part) or None
        rows.append(
            {
                "player_id": projection.player_id,
                "web_name": player.web_name if player.web_name else f"Player {projection.player_id}",
                "full_name": full_name,
                "photo_code": player.code,
                "photo_url": f"https://resources.premierleague.com/premierleague/photos/players/250x250/p{player.code}.png"
                if player.code is not None
                else None,
                "team_id": player.team_id,
                "team_name": team.name if team else None,
                "team_short_name": team.short_name if team else None,
                "position": element_type.singular_name_short if element_type else None,
                "current_price": player.now_cost,
                "selected_by_percent": snapshot.selected_by_percent if snapshot else _float_or_none(player.selected_by_percent),
                "form": snapshot.form if snapshot else _float_or_none(player.form),
                "points_per_game": snapshot.points_per_game if snapshot else _float_or_none(player.points_per_game),
                "total_points": player.total_points,
                "event_points": latest_event_points.get(projection.player_id),
                "bonus": player.bonus,
                "influence": snapshot.influence if snapshot else _float_or_none(player.influence),
                "creativity": snapshot.creativity if snapshot else _float_or_none(player.creativity),
                "threat": snapshot.threat if snapshot else _float_or_none(player.threat),
                "ict_index": snapshot.ict_index if snapshot else _float_or_none(player.ict_index),
                "projected_points_next_1": projection.projected_points_next_1,
                "projected_points_next_3": projection.projected_points_next_3,
                "projected_points_next_5": projection.projected_points_next_5,
                "confidence_label": projection.confidence_label,
                "availability_flag": projection.availability_flag,
                "status": player.status,
                "chance_of_playing_this_round": player.chance_of_playing_this_round,
                "chance_of_playing_next_round": player.chance_of_playing_next_round,
                "next_three_fixtures": upcoming_fixture_map.get(projection.player_id, []),
                "recent_history": recent_history_map.get(projection.player_id, []),
                "excluded": projection.player_id in excluded_ids,
                "locked": projection.player_id in locked_ids,
                "in_current_squad": projection.player_id in squad_ids,
            }
        )

    return {
        "entry_id": entry_id,
        "projection_run": _serialize_run(latest_run, snapshot_count, len(projection_rows)),
        "players": rows,
    }


def _project_player(payload, profile: dict[str, object]) -> dict[str, object]:
    # This MVP model keeps the feature combination transparent so we can tune weights later
    # without replacing the shape of the stored snapshot tables.
    recent_points_per_match = (
        ((payload.total_points_last_3 / 3.0) * 0.45)
        + ((payload.total_points_last_5 / 5.0) * 0.35)
        + ((payload.total_points_last_8 / 8.0) * 0.20)
    )
    minutes_reliability = _clamp(
        ((payload.avg_minutes_last_3 / 90.0) * 0.35)
        + ((payload.avg_minutes_last_5 / 90.0) * 0.45)
        + ((payload.avg_minutes_last_8 / 90.0) * 0.20),
        0.0,
        1.0,
    )
    starts_reliability = _clamp(
        ((payload.starts_last_3 / 3.0) * 0.5) + ((payload.starts_last_5 / 5.0) * 0.5),
        0.0,
        1.0,
    )
    underlying_quality = _clamp(
        ((_safe_number(payload.influence) / 120.0) * 0.25)
        + ((_safe_number(payload.creativity) / 120.0) * 0.20)
        + ((_safe_number(payload.threat) / 120.0) * 0.25)
        + ((_safe_number(payload.ict_index) / 40.0) * 0.30),
        0.0,
        1.4,
    )
    value_efficiency = 0.0
    if payload.price:
        value_efficiency = _clamp((_safe_number(payload.points_per_game) / max(payload.price / 10.0, 4.0)) * 1.8, 0.0, 1.2)

    availability = availability_multiplier(
        payload.status,
        payload.chance_of_playing_this_round,
        payload.chance_of_playing_next_round,
    )
    minutes_weight = float(profile.get("minutes_weight") or 1.0)
    rotation_penalty = float(profile.get("rotation_risk_penalty") or 1.0)
    fixture_weight = float(profile.get("fixture_ease_weight") or 1.0)
    safety_bias = float(profile.get("safety_bias") or 0.5)
    horizon_focus_gws = int(profile.get("horizon_focus_gws") or 3)
    focus_mix = _focus_weight_mix(horizon_focus_gws)

    base_per_fixture = max(
        0.5,
        1.1
        + (recent_points_per_match * 0.42)
        + (_safe_number(payload.points_per_game) * 0.35)
        + (minutes_reliability * 1.1 * minutes_weight)
        + (starts_reliability * (0.55 + safety_bias * 0.5))
        + (payload.team_strength * 0.9)
        + (underlying_quality * 1.3)
        + (value_efficiency * 0.5),
    )
    adjusted_availability = _clamp(availability ** rotation_penalty, 0.0, 1.0)

    horizons = {}
    for horizon in PROJECTION_HORIZONS:
        fixture_factors = [
            _fixture_factor(
                difficulty,
                fixture_weight=fixture_weight,
                focus_multiplier=focus_mix[min(index, len(focus_mix) - 1)],
            )
            for index, difficulty in enumerate(payload.upcoming_difficulties[:horizon])
        ]
        while len(fixture_factors) < horizon:
            fixture_factors.append(_fixture_factor(3.0, fixture_weight=fixture_weight, focus_multiplier=1.0))
        projected_total = sum(base_per_fixture * factor for factor in fixture_factors) * adjusted_availability
        horizons[horizon] = round(projected_total, 2)

    return {
        "projected_points_next_1": horizons[1],
        "projected_points_next_3": horizons[3],
        "projected_points_next_5": horizons[5],
        "confidence_label": _confidence_label(payload, adjusted_availability),
        "availability_flag": payload.availability_flag,
    }


def _fixture_factor(difficulty: float | None, fixture_weight: float = 1.0, focus_multiplier: float = 1.0) -> float:
    difficulty_value = difficulty if difficulty is not None else 3.0
    # Easier fixtures gently boost the base expectation, while tougher fixtures trim it.
    baseline = 1.35 - ((difficulty_value - 2.0) * 0.12 * fixture_weight)
    return round(_clamp(baseline * focus_multiplier, 0.7, 1.35), 4)


def _focus_weight_mix(horizon_focus_gws: int) -> list[float]:
    if horizon_focus_gws <= 1:
        return [1.12, 0.98, 0.94, 0.92, 0.9]
    if horizon_focus_gws >= 5:
        return [0.96, 1.0, 1.04, 1.06, 1.08]
    return [1.02, 1.03, 1.0, 0.98, 0.96]


def _confidence_label(payload, availability: float) -> str:
    if payload.avg_minutes_last_5 >= 70 and payload.starts_last_5 >= 4 and availability >= 0.9:
        return "high"
    if payload.avg_minutes_last_5 >= 40 and availability >= 0.5:
        return "medium"
    return "low"


def _safe_number(value: float | None) -> float:
    return float(value or 0.0)


def _float_or_none(value: str | float | int | None) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(value, maximum))


def _get_latest_run(session: Session) -> ProjectionRun:
    latest_run = session.scalar(select(ProjectionRun).order_by(desc(ProjectionRun.created_at), desc(ProjectionRun.id)).limit(1))
    if latest_run is None:
        raise ValueError("No projection run has been generated yet.")
    return latest_run


def _serialize_run(run: ProjectionRun, snapshot_count: int, projection_count: int) -> dict[str, object]:
    return {
        "run_id": run.id,
        "model_version": run.model_version,
        "source_event": run.source_event,
        "projection_horizons_available": json.loads(run.projection_horizons_available),
        "snapshot_count": snapshot_count,
        "projection_count": projection_count,
        "created_at": run.created_at or datetime.utcnow(),
        "notes": run.notes,
    }


def _serialize_top_projected_player(
    projection: PlayerProjection,
    player: Player | None,
    teams: dict[int, Team],
    element_types: dict[int, ElementType],
) -> dict[str, object]:
    team = teams.get(player.team_id) if player and player.team_id is not None else None
    position = None
    if player and player.element_type_id is not None and player.element_type_id in element_types:
        position = element_types[player.element_type_id].singular_name_short
    return {
        "player_id": projection.player_id,
        "web_name": player.web_name if player and player.web_name else f"Player {projection.player_id}",
        "photo_code": player.code if player else None,
        "photo_url": f"https://resources.premierleague.com/premierleague/photos/players/250x250/p{player.code}.png"
        if player and player.code is not None
        else None,
        "team_name": team.name if team else None,
        "team_short_name": team.short_name if team else None,
        "position": position,
        "projected_points_next_1": projection.projected_points_next_1,
        "projected_points_next_3": projection.projected_points_next_3,
        "projected_points_next_5": projection.projected_points_next_5,
        "confidence_label": projection.confidence_label,
        "availability_flag": projection.availability_flag,
    }
