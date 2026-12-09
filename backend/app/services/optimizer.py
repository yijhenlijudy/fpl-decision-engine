from __future__ import annotations

import json
from datetime import date, datetime
from dataclasses import dataclass

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models import (
    ElementType,
    OptimizerPlanLineup,
    OptimizerPlanResult,
    OptimizerPlanTransfer,
    OptimizerRun,
    Player,
    PlayerProjection,
    PlayerUpcomingFixture,
    ProjectionRun,
    Team,
)
from app.services.chip_scenarios import determine_chip_scenarios, plan_type_for_transfer_count
from app.services.team_selector import TeamSelectionResult, select_best_lineup
from app.services.team_state import build_enriched_team_state
from app.services.transfer_generator import (
    PlayerProjectionView,
    TransferDraft,
    apply_transfers_to_squad,
    effective_next_1_projection,
    generate_transfer_drafts,
    owned_excluded_player_ids,
)


FREE_TRANSFER_FALLBACK = 1
PREFERRED_TEAM_SOFT_BONUS = 0.15
MAX_PERSISTED_PLANS = 20
SQUAD_COMPOSITION = {"GKP": 2, "DEF": 5, "MID": 5, "FWD": 3}
CANDIDATE_POOL_LIMITS = {"GKP": 12, "DEF": 28, "MID": 28, "FWD": 20}
FREE_HIT_BEAM_WIDTH = 180
WILDCARD_BEAM_WIDTH = 220


def _player_photo_url(player: Player | None) -> str | None:
    if player is None or player.code is None:
        return None
    return f"https://resources.premierleague.com/premierleague/photos/players/250x250/p{player.code}.png"


def _player_age(player: Player | None) -> int | None:
    if player is None or not player.extra_data:
        return None
    try:
        extra_data = json.loads(player.extra_data)
    except json.JSONDecodeError:
        return None
    birth_date = extra_data.get("birth_date")
    if not birth_date:
        return None
    try:
        birth = date.fromisoformat(str(birth_date))
    except ValueError:
        return None
    today = date.today()
    return today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))

@dataclass(slots=True)
class EvaluatedPlan:
    transfers: list[tuple[int, int]]
    transfer_count: int
    transfer_hit_cost: int
    chip_used: str
    plan_type: str
    projected_points_next_1: float
    projected_points_next_3: float
    projected_points_next_5: float
    horizon_score: float
    projected_gain_vs_current: float
    team_selection: TeamSelectionResult
    summary_text: str
    constraint_notes: list[str]


@dataclass(slots=True)
class SquadBuildState:
    selected_ids: tuple[int, ...]
    spent: int
    score: float
    club_counts: dict[int, int]


def run_optimizer_for_entry(session: Session, entry_id: int) -> dict[str, object]:
    computed = _compute_optimizer_output(session, entry_id)
    projection_run = computed["projection_run"]
    top_plans = computed["top_plans"]
    planning_horizon = computed["planning_horizon"]
    max_hit = computed["max_hit"]
    allow_hits = computed["allow_hits"]
    allow_chip_usage = computed["allow_chip_usage"]
    preferences = computed["preferences"]

    optimizer_run = OptimizerRun(
        entry_id=entry_id,
        projection_run_id=projection_run.id,
        planning_horizon_gws=planning_horizon,
        max_hit=max_hit,
        allow_hits=allow_hits,
        allow_chip_usage=allow_chip_usage,
        notes=preferences.get("notes"),
    )
    session.add(optimizer_run)
    session.flush()

    for rank, plan in enumerate(top_plans, start=1):
        plan_row = OptimizerPlanResult(
            optimizer_run_id=optimizer_run.id,
            plan_rank=rank,
            plan_type=plan.plan_type,
            chip_used=plan.chip_used,
            transfer_count=plan.transfer_count,
            transfer_hit_cost=plan.transfer_hit_cost,
            projected_points_next_1=plan.projected_points_next_1,
            projected_points_next_3=plan.projected_points_next_3,
            projected_points_next_5=plan.projected_points_next_5,
            projected_gain_vs_current=plan.projected_gain_vs_current,
            captain_player_id=plan.team_selection.captain_id,
            vice_captain_player_id=plan.team_selection.vice_captain_id,
            summary_text=plan.summary_text,
            constraint_notes_json=json.dumps(plan.constraint_notes),
        )
        session.add(plan_row)
        session.flush()

        for out_id, in_id in plan.transfers:
            session.add(
                OptimizerPlanTransfer(
                    optimizer_plan_result_id=plan_row.id,
                    direction="out",
                    player_id=out_id,
                    related_player_id=in_id,
                )
            )
            session.add(
                OptimizerPlanTransfer(
                    optimizer_plan_result_id=plan_row.id,
                    direction="in",
                    player_id=in_id,
                    related_player_id=out_id,
                )
            )

        bench_order_map = {pid: index for index, pid in enumerate(plan.team_selection.bench_ids, start=1)}
        for player_id in plan.team_selection.starting_ids:
            session.add(
                OptimizerPlanLineup(
                    optimizer_plan_result_id=plan_row.id,
                    player_id=player_id,
                    lineup_role="starting_xi",
                    bench_order=None,
                    multiplier=plan.team_selection.multipliers.get(player_id, 1),
                )
            )
        for player_id in plan.team_selection.bench_ids:
            session.add(
                OptimizerPlanLineup(
                    optimizer_plan_result_id=plan_row.id,
                    player_id=player_id,
                    lineup_role="bench",
                    bench_order=bench_order_map[player_id],
                    multiplier=plan.team_selection.multipliers.get(player_id, 0),
                )
            )
        if plan.team_selection.captain_id is not None:
            session.add(
                OptimizerPlanLineup(
                    optimizer_plan_result_id=plan_row.id,
                    player_id=plan.team_selection.captain_id,
                    lineup_role="captain",
                    bench_order=None,
                    multiplier=plan.team_selection.multipliers.get(plan.team_selection.captain_id, 2),
                )
            )
        if plan.team_selection.vice_captain_id is not None:
            session.add(
                OptimizerPlanLineup(
                    optimizer_plan_result_id=plan_row.id,
                    player_id=plan.team_selection.vice_captain_id,
                    lineup_role="vice_captain",
                    bench_order=None,
                    multiplier=1,
                )
            )

    session.commit()
    return get_latest_optimizer_run(session, entry_id)


