export type SyncResponse = {
  sync_type: string;
  status: string;
  counts: Record<string, number>;
  synced_at: string;
  entry_id?: number | null;
  latest_event?: number | null;
};

export type SquadPlayer = {
  player_id: number;
  player_name: string;
  photo_code?: number | null;
  photo_url?: string | null;
  position: string | null;
  club: string | null;
  multiplier: number | null;
  is_captain: boolean | null;
  is_vice_captain: boolean | null;
  purchase_price: number | null;
  selling_price: number | null;
  current_price: number | null;
};

export type PreferencesResponse = {
  entry_id: number;
  max_hit: number;
  planning_horizon_gws: number;
  allow_chip_usage: boolean;
  allow_hits: boolean;
  notes: string | null;
  excluded_player_ids: number[];
  locked_player_ids: number[];
  preferred_team_ids: number[];
  banned_team_ids: number[];
  created_at: string | null;
  updated_at: string | null;
};

export type TeamStateSquadPlayer = SquadPlayer & {
  web_name: string;
  full_name: string | null;
  team_id: number | null;
  team_name: string | null;
  team_short_name: string | null;
  status: string | null;
  chance_of_playing_this_round: number | null;
  chance_of_playing_next_round: number | null;
  selected_by_percent: string | null;
};

export type ChipState = {
  chip_name: string;
  event: number;
  status: string | null;
  played_time: string | null;
  stop_event: number | null;
  season_half?: string | null;
};

export type CurrentTeamResponse = {
  entry_id: number;
  entry_name?: string | null;
  manager_name?: string | null;
  current_squad: SquadPlayer[];
  bank: number | null;
  free_transfers: number | null;
  chip_state: ChipState[];
  chip_history: ChipState[];
  used_chip_history: ChipState[];
  remaining_chips: string[];
  active_chip: string | null;
  last_synced_at: string | null;
};

export type TeamStateResponse = {
  entry_id: number;
  entry_name?: string | null;
  manager_name?: string | null;
  current_squad: TeamStateSquadPlayer[];
  bank: number | null;
  free_transfers: number | null;
  chip_state: ChipState[];
  chip_history: ChipState[];
  used_chip_history: ChipState[];
  remaining_chips: string[];
  active_chip: string | null;
  club_counts: Record<string, number>;
  position_counts: Record<string, number>;
  missing_data_flags: string[];
  last_synced_at: string | null;
  preferences: PreferencesResponse;
};

export type OptimizerInputResponse = {
  entry_id: number;
  synced_team_state: TeamStateResponse;
  constraints: {
    excluded_player_ids: number[];
    locked_player_ids: number[];
    preferred_team_ids: number[];
    banned_team_ids: number[];
    max_hit: number;
    allow_chip_usage: boolean;
    allow_hits: boolean;
    notes: string | null;
  };
  bank: number | null;
  free_transfers: number | null;
  chips: {
    remaining_chips: string[];
    chip_history: ChipState[];
    active_chip: string | null;
  };
  planning_horizon_gws: number;
};

export type BasePreferencesPayload = {
  max_hit: number;
  planning_horizon_gws: number;
  allow_chip_usage: boolean;
  allow_hits: boolean;
  notes: string | null;
};

export type ProjectionRun = {
  run_id: number;
  model_version: string;
  source_event: number | null;
  projection_horizons_available: number[];
  snapshot_count: number;
  projection_count: number;
  created_at: string;
  notes: string | null;
};

export type PlannerFixture = {
  event: number | null;
  opponent_team_short_name: string | null;
  is_home: boolean | null;
  difficulty: number | null;
  kickoff_time: string | null;
};

export type PlannerRecentHistory = {
  round: number | null;
  opponent_team_short_name: string | null;
  was_home: boolean | null;
  total_points: number | null;
  bonus: number | null;
};

export type TopProjectedPlayer = {
  player_id: number;
  web_name: string;
  photo_code?: number | null;
  photo_url?: string | null;
  team_name: string | null;
  team_short_name?: string | null;
  position: string | null;
  projected_points_next_1: number | null;
  projected_points_next_3: number | null;
  projected_points_next_5: number | null;
  confidence_label: string | null;
  availability_flag: string | null;
};

export type ProjectionLatestResponse = {
  projection_run: ProjectionRun;
  top_projected_players: TopProjectedPlayer[];
};

