import { AssistantActionRecord, AssistantChatResponse, AssistantContextResponse, AssistantConversationTurn } from "../lib/types";

type AssistantPanelProps = {
  assistantContext: AssistantContextResponse | null;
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

function renderAction(action: AssistantActionRecord) {
  return (
    <div key={`${action.type}-${action.detail}`} className="assistant-action">
      <strong>{action.type.replace(/_/g, " ")}</strong>
      <span>{action.detail}</span>
    </div>
  );
}

export function AssistantPanel({
  assistantContext,
  history,
  input,
  onInputChange,
  onSend,
  onExampleClick,
  isLoading,
  latestResponse,
}: AssistantPanelProps) {
  return (
    <section className="panel assistant-panel">
      <div className="section-heading">
        <div>
          <span className="eyebrow">Assistant</span>
          <h2>Optimizer copilot</h2>
        </div>
        <p>
          Parse natural-language preferences, explain recommendations, and run temporary what-if checks without replacing the deterministic engine.
        </p>
      </div>

      <div className="assistant-prompt-row">
        {EXAMPLE_PROMPTS.map((prompt) => (
          <button key={prompt} type="button" className="assistant-chip" onClick={() => onExampleClick(prompt)}>
            {prompt}
          </button>
        ))}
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
            Ask the assistant to update preferences, explain a recommendation, or preview a safer scenario.
          </div>
        )}
        {isLoading ? (
          <article className="assistant-bubble assistant-bubble--assistant assistant-bubble--loading">
            <span className="assistant-bubble__role">Assistant</span>
            <p>Thinking through the current squad, preferences, and optimizer context...</p>
          </article>
        ) : null}
      </div>

      {latestResponse?.actions_taken.length ? (
        <div className="assistant-actions">
          {latestResponse.actions_taken.map(renderAction)}
        </div>
      ) : null}

      {latestResponse?.updated_top_recommendation ? (
        <div className="subtle-note">
          Updated top plan: #{latestResponse.updated_top_recommendation.plan_rank}{" "}
          {latestResponse.updated_top_recommendation.plan_type} · gain{" "}
          {latestResponse.updated_top_recommendation.projected_gain_vs_current.toFixed(2)}
        </div>
      ) : null}

      {!assistantContext?.assistant_available && assistantContext?.disabled_reason ? (
        <div className="empty-state compact-empty">{assistantContext.disabled_reason}</div>
      ) : null}

      <div className="assistant-input-row">
        <textarea
          rows={3}
          value={input}
          onChange={(event) => onInputChange(event.target.value)}
          placeholder="Ask about constraints, explanations, or what-if scenarios..."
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
    </section>
  );
}