def preview_optimizer_for_entry(
    session: Session,
    entry_id: int,
    preference_overrides: dict[str, object] | None = None,
    projection_override_map: dict[int, dict[str, object]] | None = None,
    projection_source_event: int | None = None,
) -> dict[str, object]:
    computed = _compute_optimizer_output(
        session,
        entry_id,
        preference_overrides=preference_overrides,
        projection_override_map=projection_override_map,
        projection_source_event=projection_source_event,
    )
    projection_run = computed["projection_run"]
    top_plans = computed["top_plans"]
    planning_horizon = computed["planning_horizon"]
    max_hit = computed["max_hit"]
    allow_hits = computed["allow_hits"]
    allow_chip_usage = computed["allow_chip_usage"]
    player_views = computed["player_views"]
    player_names = computed["player_names"]
    players = {player.id: player for player in session.scalars(select(Player)).all()}
    teams = {team.id: team for team in session.scalars(select(Team)).all()}
    team_state = build_enriched_team_state(session, entry_id)
    player_sell_prices = {
        int(player["player_id"]): int(
            player["selling_price"] if player.get("selling_price") is not None else player.get("current_price") or 0
        )
        for player in team_state["current_squad"]
    }
    current_bank = int(team_state["bank"] or 0)

    plans = [
        {
            "plan_id": index,
            "plan_rank": index,
            "plan_type": plan.plan_type,
            "chip_used": plan.chip_used,
            "transfer_count": plan.transfer_count,
            "transfer_hit_cost": plan.transfer_hit_cost,
            "projected_points_next_1": plan.projected_points_next_1,
            "projected_points_next_3": plan.projected_points_next_3,
            "projected_points_next_5": plan.projected_points_next_5,
            "projected_gain_vs_current": plan.projected_gain_vs_current,
            "new_bank": _calculate_new_bank(
                current_bank=current_bank,
                transfers=plan.transfers,
                players=players,
                player_sell_prices=player_sell_prices,
            ),
            "captain_player_id": plan.team_selection.captain_id,
            "vice_captain_player_id": plan.team_selection.vice_captain_id,
            "summary_text": plan.summary_text,
            "transfers": [
                {
                    "direction": "out",
                    "player_id": out_id,
                    "player_name": computed["player_names"].get(out_id),
                    "related_player_id": in_id,
                    "related_player_name": computed["player_names"].get(in_id),
                }
                for out_id, in_id in plan.transfers
            ]
            + [
                {
                    "direction": "in",
                    "player_id": in_id,
                    "player_name": computed["player_names"].get(in_id),
                    "related_player_id": out_id,
                    "related_player_name": computed["player_names"].get(out_id),
                }
                for out_id, in_id in plan.transfers
            ],
        }
        for index, plan in enumerate(top_plans, start=1)
    ]
    plan_details = [
        _serialize_preview_plan_detail(
            plan_id=index,
            entry_id=entry_id,
            projection_run_id=projection_run.id,
            plan=plan,
            player_views=player_views,
            player_names=player_names,
            players=players,
            teams=teams,
            current_bank=current_bank,
            player_sell_prices=player_sell_prices,
        )
        for index, plan in enumerate(top_plans, start=1)
    ]

    return {
        "optimizer_run": {
            "optimizer_run_id": 0,
            "entry_id": entry_id,
            "projection_run_id": projection_run.id,
            "planning_horizon_gws": planning_horizon,
            "max_hit": max_hit,
            "allow_hits": allow_hits,
            "allow_chip_usage": allow_chip_usage,
            "free_transfers_assumed": FREE_TRANSFER_FALLBACK,
            "created_at": datetime.utcnow(),
            "plans": plans,
        },
        "plan_details": plan_details,
    }


