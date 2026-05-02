from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Player, Team
from app.schemas.assistant import (
    AssistantActionRecord,
    AssistantActionType,
    AssistantParsedAction,
    AssistantResolutionCandidate,
    AssistantResolutionIssue,
)
from app.schemas.preferences import BasePreferenceUpdate
from app.services.optimizer import (
    get_latest_optimizer_run,
    get_optimizer_plan_detail,
    preview_optimizer_for_entry,
    run_optimizer_for_entry,
)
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
from app.services.projection_profiles import (
    DEFAULT_PROJECTION_PROFILE,
    PROFILE_PRESETS,
    get_projection_profile,
    resolve_projection_profile,
    save_projection_profile,
)
from app.services.projections import (
    get_latest_projection_summary,
    preview_projection_generation,
    run_projection_generation,
)
from app.services.team_state import build_enriched_team_state


SAFE_OPTION_OVERRIDES = {"allow_hits": False, "max_hit": 0}


@dataclass(slots=True)
class ResolutionResult:
    actions: list[AssistantParsedAction]
    issues: list[AssistantResolutionIssue]


def normalize_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower()).strip()


def build_assistant_context_snapshot(session: Session, entry_id: int) -> dict[str, object]:
    context: dict[str, object] = {
        "assistant_available": True,
        "disabled_reason": None,
        "context_issues": [],
    }
    try:
        team_state = build_enriched_team_state(session, entry_id)
        context["team_state"] = team_state
        context["preferences"] = team_state["preferences"]
    except Exception as exc:
        context["team_state"] = None
        context["preferences"] = None
        context["context_issues"].append(f"team_state_unavailable:{exc}")

    try:
        context["projection_profile"] = get_projection_profile(session, entry_id)
    except Exception as exc:
        context["projection_profile"] = None
        context["context_issues"].append(f"projection_profile_unavailable:{exc}")

    try:
        context["latest_optimizer"] = get_latest_optimizer_run(session, entry_id)
    except Exception as exc:
        context["latest_optimizer"] = None
        context["context_issues"].append(f"optimizer_unavailable:{exc}")

    try:
        context["latest_projection"] = get_latest_projection_summary(session)
    except Exception as exc:
        context["latest_projection"] = None
        context["context_issues"].append(f"projection_unavailable:{exc}")

    return context


def resolve_actions(session: Session, actions: list[AssistantParsedAction]) -> ResolutionResult:
    resolved: list[AssistantParsedAction] = []
    issues: list[AssistantResolutionIssue] = []

    for action in actions:
        next_action = action.model_copy(deep=True)
        if next_action.player_id is None and next_action.player_name:
            result = resolve_player_name(session, next_action.player_name)
            if result["issue"] is not None:
                issues.append(result["issue"])
                continue
            next_action.player_id = result["entity_id"]
            next_action.player_name = result["name"]
        if next_action.team_id is None and next_action.team_name:
            result = resolve_team_name(session, next_action.team_name)
            if result["issue"] is not None:
                issues.append(result["issue"])
                continue
            next_action.team_id = result["entity_id"]
            next_action.team_name = result["name"]
        resolved.append(next_action)

    return ResolutionResult(actions=resolved, issues=issues)


def resolve_player_name(session: Session, query: str) -> dict[str, object | None]:
    normalized = normalize_name(query)
    players = list(session.scalars(select(Player).order_by(Player.web_name, Player.second_name, Player.id)).all())
    candidates: list[tuple[int, str, str]] = []

    for player in players:
        display_name = " ".join(part for part in [player.first_name, player.second_name] if part).strip() or player.web_name or f"Player {player.id}"
        aliases = {
            normalize_name(player.web_name or ""),
            normalize_name(display_name),
            normalize_name(player.second_name or ""),
            normalize_name(player.first_name or ""),
        }
        aliases.discard("")
        if normalized in aliases:
            return {"entity_id": player.id, "name": display_name, "issue": None}
        if normalized and any(normalized in alias for alias in aliases):
            candidates.append((player.id, display_name, player.web_name or display_name))

    if len(candidates) == 1:
        entity_id, name, _ = candidates[0]
        return {"entity_id": entity_id, "name": name, "issue": None}

    if candidates:
        return {
            "entity_id": None,
            "name": None,
            "issue": AssistantResolutionIssue(
                entity_type="player",
                query=query,
                reason="ambiguous_match",
                candidates=[
                    AssistantResolutionCandidate(entity_type="player", entity_id=entity_id, name=name, short_name=short_name)
                    for entity_id, name, short_name in candidates[:5]
                ],
            ),
        }

    return {
        "entity_id": None,
        "name": None,
        "issue": AssistantResolutionIssue(entity_type="player", query=query, reason="not_found", candidates=[]),
    }


