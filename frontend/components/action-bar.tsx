type ActionBarProps = {
  entryId: string;
  onEntryIdChange: (value: string) => void;
  onSync: () => void;
  onRunProjections: () => void;
  onOptimize: () => void;
  isSyncing: boolean;
  isRunningProjections: boolean;
  isOptimizing: boolean;
  elapsedSeconds: number;
};

export function ActionBar({
  entryId,
  onEntryIdChange,
  onSync,
  onRunProjections,
  onOptimize,
  isSyncing,
  isRunningProjections,
  isOptimizing,
  elapsedSeconds,
}: ActionBarProps) {
  return (
    <section className="action-bar panel">
      <div className="action-bar__intro">
        <span className="eyebrow">Matchday Control Center</span>
        <h2>Run the local FPL workflow from one place</h2>
        <p>Sync your live squad snapshot, refresh stored projections, and generate the best transfer plans for this week.</p>
      </div>
      <div className="action-bar__controls">
        <label className="entry-input">
          <span>FPL Entry ID</span>
          <input
            aria-label="FPL Team ID"
            value={entryId}
            onChange={(event) => onEntryIdChange(event.target.value)}
            placeholder="Enter FPL team ID"
          />
        </label>
        <button type="button" className="primary-button" onClick={onSync} disabled={isSyncing || !entryId.trim()}>
          {isSyncing ? `Syncing ${elapsedSeconds}s` : "Sync Team"}
        </button>
        <button
          type="button"
          className="secondary-button"
          onClick={onRunProjections}
          disabled={isRunningProjections || !entryId.trim()}
        >
          {isRunningProjections ? "Running Projections" : "Run Projections"}
        </button>
        <button
          type="button"
          className="secondary-button"
          onClick={onOptimize}
          disabled={isOptimizing || !entryId.trim()}
        >
          {isOptimizing ? "Optimizing" : "Optimize This Week"}
        </button>
      </div>
    </section>
  );
}
