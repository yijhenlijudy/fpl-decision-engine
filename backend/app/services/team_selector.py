from __future__ import annotations

from dataclasses import dataclass
import logging

from app.services.transfer_generator import PlayerProjectionView, effective_next_1_projection

logger = logging.getLogger(__name__)

POSITION_LIMITS = {"GKP": 2, "DEF": 5, "MID": 5, "FWD": 3}
VALID_FORMATIONS = [
    {"DEF": 3, "MID": 4, "FWD": 3},
    {"DEF": 3, "MID": 5, "FWD": 2},
    {"DEF": 4, "MID": 3, "FWD": 3},
    {"DEF": 4, "MID": 4, "FWD": 2},
    {"DEF": 4, "MID": 5, "FWD": 1},
    {"DEF": 5, "MID": 2, "FWD": 3},
    {"DEF": 5, "MID": 3, "FWD": 2},
    {"DEF": 5, "MID": 4, "FWD": 1},
]


@dataclass(slots=True)
class TeamSelectionResult:
    is_valid: bool
    notes: list[str]
    starting_ids: list[int]
    bench_ids: list[int]
    captain_id: int | None
    vice_captain_id: int | None
    multipliers: dict[int, int]
    projected_points_next_1: float
    projected_points_next_3: float
    projected_points_next_5: float


def _lineup_position_counts(
    player_ids: list[int],
    player_views: dict[int, PlayerProjectionView],
) -> dict[str, int]:
    counts = {"GKP": 0, "DEF": 0, "MID": 0, "FWD": 0}
    for player_id in player_ids:
        player = player_views.get(player_id)
        if player is None:
            continue
        counts[player.position] = counts.get(player.position, 0) + 1
    return counts


def _validate_selected_lineup(
    starting_ids: list[int],
    bench_ids: list[int],
    player_views: dict[int, PlayerProjectionView],
) -> list[str]:
    counts = _lineup_position_counts(starting_ids, player_views)
    notes: list[str] = []
    if len(starting_ids) != 11:
        notes.append(f"Starting XI must contain 11 players, got {len(starting_ids)}.")
    if counts.get("GKP", 0) != 1:
        notes.append(f"Starting XI must contain exactly 1 goalkeeper, got {counts.get('GKP', 0)}.")
    if len(bench_ids) != 4:
        notes.append(f"Bench must contain 4 players, got {len(bench_ids)}.")
    return notes


