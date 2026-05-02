from datetime import datetime

from pydantic import BaseModel

from app.schemas.preferences import PreferencesResponse


class CurrentSquadPlayer(BaseModel):
    player_id: int
    player_name: str
    photo_code: int | None = None
    photo_url: str | None = None
    position: str | None = None
    club: str | None = None
    multiplier: int | None = None
    is_captain: bool | None = None
    is_vice_captain: bool | None = None
    purchase_price: int | None = None
    selling_price: int | None = None
    current_price: int | None = None


class EnrichedSquadPlayer(CurrentSquadPlayer):
    web_name: str
    full_name: str | None = None
    team_id: int | None = None
    team_name: str | None = None
    team_short_name: str | None = None
    status: str | None = None
    chance_of_playing_this_round: int | None = None
    chance_of_playing_next_round: int | None = None
    selected_by_percent: str | None = None


class CurrentTeamResponse(BaseModel):
    entry_id: int
    entry_name: str | None = None
    manager_name: str | None = None
    current_squad: list[CurrentSquadPlayer]
    bank: int | None = None
    free_transfers: int | None = None
    chip_state: list[dict[str, object | None]]
    chip_history: list[dict[str, object | None]]
    used_chip_history: list[dict[str, object | None]]
    remaining_chips: list[str]
    active_chip: str | None = None
    last_synced_at: datetime | None = None


class TeamStateResponse(BaseModel):
    entry_id: int
    entry_name: str | None = None
    manager_name: str | None = None
    current_squad: list[EnrichedSquadPlayer]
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


class OptimizerInputResponse(BaseModel):
    entry_id: int
    synced_team_state: TeamStateResponse
    constraints: dict[str, object | None]
    bank: int | None = None
    free_transfers: int | None = None
    chips: dict[str, object | None]
    planning_horizon_gws: int
