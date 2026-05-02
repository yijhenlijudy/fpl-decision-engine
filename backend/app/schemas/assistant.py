from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.optimizer import OptimizerLatestResponse, OptimizerPlanDetailResponse, OptimizerPlanSummary
from app.schemas.preferences import PreferencesResponse
from app.schemas.projection_profiles import ProjectionProfileResponse
from app.schemas.projections import ProjectionLatestResponse
from app.schemas.team import TeamStateResponse


class AssistantMode(str, Enum):
    update_constraints = "update_constraints"
    update_projection_profile = "update_projection_profile"
    what_if_temporary = "what_if_temporary"
    explain_recommendation = "explain_recommendation"
    general_help = "general_help"


class AssistantActionType(str, Enum):
    exclude_player = "exclude_player"
    remove_excluded_player = "remove_excluded_player"
    lock_player = "lock_player"
    unlock_player = "unlock_player"
    prefer_team = "prefer_team"
    ban_team = "ban_team"
    remove_preferred_team = "remove_preferred_team"
    remove_banned_team = "remove_banned_team"
    set_planning_horizon = "set_planning_horizon"
    set_max_hit = "set_max_hit"
    set_allow_hits = "set_allow_hits"
    set_allow_chip_usage = "set_allow_chip_usage"
    set_notes = "set_notes"
    keep_player = "keep_player"
    set_projection_profile = "set_projection_profile"
    set_minutes_weight = "set_minutes_weight"
    set_rotation_risk_penalty = "set_rotation_risk_penalty"
    set_fixture_ease_weight = "set_fixture_ease_weight"
    set_horizon_focus = "set_horizon_focus"
    set_safety_bias = "set_safety_bias"
    explain_best_plan = "explain_best_plan"
    explain_captain_choice = "explain_captain_choice"
    explain_player_tradeoff = "explain_player_tradeoff"


class AssistantResolutionCandidate(BaseModel):
    entity_type: str
    entity_id: int
    name: str
    short_name: str | None = None


class AssistantResolutionIssue(BaseModel):
    entity_type: str
    query: str
    reason: str
    candidates: list[AssistantResolutionCandidate] = Field(default_factory=list)


class AssistantParsedAction(BaseModel):
    type: AssistantActionType
    player_name: str | None = None
    player_id: int | None = None
    team_name: str | None = None
    team_id: int | None = None
    planning_horizon_gws: int | None = None
    max_hit: int | None = None
    allow_hits: bool | None = None
    allow_chip_usage: bool | None = None
    notes: str | None = None
    profile_name: str | None = None
    minutes_weight: float | None = None
    rotation_risk_penalty: float | None = None
    fixture_ease_weight: float | None = None
    horizon_focus_gws: int | None = None
    safety_bias: float | None = None
    reason: str | None = None


class AssistantParseRequest(BaseModel):
    message: str = Field(min_length=1)
    selected_plan_id: int | None = None


class AssistantParseResponse(BaseModel):
    assistant_available: bool = True
    disabled_reason: str | None = None
    detected_mode: AssistantMode
    persist_changes: bool = False
    actions: list[AssistantParsedAction] = Field(default_factory=list)
    resolution_issues: list[AssistantResolutionIssue] = Field(default_factory=list)
    context_issues: list[str] = Field(default_factory=list)


class AssistantConversationTurn(BaseModel):
    role: str
    content: str


class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1)
    selected_plan_id: int | None = None
    conversation_history: list[AssistantConversationTurn] = Field(default_factory=list)
    persist_preview: bool = False
    preview_actions: list[AssistantParsedAction] = Field(default_factory=list)


class AssistantActionRecord(BaseModel):
    type: str
    status: str
    detail: str
    entity_id: int | None = None
    entity_name: str | None = None
    temporary: bool = False


class AssistantRecommendationSummary(BaseModel):
    plan_id: int
    plan_rank: int
    plan_type: str
    chip_used: str
    projected_gain_vs_current: float
    transfer_count: int
    summary_text: str | None = None


class AssistantHealthResponse(BaseModel):
    assistant_available: bool
    openai_configured: bool
    model: str | None = None
    last_disabled_reason: str | None = None
    supported_modes: list[AssistantMode]
    tooling_ready: bool


class AssistantChatResponse(BaseModel):
    assistant_available: bool
    disabled_reason: str | None = None
    message: str
    detected_mode: AssistantMode
    actions_taken: list[AssistantActionRecord] = Field(default_factory=list)
    changes_saved: bool = False
    preferences_changed: bool = False
    reran_projections: bool = False
    reran_optimizer: bool = False
    temporary_changes: bool = False
    clarification_needed: bool = False
    resolution_issues: list[AssistantResolutionIssue] = Field(default_factory=list)
    context_issues: list[str] = Field(default_factory=list)
    updated_top_recommendation: AssistantRecommendationSummary | None = None
    refresh_scope: list[str] = Field(default_factory=list)
    scenario_optimizer: OptimizerLatestResponse | None = None
    scenario_plan_detail: OptimizerPlanDetailResponse | None = None
    scenario_projection_summary: ProjectionLatestResponse | None = None
    persistable_actions: list[AssistantParsedAction] = Field(default_factory=list)


class AssistantContextResponse(BaseModel):
    assistant_available: bool
    disabled_reason: str | None = None
    team_state: TeamStateResponse | None = None
    preferences: PreferencesResponse | None = None
    projection_profile: ProjectionProfileResponse | None = None
    latest_optimizer: OptimizerLatestResponse | None = None
    latest_projection: ProjectionLatestResponse | None = None
    context_issues: list[str] = Field(default_factory=list)
