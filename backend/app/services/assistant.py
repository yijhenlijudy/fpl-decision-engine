from __future__ import annotations

import json
import importlib.util
import logging
import re
import time
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.schemas.assistant import (
    AssistantActionRecord,
    AssistantActionType,
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantContextResponse,
    AssistantHealthResponse,
    AssistantMode,
    AssistantParseRequest,
    AssistantParseResponse,
    AssistantParsedAction,
)
from app.services.assistant_tools import (
    apply_persisted_actions,
    build_assistant_context_snapshot,
    build_temporary_overrides,
    build_tool_definitions,
    ensure_projections,
    execute_read_tool,
    latest_recommendation_summary,
    preview_optimizer,
    rerun_optimizer,
    resolve_actions,
)
from app.services.optimizer import get_latest_optimizer_run
from app.services.projections import get_latest_projection_summary, preview_projection_generation, run_projection_generation


logger = logging.getLogger(__name__)


PARSER_SYSTEM_PROMPT = """
You are the structured parser for an FPL lineup optimizer assistant.
Classify the user's message into exactly one mode:
- update_constraints
- update_projection_profile
- what_if_temporary
- explain_recommendation
- general_help

Rules:
- The optimizer is the source of truth for recommendations.
- Never invent player IDs or team IDs.
- Use named entities only via player_name or team_name fields.
- "Don't include X" means exclude_player.
- "No chips this week" means set_allow_chip_usage=false.
- "Max hit 4" means set_max_hit=4.
- "Prefer Arsenal players" means prefer_team with team_name Arsenal.
- "Make the model safer" means update_projection_profile, usually set_projection_profile=safer.
- "Weight minutes more heavily" means update_projection_profile with set_minutes_weight.
- "Punish rotation risk more" means update_projection_profile with set_rotation_risk_penalty.
- "Focus more on the next 1 GW" means update_projection_profile with set_horizon_focus=1.
- "Prioritise fixture ease more" means update_projection_profile with set_fixture_ease_weight.
- "What if I keep X" means what_if_temporary with keep_player.
- "What if I don't use Bench Boost" means what_if_temporary and set_allow_chip_usage=false.
- "Give me a safer option" means what_if_temporary and set_projection_profile=safer.
- "Why is this the best move?" means explain_recommendation with explain_best_plan.
- "Why captain X?" means explain_recommendation with explain_captain_choice and player_name.
- "Why not keep X?" means explain_recommendation with explain_player_tradeoff and player_name.
- If the user says save, apply, persist, or update my settings, set persist_changes=true.
- Otherwise what-if requests remain temporary.
- Keep actions minimal and explicit.
""".strip()

ASSISTANT_SYSTEM_PROMPT = """
You are the in-app FPL assistant for a local lineup optimizer product.

Non-negotiable rules:
- The deterministic optimizer is the source of truth for recommendations.
- You do not invent transfers, scores, or unavailable facts.
- You explain plans, tradeoffs, captaincy, chip use, saved constraints, and temporary scenarios.
- Ground every factual claim in tool output or the provided orchestration context.
- Be concise, product-focused, and operationally clear.
- If a player or team match is ambiguous, ask for clarification instead of guessing.
""".strip()


def assistant_is_available() -> tuple[bool, str | None]:
    settings = get_settings()
    if not settings.openai_api_key:
        return False, "Assistant unavailable: OPENAI_API_KEY is not configured on the backend."
    if importlib.util.find_spec("openai") is None:
        return False, "Assistant unavailable: the backend Python environment is missing the 'openai' package. Run `pip install -r backend/requirements.txt`."
    return True, None


def get_assistant_health() -> dict[str, object]:
    available, disabled_reason = assistant_is_available()
    settings = get_settings()
    return AssistantHealthResponse(
        assistant_available=available,
        openai_configured=bool(settings.openai_api_key),
        model=settings.openai_model if settings.openai_api_key else None,
        last_disabled_reason=disabled_reason,
        supported_modes=list(AssistantMode),
        tooling_ready=importlib.util.find_spec("openai") is not None,
    ).model_dump()


def get_assistant_context(session: Session, entry_id: int) -> dict[str, object]:
    available, disabled_reason = assistant_is_available()
    context = build_assistant_context_snapshot(session, entry_id)
    context["assistant_available"] = available
    context["disabled_reason"] = disabled_reason
    return AssistantContextResponse.model_validate(context).model_dump()


