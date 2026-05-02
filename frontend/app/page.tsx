"use client";

import { useEffect, useMemo, useState } from "react";

import { AppBar } from "../components/app-bar";
import { AssistantDrawer } from "../components/assistant-drawer";
import { LoadingState } from "../components/loading-state";
import { normalizePitchPosition, PitchPlayer, PitchView } from "../components/pitch-view";
import { PlanSelector } from "../components/plan-selector";
import { PlayerDetailPanel } from "../components/player-detail-panel";
import { PlannerPositionTab, PlannerSortKey, ProjectedSquadBoard } from "../components/projected-squad-board";
import { RecommendationSummary } from "../components/recommendation-summary";
import { StatusBanner } from "../components/status-banner";
import { StrategySettingsDrawer } from "../components/strategy-settings-drawer";
import { SummaryStrip } from "../components/summary-strip";
import { TabNav } from "../components/tab-nav";
import { TransferComparison } from "../components/transfer-comparison";
import {
  banTeam,
  chatWithAssistant,
  excludePlayer,
  fetchAssistantContext,
  fetchAssistantHealth,
  fetchLatestOptimizer,
  fetchLatestProjections,
  fetchOptimizerInput,
  fetchOptimizerPlan,
  fetchPlannerPlayers,
  fetchPlayerProjection,
  fetchProjectedSquad,
  fetchTeamState,
  lockPlayer,
  preferTeam,
  removeBannedTeam,
  removeExcludedPlayer,
  removeLockedPlayer,
  removePreferredTeam,
  runOptimizer,
  runProjections,
  savePreferences,
  syncBootstrap,
  syncFixtures,
  syncPlayerSummaries,
  syncTeam,
} from "../lib/api";
import {
  AssistantChatResponse,
  AssistantContextResponse,
  AssistantConversationTurn,
  AssistantHealthResponse,
  ChipState,
  OptimizerLatestResponse,
  OptimizerPlanDetailResponse,
  PlannerPlayerRow,
  PlannerPlayersResponse,
  ProjectedSquadPlayer,
  ProjectedSquadResponse,
  ProjectionLatestResponse,
  TeamStateResponse,
} from "../lib/types";

const DEFAULT_ENTRY_ID = "7894001";

type PreferenceFormState = {
  max_hit: number;
  planning_horizon_gws: number;
  allow_chip_usage: boolean;
  allow_hits: boolean;
  notes: string;
};

type LongRunningAction = "sync" | "projections" | "optimizer" | null;
type ActiveTab = "my-team" | "suggested-team" | "planner";

type ProjectionLookup = Record<
  number,
  {
    projected_points_next_1: number | null;
    projected_points_next_3: number | null;
    projected_points_next_5: number | null;
    confidence_label: string | null;
    availability_flag: string | null;
  }
>;

const DEFAULT_FORM_STATE: PreferenceFormState = {
  max_hit: 4,
  planning_horizon_gws: 3,
  allow_chip_usage: true,
  allow_hits: true,
  notes: "",
};

function formatChipLabel(chip: string | null | undefined): string {
  if (!chip || chip === "none") {
    return "No Chip";
  }
  if (chip === "3xc") {
    return "Triple Captain";
  }
  if (chip === "bboost") {
    return "Bench Boost";
  }
  if (chip === "freehit" || chip === "free_hit") {
    return "Free Hit";
  }
  if (chip === "wildcard") {
    return "Wildcard";
  }
  return chip.replace(/_/g, " ");
}

function formatProjection(value: number | null): string {
  return value === null ? "--" : value.toFixed(1);
}

function formatBank(value: number | null): string {
  if (value === null) {
    return "N/A";
  }
  return `£${(value / 10).toFixed(1)}m`;
}

function formatTimestamp(value: string | null): string {
  if (!value) {
    return "N/A";
  }
  return value.replace("T", " ").replace(/\.\d+/, "").replace("Z", " UTC");
}

function formatChipHistoryLabel(chip: ChipState): string {
  const label = formatChipLabel(chip.chip_name);
  return chip.event ? `${label} · GW${chip.event}` : label;
}

function sanitizeUiText(value: string | null | undefined): string {
  if (!value) {
    return "";
  }
  return value
    .replace(/\*\*/g, "")
    .replace(/\s+/g, " ")
    .replace(/baseline squad resumes/gi, "your original squad returns next gameweek")
    .replace(/what-if temporary/gi, "temporary scenario")
    .replace(/horizon score[^.]*\.?/gi, "")
    .trim();
}

function currentActionLabel(activeAction: LongRunningAction): string | null {
  if (activeAction === "sync") {
    return "Squad sync in progress";
  }
  if (activeAction === "projections") {
    return "Projections updating";
  }
  if (activeAction === "optimizer") {
    return "Recommendation engine running";
  }
  return null;
}

function getProjectionKey(
  planningHorizon: number,
): "projected_points_next_1" | "projected_points_next_3" | "projected_points_next_5" {
  if (planningHorizon === 1) {
    return "projected_points_next_1";
  }
  if (planningHorizon === 5) {
    return "projected_points_next_5";
  }
  return "projected_points_next_3";
}

function getProjectionLabel(planningHorizon: number): string {
  if (planningHorizon === 1) {
    return "N1";
  }
  if (planningHorizon === 5) {
    return "N5";
  }
  return "N3";
}

