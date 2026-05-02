import { OptimizerPlanDetailResponse, OptimizerPlanSummary } from "../lib/types";

type RecommendationCardProps = {
  plan: OptimizerPlanSummary;
  detail?: OptimizerPlanDetailResponse | null;
  selected?: boolean;
  onSelect?: () => void;
  chipLabel: string;
  variant?: "hero" | "compact";
};

export function RecommendationCard({
  plan,
  detail,
  selected = false,
  onSelect,
  chipLabel,
  variant = "compact",
}: RecommendationCardProps) {
  const content = (
    <>
      <div className="recommendation-card__header">
        <div>
          <span className="eyebrow">Plan #{plan.plan_rank}</span>
          <h3>{variant === "hero" ? "Best recommendation" : plan.plan_type}</h3>
        </div>
        <span className={`chip-badge ${plan.chip_used !== "none" ? "chip-badge--accent" : ""}`}>{chipLabel}</span>
      </div>

      <p className="recommendation-card__summary">{plan.summary_text ?? "No summary stored for this plan."}</p>

      <div className="recommendation-card__metrics">
        <span>
          <em>Gain</em>
          {plan.projected_gain_vs_current.toFixed(2)}
        </span>
        <span>
          <em>Transfers</em>
          {plan.transfer_count}
        </span>
        <span>
          <em>Hit Cost</em>
          {plan.transfer_hit_cost}
        </span>
        <span>
          <em>Next 3</em>
          {plan.projected_points_next_3.toFixed(2)}
        </span>
      </div>

      <div className="transfer-pill-list">
        {plan.transfers.length ? (
          plan.transfers.map((move, index) => (
            <span key={`${plan.plan_id}-${index}`} className={`transfer-pill transfer-pill--${move.direction}`}>
              {move.direction === "out" ? "Out" : "In"}: {move.player_name ?? move.player_id}
            </span>
          ))
        ) : (
          <span className="empty-pill">Hold plan</span>
        )}
      </div>

      {variant === "hero" && detail ? (
        <div className="recommendation-card__captains">
          <span>C: {detail.captain_name ?? "N/A"}</span>
          <span>VC: {detail.vice_captain_name ?? "N/A"}</span>
        </div>
      ) : null}
    </>
  );

  if (variant === "compact") {
    return (
      <button type="button" className={`recommendation-card recommendation-card--compact ${selected ? "is-selected" : ""}`} onClick={onSelect}>
        {content}
      </button>
    );
  }

  return <article className="recommendation-card recommendation-card--hero">{content}</article>;
}