def parse_assistant_instruction(session: Session, entry_id: int, payload: AssistantParseRequest) -> dict[str, object]:
    available, disabled_reason = assistant_is_available()
    if not available:
        return AssistantParseResponse(
            assistant_available=False,
            disabled_reason=disabled_reason,
            detected_mode=AssistantMode.general_help,
            persist_changes=False,
            actions=[],
            resolution_issues=[],
            context_issues=[],
        ).model_dump()

    context = build_assistant_context_snapshot(session, entry_id)
    try:
        client = _get_openai_client()
        logger.info("assistant_parse_start entry_id=%s message=%s", entry_id, payload.message)
        parsed = client.responses.parse(
            model=get_settings().openai_model,
            instructions=PARSER_SYSTEM_PROMPT,
            input=[
                {
                    "role": "user",
                    "content": _build_parse_prompt(
                        message=payload.message,
                        selected_plan_id=payload.selected_plan_id,
                        context=context,
                    ),
                }
            ],
            text_format=AssistantParseResponse,
        )
        logger.info("assistant_parse_complete entry_id=%s parsed=%s", entry_id, bool(getattr(parsed, "output_parsed", None)))
    except Exception as exc:
        logger.exception("Assistant parse failed for entry %s", entry_id)
        raise RuntimeError(f"Assistant parse failed: {exc}") from exc

    if getattr(parsed, "output_parsed", None) is None:
        result = AssistantParseResponse(
            assistant_available=True,
            disabled_reason=None,
            detected_mode=AssistantMode.general_help,
            persist_changes=False,
            actions=[],
            resolution_issues=[],
            context_issues=list(context.get("context_issues", [])),
        )
        return result.model_dump()

    parsed_output = parsed.output_parsed.model_copy(
        update={
            "assistant_available": True,
            "disabled_reason": None,
            "context_issues": list(context.get("context_issues", [])),
        }
    )
    resolution = resolve_actions(session, parsed_output.actions)
    parsed_output.actions = resolution.actions
    parsed_output.resolution_issues = resolution.issues
    return parsed_output.model_dump()


def chat_with_assistant(session: Session, entry_id: int, payload: AssistantChatRequest) -> dict[str, object]:
    started = time.perf_counter()
    available, disabled_reason = assistant_is_available()
    if not available:
        return AssistantChatResponse(
            assistant_available=False,
            disabled_reason=disabled_reason,
            message=disabled_reason or "Assistant unavailable.",
            detected_mode=AssistantMode.general_help,
        ).model_dump()

    try:
        logger.info(
            "assistant_chat_start entry_id=%s selected_plan_id=%s persist_preview=%s message=%s",
            entry_id,
            payload.selected_plan_id,
            payload.persist_preview,
            payload.message,
        )
        context = build_assistant_context_snapshot(session, entry_id)
        if payload.persist_preview and payload.preview_actions:
            parse_result = AssistantParseResponse(
                assistant_available=True,
                disabled_reason=None,
                detected_mode=_infer_mode_from_actions(payload.preview_actions),
                persist_changes=True,
                actions=payload.preview_actions,
                resolution_issues=[],
                context_issues=list(context.get("context_issues", [])),
            )
        else:
            parse_result = AssistantParseResponse.model_validate(
                parse_assistant_instruction(
                    session,
                    entry_id,
                    AssistantParseRequest(message=payload.message, selected_plan_id=payload.selected_plan_id),
                )
            )

        if parse_result.resolution_issues:
            message = _format_resolution_message(parse_result.resolution_issues)
            return AssistantChatResponse(
                assistant_available=True,
                message=message,
                detected_mode=parse_result.detected_mode,
                clarification_needed=True,
                resolution_issues=parse_result.resolution_issues,
                context_issues=parse_result.context_issues,
                temporary_changes=parse_result.detected_mode == AssistantMode.what_if_temporary,
            ).model_dump()

        response = _execute_assistant_mode(session, entry_id, payload, parse_result, context)
        logger.info(
            "assistant_request entry_id=%s mode=%s actions=%s reran_projections=%s reran_optimizer=%s saved=%s temporary=%s duration_ms=%s",
            entry_id,
            response["detected_mode"],
            [action["type"] for action in response.get("actions_taken", [])],
            response.get("reran_projections"),
            response.get("reran_optimizer"),
            response.get("changes_saved"),
            response.get("temporary_changes"),
            round((time.perf_counter() - started) * 1000, 2),
        )
        return response
    except Exception as exc:
        logger.exception("Assistant chat failed for entry %s", entry_id)
        raise RuntimeError(f"Assistant orchestration failed: {exc}") from exc


