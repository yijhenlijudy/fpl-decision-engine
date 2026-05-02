type SummaryItem = {
  label: string;
  value: string;
};

type ChipPill = {
  label: string;
  tone?: "active" | "remaining" | "used";
};

type ChipSection = {
  label: string;
  chips: ChipPill[];
  emptyLabel: string;
};

type SummaryStripProps = {
  items: SummaryItem[];
  chipSections?: ChipSection[];
};

export function SummaryStrip({ items, chipSections = [] }: SummaryStripProps) {
  return (
    <section className="summary-strip panel">
      <div className="summary-strip__meta">
        {items.map((item) => (
          <article key={item.label} className="summary-strip__item">
            <span>{item.label}</span>
            <strong title={item.value}>{item.value}</strong>
          </article>
        ))}
      </div>

      {chipSections.length ? (
        <div className="summary-strip__chips">
          {chipSections.map((section) => (
            <article key={section.label} className="summary-chip-card">
              <span>{section.label}</span>
              <div className="summary-chip-card__list">
                {section.chips.length ? (
                  section.chips.map((chip) => (
                    <span
                      key={`${section.label}-${chip.label}`}
                      className={`summary-chip-pill summary-chip-pill--${chip.tone ?? "remaining"}`}
                    >
                      {chip.label}
                    </span>
                  ))
                ) : (
                  <span className="summary-chip-pill summary-chip-pill--empty">{section.emptyLabel}</span>
                )}
              </div>
            </article>
          ))}
        </div>
      ) : null}
    </section>
  );
}