def _compute_optimizer_output(
    session: Session,
    entry_id: int,
    preference_overrides: dict[str, object] | None = None,
    projection_override_map: dict[int, dict[str, object]] | None = None,
    projection_source_event: int | None = None,
) -> dict[str, object]:
    team_state = build_enriched_team_state(session, entry_id)
    projection_run = _latest_projection_run(session)
    player_views = _build_player_views(
        session,
        projection_run.id,
        projection_source_event if projection_override_map is not None else projection_run.source_event,
        projection_override_map=projection_override_map,
    )

    current_squad_ids = [int(player["player_id"]) for player in team_state["current_squad"]]
    if len(current_squad_ids) != 15:
        raise ValueError(f"Entry {entry_id} must have 15 synced players before optimization.")

    for player_id in current_squad_ids:
        if player_id not in player_views:
            raise ValueError(f"Missing projection for current squad player {player_id}. Run projections first.")

    preferences = dict(team_state["preferences"])
    if preference_overrides:
        preferences.update(preference_overrides)
    planning_horizon = int(preferences["planning_horizon_gws"] or 3)
    bank = int(team_state["bank"] or 0)
    free_transfers_raw = team_state["free_transfers"]
    free_transfers_assumed = int(free_transfers_raw) if free_transfers_raw is not None else FREE_TRANSFER_FALLBACK

    excluded = set(int(pid) for pid in preferences["excluded_player_ids"])
    locked = set(int(pid) for pid in preferences["locked_player_ids"])
    preferred_teams = set(int(tid) for tid in preferences["preferred_team_ids"])
    banned_teams = set(int(tid) for tid in preferences["banned_team_ids"])
    allow_hits = bool(preferences["allow_hits"])
    allow_chip_usage = bool(preferences["allow_chip_usage"])
    max_hit = int(preferences["max_hit"])

    player_sell_prices = {
        int(player["player_id"]): int(
            player["selling_price"] if player.get("selling_price") is not None else player.get("current_price") or 0
        )
        for player in team_state["current_squad"]
    }
    total_budget = bank + sum(player_sell_prices.get(player_id, 0) for player_id in current_squad_ids)

    chip_scenarios = determine_chip_scenarios(
        allow_chip_usage=allow_chip_usage,
        remaining_chips=team_state["remaining_chips"],
    )
    standard_chip_scenarios = [chip for chip in chip_scenarios if chip in {"none", "triple_captain", "bench_boost"}]
    if "none" not in standard_chip_scenarios:
        standard_chip_scenarios.insert(0, "none")

    baseline = _evaluate_standard_plan(
        transfers=[],
        squad_ids=current_squad_ids,
        player_views=player_views,
        preferred_team_ids=preferred_teams,
        planning_horizon=planning_horizon,
        chip_scenarios=["none"],
        free_transfers=free_transfers_assumed,
        allow_hits=allow_hits,
        max_hit=max_hit,
    )
    if baseline is None:
        raise ValueError("Unable to evaluate baseline squad plan.")

    evaluated: list[EvaluatedPlan] = []
    owned_excluded = owned_excluded_player_ids(current_squad_ids, excluded)
    # Holding would keep excluded players, so only offer it when none are owned.
    hold_variant = None
    if not owned_excluded:
        hold_variant = _evaluate_standard_plan(
            transfers=[],
            squad_ids=current_squad_ids,
            player_views=player_views,
            preferred_team_ids=preferred_teams,
            planning_horizon=planning_horizon,
            chip_scenarios=standard_chip_scenarios,
            free_transfers=free_transfers_assumed,
            allow_hits=allow_hits,
            max_hit=max_hit,
        )
    if hold_variant is not None:
        evaluated.append(hold_variant)

    drafts: list[TransferDraft] = []
    drafts.extend(
        generate_transfer_drafts(
            current_squad_ids=current_squad_ids,
            player_views=player_views,
            locked_player_ids=locked,
            excluded_player_ids=excluded,
            banned_team_ids=banned_teams,
            bank=bank,
            player_sell_prices=player_sell_prices,
            transfer_count=1,
            horizon=planning_horizon,
            max_plans=160,
        )
    )
    drafts.extend(
        generate_transfer_drafts(
            current_squad_ids=current_squad_ids,
            player_views=player_views,
            locked_player_ids=locked,
            excluded_player_ids=excluded,
            banned_team_ids=banned_teams,
            bank=bank,
            player_sell_prices=player_sell_prices,
            transfer_count=2,
            horizon=planning_horizon,
            max_plans=220,
        )
    )

    for draft in drafts:
        squad_ids = apply_transfers_to_squad(current_squad_ids, draft.transfers)
        notes = _validate_transfer_constraints(
            transfers=draft.transfers,
            current_squad_ids=current_squad_ids,
            player_views=player_views,
            locked_player_ids=locked,
            excluded_player_ids=excluded,
            banned_team_ids=banned_teams,
        )
        if notes:
            continue

        candidate = _evaluate_standard_plan(
            transfers=draft.transfers,
            squad_ids=squad_ids,
            player_views=player_views,
            preferred_team_ids=preferred_teams,
            planning_horizon=planning_horizon,
            chip_scenarios=standard_chip_scenarios,
            free_transfers=free_transfers_assumed,
            allow_hits=allow_hits,
            max_hit=max_hit,
        )
        if candidate is not None:
            evaluated.append(candidate)

    if "free_hit" in chip_scenarios:
        free_hit_plan = _build_chip_rebuild_plan(
            chip_used="free_hit",
            current_squad_ids=current_squad_ids,
            player_views=player_views,
            total_budget=total_budget,
            excluded_player_ids=excluded,
            banned_team_ids=banned_teams,
            preferred_team_ids=preferred_teams,
            planning_horizon=planning_horizon,
            baseline_selection=baseline.team_selection,
        )
        if free_hit_plan is not None:
            evaluated.append(free_hit_plan)

    if "wildcard" in chip_scenarios:
        wildcard_plan = _build_chip_rebuild_plan(
            chip_used="wildcard",
            current_squad_ids=current_squad_ids,
            player_views=player_views,
            total_budget=total_budget,
            excluded_player_ids=excluded,
            banned_team_ids=banned_teams,
            preferred_team_ids=preferred_teams,
            planning_horizon=planning_horizon,
            baseline_selection=baseline.team_selection,
        )
        if wildcard_plan is not None:
            evaluated.append(wildcard_plan)

    if not evaluated and owned_excluded:
        names = ", ".join(
            player_views[pid].player_name if pid in player_views else str(pid) for pid in owned_excluded
        )
        raise ValueError(
            f"No valid plan sells every excluded player you own ({names}). "
            "Allow hits, enable Wildcard/Free Hit, or remove some exclusions."
        )
    if not evaluated:
        raise ValueError(
            f"No valid suggested squads found using the {AGE_MIN}-{AGE_MAX} age filter. "
            "Try allowing a chip like Free Hit or relaxing the age rule."
        )

    deduped = _dedupe_plans(evaluated)
    for plan in deduped:
        plan.projected_gain_vs_current = round(plan.horizon_score - baseline.horizon_score, 2)
    deduped.sort(
        key=lambda plan: (
            plan.horizon_score,
            plan.projected_gain_vs_current,
            -plan.transfer_hit_cost,
            -plan.transfer_count,
        ),
        reverse=True,
    )

    top_plans = _select_persisted_plans(deduped, MAX_PERSISTED_PLANS)
    return {
        "projection_run": projection_run,
        "top_plans": top_plans,
        "planning_horizon": planning_horizon,
        "max_hit": max_hit,
        "allow_hits": allow_hits,
        "allow_chip_usage": allow_chip_usage,
        "preferences": preferences,
        "player_names": _player_name_map(session),
        "player_views": player_views,
    }


