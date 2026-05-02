from datetime import datetime

from pydantic import BaseModel


class OptimizerTransferItem(BaseModel):
    direction: str
    player_id: int
    player_name: str | None = None
    player_photo_url: str | None = None
    related_player_id: int | None = None
    related_player_name: str | None = None
    related_player_photo_url: str | None = None


class OptimizerLineupItem(BaseModel):
    player_id: int
    player_name: str
    team_name: str | None = None
    team_short_name: str | None = None
    position: str | None = None
    player_photo_url: str | None = None
    player_age: int | None = None
    lineup_role: str
    bench_order: int | None = None
    multiplier: int


class OptimizerPlanSummary(BaseModel):
    plan_id: int
    plan_rank: int
    plan_type: str
    chip_used: str
    transfer_count: int
    transfer_hit_cost: int
    projected_points_next_1: float
    projected_points_next_3: float
    projected_points_next_5: float
    projected_gain_vs_current: float
    new_bank: int | None = None
    captain_player_id: int | None = None
    vice_captain_player_id: int | None = None
    summary_text: str | None = None
    transfers: list[OptimizerTransferItem]


class OptimizerRunResponse(BaseModel):
    optimizer_run_id: int
    entry_id: int
    projection_run_id: int
    planning_horizon_gws: int
    max_hit: int
    allow_hits: bool
    allow_chip_usage: bool
    free_transfers_assumed: int
    created_at: datetime
    plans: list[OptimizerPlanSummary]


class OptimizerLatestResponse(BaseModel):
    optimizer_run: OptimizerRunResponse


class OptimizerPlanDetailResponse(BaseModel):
    plan_id: int
    optimizer_run_id: int
    entry_id: int
    plan_rank: int
    plan_type: str
    chip_used: str
    transfer_count: int
    transfer_hit_cost: int
    projected_points_next_1: float
    projected_points_next_3: float
    projected_points_next_5: float
    projected_gain_vs_current: float
    new_bank: int | None = None
    captain_player_id: int | None = None
    captain_name: str | None = None
    vice_captain_player_id: int | None = None
    vice_captain_name: str | None = None
    summary_text: str | None = None
    constraint_notes: list[str]
    transfers: list[OptimizerTransferItem]
    starting_xi: list[OptimizerLineupItem]
    bench: list[OptimizerLineupItem]
    created_at: datetime