def resolve_team_name(session: Session, query: str) -> dict[str, object | None]:
    normalized = normalize_name(query)
    teams = list(session.scalars(select(Team).order_by(Team.name, Team.id)).all())
    candidates: list[tuple[int, str, str | None]] = []

    for team in teams:
        aliases = {
            normalize_name(team.name or ""),
            normalize_name(team.short_name or ""),
        }
        aliases.discard("")
        if normalized in aliases:
            return {"entity_id": team.id, "name": team.name, "issue": None}
        if normalized and any(normalized in alias for alias in aliases):
            candidates.append((team.id, team.name, team.short_name))

    if len(candidates) == 1:
        entity_id, name, _ = candidates[0]
        return {"entity_id": entity_id, "name": name, "issue": None}

    if candidates:
        return {
            "entity_id": None,
            "name": None,
            "issue": AssistantResolutionIssue(
                entity_type="team",
                query=query,
                reason="ambiguous_match",
                candidates=[
                    AssistantResolutionCandidate(entity_type="team", entity_id=entity_id, name=name, short_name=short_name)
                    for entity_id, name, short_name in candidates[:5]
                ],
            ),
        }

    return {
        "entity_id": None,
        "name": None,
        "issue": AssistantResolutionIssue(entity_type="team", query=query, reason="not_found", candidates=[]),
    }