def get_latest_optimizer_run(session: Session, entry_id: int) -> dict[str, object]:
    run = session.scalar(
        select(OptimizerRun)
        .where(OptimizerRun.entry_id == entry_id)
        .order_by(desc(OptimizerRun.created_at), desc(OptimizerRun.id))
        .limit(1)
    )
    if run is None:
        raise ValueError(f"No optimizer run found for entry {entry_id}.")

    plan_rows = list(
        session.scalars(
            select(OptimizerPlanResult)
            .where(OptimizerPlanResult.optimizer_run_id == run.id)
            .order_by(OptimizerPlanResult.plan_rank)
        ).all()
    )
    player_names = _player_name_map(session)
    players = {player.id: player for player in session.scalars(select(Player)).all()}
    transfer_map = _plan_transfer_map(session, [plan.id for plan in plan_rows], player_names, players)
    team_state = build_enriched_team_state(session, entry_id)
    player_sell_prices = {
        int(player["player_id"]): int(
            player["selling_price"] if player.get("selling_price") is not None else player.get("current_price") or 0
        )
        for player in team_state["current_squad"]
    }
    current_bank = int(team_state["bank"] or 0)
    plans = [
        {
            "plan_id": plan.id,
            "plan_rank": plan.plan_rank,
            "plan_type": plan.plan_type,
            "chip_used": plan.chip_used,
            "transfer_count": plan.transfer_count,
            "transfer_hit_cost": plan.transfer_hit_cost,
            "projected_points_next_1": plan.projected_points_next_1,
            "projected_points_next_3": plan.projected_points_next_3,
            "projected_points_next_5": plan.projected_points_next_5,
            "projected_gain_vs_current": plan.projected_gain_vs_current,
            "new_bank": _calculate_new_bank_from_transfer_rows(
                current_bank=current_bank,
                transfer_rows=transfer_map.get(plan.id, []),
                players=players,
                player_sell_prices=player_sell_prices,
            ),
            "captain_player_id": plan.captain_player_id,
            "vice_captain_player_id": plan.vice_captain_player_id,
            "summary_text": plan.summary_text,
            "transfers": transfer_map.get(plan.id, []),
        }
        for plan in plan_rows
    ]

    return {
        "optimizer_run": {
            "optimizer_run_id": run.id,
            "entry_id": run.entry_id,
            "projection_run_id": run.projection_run_id,
            "planning_horizon_gws": run.planning_horizon_gws,
            "max_hit": run.max_hit,
            "allow_hits": run.allow_hits,
            "allow_chip_usage": run.allow_chip_usage,
            "free_transfers_assumed": FREE_TRANSFER_FALLBACK,
            "created_at": run.created_at,
            "plans": plans,
        }
    }


def get_optimizer_plan_detail(session: Session, plan_id: int) -> dict[str, object]:
    plan = session.get(OptimizerPlanResult, plan_id)
    if plan is None:
        raise ValueError(f"Optimizer plan {plan_id} not found.")
    run = session.get(OptimizerRun, plan.optimizer_run_id)
    if run is None:
        raise ValueError("Optimizer run for plan is missing.")

    player_names = _player_name_map(session)
    players = {player.id: player for player in session.scalars(select(Player)).all()}
    teams = {team.id: team for team in session.scalars(select(Team)).all()}
    transfers = _plan_transfer_map(session, [plan.id], player_names, players).get(plan.id, [])
    team_state = build_enriched_team_state(session, run.entry_id)
    player_sell_prices = {
        int(player["player_id"]): int(
            player["selling_price"] if player.get("selling_price") is not None else player.get("current_price") or 0
        )
        for player in team_state["current_squad"]
    }
    current_bank = int(team_state["bank"] or 0)
    lineup_rows = list(
        session.scalars(
            select(OptimizerPlanLineup)
            .where(OptimizerPlanLineup.optimizer_plan_result_id == plan.id)
            .order_by(OptimizerPlanLineup.lineup_role, OptimizerPlanLineup.bench_order, OptimizerPlanLineup.id)
        ).all()
    )
    player_views = _build_player_views(session, run.projection_run_id, None)

    starting_xi = []
    bench = []
    captain_name = player_names.get(plan.captain_player_id) if plan.captain_player_id is not None else None
    vice_name = player_names.get(plan.vice_captain_player_id) if plan.vice_captain_player_id is not None else None

    for row in lineup_rows:
        if row.lineup_role not in {"starting_xi", "bench"}:
            continue
        view = player_views.get(row.player_id)
        item = {
            "player_id": row.player_id,
            "player_name": player_names.get(row.player_id, f"Player {row.player_id}"),
            "team_name": view.team_name if view else None,
            "team_short_name": teams.get(players[row.player_id].team_id).short_name
            if row.player_id in players and players[row.player_id].team_id in teams
            else None,
            "position": view.position if view else None,
            "player_photo_url": _player_photo_url(players.get(row.player_id)),
            "player_age": view.age if view else None,
            "lineup_role": row.lineup_role,
            "bench_order": row.bench_order,
            "multiplier": row.multiplier,
        }
        if row.lineup_role == "starting_xi":
            starting_xi.append(item)
        else:
            bench.append(item)
    bench.sort(key=lambda item: item["bench_order"] or 99)

    return {
        "plan_id": plan.id,
        "optimizer_run_id": run.id,
        "entry_id": run.entry_id,
        "plan_rank": plan.plan_rank,
        "plan_type": plan.plan_type,
        "chip_used": plan.chip_used,
        "transfer_count": plan.transfer_count,
        "transfer_hit_cost": plan.transfer_hit_cost,
        "projected_points_next_1": plan.projected_points_next_1,
        "projected_points_next_3": plan.projected_points_next_3,
        "projected_points_next_5": plan.projected_points_next_5,
        "projected_gain_vs_current": plan.projected_gain_vs_current,
        "new_bank": _calculate_new_bank_from_transfer_rows(
            current_bank=current_bank,
            transfer_rows=transfers,
            players=players,
            player_sell_prices=player_sell_prices,
        ),
        "captain_player_id": plan.captain_player_id,
        "captain_name": captain_name,
        "vice_captain_player_id": plan.vice_captain_player_id,
        "vice_captain_name": vice_name,
        "summary_text": plan.summary_text,
        "constraint_notes": json.loads(plan.constraint_notes_json) if plan.constraint_notes_json else [],
        "transfers": transfers,
        "starting_xi": starting_xi,
        "bench": bench,
        "created_at": plan.created_at,
    }


