from datetime import datetime

from pydantic import BaseModel, Field


class BasePreferenceUpdate(BaseModel):
    max_hit: int = Field(ge=0, le=20)
    planning_horizon_gws: int = Field(ge=1, le=10)
    allow_chip_usage: bool
    allow_hits: bool
    notes: str | None = None


class PlayerConstraintRequest(BaseModel):
    player_id: int


class TeamConstraintRequest(BaseModel):
    team_id: int


class PreferencesResponse(BaseModel):
    entry_id: int
    max_hit: int
    planning_horizon_gws: int
    allow_chip_usage: bool
    allow_hits: bool
    notes: str | None = None
    excluded_player_ids: list[int]
    locked_player_ids: list[int]
    preferred_team_ids: list[int]
    banned_team_ids: list[int]
    created_at: datetime | None = None
    updated_at: datetime | None = None