def apply_persisted_actions(
    session: Session,
    entry_id: int,
    actions: list[AssistantParsedAction],
) -> tuple[list[AssistantActionRecord], bool, bool]:
    current_preferences = get_preferences(session, entry_id)
    base_preferences = {
        "max_hit": current_preferences["max_hit"],
        "planning_horizon_gws": current_preferences["planning_horizon_gws"],
        "allow_chip_usage": current_preferences["allow_chip_usage"],
        "allow_hits": current_preferences["allow_hits"],
        "notes": current_preferences["notes"],
    }
    projection_profile = resolve_projection_profile(session, entry_id)
    changed_base_preferences = False
    changed_projection_profile = False
    records: list[AssistantActionRecord] = []

    direct_actions: dict[AssistantActionType, Callable[[Session, int, int], dict[str, object | None]]] = {
        AssistantActionType.exclude_player: add_excluded_player,
        AssistantActionType.remove_excluded_player: remove_excluded_player,
        AssistantActionType.lock_player: add_locked_player,
        AssistantActionType.unlock_player: remove_locked_player,
        AssistantActionType.prefer_team: add_preferred_team,
        AssistantActionType.ban_team: add_banned_team,
        AssistantActionType.remove_preferred_team: remove_preferred_team,
        AssistantActionType.remove_banned_team: remove_banned_team,
    }

    for action in actions:
        if action.type == AssistantActionType.set_planning_horizon and action.planning_horizon_gws is not None:
            base_preferences["planning_horizon_gws"] = action.planning_horizon_gws
            changed_base_preferences = True
            records.append(AssistantActionRecord(type=action.type.value, status="applied", detail=f"Planning horizon set to {action.planning_horizon_gws} gameweeks."))
        elif action.type == AssistantActionType.set_max_hit and action.max_hit is not None:
            base_preferences["max_hit"] = action.max_hit
            changed_base_preferences = True
            records.append(AssistantActionRecord(type=action.type.value, status="applied", detail=f"Max hit set to {action.max_hit}."))
        elif action.type == AssistantActionType.set_allow_hits and action.allow_hits is not None:
            base_preferences["allow_hits"] = action.allow_hits
            changed_base_preferences = True
            records.append(AssistantActionRecord(type=action.type.value, status="applied", detail=f"Allow hits set to {action.allow_hits}."))
        elif action.type == AssistantActionType.set_allow_chip_usage and action.allow_chip_usage is not None:
            base_preferences["allow_chip_usage"] = action.allow_chip_usage
            changed_base_preferences = True
            records.append(AssistantActionRecord(type=action.type.value, status="applied", detail=f"Allow chip usage set to {action.allow_chip_usage}."))
        elif action.type == AssistantActionType.set_notes:
            base_preferences["notes"] = action.notes
            changed_base_preferences = True
            records.append(AssistantActionRecord(type=action.type.value, status="applied", detail="Notes updated."))
        elif action.type == AssistantActionType.set_projection_profile and action.profile_name:
            preset = PROFILE_PRESETS.get(action.profile_name, PROFILE_PRESETS["balanced"])
            projection_profile.update(
                {
                    "profile_name": action.profile_name,
                    "minutes_weight": preset["minutes_weight"],
                    "rotation_risk_penalty": preset["rotation_risk_penalty"],
                    "fixture_ease_weight": preset["fixture_ease_weight"],
                    "horizon_focus_gws": preset["horizon_focus_gws"],
                    "safety_bias": preset["safety_bias"],
                    "model_profile_metadata": {"preset": action.profile_name, "description": preset["description"]},
                }
            )
            changed_projection_profile = True
            records.append(AssistantActionRecord(type=action.type.value, status="applied", detail=f"Projection profile set to {action.profile_name}."))
        elif action.type == AssistantActionType.set_minutes_weight and action.minutes_weight is not None:
            projection_profile["minutes_weight"] = action.minutes_weight
            changed_projection_profile = True
            records.append(AssistantActionRecord(type=action.type.value, status="applied", detail=f"Minutes weighting set to {action.minutes_weight:.2f}."))
        elif action.type == AssistantActionType.set_rotation_risk_penalty and action.rotation_risk_penalty is not None:
            projection_profile["rotation_risk_penalty"] = action.rotation_risk_penalty
            changed_projection_profile = True
            records.append(AssistantActionRecord(type=action.type.value, status="applied", detail=f"Rotation risk penalty set to {action.rotation_risk_penalty:.2f}."))
        elif action.type == AssistantActionType.set_fixture_ease_weight and action.fixture_ease_weight is not None:
            projection_profile["fixture_ease_weight"] = action.fixture_ease_weight
            changed_projection_profile = True
            records.append(AssistantActionRecord(type=action.type.value, status="applied", detail=f"Fixture ease weighting set to {action.fixture_ease_weight:.2f}."))
        elif action.type == AssistantActionType.set_horizon_focus and action.horizon_focus_gws is not None:
            projection_profile["horizon_focus_gws"] = action.horizon_focus_gws
            changed_projection_profile = True
            records.append(AssistantActionRecord(type=action.type.value, status="applied", detail=f"Projection profile focused on the next {action.horizon_focus_gws} GW."))
        elif action.type == AssistantActionType.set_safety_bias and action.safety_bias is not None:
            projection_profile["safety_bias"] = action.safety_bias
            changed_projection_profile = True
            records.append(AssistantActionRecord(type=action.type.value, status="applied", detail=f"Safety bias set to {action.safety_bias:.2f}."))
        elif action.type in direct_actions:
            if action.player_id is not None:
                direct_actions[action.type](session, entry_id, action.player_id)
                records.append(
                    AssistantActionRecord(
                        type=action.type.value,
                        status="applied",
                        detail=f"{action.type.value.replace('_', ' ')} applied.",
                        entity_id=action.player_id,
                        entity_name=action.player_name,
                    )
                )
            elif action.team_id is not None:
                direct_actions[action.type](session, entry_id, action.team_id)
                records.append(
                    AssistantActionRecord(
                        type=action.type.value,
                        status="applied",
                        detail=f"{action.type.value.replace('_', ' ')} applied.",
                        entity_id=action.team_id,
                        entity_name=action.team_name,
                    )
                )

    if changed_base_preferences:
        replace_preferences(session, entry_id, BasePreferenceUpdate(**base_preferences))
    if changed_projection_profile:
        save_projection_profile(session, entry_id, projection_profile)

    return records, (changed_base_preferences or any(record.type not in {"set_notes"} for record in records)), changed_projection_profile