def _evaluate_standard_plan(
    *,
    transfers: list[tuple[int, int]],
    squad_ids: list[int],
    player_views: dict[int, PlayerProjectionView],
    preferred_team_ids: set[int],
    planning_horizon: int,
    chip_scenarios: list[str],
    free_transfers: int,
    allow_hits: bool,
    max_hit: int,
) -> EvaluatedPlan | None:
    transfer_count = len(transfers)
    transfer_hit_cost = max(0, transfer_count - free_transfers) * 4
    if not allow_hits and transfer_hit_cost > 0:
        return None
    if transfer_hit_cost > max_hit:
        return None

    best_variant: EvaluatedPlan | None = None
    candidate_scores: dict[str, float] = {}
    for chip in chip_scenarios:
        selection = select_best_lineup(squad_ids, player_views, chip)
        if not selection.is_valid:
            continue
        preferred_bonus = _preferred_team_bonus(selection.starting_ids, player_views, preferred_team_ids)
        horizon_points = _horizon_points(selection, planning_horizon) - transfer_hit_cost + preferred_bonus
        candidate_scores[chip] = round(horizon_points, 2)
        candidate = EvaluatedPlan(
            transfers=transfers,
            transfer_count=transfer_count,
            transfer_hit_cost=transfer_hit_cost,
            chip_used=chip,
            plan_type=plan_type_for_transfer_count(transfer_count),
            projected_points_next_1=selection.projected_points_next_1,
            projected_points_next_3=selection.projected_points_next_3,
            projected_points_next_5=selection.projected_points_next_5,
            horizon_score=round(horizon_points, 2),
            projected_gain_vs_current=0,
            team_selection=selection,
            summary_text="",
            constraint_notes=selection.notes.copy(),
        )
        if best_variant is None or candidate.horizon_score > best_variant.horizon_score:
            best_variant = candidate

    if best_variant is None:
        return None

    best_variant.summary_text = _build_standard_plan_summary(
        transfer_count=transfer_count,
        chip_used=best_variant.chip_used,
        transfer_hit_cost=transfer_hit_cost,
        horizon_points=best_variant.horizon_score,
        candidate_scores=candidate_scores,
    )
    return best_variant


def _build_chip_rebuild_plan(
    *,
    chip_used: str,
    current_squad_ids: list[int],
    player_views: dict[int, PlayerProjectionView],
    total_budget: int,
    excluded_player_ids: set[int],
    banned_team_ids: set[int],
    preferred_team_ids: set[int],
    planning_horizon: int,
    baseline_selection: TeamSelectionResult,
) -> EvaluatedPlan | None:
    squad_ids = _build_best_rebuild_squad(
        player_views=player_views,
        excluded_player_ids=excluded_player_ids,
        banned_team_ids=banned_team_ids,
        preferred_team_ids=preferred_team_ids,
        total_budget=total_budget,
        chip_used=chip_used,
        planning_horizon=planning_horizon,
    )
    if squad_ids is None:
        return None

    selection = select_best_lineup(squad_ids, player_views, "none")
    if not selection.is_valid:
        return None

    preferred_bonus = _preferred_team_bonus(selection.starting_ids, player_views, preferred_team_ids)
    if chip_used == "free_hit":
        horizon_points = _free_hit_horizon_score(selection, baseline_selection, planning_horizon) + preferred_bonus
        summary_text = _build_chip_plan_summary(
            chip_used=chip_used,
            horizon_points=horizon_points,
            note="This squad is temporary for this gameweek only. Your original squad returns next gameweek.",
        )
    else:
        horizon_points = _horizon_points(selection, planning_horizon) + preferred_bonus
        summary_text = _build_chip_plan_summary(
            chip_used=chip_used,
            horizon_points=horizon_points,
            note="This is a permanent rebuild, so the benefits are judged across your full planning horizon.",
        )

    return EvaluatedPlan(
        transfers=_derive_rebuild_transfers(current_squad_ids, squad_ids, player_views),
        transfer_count=len(set(squad_ids) - set(current_squad_ids)),
        transfer_hit_cost=0,
        chip_used=chip_used,
        plan_type=chip_used,
        projected_points_next_1=selection.projected_points_next_1,
        projected_points_next_3=selection.projected_points_next_3,
        projected_points_next_5=selection.projected_points_next_5,
        horizon_score=round(horizon_points, 2),
        projected_gain_vs_current=0,
        team_selection=selection,
        summary_text=summary_text,
        constraint_notes=[f"{chip_used.replace('_', ' ').title()} eligible and evaluated as a dedicated chip plan."],
    )


def _build_best_rebuild_squad(
    *,
    player_views: dict[int, PlayerProjectionView],
    excluded_player_ids: set[int],
    banned_team_ids: set[int],
    preferred_team_ids: set[int],
    total_budget: int,
    chip_used: str,
    planning_horizon: int,
) -> list[int] | None:
    candidate_pools: dict[str, list[PlayerProjectionView]] = {}
    for player in player_views.values():
        if player.player_id in excluded_player_ids:
            continue
        if player.team_id is not None and player.team_id in banned_team_ids:
            continue
        candidate_pools.setdefault(player.position, []).append(player)

    for position, players in candidate_pools.items():
        players.sort(
            key=lambda row: (
                _build_score(row, chip_used=chip_used, planning_horizon=planning_horizon, preferred_team_ids=preferred_team_ids),
                -row.price,
            ),
            reverse=True,
        )
        candidate_pools[position] = players[: CANDIDATE_POOL_LIMITS[position]]

    slot_sequence = (
        ["GKP"] * SQUAD_COMPOSITION["GKP"]
        + ["DEF"] * SQUAD_COMPOSITION["DEF"]
        + ["MID"] * SQUAD_COMPOSITION["MID"]
        + ["FWD"] * SQUAD_COMPOSITION["FWD"]
    )
    beam_width = FREE_HIT_BEAM_WIDTH if chip_used == "free_hit" else WILDCARD_BEAM_WIDTH
    min_remaining_costs = _minimum_remaining_costs(candidate_pools, slot_sequence)
    states = [SquadBuildState(selected_ids=(), spent=0, score=0.0, club_counts={})]

    for index, position in enumerate(slot_sequence):
        next_states: list[SquadBuildState] = []
        for state in states:
            selected_set = set(state.selected_ids)
            for player in candidate_pools.get(position, []):
                if player.player_id in selected_set:
                    continue
                if player.team_id is not None and state.club_counts.get(player.team_id, 0) >= 3:
                    continue
                spent = state.spent + player.price
                if spent + min_remaining_costs[index + 1] > total_budget:
                    continue
                club_counts = dict(state.club_counts)
                if player.team_id is not None:
                    club_counts[player.team_id] = club_counts.get(player.team_id, 0) + 1
                next_states.append(
                    SquadBuildState(
                        selected_ids=state.selected_ids + (player.player_id,),
                        spent=spent,
                        score=round(
                            state.score
                            + _build_score(
                                player,
                                chip_used=chip_used,
                                planning_horizon=planning_horizon,
                                preferred_team_ids=preferred_team_ids,
                            ),
                            4,
                        ),
                        club_counts=club_counts,
                    )
                )
        if not next_states:
            return None
        next_states.sort(key=lambda item: (item.score, -item.spent), reverse=True)
        states = next_states[:beam_width]

    best_state = max(states, key=lambda item: (item.score, -item.spent), default=None)
    return list(best_state.selected_ids) if best_state is not None else None