export type PlayerFeatureSnapshot = {
  player_id: number;
  current_event: number | null;
  price: number | null;
  selected_by_percent: number | null;
  form: number | null;
  points_per_game: number | null;
  influence: number | null;
  creativity: number | null;
  threat: number | null;
  ict_index: number | null;
  total_points_last_3: number | null;
  total_points_last_5: number | null;
  total_points_last_8: number | null;
  avg_minutes_last_3: number | null;
  avg_minutes_last_5: number | null;
  avg_minutes_last_8: number | null;
  starts_last_3: number | null;
  starts_last_5: number | null;
  starts_last_8: number | null;
  next_fixture_is_home: boolean | null;
  next_fixture_difficulty: number | null;
  next_3_fixture_difficulty_avg: number | null;
  next_5_fixture_difficulty_avg: number | null;
  status: string | null;
  chance_of_playing_next_round: number | null;
  chance_of_playing_this_round: number | null;
  team_id: number | null;
  element_type_id: number | null;
  created_at: string | null;
};

export type PlayerProjection = {
  player_id: number;
  projected_points_next_1: number | null;
  projected_points_next_3: number | null;
  projected_points_next_5: number | null;
  confidence_label: string | null;
  availability_flag: string | null;
  created_at: string | null;
};

export type PlayerProjectionDetailResponse = {
  projection_run: ProjectionRun;
  player: TopProjectedPlayer;
  feature_snapshot: PlayerFeatureSnapshot;
  projection: PlayerProjection;
};

export type ProjectedSquadPlayer = TeamStateSquadPlayer & {
  projected_points_next_1: number | null;
  projected_points_next_3: number | null;
  projected_points_next_5: number | null;
  confidence_label: string | null;
  availability_flag: string | null;
};

export type ProjectedSquadResponse = {
  entry_id: number;
  projection_run: ProjectionRun;
  current_squad: ProjectedSquadPlayer[];
  bank: number | null;
  free_transfers: number | null;
  chip_state: ChipState[];
  chip_history: ChipState[];
  used_chip_history: ChipState[];
  remaining_chips: string[];
  active_chip: string | null;
  club_counts: Record<string, number>;
  position_counts: Record<string, number>;
  missing_data_flags: string[];
  last_synced_at: string | null;
  preferences: PreferencesResponse;
  synced_team_state: TeamStateResponse;
};

export type OptimizerTransferItem = {
  direction: string;
  player_id: number;
  player_name: string | null;
  player_photo_url?: string | null;
  related_player_id: number | null;
  related_player_name: string | null;
  related_player_photo_url?: string | null;
};

export type OptimizerLineupItem = {
  player_id: number;
  player_name: string;
  team_name: string | null;
  team_short_name?: string | null;
  position: string | null;
  player_photo_url?: string | null;
  player_age?: number | null;
  lineup_role: string;
  bench_order: number | null;
  multiplier: number;
};

export type OptimizerPlanSummary = {
  plan_id: number;
  plan_rank: number;
  plan_type: string;
  chip_used: string;
  transfer_count: number;
  transfer_hit_cost: number;
  projected_points_next_1: number;
  projected_points_next_3: number;
  projected_points_next_5: number;
  projected_gain_vs_current: number;
  new_bank: number | null;
  captain_player_id: number | null;
  vice_captain_player_id: number | null;
  summary_text: string | null;
  transfers: OptimizerTransferItem[];
};

export type OptimizerRunPayload = {
  optimizer_run_id: number;
  entry_id: number;
  projection_run_id: number;
  planning_horizon_gws: number;
  max_hit: number;
  allow_hits: boolean;
  allow_chip_usage: boolean;
  free_transfers_assumed: number;
  created_at: string;
  plans: OptimizerPlanSummary[];
};

export type OptimizerLatestResponse = {
  optimizer_run: OptimizerRunPayload;
};

export type OptimizerPlanDetailResponse = {
  plan_id: number;
  optimizer_run_id: number;
  entry_id: number;
  plan_rank: number;
  plan_type: string;
  chip_used: string;
  transfer_count: number;
  transfer_hit_cost: number;
  projected_points_next_1: number;
  projected_points_next_3: number;
  projected_points_next_5: number;
  projected_gain_vs_current: number;
  new_bank: number | null;
  captain_player_id: number | null;
  captain_name: string | null;
  vice_captain_player_id: number | null;
  vice_captain_name: string | null;
  summary_text: string | null;
  constraint_notes: string[];
  transfers: OptimizerTransferItem[];
  starting_xi: OptimizerLineupItem[];
  bench: OptimizerLineupItem[];
  created_at: string;
};