def build_temporary_overrides(
    session: Session,
    entry_id: int,
    actions: list[AssistantParsedAction],
) -> tuple[dict[str, object], dict[str, object], list[AssistantActionRecord]]:
    current_preferences = get_preferences(session, entry_id)
    preference_overrides: dict[str, object] = {
        "max_hit": current_preferences["max_hit"],
        "planning_horizon_gws": current_preferences["planning_horizon_gws"],
        "allow_chip_usage": current_preferences["allow_chip_usage"],
        "allow_hits": current_preferences["allow_hits"],
        "notes": current_preferences["notes"],
        "excluded_player_ids": list(current_preferences["excluded_player_ids"]),
        "locked_player_ids": list(current_preferences["locked_player_ids"]),
        "preferred_team_ids": list(current_preferences["preferred_team_ids"]),
        "banned_team_ids": list(current_preferences["banned_team_ids"]),
    }
    projection_overrides = resolve_projection_profile(session, entry_id)
    records: list[AssistantActionRecord] = []

    for action in actions:
        if action.type == AssistantActionType.keep_player and action.player_id is not None:
            locked_ids = set(int(value) for value in preference_overrides["locked_player_ids"])
            locked_ids.add(action.player_id)
            preference_overrides["locked_player_ids"] = sorted(locked_ids)
            excluded_ids = set(int(value) for value in preference_overrides["excluded_player_ids"])
            excluded_ids.discard(action.player_id)
            preference_overrides["excluded_player_ids"] = sorted(excluded_ids)
            records.append(AssistantActionRecord(type=action.type.value, status="previewed", detail=f"Keeping {action.player_name or action.player_id} in the temporary scenario.", entity_id=action.player_id, entity_name=action.player_name, temporary=True))
        elif action.type == AssistantActionType.set_allow_chip_usage and action.allow_chip_usage is not None:
            preference_overrides["allow_chip_usage"] = action.allow_chip_usage
            records.append(AssistantActionRecord(type=action.type.value, status="previewed", detail=f"Temporary chip usage set to {action.allow_chip_usage}.", temporary=True))
        elif action.type == AssistantActionType.set_allow_hits and action.allow_hits is not None:
            preference_overrides["allow_hits"] = action.allow_hits
            records.append(AssistantActionRecord(type=action.type.value, status="previewed", detail=f"Temporary allow hits set to {action.allow_hits}.", temporary=True))
        elif action.type == AssistantActionType.set_max_hit and action.max_hit is not None:
            preference_overrides["max_hit"] = action.max_hit
            records.append(AssistantActionRecord(type=action.type.value, status="previewed", detail=f"Temporary max hit set to {action.max_hit}.", temporary=True))
        elif action.type == AssistantActionType.set_planning_horizon and action.planning_horizon_gws is not None:
            preference_overrides["planning_horizon_gws"] = action.planning_horizon_gws
            records.append(AssistantActionRecord(type=action.type.value, status="previewed", detail=f"Temporary planning horizon set to {action.planning_horizon_gws} gameweeks.", temporary=True))
        elif action.type == AssistantActionType.exclude_player and action.player_id is not None:
            excluded_ids = set(int(value) for value in preference_overrides["excluded_player_ids"])
            excluded_ids.add(action.player_id)
            preference_overrides["excluded_player_ids"] = sorted(excluded_ids)
            records.append(AssistantActionRecord(type=action.type.value, status="previewed", detail=f"Temporarily excluding {action.player_name or action.player_id}.", entity_id=action.player_id, entity_name=action.player_name, temporary=True))
        elif action.type == AssistantActionType.set_projection_profile and action.profile_name:
            preset = PROFILE_PRESETS.get(action.profile_name, PROFILE_PRESETS["balanced"])
            projection_overrides.update(
                {
                    "profile_name": action.profile_name,
                    "minutes_weight": preset["minutes_weight"],
                    "rotation_risk_penalty": preset["rotation_risk_penalty"],
                    "fixture_ease_weight": preset["fixture_ease_weight"],
                    "horizon_focus_gws": preset["horizon_focus_gws"],
                    "safety_bias": preset["safety_bias"],
                    "model_profile_metadata": {"preset": action.profile_name, "description": preset["description"]},
                }
            )
            records.append(AssistantActionRecord(type=action.type.value, status="previewed", detail=f"Temporary projection profile set to {action.profile_name}.", temporary=True))
        elif action.type == AssistantActionType.set_minutes_weight and action.minutes_weight is not None:
            projection_overrides["minutes_weight"] = action.minutes_weight
            records.append(AssistantActionRecord(type=action.type.value, status="previewed", detail=f"Temporary minutes weighting set to {action.minutes_weight:.2f}.", temporary=True))
        elif action.type == AssistantActionType.set_rotation_risk_penalty and action.rotation_risk_penalty is not None:
            projection_overrides["rotation_risk_penalty"] = action.rotation_risk_penalty
            records.append(AssistantActionRecord(type=action.type.value, status="previewed", detail=f"Temporary rotation penalty set to {action.rotation_risk_penalty:.2f}.", temporary=True))
        elif action.type == AssistantActionType.set_fixture_ease_weight and action.fixture_ease_weight is not None:
            projection_overrides["fixture_ease_weight"] = action.fixture_ease_weight
            records.append(AssistantActionRecord(type=action.type.value, status="previewed", detail=f"Temporary fixture ease weighting set to {action.fixture_ease_weight:.2f}.", temporary=True))
        elif action.type == AssistantActionType.set_horizon_focus and action.horizon_focus_gws is not None:
            projection_overrides["horizon_focus_gws"] = action.horizon_focus_gws
            records.append(AssistantActionRecord(type=action.type.value, status="previewed", detail=f"Temporary projection focus set to {action.horizon_focus_gws} GW.", temporary=True))
        elif action.type == AssistantActionType.set_safety_bias and action.safety_bias is not None:
            projection_overrides["safety_bias"] = action.safety_bias
            records.append(AssistantActionRecord(type=action.type.value, status="previewed", detail=f"Temporary safety bias set to {action.safety_bias:.2f}.", temporary=True))

    return preference_overrides, projection_overrides, records