def _execute_assistant_mode(
    session: Session,
    entry_id: int,
    payload: AssistantChatRequest,
    parse_result: AssistantParseResponse,
    context: dict[str, object],
) -> dict[str, object]:
    reran_projections = False
    reran_optimizer = False
    preferences_changed = False
    changes_saved = False
    actions_taken: list[AssistantActionRecord] = []
    updated_top_recommendation: dict[str, object] | None = None
    refresh_scope: list[str] = []
    scenario_optimizer: dict[str, object] | None = None
    scenario_plan_detail: dict[str, object] | None = None
    scenario_projection_summary: dict[str, object] | None = None
    persistable_actions: list[AssistantParsedAction] = []

    if parse_result.detected_mode == AssistantMode.update_constraints:
        actions_taken, preferences_changed, projection_profile_changed = apply_persisted_actions(session, entry_id, parse_result.actions)
        changes_saved = preferences_changed or projection_profile_changed
        if projection_profile_changed:
            run_projection_generation(session, entry_id=entry_id)
            reran_projections = True
            reran_optimizer = True
            optimizer_payload = rerun_optimizer(session, entry_id)
            refresh_scope = ["team_state", "preferences", "projections", "optimizer"]
        elif preferences_changed:
            reran_projections = ensure_projections(session, entry_id)
            optimizer_payload = rerun_optimizer(session, entry_id)
            reran_optimizer = True
            refresh_scope = ["team_state", "preferences", "optimizer"] + (["projections"] if reran_projections else [])
        else:
            optimizer_payload = get_latest_optimizer_run(session, entry_id) if context.get("latest_optimizer") else None
            refresh_scope = ["assistant"]
        updated_top_recommendation = latest_recommendation_summary(optimizer_payload)
        assistant_message = _build_saved_change_message(
            actions_taken=actions_taken,
            updated_top_recommendation=updated_top_recommendation,
            recommendation_refreshed=reran_optimizer,
        )
    elif parse_result.detected_mode == AssistantMode.update_projection_profile:
        actions_taken, _, projection_profile_changed = apply_persisted_actions(session, entry_id, parse_result.actions)
        changes_saved = projection_profile_changed
        if projection_profile_changed:
            run_projection_generation(session, entry_id=entry_id)
            reran_projections = True
            scenario_projection_summary = get_latest_projection_summary(session)
            optimizer_payload = rerun_optimizer(session, entry_id)
            reran_optimizer = True
            updated_top_recommendation = latest_recommendation_summary(optimizer_payload)
            refresh_scope = ["team_state", "projections", "optimizer"]
        else:
            optimizer_payload = None
            refresh_scope = ["assistant"]
        assistant_message = _build_projection_profile_message(
            actions_taken=actions_taken,
            updated_top_recommendation=updated_top_recommendation,
            reran_projections=reran_projections,
        )
    elif parse_result.detected_mode == AssistantMode.what_if_temporary and parse_result.persist_changes:
        actions_taken, preferences_changed, projection_profile_changed = apply_persisted_actions(session, entry_id, parse_result.actions)
        changes_saved = preferences_changed or projection_profile_changed
        if projection_profile_changed:
            run_projection_generation(session, entry_id=entry_id)
            reran_projections = True
        else:
            reran_projections = ensure_projections(session, entry_id)
        optimizer_payload = rerun_optimizer(session, entry_id)
        reran_optimizer = True
        updated_top_recommendation = latest_recommendation_summary(optimizer_payload)
        refresh_scope = ["team_state", "preferences", "optimizer"] + (["projections"] if reran_projections else [])
        assistant_message = _build_saved_change_message(
            actions_taken=actions_taken,
            updated_top_recommendation=updated_top_recommendation,
            recommendation_refreshed=True,
            persisted_from_temporary=True,
        )
    elif parse_result.detected_mode == AssistantMode.what_if_temporary:
        preference_overrides, projection_overrides, actions_taken = build_temporary_overrides(session, entry_id, parse_result.actions)
        persistable_actions = parse_result.actions
        projection_needed = _actions_touch_projection_profile(parse_result.actions)
        if projection_needed:
            scenario_projection_preview = preview_projection_generation(session, entry_id, projection_override=projection_overrides)
            reran_projections = True
            scenario_projection_summary = {
                "projection_run": scenario_projection_preview["projection_run"],
                "top_projected_players": [],
            }
            scenario_optimizer = preview_optimizer(session, entry_id, preference_overrides, projection_preview=scenario_projection_preview)
        else:
            scenario_optimizer = preview_optimizer(session, entry_id, preference_overrides)
        reran_optimizer = True
        updated_top_recommendation = latest_recommendation_summary(scenario_optimizer)
        if updated_top_recommendation is not None:
            scenario_plan_detail = next(
                (
                    detail
                    for detail in scenario_optimizer.get("plan_details", [])
                    if detail.get("plan_id") == updated_top_recommendation["plan_id"]
                ),
                None,
            )
        refresh_scope = ["optimizer"]
        assistant_message = _build_temporary_scenario_message(
            actions_taken=actions_taken,
            updated_top_recommendation=updated_top_recommendation,
        )
    elif parse_result.detected_mode == AssistantMode.explain_recommendation:
        optimizer_payload = context.get("latest_optimizer")
        if optimizer_payload is None:
            if context.get("team_state") is None:
                assistant_message = "I need a synced team before I can explain a recommendation."
            else:
                reran_projections = ensure_projections(session, entry_id)
                if reran_projections:
                    scenario_projection_summary = get_latest_projection_summary(session)
                optimizer_payload = get_latest_optimizer_run(session, entry_id) if context.get("latest_optimizer") else rerun_optimizer(session, entry_id)
                reran_optimizer = context.get("latest_optimizer") is None
                updated_top_recommendation = latest_recommendation_summary(optimizer_payload)
                assistant_message = _generate_grounded_response(
                    session,
                    entry_id,
                    payload,
                    parse_result,
                    {
                        "mode": parse_result.detected_mode.value,
                        "updated_top_recommendation": updated_top_recommendation,
                    },
                )
                refresh_scope = ["optimizer"] if reran_optimizer else ["assistant"]
        else:
            updated_top_recommendation = latest_recommendation_summary(optimizer_payload)
            assistant_message = _generate_grounded_response(
                session,
                entry_id,
                payload,
                parse_result,
                {
                    "mode": parse_result.detected_mode.value,
                    "updated_top_recommendation": updated_top_recommendation,
                },
            )
            refresh_scope = ["assistant"]
    else:
        assistant_message = _generate_plain_response(
            payload,
            parse_result,
            {"mode": parse_result.detected_mode.value},
        )
        refresh_scope = ["assistant"]

    return AssistantChatResponse(
        assistant_available=True,
        message=assistant_message,
        detected_mode=parse_result.detected_mode,
        actions_taken=actions_taken,
        preferences_changed=preferences_changed,
        changes_saved=changes_saved,
        reran_projections=reran_projections,
        reran_optimizer=reran_optimizer,
        temporary_changes=parse_result.detected_mode == AssistantMode.what_if_temporary and not parse_result.persist_changes,
        clarification_needed=False,
        resolution_issues=[],
        context_issues=parse_result.context_issues,
        updated_top_recommendation=updated_top_recommendation,
        refresh_scope=refresh_scope,
        scenario_optimizer=scenario_optimizer,
        scenario_plan_detail=scenario_plan_detail,
        scenario_projection_summary=scenario_projection_summary,
        persistable_actions=persistable_actions,
    ).model_dump()


