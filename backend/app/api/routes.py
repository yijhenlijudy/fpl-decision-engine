from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db_session
from app.schemas.common import HealthResponse, SyncResponse
from app.schemas.assistant import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantContextResponse,
    AssistantHealthResponse,
    AssistantParseRequest,
    AssistantParseResponse,
)
from app.schemas.preferences import BasePreferenceUpdate, PlayerConstraintRequest, PreferencesResponse, TeamConstraintRequest
from app.schemas.optimizer import OptimizerLatestResponse, OptimizerPlanDetailResponse, OptimizerRunResponse
from app.schemas.projections import (
    PlannerPlayersResponse,
    PlayerProjectionDetailResponse,
    ProjectedSquadResponse,
    ProjectionLatestResponse,
    ProjectionRunResponse,
)
from app.schemas.team import CurrentTeamResponse, OptimizerInputResponse, TeamStateResponse
from app.services.fpl_client import FplClient, FplClientError
from app.services.assistant import chat_with_assistant, get_assistant_context, get_assistant_health, parse_assistant_instruction
from app.services.ingest_bootstrap import sync_bootstrap
from app.services.ingest_fixtures import sync_fixtures
from app.services.ingest_player_summaries import sync_player_summaries
from app.services.ingest_user_team import sync_user_team
from app.services.preferences import (
    add_banned_team,
    add_excluded_player,
    add_locked_player,
    add_preferred_team,
    get_preferences,
    remove_banned_team,
    remove_excluded_player,
    remove_locked_player,
    remove_preferred_team,
    replace_preferences,
)
from app.services.optimizer import get_latest_optimizer_run, get_optimizer_plan_detail, run_optimizer_for_entry
from app.services.projections import (
    build_planner_players,
    build_projected_squad,
    get_latest_player_projection_detail,
    get_latest_projection_summary,
    run_projection_generation,
)
from app.services.team_state import build_current_team_response, build_enriched_team_state, build_optimizer_input


router = APIRouter()
settings = get_settings()
DbSession = Annotated[Session, Depends(get_db_session)]


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        app_env=settings.app_env,
        db_path=str(settings.sqlite_db_abspath),
    )


@router.post("/api/sync/bootstrap", response_model=SyncResponse)
async def bootstrap_sync(session: DbSession) -> SyncResponse:
    try:
        counts = await sync_bootstrap(session, FplClient())
        return SyncResponse(sync_type="bootstrap", status="success", counts=counts, synced_at=datetime.utcnow())
    except FplClientError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/api/sync/fixtures", response_model=SyncResponse)
async def fixtures_sync(session: DbSession) -> SyncResponse:
    try:
        counts = await sync_fixtures(session, FplClient())
        return SyncResponse(sync_type="fixtures", status="success", counts=counts, synced_at=datetime.utcnow())
    except FplClientError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/api/sync/player-summaries", response_model=SyncResponse)
async def player_summaries_sync(session: DbSession, force_refresh: bool = False) -> SyncResponse:
    try:
        counts = await sync_player_summaries(session, FplClient(), force_refresh=force_refresh)
        return SyncResponse(sync_type="player_summaries", status="success", counts=counts, synced_at=datetime.utcnow())
    except FplClientError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/api/sync/team/{entry_id}", response_model=SyncResponse)