def _build_score(
    player: PlayerProjectionView,
    *,
    chip_used: str,
    planning_horizon: int,
    preferred_team_ids: set[int],
) -> float:
    if chip_used == "free_hit":
        base_score = effective_next_1_projection(player)
    else:
        base_score = _player_horizon_projection(player, planning_horizon)
    preferred_bonus = PREFERRED_TEAM_SOFT_BONUS if player.team_id in preferred_team_ids else 0.0
    return round(base_score + preferred_bonus, 4)


def _minimum_remaining_costs(
    candidate_pools: dict[str, list[PlayerProjectionView]],
    slot_sequence: list[str],
) -> list[int]:
    cheapest_by_position = {
        position: min((player.price for player in players), default=0)
        for position, players in candidate_pools.items()
    }
    totals = [0] * (len(slot_sequence) + 1)
    running_total = 0
    for index in range(len(slot_sequence) - 1, -1, -1):
        running_total += cheapest_by_position.get(slot_sequence[index], 0)
        totals[index] = running_total
    return totals


def _free_hit_horizon_score(
    selection: TeamSelectionResult,
    baseline_selection: TeamSelectionResult,
    planning_horizon: int,
) -> float:
    if planning_horizon <= 1:
        return selection.projected_points_next_1
    if planning_horizon >= 5:
        return selection.projected_points_next_1 + max(
            0.0,
            baseline_selection.projected_points_next_5 - baseline_selection.projected_points_next_1,
        )
    return selection.projected_points_next_1 + max(
        0.0,
        baseline_selection.projected_points_next_3 - baseline_selection.projected_points_next_1,
    )


def _derive_rebuild_transfers(
    current_squad_ids: list[int],
    target_squad_ids: list[int],
    player_views: dict[int, PlayerProjectionView],
) -> list[tuple[int, int]]:
    target_set = set(target_squad_ids)
    current_set = set(current_squad_ids)
    transfers: list[tuple[int, int]] = []
    for position in SQUAD_COMPOSITION:
        outgoing = sorted(
            [player_id for player_id in current_set - target_set if player_views[player_id].position == position],
            key=lambda player_id: _player_sort_key(player_views[player_id]),
        )
        incoming = sorted(
            [player_id for player_id in target_set - current_set if player_views[player_id].position == position],
            key=lambda player_id: _player_sort_key(player_views[player_id]),
        )
        for out_id, in_id in zip(outgoing, incoming):
            transfers.append((out_id, in_id))
    return transfers


def _player_sort_key(player: PlayerProjectionView) -> tuple[float, int]:
    return (_player_horizon_projection(player, 3), -player.price)


def _validate_transfer_constraints(
    *,
    transfers: list[tuple[int, int]],
    current_squad_ids: list[int],
    player_views: dict[int, PlayerProjectionView],
    locked_player_ids: set[int],
    excluded_player_ids: set[int],
    banned_team_ids: set[int],
) -> list[str]:
    notes: list[str] = []
    current_set = set(current_squad_ids)
    in_ids = [in_id for _, in_id in transfers]
    out_ids = [out_id for out_id, _ in transfers]

    if any(out_id in locked_player_ids for out_id in out_ids):
        notes.append("Locked players cannot be transferred out.")
    if any(in_id in excluded_player_ids for in_id in in_ids):
        notes.append("Excluded players cannot be transferred in.")
    if any(pid not in out_ids for pid in owned_excluded_player_ids(current_squad_ids, excluded_player_ids)):
        notes.append("Excluded players in the current squad must be transferred out.")
    if any(player_views[in_id].team_id in banned_team_ids for in_id in in_ids if in_id in player_views):
        notes.append("Banned team players cannot be transferred in.")
    if any(in_id in current_set for in_id in in_ids):
        notes.append("Transfer-in player already exists in current squad.")
    if len(set(in_ids)) != len(in_ids):
        notes.append("Duplicate transfer-in player detected.")
    if len(set(out_ids)) != len(out_ids):
        notes.append("Duplicate transfer-out player detected.")
    return notes


