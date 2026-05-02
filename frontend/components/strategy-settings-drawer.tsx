import { TeamStateResponse } from "../lib/types";
import { PreferencePanel } from "./preference-panel";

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

type StrategySettingsDrawerProps = {
  open: boolean;
  teamState: TeamStateResponse | null;
  preferenceForm: PreferenceFormState;
  onFormChange: (nextValue: PreferenceFormState) => void;
  onSave: () => void;
  isSaving: boolean;
  onClose: () => void;
  onPlayerConstraint: (action: "exclude" | "removeExclude" | "lock" | "removeLock", playerId: number) => void;
  onTeamConstraint: (action: "prefer" | "removePrefer" | "ban" | "removeBan", teamId: number) => void;
  uniqueTeams: TeamOption[];
};

export function StrategySettingsDrawer({
  open,
  teamState,
  preferenceForm,
  onFormChange,
  onSave,
  isSaving,
  onClose,
  onPlayerConstraint,
  onTeamConstraint,
  uniqueTeams,
}: StrategySettingsDrawerProps) {
  if (!open) {
    return null;
  }

  return (
    <div className="drawer-shell" role="dialog" aria-modal="true">
      <button type="button" className="drawer-backdrop" aria-label="Close strategy settings" onClick={onClose} />
      <aside className="drawer settings-drawer">
        <div className="drawer__header">
          <div>
            <span className="eyebrow">Strategy Settings</span>
            <h2>Manager preferences</h2>
          </div>
          <button type="button" className="drawer__close" onClick={onClose}>
            Close
          </button>
        </div>

        {teamState ? (
          <PreferencePanel
            teamState={teamState}
            preferenceForm={preferenceForm}
            onFormChange={onFormChange}
            onSave={onSave}
            isSaving={isSaving}
            onPlayerConstraint={onPlayerConstraint}
            onTeamConstraint={onTeamConstraint}
            uniqueTeams={uniqueTeams}
          />
        ) : (
          <div className="empty-state">Sync your team first to edit strategy settings.</div>
        )}
      </aside>
    </div>
  );
}
