import { OptimizerPlanDetailResponse, OptimizerPlanSummary } from "../lib/types";

type RecommendationSummaryProps = {
  plan: OptimizerPlanSummary | null;
  detail: OptimizerPlanDetailResponse | null;
  chipLabel: string;
};

export function RecommendationSummary({ plan, detail, chipLabel }: RecommendationSummaryProps) {
  if (!plan) {
    return (
      <section className="panel empty-panel">
        <div className="empty-state">Run the optimizer to load a suggested team and transfer recommendation.</div>
      </section>
    );
  }

  const summaryText =
    plan.summary_text
      ?.replace(/horizon score[^.]*\.?/gi, "")
      .replace(/baseline squad resumes/gi, "your original squad returns next gameweek")
      .trim() ?? "No summary stored for this plan yet.";

  return (
    <section className="panel recommendation-summary recommendation-summary--heroic">
      <div className="recommendation-summary__header">
        <div>
          <span className="eyebrow">Best Recommendation</span>
          <h2>Plan #{plan.plan_rank}</h2>
          <div className="recommendation-summary__subline">
            <span>{plan.plan_type.replace(/_/g, " ")}</span>
            <span>·</span>
            <span>{plan.chip_used !== "none" ? "Chip plan selected" : "Best no-chip route"}</span>
          </div>
        </div>
        <span className={`chip-badge ${plan.chip_used !== "none" ? "chip-badge--accent" : ""}`}>
          {plan.chip_used !== "none" ? `Chip: ${chipLabel}` : "No chip"}
        </span>
      </div>

      <div className="recommendation-summary__stats">
        <article>
          <span>Projected gain</span>
          <strong>+{plan.projected_gain_vs_current.toFixed(2)}</strong>
        </article>
        <article>
          <span>Transfers</span>
          <strong>{plan.transfer_count}</strong>
        </article>
        <article>
          <span>Hit cost</span>
          <strong>{plan.transfer_hit_cost}</strong>
        </article>
        <article>
          <span>New bank</span>
          <strong>{plan.new_bank === null ? "N/A" : `£${(plan.new_bank / 10).toFixed(1)}m`}</strong>
        </article>
        <article>
          <span>Captain</span>
          <strong>{detail?.captain_name ?? "N/A"}</strong>
        </article>
        <article>
          <span>Vice</span>
          <strong>{detail?.vice_captain_name ?? "N/A"}</strong>
        </article>
      </div>

      <p className="recommendation-summary__text">{summaryText}</p>
    </section>
  );
}
