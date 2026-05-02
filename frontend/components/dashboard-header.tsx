type HeaderStat = {
  label: string;
  value: string;
};

type DashboardHeaderProps = {
  title: string;
  description: string;
  stats: HeaderStat[];
};

export function DashboardHeader({ title, description, stats }: DashboardHeaderProps) {
  return (
    <section className="dashboard-hero">
      <div className="dashboard-hero__copy">
        <span className="eyebrow">Fantasy Strategy Dashboard</span>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      <div className="dashboard-hero__stats">
        {stats.map((stat) => (
          <article key={stat.label} className="hero-stat">
            <span>{stat.label}</span>
            <strong>{stat.value}</strong>
          </article>
        ))}
      </div>
    </section>
  );
}
