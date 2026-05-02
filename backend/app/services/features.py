from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import Event, Fixture, Player, PlayerGwHistory, PlayerUpcomingFixture, Team


NEUTRAL_FIXTURE_DIFFICULTY = 3.0


@dataclass(slots=True)
class PlayerFeaturePayload:
    player_id: int
    current_event: int | None
    price: int | None
    selected_by_percent: float | None
    form: float | None
    points_per_game: float | None
    influence: float | None
    creativity: float | None
    threat: float | None
    ict_index: float | None
    total_points_last_3: float
    total_points_last_5: float
    total_points_last_8: float
    avg_minutes_last_3: float
    avg_minutes_last_5: float
    avg_minutes_last_8: float
    starts_last_3: int
    starts_last_5: int
    starts_last_8: int
    next_fixture_is_home: bool | None
    next_fixture_difficulty: float
    next_3_fixture_difficulty_avg: float
    next_5_fixture_difficulty_avg: float
    status: str | None
    chance_of_playing_next_round: int | None
    chance_of_playing_this_round: int | None
    team_id: int | None
    element_type_id: int | None
    upcoming_difficulties: list[float]
    availability_flag: str
    team_strength: float
    missing_data_flags: list[str]

    def to_snapshot_dict(self) -> dict[str, object | None]:
        return {
            "player_id": self.player_id,
            "current_event": self.current_event,
            "price": self.price,
            "selected_by_percent": self.selected_by_percent,
            "form": self.form,
            "points_per_game": self.points_per_game,
            "influence": self.influence,
            "creativity": self.creativity,
            "threat": self.threat,
            "ict_index": self.ict_index,
            "total_points_last_3": self.total_points_last_3,
            "total_points_last_5": self.total_points_last_5,
            "total_points_last_8": self.total_points_last_8,
            "avg_minutes_last_3": self.avg_minutes_last_3,
            "avg_minutes_last_5": self.avg_minutes_last_5,
            "avg_minutes_last_8": self.avg_minutes_last_8,
            "starts_last_3": self.starts_last_3,
            "starts_last_5": self.starts_last_5,
            "starts_last_8": self.starts_last_8,
            "next_fixture_is_home": self.next_fixture_is_home,
            "next_fixture_difficulty": self.next_fixture_difficulty,
            "next_3_fixture_difficulty_avg": self.next_3_fixture_difficulty_avg,
            "next_5_fixture_difficulty_avg": self.next_5_fixture_difficulty_avg,
            "status": self.status,
            "chance_of_playing_next_round": self.chance_of_playing_next_round,
            "chance_of_playing_this_round": self.chance_of_playing_this_round,
            "team_id": self.team_id,
            "element_type_id": self.element_type_id,
        }


def determine_source_event(session: Session) -> int | None:
    current_event = session.scalar(select(Event.id).where(Event.is_current.is_(True)).limit(1))
    if current_event is not None:
        return current_event

    next_event = session.scalar(select(Event.id).where(Event.is_next.is_(True)).limit(1))
    if next_event is not None:
        return next_event

    latest_finished = session.scalar(select(Event.id).where(Event.finished.is_(True)).order_by(desc(Event.id)).limit(1))
    if latest_finished is not None:
        return latest_finished

    return session.scalar(select(PlayerGwHistory.round).order_by(desc(PlayerGwHistory.round)).limit(1))


