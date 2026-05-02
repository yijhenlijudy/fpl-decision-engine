"use client";

import { useState } from "react";

import { fetchCurrentTeam, syncTeam } from "../lib/api";
import { CurrentTeamResponse } from "../lib/types";

const DEFAULT_ENTRY_ID = "7894001";

export default function HomePage() {
  const [entryId, setEntryId] = useState(DEFAULT_ENTRY_ID);
  const [isSyncing, setIsSyncing] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [statusKind, setStatusKind] = useState<"success" | "error" | null>(null);
  const [team, setTeam] = useState<CurrentTeamResponse | null>(null);

  async function handleSync() {
    setIsSyncing(true);
    setStatusKind(null);
    setStatusMessage("Running bootstrap, fixtures, player summaries, and team sync...");

    try {
      const syncResult = await syncTeam(entryId.trim());
      const currentTeam = await fetchCurrentTeam(entryId.trim());
      setTeam(currentTeam);
      setStatusKind("success");
      setStatusMessage(
        `Sync completed for entry ${syncResult.entry_id}. Latest event: ${syncResult.latest_event ?? "unknown"}.`,
      );
    } catch (error) {
      setStatusKind("error");
      setStatusMessage(error instanceof Error ? error.message : "Sync failed.");
    } finally {
      setIsSyncing(false);
    }
  }

  return (
    <main className="page-shell">
      <section className="hero">
        <h1>FPL MVP Foundation</h1>
        <p>
          Enter an FPL team ID to run the initial local sync flow and inspect the
          current squad from the FastAPI backend.
        </p>
      </section>

      <section className="panel">
        <div className="sync-controls">
          <input
            aria-label="FPL Team ID"
            value={entryId}
            onChange={(event) => setEntryId(event.target.value)}
            placeholder="Enter FPL team ID"
          />
          <button type="button" onClick={handleSync} disabled={isSyncing || !entryId.trim()}>
            {isSyncing ? "Syncing..." : "Sync Team"}
          </button>
        </div>

        {statusMessage ? (
          <div className={`status ${statusKind === "error" ? "error" : ""}`}>
            {statusMessage}
          </div>
        ) : null}

        {team ? (
          <div>
            <div className="summary-meta">
              <span>Entry: {team.entry_id}</span>
              <span>Bank: {team.bank ?? "N/A"}</span>
              <span>Free transfers: {team.free_transfers ?? "N/A"}</span>
              <span>
                Last synced:{" "}
                {team.last_synced_at
                  ? new Date(team.last_synced_at).toLocaleString()
                  : "N/A"}
              </span>
            </div>

            <div className="summary-grid">
              {team.current_squad.map((player) => (
                <article key={player.player_id} className="player-card">
                  <div>
                    <strong>{player.player_name}</strong>
                    <span>
                      {player.position ?? "Unknown position"} |{" "}
                      {player.club ?? "Unknown club"}
                    </span>
                  </div>
                  <span>Multiplier: {player.multiplier ?? "N/A"}</span>
                  <span>
                    Prices: sell {player.selling_price ?? "N/A"} / now{" "}
                    {player.current_price ?? "N/A"}
                  </span>
                  <span>
                    {player.is_captain
                      ? "Captain"
                      : player.is_vice_captain
                        ? "Vice Captain"
                        : "Starter / Bench"}
                  </span>
                </article>
              ))}
            </div>
          </div>
        ) : null}
      </section>
    </main>
  );
}
