from datetime import datetime

from pydantic import BaseModel

from app.schemas.preferences import PreferencesResponse
from app.schemas.team import EnrichedSquadPlayer, TeamStateResponse


class ProjectionRunResponse(BaseModel):
    run_id: int
    model_version: str
    source_event: int | None = None
    projection_horizons_available: list[int]
    snapshot_count: int
    projection_count: int
    created_at: datetime
    notes: str | None = None


class TopProjectedPlayerResponse(BaseModel):
    player_id: int
    web_name: str
    photo_code: int | None = None
    photo_url: str | None = None
    team_name: str | None = None
    team_short_name: str | None = None
    position: str | None = None
    projected_points_next_1: float | None = None
    projected_points_next_3: float | None = None
    projected_points_next_5: float | None = None
    confidence_label: str | None = None
    availability_flag: str | None = None


class ProjectionLatestResponse(BaseModel):
    projection_run: ProjectionRunResponse
    top_projected_players: list[TopProjectedPlayerResponse]


class PlayerFeatureSnapshotResponse(BaseModel):
    player_id: int
    current_event: int | None = None
    price: int | None = None
    selected_by_percent: float | None = None
    form: float | None = None
    points_per_game: float | None = None
    influence: float | None = None
    creativity: float | None = None
    threat: float | None = None
    ict_index: float | None = None
    total_points_last_3: float | None = None
    total_points_last_5: float | None = None
    total_points_last_8: float | None = None
    avg_minutes_last_3: float | None = None
    avg_minutes_last_5: float | None = None
    avg_minutes_last_8: float | None = None
    starts_last_3: int | None = None
    starts_last_5: int | None = None
    starts_last_8: int | None = None
    next_fixture_is_home: bool | None = None
    next_fixture_difficulty: float | None = None
    next_3_fixture_difficulty_avg: float | None = None
    next_5_fixture_difficulty_avg: float | None = None
    status: str | None = None
    chance_of_playing_next_round: int | None = None
    chance_of_playing_this_round: int | None = None
    team_id: int | None = None
    element_type_id: int | None = None
    created_at: datetime | None = None


class PlayerProjectionResponse(BaseModel):
    player_id: int
    projected_points_next_1: float | None = None
    projected_points_next_3: float | None = None
    projected_points_next_5: float | None = None
    confidence_label: str | None = None
    availability_flag: str | None = None
    created_at: datetime | None = None


class PlayerProjectionDetailResponse(BaseModel):
    projection_run: ProjectionRunResponse
    player: TopProjectedPlayerResponse
    feature_snapshot: PlayerFeatureSnapshotResponse
    projection: PlayerProjectionResponse


class ProjectedSquadPlayerResponse(EnrichedSquadPlayer):
    projected_points_next_1: float | None = None
    projected_points_next_3: float | None = None
    projected_points_next_5: float | None = None
    confidence_label: str | None = None
    availability_flag: str | None = None


class ProjectedSquadResponse(BaseModel):
    entry_id: int
    projection_run: ProjectionRunResponse
    current_squad: list[ProjectedSquadPlayerResponse]
    bank: int | None = None
    free_transfers: int | None = None
    chip_state: list[dict[str, object | None]]
    chip_history: list[dict[str, object | None]]
    used_chip_history: list[dict[str, object | None]]
    remaining_chips: list[str]
    active_chip: str | None = None
    club_counts: dict[str, int]
    position_counts: dict[str, int]
    missing_data_flags: list[str]
    last_synced_at: datetime | None = None
    preferences: PreferencesResponse
    synced_team_state: TeamStateResponse


class PlannerFixtureResponse(BaseModel):
    event: int | None = None
    opponent_team_short_name: str | None = None
    is_home: bool | None = None
    difficulty: int | None = None
    kickoff_time: str | None = None


class PlannerRecentHistoryResponse(BaseModel):
    round: int | None = None
    opponent_team_short_name: str | None = None
    was_home: bool | None = None
    total_points: int | None = None
    bonus: int | None = None


class PlannerPlayerRowResponse(BaseModel):
    player_id: int
    web_name: str
    full_name: str | None = None
    photo_code: int | None = None
    photo_url: str | None = None
    team_id: int | None = None
    team_name: str | None = None
    team_short_name: str | None = None
    position: str | None = None
    current_price: int | None = None
    selected_by_percent: float | None = None
    form: float | None = None
    points_per_game: float | None = None
    total_points: int | None = None
    event_points: int | None = None
    bonus: int | None = None
    influence: float | None = None
    creativity: float | None = None
    threat: float | None = None
    ict_index: float | None = None
    projected_points_next_1: float | None = None
    projected_points_next_3: float | None = None
    projected_points_next_5: float | None = None
    confidence_label: str | None = None
    availability_flag: str | None = None
    status: str | None = None
    chance_of_playing_this_round: int | None = None
    chance_of_playing_next_round: int | None = None
    next_three_fixtures: list[PlannerFixtureResponse]
    recent_history: list[PlannerRecentHistoryResponse]
    excluded: bool = False
    locked: bool = False
    in_current_squad: bool = False


class PlannerPlayersResponse(BaseModel):
    entry_id: int
    projection_run: ProjectionRunResponse
    players: list[PlannerPlayerRowResponse]
