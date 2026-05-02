import { OptimizerPlanSummary } from "../lib/types";

type PlanSelectorProps = {
  plans: OptimizerPlanSummary[];
  selectedPlanId: number | null;
  onSelect: (planId: number) => void;
  formatChipLabel: (chip: string | null | undefined) => string;
};

export function PlanSelector({ plans, selectedPlanId, onSelect, formatChipLabel }: PlanSelectorProps) {
  if (!plans.length) {
    return null;
  }

  return (
    <section className="plan-selector">
      {plans.slice(0, 3).map((plan) => (
        <button
          key={plan.plan_id}
          type="button"
          className={`plan-selector__card ${selectedPlanId === plan.plan_id ? "is-active" : ""}`}
          onClick={() => onSelect(plan.plan_id)}
        >
          <span className="plan-selector__shine" aria-hidden="true" />
          <div className="plan-selector__row">
            <strong>Plan #{plan.plan_rank}</strong>
            <span>{formatChipLabel(plan.chip_used)}</span>
          </div>
          <div className="plan-selector__row">
            <span>{plan.plan_type}</span>
            <span>+{plan.projected_gain_vs_current.toFixed(2)}</span>
          </div>
          <div className="plan-selector__row">
            <span>Bank</span>
            <span>{plan.new_bank === null ? "N/A" : `£${(plan.new_bank / 10).toFixed(1)}m`}</span>
          </div>
        </button>
      ))}
    </section>
  );
}