def compute_feature_snapshots(session: Session) -> tuple[int | None, list[PlayerFeaturePayload]]:
    source_event = determine_source_event(session)
    players = list(session.scalars(select(Player).order_by(Player.id)).all())
    teams = {team.id: team for team in session.scalars(select(Team)).all()}
    fixture_map = {fixture.id: fixture for fixture in session.scalars(select(Fixture)).all()}

    history_map: dict[int, list[PlayerGwHistory]] = defaultdict(list)
    for row in session.scalars(
        select(PlayerGwHistory).order_by(PlayerGwHistory.player_id, desc(PlayerGwHistory.round), desc(PlayerGwHistory.fixture))
    ):
        history_map[row.player_id].append(row)

    upcoming_map: dict[int, list[PlayerUpcomingFixture]] = defaultdict(list)
    for row in session.scalars(
        select(PlayerUpcomingFixture).order_by(
            PlayerUpcomingFixture.player_id,
            PlayerUpcomingFixture.event,
            PlayerUpcomingFixture.kickoff_time,
            PlayerUpcomingFixture.fixture,
        )
    ):
        upcoming_map[row.player_id].append(row)

    payloads: list[PlayerFeaturePayload] = []
    for player in players:
        history = history_map.get(player.id, [])
        filtered_upcoming = _filter_upcoming(upcoming_map.get(player.id, []), source_event)
        payloads.append(_build_player_payload(player, teams.get(player.team_id), fixture_map, history, filtered_upcoming, source_event))

    return source_event, payloads


def _build_player_payload(
    player: Player,
    team: Team | None,
    fixture_map: dict[int, Fixture],
    history: list[PlayerGwHistory],
    upcoming: list[PlayerUpcomingFixture],
    source_event: int | None,
) -> PlayerFeaturePayload:
    missing_data_flags: list[str] = []
    if not history:
        missing_data_flags.append("missing_history")
    if not upcoming:
        missing_data_flags.append("missing_upcoming_fixtures")

    upcoming_difficulties = _fixture_difficulties(upcoming, 5)
    next_fixture = upcoming[0] if upcoming else None
    next_fixture_is_home = next_fixture.is_home if next_fixture else None
    next_fixture_difficulty = upcoming_difficulties[0]

    if next_fixture is not None and next_fixture.fixture is not None and next_fixture.fixture in fixture_map:
        fixture = fixture_map[next_fixture.fixture]
        next_fixture_is_home = next_fixture.is_home if next_fixture.is_home is not None else (
            fixture.team_h == player.team_id if fixture.team_h is not None and player.team_id is not None else None
        )

    availability_flag = normalize_availability(
        player.status,
        player.chance_of_playing_this_round,
        player.chance_of_playing_next_round,
    )

    return PlayerFeaturePayload(
        player_id=player.id,
        current_event=source_event,
        price=player.now_cost,
        selected_by_percent=_safe_float(player.selected_by_percent),
        form=_safe_float(player.form),
        points_per_game=_safe_float(player.points_per_game),
        influence=_safe_float(player.influence),
        creativity=_safe_float(player.creativity),
        threat=_safe_float(player.threat),
        ict_index=_safe_float(player.ict_index),
        total_points_last_3=_rolling_sum(history, "total_points", 3),
        total_points_last_5=_rolling_sum(history, "total_points", 5),
        total_points_last_8=_rolling_sum(history, "total_points", 8),
        avg_minutes_last_3=_rolling_avg(history, "minutes", 3),
        avg_minutes_last_5=_rolling_avg(history, "minutes", 5),
        avg_minutes_last_8=_rolling_avg(history, "minutes", 8),
        starts_last_3=_count_starts(history, 3),
        starts_last_5=_count_starts(history, 5),
        starts_last_8=_count_starts(history, 8),
        next_fixture_is_home=next_fixture_is_home,
        next_fixture_difficulty=next_fixture_difficulty,
        next_3_fixture_difficulty_avg=_avg_fixture_difficulty(upcoming, 3),
        next_5_fixture_difficulty_avg=_avg_fixture_difficulty(upcoming, 5),
        status=player.status,
        chance_of_playing_next_round=player.chance_of_playing_next_round,
        chance_of_playing_this_round=player.chance_of_playing_this_round,
        team_id=player.team_id,
        element_type_id=player.element_type_id,
        upcoming_difficulties=upcoming_difficulties,
        availability_flag=availability_flag,
        team_strength=_team_strength(team, next_fixture_is_home),
        missing_data_flags=missing_data_flags,
    )