def _actions_touch_projection_profile(actions: list[AssistantParsedAction]) -> bool:
    return any(
        action.type
        in {
            AssistantActionType.set_projection_profile,
            AssistantActionType.set_minutes_weight,
            AssistantActionType.set_rotation_risk_penalty,
            AssistantActionType.set_fixture_ease_weight,
            AssistantActionType.set_horizon_focus,
            AssistantActionType.set_safety_bias,
        }
        for action in actions
    )


def _generate_grounded_response(
    session: Session,
    entry_id: int,
    payload: AssistantChatRequest,
    parse_result: AssistantParseResponse,
    narrative_context: dict[str, object],
) -> str:
    client = _get_openai_client()
    tools = build_tool_definitions()
    input_items: list[dict[str, object]] = []
    for turn in payload.conversation_history[-8:]:
        input_items.append({"role": turn.role, "content": turn.content})
    input_items.append(
        {
            "role": "user",
            "content": json.dumps(
                {
                    "user_message": payload.message,
                    "detected_mode": parse_result.detected_mode.value,
                    "selected_plan_id": payload.selected_plan_id,
                    "resolved_actions": [action.model_dump(exclude_none=True) for action in parse_result.actions],
                    "narrative_context": narrative_context,
                }
            ),
        }
    )

    logger.info("assistant_openai_response_start entry_id=%s mode=%s", entry_id, parse_result.detected_mode.value)
    response = client.responses.create(
        model=get_settings().openai_model,
        instructions=ASSISTANT_SYSTEM_PROMPT,
        input=input_items,
        tools=tools,
        parallel_tool_calls=False,
    )
    input_chain = list(input_items)
    while True:
        function_calls = [item for item in response.output if getattr(item, "type", None) == "function_call"]
        if not function_calls:
            logger.info("assistant_openai_response_complete entry_id=%s tool_calls=%s", entry_id, 0)
            return _sanitize_assistant_text(response.output_text.strip() or "I’ve updated the dashboard context.")
        input_chain.extend(response.output)
        logger.info("assistant_tool_calls entry_id=%s names=%s", entry_id, [call.name for call in function_calls])
        for call in function_calls:
            arguments = json.loads(call.arguments)
            tool_output = execute_read_tool(session, entry_id, call.name, arguments)
            input_chain.append({"type": "function_call_output", "call_id": call.call_id, "output": json.dumps(tool_output, default=str)})
        response = client.responses.create(
            model=get_settings().openai_model,
            instructions=ASSISTANT_SYSTEM_PROMPT,
            input=input_chain,
            tools=tools,
            parallel_tool_calls=False,
        )