def select_best_lineup(
    squad_ids: list[int],
    player_views: dict[int, PlayerProjectionView],
    chip_used: str,
) -> TeamSelectionResult:
    notes: list[str] = []
    if len(squad_ids) != 15:
        return TeamSelectionResult(
            is_valid=False,
            notes=["Squad must contain 15 players."],
            starting_ids=[],
            bench_ids=[],
            captain_id=None,
            vice_captain_id=None,
            multipliers={},
            projected_points_next_1=0.0,
            projected_points_next_3=0.0,
            projected_points_next_5=0.0,
        )

    try:
        squad_players = [player_views[player_id] for player_id in squad_ids]
    except KeyError as exc:
        return TeamSelectionResult(
            is_valid=False,
            notes=[f"Missing projection data for player {exc.args[0]}."],
            starting_ids=[],
            bench_ids=[],
            captain_id=None,
            vice_captain_id=None,
            multipliers={},
            projected_points_next_1=0.0,
            projected_points_next_3=0.0,
            projected_points_next_5=0.0,
        )

    team_counts: dict[int, int] = {}
    position_groups: dict[str, list[PlayerProjectionView]] = {"GKP": [], "DEF": [], "MID": [], "FWD": []}
    for player in squad_players:
        if player.team_id is not None:
            team_counts[player.team_id] = team_counts.get(player.team_id, 0) + 1
        if player.position not in position_groups:
            notes.append(f"Unsupported position for player {player.player_id}.")
            continue
        position_groups[player.position].append(player)

    if any(count > 3 for count in team_counts.values()):
        notes.append("Squad violates max 3 players per club.")
    for position, expected in POSITION_LIMITS.items():
        if len(position_groups[position]) != expected:
            notes.append(f"Squad composition invalid for {position}: expected {expected}, got {len(position_groups[position])}.")

    if notes:
        return TeamSelectionResult(
            is_valid=False,
            notes=notes,
            starting_ids=[],
            bench_ids=[],
            captain_id=None,
            vice_captain_id=None,
            multipliers={},
            projected_points_next_1=0.0,
            projected_points_next_3=0.0,
            projected_points_next_5=0.0,
        )

    for players in position_groups.values():
        players.sort(key=effective_next_1_projection, reverse=True)

    # Exactly one goalkeeper in the XI.
    starting_ids = [position_groups["GKP"][0].player_id]
    bench_gk_id = position_groups["GKP"][1].player_id

    best_outfield_ids: list[int] = []
    best_outfield_score = -10_000.0
    for formation in VALID_FORMATIONS:
        defenders = position_groups["DEF"][: formation["DEF"]]
        mids = position_groups["MID"][: formation["MID"]]
        fwds = position_groups["FWD"][: formation["FWD"]]
        outfield = defenders + mids + fwds
        score = sum(effective_next_1_projection(player) for player in outfield)
        if score > best_outfield_score:
            best_outfield_score = score
            best_outfield_ids = [player.player_id for player in outfield]

    if len(best_outfield_ids) != 10:
        return TeamSelectionResult(
            is_valid=False,
            notes=["Unable to derive a valid starting XI formation."],
            starting_ids=[],
            bench_ids=[],
            captain_id=None,
            vice_captain_id=None,
            multipliers={},
            projected_points_next_1=0.0,
            projected_points_next_3=0.0,
            projected_points_next_5=0.0,
        )

    starting_ids.extend(best_outfield_ids)
    starting_set = set(starting_ids)
    bench_outfield = [player for player in squad_players if player.player_id not in starting_set and player.player_id != bench_gk_id]
    bench_outfield.sort(key=lambda row: row.projected_points_next_1, reverse=True)
    bench_ids = [bench_gk_id] + [player.player_id for player in bench_outfield]
    if len(bench_ids) != 4:
        return TeamSelectionResult(
            is_valid=False,
            notes=["Bench must contain 4 players."],
            starting_ids=[],
            bench_ids=[],
            captain_id=None,
            vice_captain_id=None,
            multipliers={},
            projected_points_next_1=0.0,
            projected_points_next_3=0.0,
            projected_points_next_5=0.0,
        )

    validation_notes = _validate_selected_lineup(starting_ids, bench_ids, player_views)
    logger.debug(
        "Optimizer lineup composition: starters=%s bench=%s",
        _lineup_position_counts(starting_ids, player_views),
        _lineup_position_counts(bench_ids, player_views),
    )
    if validation_notes:
        return TeamSelectionResult(
            is_valid=False,
            notes=validation_notes,
            starting_ids=[],
            bench_ids=[],
            captain_id=None,
            vice_captain_id=None,
            multipliers={},
            projected_points_next_1=0.0,
            projected_points_next_3=0.0,
            projected_points_next_5=0.0,
        )

    starters_sorted = sorted(
        (player_views[player_id] for player_id in starting_ids),
        key=effective_next_1_projection,
        reverse=True,
    )
    captain_id = starters_sorted[0].player_id
    vice_captain_id = starters_sorted[1].player_id

    multipliers = {player_id: 1 for player_id in starting_ids}
    for player_id in bench_ids:
        multipliers[player_id] = 0
    if chip_used == "triple_captain":
        multipliers[captain_id] = 3
    else:
        multipliers[captain_id] = 2

    if chip_used == "bench_boost":
        for player_id in bench_ids:
            multipliers[player_id] = 1

    points_1 = _calculate_team_points(squad_players, multipliers, horizon=1)
    points_3 = _calculate_team_points(squad_players, multipliers, horizon=3)
    points_5 = _calculate_team_points(squad_players, multipliers, horizon=5)

    return TeamSelectionResult(
        is_valid=True,
        notes=[],
        starting_ids=starting_ids,
        bench_ids=bench_ids,
        captain_id=captain_id,
        vice_captain_id=vice_captain_id,
        multipliers=multipliers,
        projected_points_next_1=round(points_1, 2),
        projected_points_next_3=round(points_3, 2),
        projected_points_next_5=round(points_5, 2),
    )


def _calculate_team_points(players: list[PlayerProjectionView], multipliers: dict[int, int], horizon: int) -> float:
    total = 0.0
    for player in players:
        if horizon == 1:
            projection = effective_next_1_projection(player)
        elif horizon == 5:
            projection = player.projected_points_next_5
        else:
            projection = player.projected_points_next_3
        total += projection * multipliers.get(player.player_id, 0)
    return total
