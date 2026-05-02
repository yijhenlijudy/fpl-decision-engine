import {
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantContextResponse,
    AssistantHealthResponse,
    AssistantParseRequest,
    AssistantParseResponse,
    BasePreferencesPayload,
    CurrentTeamResponse,
    OptimizerInputResponse,
    OptimizerLatestResponse,
    OptimizerPlanDetailResponse,
    PlannerPlayersResponse,
    PlayerProjectionDetailResponse,
    PreferencesResponse,
    ProjectedSquadResponse,
    ProjectionLatestResponse,
    SyncResponse,
    TeamStateResponse,
} from "./types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

async function apiFetch(input: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(input, init);
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error(
        `Network request failed while contacting ${API_BASE_URL}. Check that the backend is running and that local CORS allows both localhost:3000 and 127.0.0.1:3000.`,
      );
    }
    throw error;
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (response.ok) {
    return (await response.json()) as T;
  }

  let detail = "Unknown error";
  try {
    const payload = (await response.json()) as { detail?: string };
    detail = payload.detail ?? detail;
  } catch {
    detail = response.statusText || detail;
  }
  throw new Error(detail);
}

export async function syncTeam(entryId: string): Promise<SyncResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/sync/team/${entryId}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    cache: "no-store",
  });
  return handleResponse<SyncResponse>(response);
}

export async function syncBootstrap(): Promise<SyncResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/sync/bootstrap`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    cache: "no-store",
  });
  return handleResponse<SyncResponse>(response);
}

export async function syncFixtures(): Promise<SyncResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/sync/fixtures`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    cache: "no-store",
  });
  return handleResponse<SyncResponse>(response);
}

export async function syncPlayerSummaries(): Promise<SyncResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/sync/player-summaries`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    cache: "no-store",
  });
  return handleResponse<SyncResponse>(response);
}

export async function fetchCurrentTeam(
  entryId: string,
): Promise<CurrentTeamResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/team/${entryId}/current`, {
    cache: "no-store",
  });
  return handleResponse<CurrentTeamResponse>(response);
}

export async function fetchTeamState(entryId: string): Promise<TeamStateResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/team/${entryId}/state`, {
    cache: "no-store",
  });
  return handleResponse<TeamStateResponse>(response);
}

export async function fetchPreferences(entryId: string): Promise<PreferencesResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/preferences/${entryId}`, {
    cache: "no-store",
  });
  return handleResponse<PreferencesResponse>(response);
}

export async function savePreferences(
  entryId: string,
  payload: BasePreferencesPayload,
): Promise<PreferencesResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/preferences/${entryId}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
  return handleResponse<PreferencesResponse>(response);
}

export async function excludePlayer(entryId: string, playerId: number): Promise<PreferencesResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/preferences/${entryId}/exclude-player`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ player_id: playerId }),
  });
  return handleResponse<PreferencesResponse>(response);
}

export async function removeExcludedPlayer(entryId: string, playerId: number): Promise<PreferencesResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/preferences/${entryId}/exclude-player/${playerId}`, {
    method: "DELETE",
  });
  return handleResponse<PreferencesResponse>(response);
}

export async function lockPlayer(entryId: string, playerId: number): Promise<PreferencesResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/preferences/${entryId}/lock-player`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ player_id: playerId }),
  });
  return handleResponse<PreferencesResponse>(response);
}

export async function removeLockedPlayer(entryId: string, playerId: number): Promise<PreferencesResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/preferences/${entryId}/lock-player/${playerId}`, {
    method: "DELETE",
  });
  return handleResponse<PreferencesResponse>(response);
}

export async function preferTeam(entryId: string, teamId: number): Promise<PreferencesResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/preferences/${entryId}/prefer-team`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ team_id: teamId }),
  });
  return handleResponse<PreferencesResponse>(response);
}

export async function removePreferredTeam(entryId: string, teamId: number): Promise<PreferencesResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/preferences/${entryId}/prefer-team/${teamId}`, {
    method: "DELETE",
  });
  return handleResponse<PreferencesResponse>(response);
}

export async function banTeam(entryId: string, teamId: number): Promise<PreferencesResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/preferences/${entryId}/ban-team`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ team_id: teamId }),
  });
  return handleResponse<PreferencesResponse>(response);
}

export async function removeBannedTeam(entryId: string, teamId: number): Promise<PreferencesResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/preferences/${entryId}/ban-team/${teamId}`, {
    method: "DELETE",
  });
  return handleResponse<PreferencesResponse>(response);
}

export async function fetchOptimizerInput(entryId: string): Promise<OptimizerInputResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/team/${entryId}/optimizer-input`, {
    cache: "no-store",
  });
  return handleResponse<OptimizerInputResponse>(response);
}

export async function runProjections(): Promise<ProjectionLatestResponse["projection_run"]> {
  const response = await apiFetch(`${API_BASE_URL}/api/projections/run`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
  });
  return handleResponse<ProjectionLatestResponse["projection_run"]>(response);
}

export async function fetchLatestProjections(): Promise<ProjectionLatestResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/projections/latest`, {
    cache: "no-store",
  });
  return handleResponse<ProjectionLatestResponse>(response);
}

export async function fetchPlayerProjection(playerId: number): Promise<PlayerProjectionDetailResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/projections/player/${playerId}`, {
    cache: "no-store",
  });
  return handleResponse<PlayerProjectionDetailResponse>(response);
}

export async function fetchProjectedSquad(entryId: string): Promise<ProjectedSquadResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/team/${entryId}/projected-squad`, {
    cache: "no-store",
  });
  return handleResponse<ProjectedSquadResponse>(response);
}

export async function fetchPlannerPlayers(entryId: string): Promise<PlannerPlayersResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/planner/${entryId}/players`, {
    cache: "no-store",
  });
  return handleResponse<PlannerPlayersResponse>(response);
}

export async function runOptimizer(entryId: string): Promise<OptimizerLatestResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/optimizer/run/${entryId}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
  });
  return handleResponse<OptimizerLatestResponse>(response);
}

export async function fetchLatestOptimizer(entryId: string): Promise<OptimizerLatestResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/optimizer/latest/${entryId}`, {
    cache: "no-store",
  });
  return handleResponse<OptimizerLatestResponse>(response);
}

export async function fetchOptimizerPlan(planId: number): Promise<OptimizerPlanDetailResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/optimizer/plan/${planId}`, {
    cache: "no-store",
  });
  return handleResponse<OptimizerPlanDetailResponse>(response);
}

export async function fetchAssistantContext(entryId: string): Promise<AssistantContextResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/assistant/context/${entryId}`, {
    cache: "no-store",
  });
  return handleResponse<AssistantContextResponse>(response);
}

export async function parseAssistantInstruction(
  entryId: string,
  payload: AssistantParseRequest,
): Promise<AssistantParseResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/assistant/parse/${entryId}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
  return handleResponse<AssistantParseResponse>(response);
}

export async function fetchAssistantHealth(): Promise<AssistantHealthResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/assistant/health`, {
    cache: "no-store",
  });
  return handleResponse<AssistantHealthResponse>(response);
}

export async function chatWithAssistant(
  entryId: string,
  payload: AssistantChatRequest,
): Promise<AssistantChatResponse> {
  const response = await apiFetch(`${API_BASE_URL}/api/assistant/chat/${entryId}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
  return handleResponse<AssistantChatResponse>(response);
}
