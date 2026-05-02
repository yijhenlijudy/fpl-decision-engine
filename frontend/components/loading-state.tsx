type LoadingStateProps = {
  label: string;
  step: string;
  elapsedSeconds: number;
  hint?: string | null;
};

export function LoadingState({ label, step, elapsedSeconds, hint }: LoadingStateProps) {
  return (
    <div className="activity-panel">
      <div className="activity-header">
        <strong>{label}</strong>
        <span>{elapsedSeconds}s elapsed</span>
      </div>
      <div className="activity-bar" aria-hidden="true">
        <span className="activity-bar-fill" />
      </div>
      <div className="activity-step">{step}</div>
      {hint ? <div className="activity-hint">{hint}</div> : null}
    </div>
  );
}