async def team_sync(entry_id: int, session: DbSession) -> SyncResponse:
    try:
        detail = await sync_user_team(session, FplClient(), entry_id)
        return SyncResponse(
            sync_type="team",
            status="success",
            counts=detail["counts"],
            synced_at=datetime.utcnow(),
            entry_id=entry_id,
            latest_event=detail["latest_event"],
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FplClientError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/api/team/{entry_id}/current", response_model=CurrentTeamResponse)
async def current_team(entry_id: int, session: DbSession) -> CurrentTeamResponse:
    try:
        return CurrentTeamResponse.model_validate(build_current_team_response(session, entry_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/team/{entry_id}/state", response_model=TeamStateResponse)
async def team_state(entry_id: int, session: DbSession) -> TeamStateResponse:
    try:
        return TeamStateResponse.model_validate(build_enriched_team_state(session, entry_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/team/{entry_id}/optimizer-input", response_model=OptimizerInputResponse)
async def optimizer_input(entry_id: int, session: DbSession) -> OptimizerInputResponse:
    try:
        return OptimizerInputResponse.model_validate(build_optimizer_input(session, entry_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/projections/run", response_model=ProjectionRunResponse)
async def projections_run(session: DbSession) -> ProjectionRunResponse:
    try:
        return ProjectionRunResponse.model_validate(run_projection_generation(session))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/api/projections/latest", response_model=ProjectionLatestResponse)
async def projections_latest(session: DbSession) -> ProjectionLatestResponse:
    try:
        return ProjectionLatestResponse.model_validate(get_latest_projection_summary(session))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/projections/player/{player_id}", response_model=PlayerProjectionDetailResponse)
async def projections_player(player_id: int, session: DbSession) -> PlayerProjectionDetailResponse:
    try:
        return PlayerProjectionDetailResponse.model_validate(get_latest_player_projection_detail(session, player_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/team/{entry_id}/projected-squad", response_model=ProjectedSquadResponse)
async def team_projected_squad(entry_id: int, session: DbSession) -> ProjectedSquadResponse:
    try:
        return ProjectedSquadResponse.model_validate(build_projected_squad(session, entry_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/planner/{entry_id}/players", response_model=PlannerPlayersResponse)
async def planner_players(entry_id: int, session: DbSession) -> PlannerPlayersResponse:
    try:
        return PlannerPlayersResponse.model_validate(build_planner_players(session, entry_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/optimizer/run/{entry_id}", response_model=OptimizerLatestResponse)
async def optimizer_run(entry_id: int, session: DbSession) -> OptimizerLatestResponse:
    try:
        return OptimizerLatestResponse.model_validate(run_optimizer_for_entry(session, entry_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/optimizer/latest/{entry_id}", response_model=OptimizerLatestResponse)
async def optimizer_latest(entry_id: int, session: DbSession) -> OptimizerLatestResponse:
    try:
        return OptimizerLatestResponse.model_validate(get_latest_optimizer_run(session, entry_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/optimizer/plan/{plan_id}", response_model=OptimizerPlanDetailResponse)
async def optimizer_plan(plan_id: int, session: DbSession) -> OptimizerPlanDetailResponse:
    try:
        return OptimizerPlanDetailResponse.model_validate(get_optimizer_plan_detail(session, plan_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/preferences/{entry_id}", response_model=PreferencesResponse)
async def preferences(entry_id: int, session: DbSession) -> PreferencesResponse:
    return PreferencesResponse.model_validate(get_preferences(session, entry_id))


@router.put("/api/preferences/{entry_id}", response_model=PreferencesResponse)
async def update_preferences(entry_id: int, payload: BasePreferenceUpdate, session: DbSession) -> PreferencesResponse:
    return PreferencesResponse.model_validate(replace_preferences(session, entry_id, payload))


@router.post("/api/preferences/{entry_id}/exclude-player", response_model=PreferencesResponse)
async def exclude_player(entry_id: int, payload: PlayerConstraintRequest, session: DbSession) -> PreferencesResponse:
    return PreferencesResponse.model_validate(add_excluded_player(session, entry_id, payload.player_id))


@router.delete("/api/preferences/{entry_id}/exclude-player/{player_id}", response_model=PreferencesResponse)
async def delete_excluded_player(entry_id: int, player_id: int, session: DbSession) -> PreferencesResponse:
    return PreferencesResponse.model_validate(remove_excluded_player(session, entry_id, player_id))


@router.post("/api/preferences/{entry_id}/lock-player", response_model=PreferencesResponse)
async def lock_player(entry_id: int, payload: PlayerConstraintRequest, session: DbSession) -> PreferencesResponse:
    return PreferencesResponse.model_validate(add_locked_player(session, entry_id, payload.player_id))


@router.delete("/api/preferences/{entry_id}/lock-player/{player_id}", response_model=PreferencesResponse)
async def delete_locked_player(entry_id: int, player_id: int, session: DbSession) -> PreferencesResponse:
    return PreferencesResponse.model_validate(remove_locked_player(session, entry_id, player_id))


@router.post("/api/preferences/{entry_id}/prefer-team", response_model=PreferencesResponse)
async def prefer_team(entry_id: int, payload: TeamConstraintRequest, session: DbSession) -> PreferencesResponse:
    return PreferencesResponse.model_validate(add_preferred_team(session, entry_id, payload.team_id))


@router.delete("/api/preferences/{entry_id}/prefer-team/{team_id}", response_model=PreferencesResponse)
async def delete_preferred_team(entry_id: int, team_id: int, session: DbSession) -> PreferencesResponse:
    return PreferencesResponse.model_validate(remove_preferred_team(session, entry_id, team_id))


@router.post("/api/preferences/{entry_id}/ban-team", response_model=PreferencesResponse)
async def ban_team(entry_id: int, payload: TeamConstraintRequest, session: DbSession) -> PreferencesResponse:
    return PreferencesResponse.model_validate(add_banned_team(session, entry_id, payload.team_id))


@router.delete("/api/preferences/{entry_id}/ban-team/{team_id}", response_model=PreferencesResponse)
async def delete_banned_team(entry_id: int, team_id: int, session: DbSession) -> PreferencesResponse:
    return PreferencesResponse.model_validate(remove_banned_team(session, entry_id, team_id))


@router.get("/api/assistant/context/{entry_id}", response_model=AssistantContextResponse)
async def assistant_context(entry_id: int, session: DbSession) -> AssistantContextResponse:
    return AssistantContextResponse.model_validate(get_assistant_context(session, entry_id))


@router.get("/api/assistant/health", response_model=AssistantHealthResponse)
async def assistant_health() -> AssistantHealthResponse:
    return AssistantHealthResponse.model_validate(get_assistant_health())


@router.post("/api/assistant/parse/{entry_id}", response_model=AssistantParseResponse)
async def assistant_parse(entry_id: int, payload: AssistantParseRequest, session: DbSession) -> AssistantParseResponse:
    try:
        return AssistantParseResponse.model_validate(parse_assistant_instruction(session, entry_id, payload))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/api/assistant/chat/{entry_id}", response_model=AssistantChatResponse)
async def assistant_chat(entry_id: int, payload: AssistantChatRequest, session: DbSession) -> AssistantChatResponse:
    try:
        return AssistantChatResponse.model_validate(chat_with_assistant(session, entry_id, payload))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