def _build_player_views(
    session: Session,
    projection_run_id: int,
    source_event: int | None,
    projection_override_map: dict[int, dict[str, object]] | None = None,
) -> dict[int, PlayerProjectionView]:
    if projection_override_map is None:
        projections = list(
            session.scalars(
                select(PlayerProjection).where(PlayerProjection.projection_run_id == projection_run_id)
            ).all()
        )
        if not projections:
            raise ValueError("No player projections available for optimizer.")
    else:
        projections = []

    fixture_count_map: dict[int, int] = {}
    if source_event is not None:
        upcoming_rows = list(
            session.scalars(
                select(PlayerUpcomingFixture).where(PlayerUpcomingFixture.event == source_event)
            ).all()
        )
        distinct_counts: dict[int, set[object]] = {}
        for row in upcoming_rows:
            bucket = distinct_counts.setdefault(int(row.player_id), set())
            if row.fixture is not None:
                bucket.add(("fixture", int(row.fixture)))
                continue
            if row.kickoff_time:
                bucket.add(("kickoff", row.kickoff_time, row.opponent_team, row.is_home))
                continue
            if row.opponent_team is not None:
                bucket.add(("opponent", int(row.opponent_team), row.is_home))
        fixture_count_map = {
            player_id: max(1, min(len(keys), 3))
            for player_id, keys in distinct_counts.items()
        }

    players = {player.id: player for player in session.scalars(select(Player)).all()}
    teams = {team.id: team for team in session.scalars(select(Team)).all()}
    element_types = {row.id: row for row in session.scalars(select(ElementType)).all()}
    position_map = {
        element_id: (element.singular_name_short or element.singular_name or "UNK")
        for element_id, element in element_types.items()
    }

    views: dict[int, PlayerProjectionView] = {}
    iterable = (
        (
            projection.player_id,
            float(projection.projected_points_next_1 or 0),
            float(projection.projected_points_next_3 or 0),
            float(projection.projected_points_next_5 or 0),
        )
        for projection in projections
    ) if projection_override_map is None else (
        (
            int(player_id),
            float(payload.get("projected_points_next_1") or 0),
            float(payload.get("projected_points_next_3") or 0),
            float(payload.get("projected_points_next_5") or 0),
        )
        for player_id, payload in projection_override_map.items()
    )

    for player_id, next_1, next_3, next_5 in iterable:
        player = players.get(player_id)
        if player is None:
            continue
        team = teams.get(player.team_id) if player.team_id is not None else None
        position = position_map.get(player.element_type_id, "UNK")
        views[player_id] = PlayerProjectionView(
            player_id=player_id,
            player_name=player.web_name or f"Player {player_id}",
            team_id=player.team_id,
            team_name=team.name if team else None,
            position=position,
            price=int(player.now_cost or 0),
            projected_points_next_1=next_1,
            projected_points_next_3=next_3,
            projected_points_next_5=next_5,
            age=_player_age(player),
            next_event_fixture_count=fixture_count_map.get(player_id, 1),
        )
    return views


def _latest_projection_run(session: Session) -> ProjectionRun:
    row = session.scalar(select(ProjectionRun).order_by(desc(ProjectionRun.created_at), desc(ProjectionRun.id)).limit(1))
    if row is None:
        raise ValueError("No projection run available. Run projections before optimizer.")
    return row


def _horizon_points(selection: TeamSelectionResult, planning_horizon: int) -> float:
    if planning_horizon <= 1:
        return selection.projected_points_next_1
    if planning_horizon >= 5:
        return selection.projected_points_next_5
    return selection.projected_points_next_3


def _player_horizon_projection(player: PlayerProjectionView, planning_horizon: int) -> float:
    if planning_horizon <= 1:
        return effective_next_1_projection(player)
    if planning_horizon >= 5:
        return player.projected_points_next_5
    return player.projected_points_next_3


def _preferred_team_bonus(
    starting_ids: list[int],
    player_views: dict[int, PlayerProjectionView],
    preferred_team_ids: set[int],
) -> float:
    if not preferred_team_ids:
        return 0.0
    preferred_count = sum(
        1 for player_id in starting_ids if player_id in player_views and player_views[player_id].team_id in preferred_team_ids
    )
    return round(preferred_count * PREFERRED_TEAM_SOFT_BONUS, 4)


def _serialize_preview_plan_detail(
    *,
    plan_id: int,
    entry_id: int,
    projection_run_id: int,
    plan: EvaluatedPlan,
    player_views: dict[int, PlayerProjectionView],
    player_names: dict[int, str],
    players: dict[int, Player],
    teams: dict[int, Team],
    current_bank: int,
    player_sell_prices: dict[int, int],
) -> dict[str, object]:
    starting_xi = []
    bench = []
    for player_id in plan.team_selection.starting_ids:
        view = player_views.get(player_id)
        player = players.get(player_id)
        team = teams.get(player.team_id) if player and player.team_id is not None else None
        starting_xi.append(
            {
                "player_id": player_id,
                "player_name": player_names.get(player_id, f"Player {player_id}"),
                "team_name": view.team_name if view else None,
                "team_short_name": team.short_name if team else None,
                "position": view.position if view else None,
                "player_photo_url": _player_photo_url(player),
                "lineup_role": "starting_xi",
                "bench_order": None,
                "multiplier": plan.team_selection.multipliers.get(player_id, 1),
            }
        )
    for bench_order, player_id in enumerate(plan.team_selection.bench_ids, start=1):
        view = player_views.get(player_id)
        player = players.get(player_id)
        team = teams.get(player.team_id) if player and player.team_id is not None else None
        bench.append(
            {
                "player_id": player_id,
                "player_name": player_names.get(player_id, f"Player {player_id}"),
                "team_name": view.team_name if view else None,
                "team_short_name": team.short_name if team else None,
                "position": view.position if view else None,
                "player_photo_url": _player_photo_url(player),
                "lineup_role": "bench",
                "bench_order": bench_order,
                "multiplier": plan.team_selection.multipliers.get(player_id, 0),
            }
        )
    transfers = [
        {
            "direction": "out",
            "player_id": out_id,
            "player_name": player_names.get(out_id),
            "player_photo_url": _player_photo_url(players.get(out_id)),
            "related_player_id": in_id,
            "related_player_name": player_names.get(in_id),
            "related_player_photo_url": _player_photo_url(players.get(in_id)),
        }
        for out_id, in_id in plan.transfers
    ] + [
        {
            "direction": "in",
            "player_id": in_id,
            "player_name": player_names.get(in_id),
            "player_photo_url": _player_photo_url(players.get(in_id)),
            "related_player_id": out_id,
            "related_player_name": player_names.get(out_id),
            "related_player_photo_url": _player_photo_url(players.get(out_id)),
        }
        for out_id, in_id in plan.transfers
    ]
    return {
        "plan_id": plan_id,
        "optimizer_run_id": 0,
        "entry_id": entry_id,
        "plan_rank": plan_id,
        "plan_type": plan.plan_type,
        "chip_used": plan.chip_used,
        "transfer_count": plan.transfer_count,
        "transfer_hit_cost": plan.transfer_hit_cost,
        "projected_points_next_1": plan.projected_points_next_1,
        "projected_points_next_3": plan.projected_points_next_3,
        "projected_points_next_5": plan.projected_points_next_5,
        "projected_gain_vs_current": plan.projected_gain_vs_current,
        "new_bank": _calculate_new_bank(
            current_bank=current_bank,
            transfers=plan.transfers,
            players=players,
            player_sell_prices=player_sell_prices,
        ),
        "captain_player_id": plan.team_selection.captain_id,
        "captain_name": player_names.get(plan.team_selection.captain_id) if plan.team_selection.captain_id else None,
        "vice_captain_player_id": plan.team_selection.vice_captain_id,
        "vice_captain_name": player_names.get(plan.team_selection.vice_captain_id) if plan.team_selection.vice_captain_id else None,
        "summary_text": plan.summary_text,
        "constraint_notes": plan.constraint_notes,
        "transfers": transfers,
        "starting_xi": starting_xi,
        "bench": bench,
        "created_at": datetime.utcnow(),
    }