function buildPitchPlayers(
  players: Array<{
    player_id: number;
    player_name?: string;
    web_name?: string | null;
    team_short_name?: string | null;
    club?: string | null;
    position?: string | null;
    photo_url?: string | null;
    player_age?: number | null;
    is_captain?: boolean | null;
    is_vice_captain?: boolean | null;
    current_price?: number | null;
    projected_points_next_1?: number | null;
    projected_points_next_3?: number | null;
    projected_points_next_5?: number | null;
  }>,
  planningHorizon: number,
  transferStateLookup?: Map<number, "in" | "out">,
): PitchPlayer[] {
  const projectionKey = getProjectionKey(planningHorizon);
  const projectionLabel = getProjectionLabel(planningHorizon);

  return players.map((player) => ({
    id: player.player_id,
    key: `${player.player_id}-${player.position ?? "UNK"}`,
    playerName: player.web_name ?? player.player_name ?? `Player ${player.player_id}`,
    clubShortName: player.team_short_name ?? player.club ?? "UNK",
    position: normalizePitchPosition(player.position),
    photoUrl: player.photo_url ?? null,
    projection: `${projectionLabel} ${formatProjection(player[projectionKey] ?? null)}`,
    captainLabel: player.is_captain ? "C" : player.is_vice_captain ? "VC" : null,
    transferState: transferStateLookup?.get(player.player_id) ?? null,
  }));
}

function summarizePitchLineup(starters: PitchPlayer[], bench: PitchPlayer[]) {
  const starterCounts = starters.reduce<Record<string, number>>((counts, player) => {
    counts[player.position] = (counts[player.position] ?? 0) + 1;
    return counts;
  }, {});

  return {
    starters: {
      total: starters.length,
      gk: starterCounts.GK ?? 0,
      def: starterCounts.DEF ?? 0,
      mid: starterCounts.MID ?? 0,
      fwd: starterCounts.FWD ?? 0,
      unk: starterCounts.UNK ?? 0,
    },
    benchCount: bench.length,
  };
}

function splitCurrentSquadForPitch(
  players: Array<ProjectedSquadPlayer | TeamStateResponse["current_squad"][number]>,
): {
  starters: Array<ProjectedSquadPlayer | TeamStateResponse["current_squad"][number]>;
  bench: Array<ProjectedSquadPlayer | TeamStateResponse["current_squad"][number]>;
} {
  const starters = players.filter((player) => (player.multiplier ?? 0) > 0);
  const bench = players.filter((player) => (player.multiplier ?? 0) === 0);

  if (starters.length === 11 && bench.length === 4) {
    return { starters, bench };
  }

  return {
    starters: players.slice(0, 11),
    bench: players.slice(11),
  };
}