def _generate_plain_response(
    payload: AssistantChatRequest,
    parse_result: AssistantParseResponse,
    narrative_context: dict[str, object],
) -> str:
    client = _get_openai_client()
    logger.info("assistant_openai_plain_start mode=%s", parse_result.detected_mode.value)
    response = client.responses.create(
        model=get_settings().openai_model,
        instructions=ASSISTANT_SYSTEM_PROMPT,
        input=[
            *[{"role": turn.role, "content": turn.content} for turn in payload.conversation_history[-8:]],
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "user_message": payload.message,
                        "detected_mode": parse_result.detected_mode.value,
                        "persist_changes": parse_result.persist_changes,
                        "resolved_actions": [action.model_dump(exclude_none=True) for action in parse_result.actions],
                        "narrative_context": narrative_context,
                    }
                ),
            },
        ],
    )
    logger.info("assistant_openai_plain_complete mode=%s", parse_result.detected_mode.value)
    return _sanitize_assistant_text(response.output_text.strip() or "I’ve finished that assistant step.")


def _build_parse_prompt(message: str, selected_plan_id: int | None, context: dict[str, object]) -> str:
    return json.dumps(
        {
            "user_message": message,
            "selected_plan_id": selected_plan_id,
            "available_team_state": context.get("team_state") is not None,
            "available_optimizer": context.get("latest_optimizer") is not None,
            "available_projection": context.get("latest_projection") is not None,
            "available_projection_profile": context.get("projection_profile") is not None,
        }
    )


def _format_resolution_message(issues: list[Any]) -> str:
    parts: list[str] = []
    for issue in issues:
        if issue.reason == "ambiguous_match" and issue.candidates:
            choices = ", ".join(candidate.name for candidate in issue.candidates[:3])
            parts.append(f"I found multiple matches for {issue.query}: {choices}.")
        elif issue.reason == "not_found":
            parts.append(f"I couldn’t find a matching {issue.entity_type} for {issue.query}.")
    return " ".join(parts) or "I need a little more detail before I can apply that change."


