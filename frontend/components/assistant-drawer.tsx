import {
  AssistantActionRecord,
  AssistantChatResponse,
  AssistantContextResponse,
  AssistantConversationTurn,
  AssistantHealthResponse,
} from "../lib/types";

type AssistantDrawerProps = {
  open: boolean;
  onClose: () => void;
  assistantContext: AssistantContextResponse | null;
  assistantHealth: AssistantHealthResponse | null;
  history: AssistantConversationTurn[];
  input: string;
  onInputChange: (value: string) => void;
  onSend: () => void;
  onExampleClick: (prompt: string) => void;
  isLoading: boolean;
  latestResponse: AssistantChatResponse | null;
};

const EXAMPLE_PROMPTS = [
  "Don't include Haaland",
  "No chips this week",
  "Why is this the best move?",
  "Give me a safer option",
];

function formatModeLabel(mode?: string | null) {
  if (!mode) {
    return "Awaiting request";
  }
  return mode.replace(/_/g, " ");
}

function renderAction(action: AssistantActionRecord) {
  return (
    <div key={`${action.type}-${action.detail}`} className="assistant-action">
      <strong>{action.temporary ? "Temporary change" : "Applied change"}</strong>
      <span>{action.detail}</span>
    </div>
  );
}

export function AssistantDrawer({
  open,
  onClose,
  assistantContext,
  assistantHealth,
  history,
  input,
  onInputChange,
  onSend,
  onExampleClick,
  isLoading,
  latestResponse,
}: AssistantDrawerProps) {
  if (!open) {
    return null;
  }

  return (
    <div className="drawer-shell" role="dialog" aria-modal="true">
      <button type="button" className="drawer-backdrop" aria-label="Close assistant" onClick={onClose} />
      <aside className="drawer assistant-drawer">
        <div className="drawer__header">
          <div>
            <span className="eyebrow">Assistant</span>
            <h2>Optimizer copilot</h2>
          </div>
          <button type="button" className="drawer__close" onClick={onClose}>
            Close
          </button>
        </div>

        <div className="assistant-prompt-row">
          {EXAMPLE_PROMPTS.map((prompt) => (
            <button key={prompt} type="button" className="assistant-chip" onClick={() => onExampleClick(prompt)}>
              {prompt}
            </button>
          ))}
        </div>

        <div className="assistant-meta-grid">
          <div className="assistant-meta-card">
            <strong>Health</strong>
            <span>{assistantHealth?.assistant_available ? `Online · ${assistantHealth.model ?? "model unknown"}` : "Unavailable"}</span>
          </div>
          <div className="assistant-meta-card">
            <strong>Mode</strong>
            <span>{formatModeLabel(latestResponse?.detected_mode)}</span>
          </div>
          <div className="assistant-meta-card">
            <strong>Reruns</strong>
            <span>
              {latestResponse
                ? `${latestResponse.reran_projections ? "Projections" : ""}${latestResponse.reran_projections && latestResponse.reran_optimizer ? " + " : ""}${latestResponse.reran_optimizer ? "Optimizer" : ""}` || "None"
                : "None"}
            </span>
          </div>
        </div>

        <div className="assistant-thread">
          {history.length ? (
            history.map((turn, index) => (
              <article
                key={`${turn.role}-${index}`}
                className={`assistant-bubble ${turn.role === "assistant" ? "assistant-bubble--assistant" : "assistant-bubble--user"}`}
              >
                <span className="assistant-bubble__role">{turn.role === "assistant" ? "Assistant" : "You"}</span>
                <p>{turn.content}</p>
              </article>
            ))
          ) : (
            <div className="empty-state compact-empty">
              Ask the assistant to update constraints, explain a recommendation, or preview a what-if scenario.
            </div>
          )}

          {isLoading ? (
            <article className="assistant-bubble assistant-bubble--assistant assistant-bubble--loading">
              <span className="assistant-bubble__role">Assistant</span>
              <p>Reviewing the latest team state, projections, and optimizer context...</p>
            </article>
          ) : null}
        </div>

        {latestResponse?.actions_taken.length ? <div className="assistant-actions">{latestResponse.actions_taken.map(renderAction)}</div> : null}

        {latestResponse ? (
          <div className="assistant-response-meta">
            <span>{latestResponse.changes_saved ? "Saved changes" : latestResponse.temporary_changes ? "Temporary scenario" : "No saved changes"}</span>
            <span>{latestResponse.refresh_scope.length ? `Refresh: ${latestResponse.refresh_scope.join(", ")}` : "Refresh: none"}</span>
          </div>
        ) : null}

        {latestResponse?.updated_top_recommendation ? (
          <div className="subtle-note">
            Updated top plan: #{latestResponse.updated_top_recommendation.plan_rank} · gain{" "}
            {latestResponse.updated_top_recommendation.projected_gain_vs_current.toFixed(2)}
          </div>
        ) : null}

        {!assistantContext?.assistant_available && assistantContext?.disabled_reason ? (
          <div className="empty-state compact-empty">{assistantContext.disabled_reason}</div>
        ) : null}
        {!assistantHealth?.assistant_available && assistantHealth?.last_disabled_reason ? (
          <div className="empty-state compact-empty">{assistantHealth.last_disabled_reason}</div>
        ) : null}
        {latestResponse?.context_issues.length ? (
          <div className="empty-state compact-empty">
            {latestResponse.context_issues.join(" · ")}
          </div>
        ) : null}

        <div className="assistant-input-row">
          <textarea
            rows={4}
            value={input}
            onChange={(event) => onInputChange(event.target.value)}
            placeholder="Ask about constraints, explanations, or safer alternatives..."
          />
          <button
            type="button"
            className="primary-button"
            onClick={onSend}
            disabled={isLoading || !input.trim() || assistantContext?.assistant_available === false}
          >
            {isLoading ? "Sending" : "Send"}
          </button>
        </div>
      </aside>
    </div>
  );
}
