import { PreferencesResponse, TeamStateResponse } from "../lib/types";

type PreferenceFormState = {
  max_hit: number;
  planning_horizon_gws: number;
  allow_chip_usage: boolean;
  allow_hits: boolean;
  notes: string;
};

type TeamOption = {
  team_id: number;
  team_name: string;
  team_short_name: string;
};

type PreferencePanelProps = {
  teamState: TeamStateResponse;
  preferenceForm: PreferenceFormState;
  onFormChange: (nextValue: PreferenceFormState) => void;
  onSave: () => void;
  isSaving: boolean;
  onPlayerConstraint: (action: "exclude" | "removeExclude" | "lock" | "removeLock", playerId: number) => void;
  onTeamConstraint: (action: "prefer" | "removePrefer" | "ban" | "removeBan", teamId: number) => void;
  uniqueTeams: TeamOption[];
};

function selectedPlayers(teamState: TeamStateResponse, predicate: (prefs: PreferencesResponse, playerId: number) => boolean) {
  return teamState.current_squad.filter((player) => predicate(teamState.preferences, player.player_id));
}

export function PreferencePanel({
  teamState,
  preferenceForm,
  onFormChange,
  onSave,
  isSaving,
  onPlayerConstraint,
  onTeamConstraint,
  uniqueTeams,
}: PreferencePanelProps) {
  const excludedPlayers = selectedPlayers(teamState, (prefs, playerId) => prefs.excluded_player_ids.includes(playerId));
  const lockedPlayers = selectedPlayers(teamState, (prefs, playerId) => prefs.locked_player_ids.includes(playerId));

  return (
    <section className="settings-panel">
      <div className="settings-panel__section">
        <div className="settings-grid">
          <label className="field">
            <span>Planning horizon</span>
            <select
              value={preferenceForm.planning_horizon_gws}
              onChange={(event) =>
                onFormChange({
                  ...preferenceForm,
                  planning_horizon_gws: Number(event.target.value),
                })
              }
            >
              <option value={1}>1 GW</option>
              <option value={3}>3 GWs</option>
              <option value={5}>5 GWs</option>
            </select>
          </label>

          <label className="field">
            <span>Max hit</span>
            <select
              value={preferenceForm.max_hit}
              onChange={(event) =>
                onFormChange({
                  ...preferenceForm,
                  max_hit: Number(event.target.value),
                })
              }
            >
              {[0, 4, 8, 12, 16].map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="toggle-stack">
          <label className="toggle-row">
            <input
              type="checkbox"
              checked={preferenceForm.allow_chip_usage}
              onChange={(event) =>
                onFormChange({
                  ...preferenceForm,
                  allow_chip_usage: event.target.checked,
                })
              }
            />
            <span>Allow chip usage</span>
          </label>
          <label className="toggle-row">
            <input
              type="checkbox"
              checked={preferenceForm.allow_hits}
              onChange={(event) =>
                onFormChange({
                  ...preferenceForm,
                  allow_hits: event.target.checked,
                })
              }
            />
            <span>Allow hits</span>
          </label>
        </div>

        <label className="field">
          <span>Strategy Notes</span>
          <textarea
            rows={5}
            value={preferenceForm.notes}
            onChange={(event) =>
              onFormChange({
                ...preferenceForm,
                notes: event.target.value,
              })
            }
            placeholder="Avoid risky minutes, focus on doubles, no big hits..."
          />
          <small className="field-help">
            Optional: write your planning preferences in plain English. Example: avoid risky minutes, focus on doubles, no big hits.
          </small>
        </label>

        <button type="button" className="primary-button save-button" onClick={onSave} disabled={isSaving}>
          {isSaving ? "Saving" : "Save settings"}
        </button>
      </div>

      <div className="settings-panel__section">
        <div className="settings-group">
          <strong>Excluded players</strong>
          <div className="tag-list">
            {excludedPlayers.length ? (
              excludedPlayers.map((player) => (
                <button
                  key={`excluded-${player.player_id}`}
                  type="button"
                  className="tag removable"
                  onClick={() => onPlayerConstraint("removeExclude", player.player_id)}
                >
                  {player.player_name} ×
                </button>
              ))
            ) : (
              <span className="empty-pill">None saved</span>
            )}
          </div>
        </div>

        <div className="settings-group">
          <strong>Locked players</strong>
          <div className="tag-list">
            {lockedPlayers.length ? (
              lockedPlayers.map((player) => (
                <button
                  key={`locked-${player.player_id}`}
                  type="button"
                  className="tag removable"
                  onClick={() => onPlayerConstraint("removeLock", player.player_id)}
                >
                  {player.player_name} ×
                </button>
              ))
            ) : (
              <span className="empty-pill">None saved</span>
            )}
          </div>
        </div>

        <div className="settings-group">
          <strong>Club preferences</strong>
          <div className="team-chip-grid">
            {uniqueTeams.map((team) => {
              const isPreferred = teamState.preferences.preferred_team_ids.includes(team.team_id);
              const isBanned = teamState.preferences.banned_team_ids.includes(team.team_id);

              return (
                <div key={team.team_id} className="team-chip">
                  <div className="team-chip__label">
                    <strong>{team.team_short_name}</strong>
                    <span title={team.team_name}>{team.team_name}</span>
                  </div>
                  <div className="inline-actions">
                    <button
                      type="button"
                      className={isPreferred ? "chip-toggle chip-toggle--active" : "chip-toggle"}
                      onClick={() => onTeamConstraint(isPreferred ? "removePrefer" : "prefer", team.team_id)}
                    >
                      {isPreferred ? "Preferred" : "Prefer"}
                    </button>
                    <button
                      type="button"
                      className={isBanned ? "chip-toggle chip-toggle--danger" : "chip-toggle"}
                      onClick={() => onTeamConstraint(isBanned ? "removeBan" : "ban", team.team_id)}
                    >
                      {isBanned ? "Banned" : "Ban"}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