def _build_standard_plan_summary(
    *,
    transfer_count: int,
    chip_used: str,
    transfer_hit_cost: int,
    horizon_points: float,
    candidate_scores: dict[str, float],
) -> str:
    del horizon_points
    del candidate_scores
    if transfer_count == 0:
        transfer_label = "Roll the transfer and back your current squad."
    elif transfer_count == 1:
        transfer_label = "Make 1 transfer."
    else:
        transfer_label = f"Make {transfer_count} transfers."

    if chip_used == "none":
        hit_text = " No points hit needed." if transfer_hit_cost == 0 else f" This costs a {transfer_hit_cost}-point hit."
        return f"{transfer_label}{hit_text}"

    chip_label = chip_used.replace("_", " ").title()
    hit_text = " No points hit needed." if transfer_hit_cost == 0 else f" This costs a {transfer_hit_cost}-point hit."
    return f"{transfer_label} Use {chip_label} with this version.{hit_text}"


def _build_chip_plan_summary(*, chip_used: str, horizon_points: float, note: str) -> str:
    del horizon_points
    chip_label = chip_used.replace("_", " ").title()
    return f"Recommended chip: {chip_label}. {note}"


def _calculate_new_bank(
    *,
    current_bank: int,
    transfers: list[tuple[int, int]],
    players: dict[int, Player],
    player_sell_prices: dict[int, int],
) -> int:
    bank = current_bank
    for out_id, in_id in transfers:
        bank += int(player_sell_prices.get(out_id, 0))
        incoming_player = players.get(in_id)
        bank -= int(incoming_player.now_cost or 0) if incoming_player is not None else 0
    return bank


def _calculate_new_bank_from_transfer_rows(
    *,
    current_bank: int,
    transfer_rows: list[dict[str, object | None]],
    players: dict[int, Player],
    player_sell_prices: dict[int, int],
) -> int:
    bank = current_bank
    for row in transfer_rows:
        direction = row.get("direction")
        player_id = row.get("player_id")
        if not isinstance(player_id, int):
            continue
        if direction == "out":
            bank += int(player_sell_prices.get(player_id, 0))
        elif direction == "in":
            incoming_player = players.get(player_id)
            bank -= int(incoming_player.now_cost or 0) if incoming_player is not None else 0
    return bank


def _dedupe_plans(plans: list[EvaluatedPlan]) -> list[EvaluatedPlan]:
    deduped: dict[tuple, EvaluatedPlan] = {}
    for plan in plans:
        key = (
            tuple(sorted(plan.transfers)),
            plan.chip_used,
            plan.plan_type,
            tuple(sorted(plan.team_selection.starting_ids)),
            plan.team_selection.captain_id,
        )
        previous = deduped.get(key)
        if previous is None or plan.horizon_score > previous.horizon_score:
            deduped[key] = plan
    return list(deduped.values())


def _select_persisted_plans(plans: list[EvaluatedPlan], limit: int) -> list[EvaluatedPlan]:
    selected = plans[:limit]
    covered_keys = {(plan.plan_type, plan.chip_used) for plan in selected}
    required_keys = [("free_hit", "free_hit"), ("wildcard", "wildcard")]

    for required_key in required_keys:
        if required_key in covered_keys:
            continue
        special_plan = next(
            (plan for plan in plans if (plan.plan_type, plan.chip_used) == required_key),
            None,
        )
        if special_plan is None:
            continue
        if len(selected) < limit:
            selected.append(special_plan)
        else:
            selected[-1] = special_plan
        covered_keys.add(required_key)

    selected.sort(
        key=lambda plan: (
            plan.horizon_score,
            plan.projected_gain_vs_current,
            -plan.transfer_hit_cost,
            -plan.transfer_count,
        ),
        reverse=True,
    )
    return selected[:limit]


def _player_name_map(session: Session) -> dict[int, str]:
    return {player.id: player.web_name or f"Player {player.id}" for player in session.scalars(select(Player)).all()}


def _plan_transfer_map(
    session: Session,
    plan_ids: list[int],
    player_names: dict[int, str],
    players: dict[int, Player],
) -> dict[int, list[dict[str, object | None]]]:
    if not plan_ids:
        return {}
    rows = list(
        session.scalars(
            select(OptimizerPlanTransfer)
            .where(OptimizerPlanTransfer.optimizer_plan_result_id.in_(plan_ids))
            .order_by(OptimizerPlanTransfer.optimizer_plan_result_id, OptimizerPlanTransfer.id)
        ).all()
    )
    map_by_plan: dict[int, list[dict[str, object | None]]] = {pid: [] for pid in plan_ids}
    for row in rows:
        map_by_plan[row.optimizer_plan_result_id].append(
            {
                "direction": row.direction,
                "player_id": row.player_id,
                "player_name": player_names.get(row.player_id),
                "player_photo_url": _player_photo_url(players.get(row.player_id)),
                "related_player_id": row.related_player_id,
                "related_player_name": player_names.get(row.related_player_id) if row.related_player_id else None,
                "related_player_photo_url": _player_photo_url(players.get(row.related_player_id))
                if row.related_player_id
                else None,
            }
        )
    return map_by_plan