export type PlannerPlayerRow = {
  player_id: number;
  web_name: string;
  full_name: string | null;
  photo_code?: number | null;
  photo_url?: string | null;
  team_id: number | null;
  team_name: string | null;
  team_short_name: string | null;
  position: string | null;
  current_price: number | null;
  selected_by_percent: number | null;
  form: number | null;
  points_per_game: number | null;
  total_points: number | null;
  event_points: number | null;
  bonus: number | null;
  influence: number | null;
  creativity: number | null;
  threat: number | null;
  ict_index: number | null;
  projected_points_next_1: number | null;
  projected_points_next_3: number | null;
  projected_points_next_5: number | null;
  confidence_label: string | null;
  availability_flag: string | null;
  status: string | null;
  chance_of_playing_this_round: number | null;
  chance_of_playing_next_round: number | null;
  next_three_fixtures: PlannerFixture[];
  recent_history: PlannerRecentHistory[];
  excluded: boolean;
  locked: boolean;
  in_current_squad: boolean;
};

export type PlannerPlayersResponse = {
  entry_id: number;
  projection_run: ProjectionRun;
  players: PlannerPlayerRow[];
};

export type AssistantMode =
  | "update_constraints"
  | "update_projection_profile"
  | "what_if_temporary"
  | "explain_recommendation"
  | "general_help";

export type AssistantResolutionCandidate = {
  entity_type: string;
  entity_id: number;
  name: string;
  short_name: string | null;
};

export type AssistantResolutionIssue = {
  entity_type: string;
  query: string;
  reason: string;
  candidates: AssistantResolutionCandidate[];
};

export type AssistantActionRecord = {
  type: string;
  status: string;
  detail: string;
  entity_id: number | null;
  entity_name: string | null;
  temporary: boolean;
};

export type AssistantRecommendationSummary = {
  plan_id: number;
  plan_rank: number;
  plan_type: string;
  chip_used: string;
  projected_gain_vs_current: number;
  transfer_count: number;
  summary_text: string | null;
};

export type AssistantConversationTurn = {
  role: "user" | "assistant";
  content: string;
};

export type AssistantParsedAction = {
  type: string;
  player_name?: string | null;
  player_id?: number | null;
  team_name?: string | null;
  team_id?: number | null;
  planning_horizon_gws?: number | null;
  max_hit?: number | null;
  allow_hits?: boolean | null;
  allow_chip_usage?: boolean | null;
  notes?: string | null;
  profile_name?: string | null;
  minutes_weight?: number | null;
  rotation_risk_penalty?: number | null;
  fixture_ease_weight?: number | null;
  horizon_focus_gws?: number | null;
  safety_bias?: number | null;
  reason?: string | null;
};

export type ProjectionProfileResponse = {
  entry_id: number;
  profile_name: string;
  minutes_weight: number;
  rotation_risk_penalty: number;
  fixture_ease_weight: number;
  horizon_focus_gws: number;
  safety_bias: number;
  notes: string | null;
  model_profile_metadata: Record<string, unknown> | null;
  created_at: string | null;
  updated_at: string | null;
};

export type AssistantHealthResponse = {
  assistant_available: boolean;
  openai_configured: boolean;
  model: string | null;
  last_disabled_reason: string | null;
  supported_modes: AssistantMode[];
  tooling_ready: boolean;
};

export type AssistantChatRequest = {
  message: string;
  selected_plan_id?: number | null;
  conversation_history?: AssistantConversationTurn[];
  persist_preview?: boolean;
  preview_actions?: AssistantParsedAction[];
};

export type AssistantParseRequest = {
  message: string;
  selected_plan_id?: number | null;
};

export type AssistantParseResponse = {
  assistant_available: boolean;
  disabled_reason: string | null;
  detected_mode: AssistantMode;
  persist_changes: boolean;
  actions: AssistantParsedAction[];
  resolution_issues: AssistantResolutionIssue[];
  context_issues: string[];
};

export type AssistantChatResponse = {
  assistant_available: boolean;
  disabled_reason: string | null;
  message: string;
  detected_mode: AssistantMode;
  actions_taken: AssistantActionRecord[];
  changes_saved: boolean;
  preferences_changed: boolean;
  reran_projections: boolean;
  reran_optimizer: boolean;
  temporary_changes: boolean;
  clarification_needed: boolean;
  resolution_issues: AssistantResolutionIssue[];
  context_issues: string[];
  updated_top_recommendation: AssistantRecommendationSummary | null;
  refresh_scope: string[];
  scenario_optimizer: OptimizerLatestResponse | null;
  scenario_plan_detail: OptimizerPlanDetailResponse | null;
  scenario_projection_summary: ProjectionLatestResponse | null;
  persistable_actions: AssistantParsedAction[];
};

export type AssistantContextResponse = {
  assistant_available: boolean;
  disabled_reason: string | null;
  team_state: TeamStateResponse | null;
  preferences: PreferencesResponse | null;
  projection_profile: ProjectionProfileResponse | null;
  latest_optimizer: OptimizerLatestResponse | null;
  latest_projection: ProjectionLatestResponse | null;
  context_issues: string[];
};
