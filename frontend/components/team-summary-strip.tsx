type SummaryItem = {
  label: string;
  value: string;
  accent?: boolean;
};

type TeamSummaryStripProps = {
  items: SummaryItem[];
  notes: string[];
};

export function TeamSummaryStrip({ items, notes }: TeamSummaryStripProps) {
  return (
    <section className="team-summary-strip">
      <div className="team-summary-strip__grid">
        {items.map((item) => (
          <article key={item.label} className={`summary-tile ${item.accent ? "summary-tile--accent" : ""}`}>
            <span>{item.label}</span>
            <strong>{item.value}</strong>
          </article>
        ))}
      </div>
      {notes.length ? (
        <div className="insight-strip">
          {notes.map((note, index) => (
            <div key={`note-${index}`} className="insight-pill">
              {note}
            </div>
          ))}
        </div>
      ) : null}
    </section>
  );
}