export default function HomePage() {
  const [entryId, setEntryId] = useState(DEFAULT_ENTRY_ID);
  const [activeTab, setActiveTab] = useState<ActiveTab>("my-team");
  const [isSyncing, setIsSyncing] = useState(false);
  const [isSavingPreferences, setIsSavingPreferences] = useState(false);
  const [isRunningProjections, setIsRunningProjections] = useState(false);
  const [isOptimizing, setIsOptimizing] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [statusKind, setStatusKind] = useState<"success" | "error" | null>(null);
  const [teamState, setTeamState] = useState<TeamStateResponse | null>(null);
  const [projectedSquad, setProjectedSquad] = useState<ProjectedSquadResponse | null>(null);
  const [optimizerRun, setOptimizerRun] = useState<OptimizerLatestResponse | null>(null);
  const [selectedPlanId, setSelectedPlanId] = useState<number | null>(null);
  const [selectedPlanDetail, setSelectedPlanDetail] = useState<OptimizerPlanDetailResponse | null>(null);
  const [projectionLookup, setProjectionLookup] = useState<ProjectionLookup>({});
  const [preferenceForm, setPreferenceForm] = useState<PreferenceFormState>(DEFAULT_FORM_STATE);
  const [plannerData, setPlannerData] = useState<PlannerPlayersResponse | null>(null);
  const [plannerPositionTab, setPlannerPositionTab] = useState<PlannerPositionTab>("midfielders");
  const [plannerSortKey, setPlannerSortKey] = useState<PlannerSortKey>("projected_points_next_3");
  const [plannerSearchTerm, setPlannerSearchTerm] = useState("");
  const [plannerClubFilter, setPlannerClubFilter] = useState("");
  const [plannerAvailabilityFilter, setPlannerAvailabilityFilter] = useState("");
  const [shortlistedPlayerIds, setShortlistedPlayerIds] = useState<number[]>([]);
  const [assistantContext, setAssistantContext] = useState<AssistantContextResponse | null>(null);
  const [assistantHealth, setAssistantHealth] = useState<AssistantHealthResponse | null>(null);
  const [assistantHistory, setAssistantHistory] = useState<AssistantConversationTurn[]>([]);
  const [assistantInput, setAssistantInput] = useState("");
  const [assistantResponse, setAssistantResponse] = useState<AssistantChatResponse | null>(null);
  const [isAssistantLoading, setIsAssistantLoading] = useState(false);
  const [activeAction, setActiveAction] = useState<LongRunningAction>(null);
  const [actionStep, setActionStep] = useState<string | null>(null);
  const [actionStartedAtMs, setActionStartedAtMs] = useState<number | null>(null);
  const [actionElapsedSeconds, setActionElapsedSeconds] = useState(0);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [selectedPlayerId, setSelectedPlayerId] = useState<number | null>(null);
  const [projectionSummary, setProjectionSummary] = useState<string | null>(null);
  const [optimizerSummary, setOptimizerSummary] = useState<string | null>(null);
  const [temporaryScenarioResponse, setTemporaryScenarioResponse] = useState<AssistantChatResponse | null>(null);

  useEffect(() => {
    if (activeAction === null || actionStartedAtMs === null) {
      return;
    }
    const timer = window.setInterval(() => {
      setActionElapsedSeconds(Math.floor((Date.now() - actionStartedAtMs) / 1000));
    }, 500);
    return () => window.clearInterval(timer);
  }, [activeAction, actionStartedAtMs]);

  function startAction(kind: Exclude<LongRunningAction, null>, initialStep: string) {
    setActiveAction(kind);
    setActionStep(initialStep);
    setActionStartedAtMs(Date.now());
    setActionElapsedSeconds(0);
  }

  function finishAction() {
    setActiveAction(null);
    setActionStep(null);
    setActionStartedAtMs(null);
  }

  function hydratePreferenceForm(nextState: TeamStateResponse) {
    setPreferenceForm({
      max_hit: nextState.preferences.max_hit,
      planning_horizon_gws: nextState.preferences.planning_horizon_gws,
      allow_chip_usage: nextState.preferences.allow_chip_usage,
      allow_hits: nextState.preferences.allow_hits,
      notes: nextState.preferences.notes ?? "",
    });
  }

  async function loadPlanDetail(planId: number) {
    const detail = await fetchOptimizerPlan(planId);
    const playerIds = Array.from(
      new Set([
        ...detail.starting_xi.map((item) => item.player_id),
        ...detail.bench.map((item) => item.player_id),
        ...detail.transfers.map((item) => item.player_id),
        ...detail.transfers.map((item) => item.related_player_id).filter((value): value is number => value !== null),
      ]),
    );

    const projections = await Promise.allSettled(playerIds.map((playerId) => fetchPlayerProjection(playerId)));
    const nextLookup: ProjectionLookup = {};
    projections.forEach((result) => {
      if (result.status === "fulfilled") {
        nextLookup[result.value.player.player_id] = {
          projected_points_next_1: result.value.projection.projected_points_next_1,
          projected_points_next_3: result.value.projection.projected_points_next_3,
          projected_points_next_5: result.value.projection.projected_points_next_5,
          confidence_label: result.value.projection.confidence_label,
          availability_flag: result.value.projection.availability_flag,
        };
      }
    });

    setSelectedPlanId(planId);
    setSelectedPlanDetail(detail);
    setProjectionLookup(nextLookup);
  }

  async function loadProjectionState(activeEntryId: string) {
    try {
      const [latest, squad, planner] = await Promise.all([
        fetchLatestProjections(),
        fetchProjectedSquad(activeEntryId),
        fetchPlannerPlayers(activeEntryId),
      ]);
      setProjectedSquad(squad);
      setPlannerData(planner);
      setProjectionSummary(
        `Projection studio ready · run #${latest.projection_run.run_id} · source event ${
          latest.projection_run.source_event ?? "unknown"
        }`,
      );
    } catch {
      setProjectedSquad(null);
      setPlannerData(null);
      setProjectionSummary("Projection studio not ready yet.");
    }
  }

  async function loadOptimizerState(activeEntryId: string) {
    try {
      const latest = await fetchLatestOptimizer(activeEntryId);
      setOptimizerRun(latest);
      if (latest.optimizer_run.plans.length > 0) {
        const bestPlan = latest.optimizer_run.plans[0];
        await loadPlanDetail(bestPlan.plan_id);
        setOptimizerSummary(
          `Recommendation engine ready · run #${latest.optimizer_run.optimizer_run_id} · ${latest.optimizer_run.plans.length} ranked plans`,
        );
      } else {
        setSelectedPlanId(null);
        setSelectedPlanDetail(null);
        setProjectionLookup({});
        setOptimizerSummary("Recommendation engine has not been run yet.");
      }
    } catch {
      setOptimizerRun(null);
      setSelectedPlanId(null);
      setSelectedPlanDetail(null);
      setProjectionLookup({});
      setOptimizerSummary("Recommendation engine has not been run yet.");
    }
  }

  async function refreshTeamState(activeEntryId: string) {
    const nextState = await fetchTeamState(activeEntryId);
    setTeamState(nextState);
    hydratePreferenceForm(nextState);

    try {
      const optimizerInput = await fetchOptimizerInput(activeEntryId);
      setOptimizerSummary(
        `Optimizer input ready with ${optimizerInput.synced_team_state.current_squad.length} players over ${optimizerInput.planning_horizon_gws} GW`,
      );
    } catch {
      setOptimizerSummary(null);
    }

    await loadProjectionState(activeEntryId);
    await loadOptimizerState(activeEntryId);
    try {
      setAssistantContext(await fetchAssistantContext(activeEntryId));
    } catch (error) {
      setAssistantContext({
        assistant_available: false,
        disabled_reason: error instanceof Error ? error.message : "Assistant context could not be loaded.",
        team_state: null,
        preferences: null,
        projection_profile: null,
        latest_optimizer: null,
        latest_projection: null,
        context_issues: [],
      });
    }
    try {
      setAssistantHealth(await fetchAssistantHealth());
    } catch (error) {
      setAssistantHealth({
        assistant_available: false,
        openai_configured: false,
        model: null,
        tooling_ready: false,
        last_disabled_reason: error instanceof Error ? error.message : "Assistant health check failed.",
        supported_modes: [],
      });
    }
  }

  async function refreshAssistantContext(activeEntryId: string) {
    try {
      setAssistantContext(await fetchAssistantContext(activeEntryId));
    } catch (error) {
      setAssistantContext({
        assistant_available: false,
        disabled_reason: error instanceof Error ? error.message : "Assistant context could not be loaded.",
        team_state: null,
        preferences: null,
        projection_profile: null,
        latest_optimizer: null,
        latest_projection: null,
        context_issues: [],
      });
    }
    try {
      setAssistantHealth(await fetchAssistantHealth());
    } catch (error) {
      setAssistantHealth({
        assistant_available: false,
        openai_configured: false,
        model: null,
        tooling_ready: false,
        last_disabled_reason: error instanceof Error ? error.message : "Assistant health check failed.",
        supported_modes: [],
      });
    }
  }

  async function rerunOptimizerForStrategyChange(activeEntryId: string): Promise<boolean> {
    try {
      setTemporaryScenarioResponse(null);
      const latest = await runOptimizer(activeEntryId);
      setOptimizerRun(latest);
      if (latest.optimizer_run.plans.length > 0) {
        await loadPlanDetail(latest.optimizer_run.plans[0].plan_id);
      } else {
        setSelectedPlanId(null);
        setSelectedPlanDetail(null);
        setProjectionLookup({});
      }
      return true;
    } catch {
      return false;
    }
  }

  useEffect(() => {
    void refreshAssistantContext(entryId.trim());
  }, [entryId]);

  async function handleSync() {
    setIsSyncing(true);
    setStatusKind(null);
      setStatusMessage("Preparing a fresh squad sync...");
    startAction("sync", "Preparing full sync...");

    try {
      const trimmedEntryId = entryId.trim();
      const startedAt = Date.now();
      setActionStep("Step 1/4: Syncing bootstrap static data...");
      await syncBootstrap();
      setActionStep("Step 2/4: Syncing fixtures...");
      await syncFixtures();
      setActionStep("Step 3/4: Syncing player summaries. First run can take a while.");
      await syncPlayerSummaries();
      setActionStep("Step 4/4: Syncing team entry history and picks...");
      const syncResult = await syncTeam(trimmedEntryId);
      setActionStep("Loading refreshed team state...");
      setTemporaryScenarioResponse(null);
      await refreshTeamState(trimmedEntryId);
      const elapsedSeconds = Math.floor((Date.now() - startedAt) / 1000);
      setStatusKind("success");
      setStatusMessage(
        `Sync completed for entry ${syncResult.entry_id} in ${elapsedSeconds}s. Latest event: ${
          syncResult.latest_event ?? "unknown"
        }.`,
      );
    } catch (error) {
      setStatusKind("error");
      setStatusMessage(error instanceof Error ? error.message : "Sync failed.");
    } finally {
      setIsSyncing(false);
      finishAction();
    }
  }

  async function handleSavePreferences() {
    setIsSavingPreferences(true);
    setStatusKind(null);
    setStatusMessage("Saving preferences...");

    try {
      const trimmedEntryId = entryId.trim();
      await savePreferences(trimmedEntryId, {
        max_hit: preferenceForm.max_hit,
        planning_horizon_gws: preferenceForm.planning_horizon_gws,
        allow_chip_usage: preferenceForm.allow_chip_usage,
        allow_hits: preferenceForm.allow_hits,
        notes: preferenceForm.notes.trim() || null,
      });
      const optimizerRefreshed = await rerunOptimizerForStrategyChange(trimmedEntryId);
      await refreshTeamState(trimmedEntryId);
      setStatusKind("success");
      setStatusMessage(
        optimizerRefreshed ? "Strategy settings updated and recommendations refreshed." : "Strategy settings updated.",
      );
    } catch (error) {
      setStatusKind("error");
      setStatusMessage(error instanceof Error ? error.message : "Saving preferences failed.");
    } finally {
      setIsSavingPreferences(false);
    }
  }

  async function handleRunProjections() {
    setIsRunningProjections(true);
    setStatusKind(null);
    setStatusMessage("Building fresh projections from local data...");
    startAction("projections", "Building feature snapshots from local SQLite data...");

    try {
      const trimmedEntryId = entryId.trim();
      setActionStep("Scoring every player and storing the latest projection run...");
      const run = await runProjections();
      setActionStep("Loading the projected squad view...");
      await loadProjectionState(trimmedEntryId);
      setStatusKind("success");
      setStatusMessage(
        `Projection run ${run.run_id} stored with ${run.projection_count} player projections for horizons ${run.projection_horizons_available.join(
          ", ",
        )}.`,
      );
    } catch (error) {
      setStatusKind("error");
      setStatusMessage(error instanceof Error ? error.message : "Projection run failed.");
    } finally {
      setIsRunningProjections(false);
      finishAction();
    }
  }

  async function handleRunOptimizer() {
    setIsOptimizing(true);
    setStatusKind(null);
    setStatusMessage("Generating this week's premium recommendation set...");
    startAction("optimizer", "Loading team state, projections, and saved constraints...");

    try {
      const trimmedEntryId = entryId.trim();
      setActionStep("Enumerating transfer, captaincy, and chip scenarios...");
      const latest = await runOptimizer(trimmedEntryId);
      setOptimizerRun(latest);
      setActionStep("Loading the top ranked plans...");
      await loadOptimizerState(trimmedEntryId);
      const bestPlan = latest.optimizer_run.plans[0];
      setStatusKind("success");
      setStatusMessage(
        bestPlan
          ? `Optimizer completed. Best plan gain: ${bestPlan.projected_gain_vs_current.toFixed(2)} points.`
          : "Optimizer completed but no valid plans were produced.",
      );
      setActiveTab("suggested-team");
    } catch (error) {
      setStatusKind("error");
      setStatusMessage(error instanceof Error ? error.message : "Optimizer run failed.");
    } finally {
      setIsOptimizing(false);
      finishAction();
    }
  }

  async function mutatePlayerConstraint(
    action: "exclude" | "removeExclude" | "lock" | "removeLock",
    playerId: number,
  ) {
    setStatusKind(null);
    setStatusMessage("Updating player constraints...");

    try {
      const trimmedEntryId = entryId.trim();
      if (action === "exclude") {
        await excludePlayer(trimmedEntryId, playerId);
      } else if (action === "removeExclude") {
        await removeExcludedPlayer(trimmedEntryId, playerId);
      } else if (action === "lock") {
        await lockPlayer(trimmedEntryId, playerId);
      } else {
        await removeLockedPlayer(trimmedEntryId, playerId);
      }
      const optimizerRefreshed = await rerunOptimizerForStrategyChange(trimmedEntryId);
      await refreshTeamState(trimmedEntryId);
      setStatusKind("success");
      setStatusMessage(
        optimizerRefreshed ? "Player strategy updated and recommendations refreshed." : "Player strategy updated.",
      );
    } catch (error) {
      setStatusKind("error");
      setStatusMessage(error instanceof Error ? error.message : "Player constraint update failed.");
    }
  }

  async function mutateTeamConstraint(
    action: "prefer" | "removePrefer" | "ban" | "removeBan",
    teamId: number,
  ) {
    setStatusKind(null);
    setStatusMessage("Updating club preferences...");

    try {
      const trimmedEntryId = entryId.trim();
      if (action === "prefer") {
        await preferTeam(trimmedEntryId, teamId);
      } else if (action === "removePrefer") {
        await removePreferredTeam(trimmedEntryId, teamId);
      } else if (action === "ban") {
        await banTeam(trimmedEntryId, teamId);
      } else {
        await removeBannedTeam(trimmedEntryId, teamId);
      }
      const optimizerRefreshed = await rerunOptimizerForStrategyChange(trimmedEntryId);
      await refreshTeamState(trimmedEntryId);
      setStatusKind("success");
      setStatusMessage(
        optimizerRefreshed ? "Club strategy updated and recommendations refreshed." : "Club strategy updated.",
      );
    } catch (error) {
      setStatusKind("error");
      setStatusMessage(error instanceof Error ? error.message : "Club preference update failed.");
    }
  }

  async function handleAssistantSend(promptOverride?: string) {
    const nextMessage = (promptOverride ?? assistantInput).trim();
    if (!nextMessage) {
      return;
    }

    setIsAssistantLoading(true);
    setStatusKind(null);
    setStatusMessage("Assistant is processing your request...");

    const nextHistory: AssistantConversationTurn[] = [...assistantHistory, { role: "user", content: nextMessage }];
    setAssistantHistory(nextHistory);
    setAssistantInput("");

    try {
      const response = await chatWithAssistant(entryId.trim(), {
        message: nextMessage,
        selected_plan_id: selectedPlanId,
        conversation_history: nextHistory.slice(-10),
      });
      const cleanedMessage = sanitizeUiText(response.message);
      setAssistantResponse(response);
      setAssistantHistory((current) => [...current, { role: "assistant", content: cleanedMessage }]);
      if (response.temporary_changes && response.scenario_optimizer) {
        setTemporaryScenarioResponse(response);
        setSelectedPlanId(response.updated_top_recommendation?.plan_id ?? null);
      } else {
        setTemporaryScenarioResponse(null);
      }
      if (response.changes_saved || response.preferences_changed || response.reran_optimizer || response.reran_projections) {
        await refreshTeamState(entryId.trim());
      } else {
        await refreshAssistantContext(entryId.trim());
      }
      setStatusKind("success");
      setStatusMessage(cleanedMessage || "Assistant update ready.");
    } catch (error) {
      setStatusKind("error");
      setStatusMessage(error instanceof Error ? error.message : "Assistant request failed.");
    } finally {
      setIsAssistantLoading(false);
    }
  }

  const uniqueTeams = useMemo(
    () =>
      Array.from(
        new Map(
          (plannerData?.players ?? teamState?.current_squad ?? [])
            .filter((player) => player.team_id !== null)
            .map((player) => [
              player.team_id as number,
              (() => {
                const fallbackClub = "club" in player ? player.club : null;
                return {
                  team_id: player.team_id as number,
                  team_name: player.team_name ?? fallbackClub ?? `Team ${player.team_id}`,
                  team_short_name: player.team_short_name ?? fallbackClub ?? `Team ${player.team_id}`,
                };
              })(),
            ]),
        ).values(),
      ).sort((left, right) => left.team_name.localeCompare(right.team_name)),
    [plannerData, teamState],
  );

  const displayedOptimizerRun = temporaryScenarioResponse?.scenario_optimizer ?? optimizerRun;
  const displayedPlanDetail = temporaryScenarioResponse?.scenario_plan_detail ?? selectedPlanDetail;

  const selectedPlan =
    displayedOptimizerRun?.optimizer_run.plans.find((plan) => plan.plan_id === selectedPlanId) ??
    displayedOptimizerRun?.optimizer_run.plans[0] ??
    null;

  const activeProjectionHorizon = teamState?.preferences.planning_horizon_gws ?? preferenceForm.planning_horizon_gws;

  const currentPitchSource: Array<ProjectedSquadPlayer | TeamStateResponse["current_squad"][number]> =
    projectedSquad?.current_squad ?? teamState?.current_squad ?? [];
  const currentPitchSplit = splitCurrentSquadForPitch(currentPitchSource);
  const currentPitchStarters = buildPitchPlayers(currentPitchSplit.starters, activeProjectionHorizon);
  const currentPitchBench = buildPitchPlayers(currentPitchSplit.bench, activeProjectionHorizon);

  const transferredInEntriesSource = displayedPlanDetail?.transfers ?? [];
  const transferredInLookupResolved = new Map<number, "in" | "out">(
    transferredInEntriesSource.filter((move) => move.direction === "in").map((move) => [move.player_id, "in"]),
  );

  const recommendedStarters = displayedPlanDetail
    ? buildPitchPlayers(
        displayedPlanDetail.starting_xi.map((item) => ({
          player_id: item.player_id,
          player_name: item.player_name,
          team_short_name: item.team_short_name ?? item.team_name,
          position: item.position,
          photo_url: item.player_photo_url ?? null,
          is_captain: displayedPlanDetail.captain_player_id === item.player_id,
          is_vice_captain: displayedPlanDetail.vice_captain_player_id === item.player_id,
          projected_points_next_1: projectionLookup[item.player_id]?.projected_points_next_1 ?? null,
          projected_points_next_3: projectionLookup[item.player_id]?.projected_points_next_3 ?? null,
          projected_points_next_5: projectionLookup[item.player_id]?.projected_points_next_5 ?? null,
        })),
        activeProjectionHorizon,
        transferredInLookupResolved,
      )
    : [];
  const recommendedBench = displayedPlanDetail
    ? buildPitchPlayers(
        displayedPlanDetail.bench.map((item) => ({
          player_id: item.player_id,
          player_name: item.player_name,
          team_short_name: item.team_short_name ?? item.team_name,
          position: item.position,
          photo_url: item.player_photo_url ?? null,
          projected_points_next_1: projectionLookup[item.player_id]?.projected_points_next_1 ?? null,
          projected_points_next_3: projectionLookup[item.player_id]?.projected_points_next_3 ?? null,
          projected_points_next_5: projectionLookup[item.player_id]?.projected_points_next_5 ?? null,
        })),
        activeProjectionHorizon,
      )
    : [];

  useEffect(() => {
    if (process.env.NODE_ENV === "production" || !teamState) {
      return;
    }

    console.debug("[Pitch Validation] current lineup", summarizePitchLineup(currentPitchStarters, currentPitchBench));
  }, [currentPitchBench, currentPitchStarters, teamState]);

  useEffect(() => {
    if (process.env.NODE_ENV === "production" || !displayedPlanDetail) {
      return;
    }

    console.debug("[Pitch Validation] recommended lineup", summarizePitchLineup(recommendedStarters, recommendedBench));
  }, [displayedPlanDetail, recommendedBench, recommendedStarters]);

  const selectedCurrentPlayer = useMemo(() => {
    if (!selectedPlayerId || !teamState) {
      return null;
    }
    const current = teamState.current_squad.find((player) => player.player_id === selectedPlayerId);
    if (!current) {
      return null;
    }
    const projected = projectedSquad?.current_squad.find((player) => player.player_id === selectedPlayerId);
    return {
      playerId: current.player_id,
      name: current.full_name ?? current.web_name ?? current.player_name,
      club: current.team_name ?? current.club ?? "Unknown club",
      position: current.position ?? "Unknown",
      price:
        current.current_price !== null && current.current_price !== undefined
          ? `£${(current.current_price / 10).toFixed(1)}m`
          : "Price unavailable",
      photoUrl: current.photo_url ?? null,
      projectionNext1: formatProjection(projected?.projected_points_next_1 ?? null),
      projectionNext3: formatProjection(projected?.projected_points_next_3 ?? null),
      projectionNext5: formatProjection(projected?.projected_points_next_5 ?? null),
      status: current.status ?? "unknown",
      availability: projected?.availability_flag ?? current.status ?? "unknown",
      captainLabel: current.is_captain ? "Captain" : current.is_vice_captain ? "Vice-captain" : null,
      excluded: teamState.preferences.excluded_player_ids.includes(current.player_id),
      locked: teamState.preferences.locked_player_ids.includes(current.player_id),
    };
  }, [projectedSquad, selectedPlayerId, teamState]);

  const myTeamSummaryItems = teamState
    ? [
        { label: "Bank", value: formatBank(teamState.bank) },
        { label: "Planning Horizon", value: `${teamState.preferences.planning_horizon_gws} GW` },
        { label: "Max Hit", value: String(teamState.preferences.max_hit) },
        { label: "Free Transfers", value: teamState.free_transfers === null ? "N/A" : String(teamState.free_transfers) },
      ]
    : [];

  const chipSections = teamState
    ? [
        {
          label: "Active This Week",
          emptyLabel: "No active chip",
          chips: teamState.active_chip ? [{ label: formatChipLabel(teamState.active_chip), tone: "active" as const }] : [],
        },
        {
          label: "Remaining Chips",
          emptyLabel: "No chips left",
          chips: teamState.remaining_chips.map((chip) => ({ label: formatChipLabel(chip), tone: "remaining" as const })),
        },
        {
          label: "Used Chips",
          emptyLabel: "No chips used yet",
          chips: teamState.used_chip_history.map((chip) => ({ label: formatChipHistoryLabel(chip), tone: "used" as const })),
        },
      ]
    : [];

  const plannerNotes = [projectionSummary, optimizerSummary].filter((value): value is string => Boolean(value));

  const lastUpdatedText = teamState?.last_synced_at ? formatTimestamp(teamState.last_synced_at) : "Awaiting first squad sync";

  function toggleShortlist(playerId: number) {
    setShortlistedPlayerIds((current) =>
      current.includes(playerId) ? current.filter((value) => value !== playerId) : [...current, playerId],
    );
  }

  function launchAssistantPrompt(prompt: string) {
    setAssistantOpen(true);
    setAssistantInput(prompt);
    void handleAssistantSend(prompt);
  }

  function handleAskAssistantAboutPlayer(player: PlannerPlayerRow) {
    launchAssistantPrompt(
      `Should I consider ${player.web_name} for next week? Use my current projections and explain the pros and cons.`,
    );
  }

  function handleBuildScenarioFromShortlist() {
    const selectedPlayers = (plannerData?.players ?? []).filter((player) => shortlistedPlayerIds.includes(player.player_id));
    if (!selectedPlayers.length) {
      return;
    }
    launchAssistantPrompt(
      `Build a temporary scenario around these shortlisted players: ${selectedPlayers
        .map((player) => player.web_name)
        .join(", ")}. Explain who fits best and what constraints I should apply.`,
    );
  }

  function handleCompareShortlist() {
    const selectedPlayers = (plannerData?.players ?? []).filter((player) => shortlistedPlayerIds.includes(player.player_id));
    if (!selectedPlayers.length) {
      return;
    }
    launchAssistantPrompt(
      `Compare these shortlisted players for my team and current horizon: ${selectedPlayers
        .map((player) => player.web_name)
        .join(", ")}.`,
    );
  }

  return (
    <main className="page-shell app-shell">
      <AppBar
        entryId={entryId}
        entryName={teamState?.entry_name ?? null}
        managerName={teamState?.manager_name ?? null}
        onEntryIdChange={setEntryId}
        onSync={handleSync}
        onRunProjections={handleRunProjections}
        onOptimize={handleRunOptimizer}
        onOpenSettings={() => setSettingsOpen(true)}
        onOpenAssistant={() => setAssistantOpen(true)}
        isSyncing={isSyncing}
        isRunningProjections={isRunningProjections}
        isOptimizing={isOptimizing}
        elapsedSeconds={actionElapsedSeconds}
        lastUpdatedText={lastUpdatedText}
      />

      <TabNav activeTab={activeTab} onChange={setActiveTab} />

      <StatusBanner kind={statusKind} message={statusMessage} />

      {activeAction && actionStep ? (
        <LoadingState
          label={currentActionLabel(activeAction) ?? "Working"}
          step={actionStep}
          elapsedSeconds={actionElapsedSeconds}
          hint={
            activeAction === "sync"
              ? "Player summaries are the slowest part on the first run. Repeat syncs should be faster."
              : null
          }
        />
      ) : null}

      {!teamState ? (
        <section className="panel empty-panel">
          <div className="empty-state">
            Sync team <strong>{DEFAULT_ENTRY_ID}</strong> to unlock your squad stage, player portraits, projections, and weekly recommendations.
          </div>
        </section>
      ) : (
        <>
          {activeTab === "my-team" ? (
            <section className="tab-panel">
              <SummaryStrip items={myTeamSummaryItems} chipSections={chipSections} />
              <PitchView
                title="Pick Team"
                subtitle="Your current fantasy club on a premium matchday pitch."
                starters={currentPitchStarters}
                bench={currentPitchBench}
                onSelectPlayer={setSelectedPlayerId}
                selectedPlayerId={selectedPlayerId}
              />
            </section>
          ) : null}

          {activeTab === "suggested-team" ? (
            <section className="tab-panel suggested-layout">
              {temporaryScenarioResponse?.temporary_changes ? (
                <section className="panel scenario-banner">
                  <div>
                    <span className="eyebrow">Temporary Scenario</span>
                    <strong>Viewing a what-if preview based on the assistant.</strong>
                  </div>
                  <div className="scenario-banner__actions">
                    <button type="button" className="secondary-button" onClick={() => setTemporaryScenarioResponse(null)}>
                      Dismiss Scenario
                    </button>
                    {temporaryScenarioResponse.persistable_actions.length ? (
                      <button
                        type="button"
                        className="primary-button"
                        onClick={async () => {
                          setIsAssistantLoading(true);
                          try {
                            const response = await chatWithAssistant(entryId.trim(), {
                              message: "Save/apply this scenario",
                              selected_plan_id: selectedPlanId,
                              persist_preview: true,
                              preview_actions: temporaryScenarioResponse.persistable_actions,
                              conversation_history: assistantHistory.slice(-10),
                            });
                            setAssistantResponse(response);
                            setTemporaryScenarioResponse(null);
                            await refreshTeamState(entryId.trim());
                            setStatusKind("success");
                            setStatusMessage(sanitizeUiText(response.message));
                          } catch (error) {
                            setStatusKind("error");
                            setStatusMessage(error instanceof Error ? error.message : "Saving scenario failed.");
                          } finally {
                            setIsAssistantLoading(false);
                          }
                        }}
                      >
                        Save This Setup
                      </button>
                    ) : null}
                  </div>
                </section>
              ) : null}
              <RecommendationSummary
                plan={selectedPlan}
                detail={displayedPlanDetail}
                chipLabel={formatChipLabel(selectedPlan?.chip_used)}
              />
              <PlanSelector
                plans={displayedOptimizerRun?.optimizer_run.plans ?? []}
                selectedPlanId={selectedPlanId}
                onSelect={temporaryScenarioResponse?.temporary_changes ? async () => {} : loadPlanDetail}
                formatChipLabel={formatChipLabel}
              />
              <PitchView
                title="Recommended XI"
                subtitle={
                  displayedPlanDetail
                    ? displayedPlanDetail.chip_used !== "none"
                      ? `Recommended chip: ${formatChipLabel(displayedPlanDetail.chip_used)}`
                      : "Best projected setup for this week"
                    : "Run the optimizer to generate a premium suggested lineup."
                }
                starters={recommendedStarters}
                bench={recommendedBench}
                emptyMessage="No recommended lineup yet."
              />
              <TransferComparison
                planDetail={displayedPlanDetail}
                projectionLookup={projectionLookup}
                formatChipLabel={formatChipLabel}
              />
            </section>
          ) : null}

          {activeTab === "planner" ? (
            <section className="tab-panel planner-layout">
              <div className="planner-meta-grid">
                <article className="panel planner-meta-card">
                  <span className="eyebrow">Projection Studio</span>
                  <strong>{projectionSummary ?? "Not run yet"}</strong>
                </article>
                <article className="panel planner-meta-card">
                  <span className="eyebrow">Recommendation Engine</span>
                  <strong>{optimizerSummary ?? "Not run yet"}</strong>
                </article>
                <article className="panel planner-meta-card">
                  <span className="eyebrow">Chip History</span>
                  <strong>
                    {teamState.used_chip_history.length
                      ? teamState.used_chip_history.map((chip) => formatChipHistoryLabel(chip)).join(", ")
                      : "No used chips synced yet"}
                  </strong>
                </article>
              </div>

              <ProjectedSquadBoard
                players={plannerData?.players ?? []}
                activePositionTab={plannerPositionTab}
                onPositionTabChange={setPlannerPositionTab}
                searchTerm={plannerSearchTerm}
                onSearchTermChange={setPlannerSearchTerm}
                clubFilter={plannerClubFilter}
                onClubFilterChange={setPlannerClubFilter}
                availabilityFilter={plannerAvailabilityFilter}
                onAvailabilityFilterChange={setPlannerAvailabilityFilter}
                sortKey={plannerSortKey}
                onSortChange={setPlannerSortKey}
                shortlistedPlayerIds={shortlistedPlayerIds}
                onToggleShortlist={toggleShortlist}
                onToggleExclude={(playerId, excluded) =>
                  void mutatePlayerConstraint(excluded ? "removeExclude" : "exclude", playerId)
                }
                onToggleLock={(playerId, locked) =>
                  void mutatePlayerConstraint(locked ? "removeLock" : "lock", playerId)
                }
                onAskAssistant={handleAskAssistantAboutPlayer}
                onBuildScenario={handleBuildScenarioFromShortlist}
                onCompareShortlist={handleCompareShortlist}
              />

              {plannerNotes.length ? (
                <section className="panel planner-notes">
                  <div className="section-heading compact-heading">
                    <div>
                      <span className="eyebrow">Context</span>
                      <h2>Run metadata</h2>
                    </div>
                  </div>
                  <div className="planner-note-list">
                    {plannerNotes.map((note) => (
                      <p key={note}>{note}</p>
                    ))}
                  </div>
                </section>
              ) : null}
            </section>
          ) : null}
        </>
      )}

      <PlayerDetailPanel
        open={selectedCurrentPlayer !== null}
        player={selectedCurrentPlayer}
        onClose={() => setSelectedPlayerId(null)}
        onToggleExclude={(playerId, excluded) =>
          mutatePlayerConstraint(excluded ? "removeExclude" : "exclude", playerId)
        }
        onToggleLock={(playerId, locked) => mutatePlayerConstraint(locked ? "removeLock" : "lock", playerId)}
      />

      <StrategySettingsDrawer
        open={settingsOpen}
        teamState={teamState}
        preferenceForm={preferenceForm}
        onFormChange={setPreferenceForm}
        onSave={handleSavePreferences}
        isSaving={isSavingPreferences}
        onClose={() => setSettingsOpen(false)}
        onPlayerConstraint={mutatePlayerConstraint}
        onTeamConstraint={mutateTeamConstraint}
        uniqueTeams={uniqueTeams}
      />

      <AssistantDrawer
        open={assistantOpen}
        onClose={() => setAssistantOpen(false)}
        assistantContext={assistantContext}
        assistantHealth={assistantHealth}
        history={assistantHistory}
        input={assistantInput}
        onInputChange={setAssistantInput}
        onSend={() => handleAssistantSend()}
        onExampleClick={handleAssistantSend}
        isLoading={isAssistantLoading}
        latestResponse={assistantResponse}
      />
    </main>
  );
}