def build_tool_definitions() -> list[dict[str, object]]:
    return [
        {
            "type": "function",
            "name": "get_team_state",
            "description": "Load the latest enriched team state for the current entry.",
            "strict": True,
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "type": "function",
            "name": "get_preferences",
            "description": "Load the saved preferences and constraints for the current entry.",
            "strict": True,
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "type": "function",
            "name": "get_projection_profile",
            "description": "Load the saved projection profile for the current entry.",
            "strict": True,
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "type": "function",
            "name": "get_latest_optimizer",
            "description": "Get the latest optimizer run and ranked plans for the current entry.",
            "strict": True,
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "type": "function",
            "name": "get_plan_detail",
            "description": "Get full detail for a specific optimizer plan.",
            "strict": True,
            "parameters": {
                "type": "object",
                "properties": {"plan_id": {"type": "integer"}},
                "required": ["plan_id"],
                "additionalProperties": False,
            },
        },
        {
            "type": "function",
            "name": "get_latest_projection",
            "description": "Get the latest stored projection summary.",
            "strict": True,
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    ]


def execute_read_tool(session: Session, entry_id: int, tool_name: str, arguments: dict[str, object]) -> dict[str, object]:
    if tool_name == "get_team_state":
        return build_enriched_team_state(session, entry_id)
    if tool_name == "get_preferences":
        return get_preferences(session, entry_id)
    if tool_name == "get_projection_profile":
        return get_projection_profile(session, entry_id)
    if tool_name == "get_latest_optimizer":
        return get_latest_optimizer_run(session, entry_id)
    if tool_name == "get_plan_detail":
        plan_id = int(arguments.get("plan_id", 0))
        return get_optimizer_plan_detail(session, plan_id)
    if tool_name == "get_latest_projection":
        return get_latest_projection_summary(session)
    raise ValueError(f"Unknown assistant tool {tool_name}.")


def latest_recommendation_summary(optimizer_payload: dict[str, object] | None) -> dict[str, object] | None:
    if not optimizer_payload:
        return None
    run = optimizer_payload.get("optimizer_run") if isinstance(optimizer_payload, dict) else None
    if not isinstance(run, dict):
        return None
    plans = run.get("plans")
    if not isinstance(plans, list) or not plans:
        return None
    best = plans[0]
    return {
        "plan_id": best["plan_id"],
        "plan_rank": best["plan_rank"],
        "plan_type": best["plan_type"],
        "chip_used": best["chip_used"],
        "projected_gain_vs_current": best["projected_gain_vs_current"],
        "transfer_count": best["transfer_count"],
        "summary_text": best.get("summary_text"),
    }


def ensure_projections(session: Session, entry_id: int) -> bool:
    try:
        get_latest_projection_summary(session)
        return False
    except Exception:
        run_projection_generation(session, entry_id=entry_id)
        return True


def rerun_optimizer(session: Session, entry_id: int) -> dict[str, object]:
    return run_optimizer_for_entry(session, entry_id)


def preview_optimizer(
    session: Session,
    entry_id: int,
    preference_overrides: dict[str, object],
    projection_preview: dict[str, object] | None = None,
) -> dict[str, object]:
    projection_map = projection_preview.get("projection_map") if projection_preview else None
    projection_source_event = projection_preview.get("projection_run", {}).get("source_event") if projection_preview else None
    return preview_optimizer_for_entry(
        session,
        entry_id,
        preference_overrides=preference_overrides,
        projection_override_map=projection_map,
        projection_source_event=projection_source_event,
    )