def _infer_mode_from_actions(actions: list[AssistantParsedAction]) -> AssistantMode:
    if _actions_touch_projection_profile(actions):
        return AssistantMode.update_projection_profile
    return AssistantMode.update_constraints


def _get_openai_client():
    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured.")
    from openai import OpenAI

    return OpenAI(api_key=settings.openai_api_key)


def _sanitize_assistant_text(text: str) -> str:
    sanitized = text.replace("**", "")
    sanitized = re.sub(r"\s+", " ", sanitized).strip()
    replacements = {
        "what-if temporary": "temporary scenario",
        "baseline squad resumes": "your original squad returns next gameweek",
        "baseline squad": "original squad",
        "horizon score": "planning score",
    }
    for old, new in replacements.items():
        sanitized = sanitized.replace(old, new)
    return sanitized


def _build_saved_change_message(
    *,
    actions_taken: list[AssistantActionRecord],
    updated_top_recommendation: dict[str, object] | None,
    recommendation_refreshed: bool,
    persisted_from_temporary: bool = False,
) -> str:
    summaries = [_action_summary(action) for action in actions_taken if _action_summary(action)]
    if not summaries:
        lead = "Your saved settings are up to date."
    elif len(summaries) == 1:
        lead = summaries[0]
    else:
        lead = "Saved changes: " + "; ".join(summaries) + "."

    persistence_line = " This was saved from the temporary scenario." if persisted_from_temporary else ""
    recommendation_line = (
        f" Recommendation refreshed. {_recommendation_summary(updated_top_recommendation)}"
        if recommendation_refreshed and updated_top_recommendation
        else ""
    )
    return f"{lead}{persistence_line}{recommendation_line}".strip()


def _build_projection_profile_message(
    *,
    actions_taken: list[AssistantActionRecord],
    updated_top_recommendation: dict[str, object] | None,
    reran_projections: bool,
) -> str:
    summaries = [_action_summary(action) for action in actions_taken if _action_summary(action)]
    lead = summaries[0] if len(summaries) == 1 else ("Saved projection profile changes." if not summaries else "Saved changes: " + "; ".join(summaries) + ".")
    rerun_line = " Projections and recommendations have been refreshed." if reran_projections else ""
    recommendation_line = f" {_recommendation_summary(updated_top_recommendation)}" if updated_top_recommendation else ""
    return f"{lead}{rerun_line}{recommendation_line}".strip()


def _build_temporary_scenario_message(
    *,
    actions_taken: list[AssistantActionRecord],
    updated_top_recommendation: dict[str, object] | None,
) -> str:
    summaries = [_action_summary(action) for action in actions_taken if _action_summary(action)]
    if summaries:
        lead = summaries[0] if len(summaries) == 1 else "Temporary scenario: " + "; ".join(summaries) + "."
    else:
        lead = "I updated the temporary scenario."
    recommendation_line = (
        f" Saved settings have not changed. Recommendation refreshed. {_recommendation_summary(updated_top_recommendation)}"
        if updated_top_recommendation
        else " Saved settings have not changed."
    )
    return f"{lead}{recommendation_line}".strip()


def _action_summary(action: AssistantActionRecord) -> str:
    detail = (action.detail or "").strip().rstrip(".")
    if not detail:
        return ""
    detail = detail[0].upper() + detail[1:] if detail else detail
    return f"{detail}."


def _recommendation_summary(updated_top_recommendation: dict[str, object] | None) -> str:
    if not updated_top_recommendation:
        return ""
    chip_used = updated_top_recommendation.get("chip_used")
    plan_label = str(updated_top_recommendation.get("plan_type") or "recommended plan").replace("_", " ").title()
    gain = updated_top_recommendation.get("projected_gain_vs_current")
    transfer_count = updated_top_recommendation.get("transfer_count")
    chip_text = ""
    if chip_used and chip_used != "none":
        chip_text = f" Recommended chip: {str(chip_used).replace('_', ' ').title()}."
    gain_text = f" Projected improvement: +{float(gain):.1f} points." if gain is not None else ""
    transfer_text = f" Transfers: {int(transfer_count)}." if transfer_count is not None else ""
    return f"Best plan: {plan_label}.{chip_text}{gain_text}{transfer_text}".strip()
