type TabKey = "my-team" | "suggested-team" | "planner";

type TabNavProps = {
  activeTab: TabKey;
  onChange: (tab: TabKey) => void;
};

const TABS: Array<{ key: TabKey; label: string }> = [
  { key: "my-team", label: "My Team" },
  { key: "suggested-team", label: "Suggested Team" },
  { key: "planner", label: "Planner" },
];

export function TabNav({ activeTab, onChange }: TabNavProps) {
  return (
    <nav className="tab-nav" aria-label="Main sections">
      {TABS.map((tab) => (
        <button
          key={tab.key}
          type="button"
          className={`tab-nav__button ${activeTab === tab.key ? "is-active" : ""}`}
          onClick={() => onChange(tab.key)}
        >
          {tab.label}
        </button>
      ))}
    </nav>
  );
}
