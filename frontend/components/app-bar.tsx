type AppBarProps = {
  entryId: string;
  entryName?: string | null;
  managerName?: string | null;
  onEntryIdChange: (value: string) => void;
  onSync: () => void;
  onRunProjections: () => void;
  onOptimize: () => void;
  onOpenSettings: () => void;
  onOpenAssistant: () => void;
  isSyncing: boolean;
  isRunningProjections: boolean;
  isOptimizing: boolean;
  elapsedSeconds: number;
  lastUpdatedText: string;
};

function actionLabel(label: string, isActive: boolean, elapsedSeconds: number): string {
  if (!isActive) {
    return label;
  }
  return `${label} (${elapsedSeconds}s)`;
}

function crestLetters(name?: string | null): string {
  if (!name) {
    return "FC";
  }
  const words = name
    .split(" ")
    .map((part) => part.trim())
    .filter(Boolean);
  if (words.length === 1) {
    return words[0].slice(0, 2).toUpperCase();
  }
  return `${words[0][0]}${words[words.length - 1][0]}`.toUpperCase();
}

export function AppBar({
  entryId,
  entryName,
  managerName,
  onEntryIdChange,
  onSync,
  onRunProjections,
  onOptimize,
  onOpenSettings,
  onOpenAssistant,
  isSyncing,
  isRunningProjections,
  isOptimizing,
  elapsedSeconds,
  lastUpdatedText,
}: AppBarProps) {
  const displayName = entryName?.trim() ? entryName : `Entry ${entryId}`;
  const hasManager = Boolean(managerName?.trim());

  return (
    <header className="app-bar panel">
      <div className="club-identity">
        <div className="club-crest" aria-hidden="true">
          <div className="club-crest__shield">
            <span>{crestLetters(entryName)}</span>
          </div>
        </div>

        <div className="club-identity__copy">
          <span className="eyebrow">Fantasy Club</span>
          <h1 title={displayName}>{displayName}</h1>
          <div className="club-identity__meta">
            {hasManager ? <span>{managerName}</span> : null}
            <span>Entry #{entryId}</span>
            <span>Updated {lastUpdatedText}</span>
          </div>
        </div>
      </div>

      <div className="app-bar__controls">
        <label className="app-bar__entry">
          <span>Switch entry</span>
          <input value={entryId} onChange={(event) => onEntryIdChange(event.target.value)} aria-label="FPL entry ID" />
        </label>

        <div className="app-bar__group">
          <span>Planning</span>
          <div className="app-bar__group-body app-bar__group-body--actions">
            <button type="button" className="primary-button" onClick={onSync} disabled={isSyncing}>
              {actionLabel("Sync Team", isSyncing, elapsedSeconds)}
            </button>
            <button type="button" className="secondary-button" onClick={onRunProjections} disabled={isRunningProjections}>
              {actionLabel("Run Projections", isRunningProjections, elapsedSeconds)}
            </button>
            <button type="button" className="secondary-button" onClick={onOptimize} disabled={isOptimizing}>
              {actionLabel("Optimize", isOptimizing, elapsedSeconds)}
            </button>
          </div>
        </div>

        <div className="app-bar__group">
          <span>Personalize</span>
          <div className="app-bar__group-body app-bar__group-body--actions app-bar__group-body--utility">
            <button type="button" className="utility-button" onClick={onOpenSettings}>
              Strategy
            </button>
            <button type="button" className="utility-button utility-button--accent" onClick={onOpenAssistant}>
              Assistant
            </button>
          </div>
        </div>
      </div>

    </header>
  );
}