def _filter_upcoming(rows: list[PlayerUpcomingFixture], source_event: int | None) -> list[PlayerUpcomingFixture]:
    if source_event is None:
        return list(rows)
    filtered = [row for row in rows if row.event is None or row.event >= source_event]
    return filtered or list(rows)


def _safe_float(value: object | None) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(str(value))
    except (TypeError, ValueError):
        return None


def _rolling_sum(rows: list[PlayerGwHistory], field_name: str, window: int) -> float:
    window_rows = rows[:window] if rows else []
    if not window_rows:
        return 0.0
    return round(sum(float(getattr(row, field_name) or 0) for row in window_rows), 4)


def _rolling_avg(rows: list[PlayerGwHistory], field_name: str, window: int) -> float:
    window_rows = rows[:window] if rows else []
    if not window_rows:
        return 0.0
    return round(sum(float(getattr(row, field_name) or 0) for row in window_rows) / len(window_rows), 4)


def _count_starts(rows: list[PlayerGwHistory], window: int) -> int:
    window_rows = rows[:window] if rows else []
    # Per-gameweek starts are not exposed directly in the stored summary history, so we use
    # a 60-minute threshold as a transparent proxy for "likely starter" until a richer model exists.
    return sum(1 for row in window_rows if (row.minutes or 0) >= 60)


def _avg_fixture_difficulty(rows: list[PlayerUpcomingFixture], window: int) -> float:
    difficulties = _fixture_difficulties(rows, window)
    return round(sum(difficulties) / len(difficulties), 4)


def _fixture_difficulties(rows: list[PlayerUpcomingFixture], window: int) -> list[float]:
    difficulties = [float(row.difficulty) for row in rows[:window] if row.difficulty is not None]
    if not difficulties:
        return [NEUTRAL_FIXTURE_DIFFICULTY] * window
    if len(difficulties) < window:
        difficulties.extend([NEUTRAL_FIXTURE_DIFFICULTY] * (window - len(difficulties)))
    return difficulties


def normalize_availability(status: str | None, chance_this_round: int | None, chance_next_round: int | None) -> str:
    normalized_status = (status or "").lower()
    if normalized_status == "a":
        if chance_next_round is not None and chance_next_round < 100:
            return "doubt"
        return "available"
    if normalized_status in {"d", "u"}:
        return "doubt"
    if normalized_status == "i":
        return "injured"
    if normalized_status == "s":
        return "suspended"
    if chance_this_round is not None and chance_this_round < 100:
        return "doubt"
    return "unknown"


def availability_multiplier(status: str | None, chance_this_round: int | None, chance_next_round: int | None) -> float:
    availability_flag = normalize_availability(status, chance_this_round, chance_next_round)
    chance = chance_next_round if chance_next_round is not None else chance_this_round
    chance_multiplier = max(0.0, min((chance or 100) / 100.0, 1.0))
    base = {
        "available": 1.0,
        "doubt": 0.72,
        "injured": 0.18,
        "suspended": 0.12,
        "unknown": 0.85,
    }[availability_flag]
    return round(base * chance_multiplier, 4)


def _team_strength(team: Team | None, next_fixture_is_home: bool | None) -> float:
    if team is None:
        return 0.5
    if next_fixture_is_home is True:
        raw_strength = team.strength_overall_home or team.strength or 1000
    elif next_fixture_is_home is False:
        raw_strength = team.strength_overall_away or team.strength or 1000
    else:
        raw_strength = team.strength or team.strength_overall_home or team.strength_overall_away or 1000

    # FPL team strengths are stored on a large scale, so we normalize them onto a stable 0-1 band.
    normalized = (float(raw_strength) - 900.0) / 400.0
    return round(max(0.0, min(normalized, 1.0)), 4)
