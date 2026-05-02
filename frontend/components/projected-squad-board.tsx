import { useMemo } from "react";

import { PlannerPlayerRow } from "../lib/types";
import { PlayerPortrait } from "./player-portrait";

export type PlannerPositionTab = "goalkeepers" | "defenders" | "midfielders" | "attackers";
export type PlannerSortKey =
  | "projected_points_next_1"
  | "projected_points_next_3"
  | "projected_points_next_5"
  | "form"
  | "current_price"
  | "total_points"
  | "ict_index"
  | "selected_by_percent";

type ProjectedSquadBoardProps = {
  players: PlannerPlayerRow[];
  activePositionTab: PlannerPositionTab;
  onPositionTabChange: (nextValue: PlannerPositionTab) => void;
  searchTerm: string;
  onSearchTermChange: (nextValue: string) => void;
  clubFilter: string;
  onClubFilterChange: (nextValue: string) => void;
  availabilityFilter: string;
  onAvailabilityFilterChange: (nextValue: string) => void;
  sortKey: PlannerSortKey;
  onSortChange: (nextValue: PlannerSortKey) => void;
  shortlistedPlayerIds: number[];
  onToggleShortlist: (playerId: number) => void;
  onToggleExclude: (playerId: number, excluded: boolean) => void;
  onToggleLock: (playerId: number, locked: boolean) => void;
  onAskAssistant: (player: PlannerPlayerRow) => void;
  onBuildScenario: () => void;
  onCompareShortlist: () => void;
};

const POSITION_TABS: Array<{ key: PlannerPositionTab; label: string }> = [
  { key: "goalkeepers", label: "Goalkeepers" },
  { key: "defenders", label: "Defenders" },
  { key: "midfielders", label: "Midfielders" },
  { key: "attackers", label: "Attackers" },
];

function formatProjection(value: number | null): string {
  return value === null ? "N/A" : value.toFixed(2);
}

function formatPrice(value: number | null): string {
  return value === null ? "N/A" : `£${(value / 10).toFixed(1)}m`;
}

function formatPercent(value: number | null): string {
  return value === null ? "N/A" : `${value.toFixed(1)}%`;
}

function positionMatchesTab(position: string | null, tab: PlannerPositionTab): boolean {
  if (tab === "goalkeepers") {
    return position === "GKP" || position === "GK";
  }
  if (tab === "defenders") {
    return position === "DEF";
  }
  if (tab === "midfielders") {
    return position === "MID";
  }
  return position === "FWD";
}

function fixtureLabel(player: PlannerPlayerRow): string {
  if (!player.next_three_fixtures.length) {
    return "No upcoming fixtures";
  }
  return player.next_three_fixtures
    .map((fixture) => `${fixture.opponent_team_short_name ?? "TBD"}${fixture.is_home ? " (H)" : " (A)"}`)
    .join(" · ");
}

function historyLabel(player: PlannerPlayerRow): string {
  if (!player.recent_history.length) {
    return "No recent games";
  }
  return player.recent_history
    .map((match) => `${match.opponent_team_short_name ?? "TBD"} ${match.total_points ?? "-"}pts`)
    .join(" · ");
}

export function ProjectedSquadBoard({
  players,
  activePositionTab,
  onPositionTabChange,
  searchTerm,
  onSearchTermChange,
  clubFilter,
  onClubFilterChange,
  availabilityFilter,
  onAvailabilityFilterChange,
  sortKey,
  onSortChange,
  shortlistedPlayerIds,
  onToggleShortlist,
  onToggleExclude,
  onToggleLock,
  onAskAssistant,
  onBuildScenario,
  onCompareShortlist,
}: ProjectedSquadBoardProps) {
  const clubOptions = useMemo(
    () =>
      Array.from(
        new Set(players.map((player) => player.team_short_name).filter((value): value is string => Boolean(value))),
      ).sort((left, right) => left.localeCompare(right)),
    [players],
  );

  const filteredPlayers = useMemo(() => {
    const search = searchTerm.trim().toLowerCase();
    return players
      .filter((player) => positionMatchesTab(player.position, activePositionTab))
      .filter((player) =>
        search
          ? `${player.web_name} ${player.full_name ?? ""} ${player.team_name ?? ""}`.toLowerCase().includes(search)
          : true,
      )
      .filter((player) => (clubFilter ? player.team_short_name === clubFilter : true))
      .filter((player) => {
        if (availabilityFilter === "available") {
          return (player.availability_flag ?? "unknown") !== "out";
        }
        if (availabilityFilter === "doubtful") {
          return ["doubtful", "yellow", "questionable"].includes((player.availability_flag ?? "").toLowerCase());
        }
        if (availabilityFilter === "unavailable") {
          return (player.availability_flag ?? "").toLowerCase() === "out";
        }
        return true;
      })
      .sort((left, right) => {
        const leftValue = left[sortKey] ?? -9999;
        const rightValue = right[sortKey] ?? -9999;
        return Number(rightValue) - Number(leftValue);
      });
  }, [players, activePositionTab, searchTerm, clubFilter, availabilityFilter, sortKey]);

  const shortlistCount = shortlistedPlayerIds.length;

  return (
    <section className="panel planner-board planner-board--expanded">
      <div className="section-heading compact-heading">
        <div>
          <span className="eyebrow">Scouting Desk</span>
          <h2>Manual planner</h2>
          <p>Browse every projected FPL player, filter by position, and build your own scenarios before rerunning the model.</p>
        </div>
        <div className="planner-toolbar">
          <button type="button" className="secondary-button" onClick={onCompareShortlist} disabled={!shortlistCount}>
            Compare shortlist
          </button>
          <button type="button" className="primary-button" onClick={onBuildScenario} disabled={!shortlistCount}>
            Build scenario
          </button>
        </div>
      </div>

      <div className="planner-position-tabs" role="tablist" aria-label="Planner positions">
        {POSITION_TABS.map((tab) => (
          <button
            key={tab.key}
            type="button"
            role="tab"
            className={`planner-position-tab ${activePositionTab === tab.key ? "is-active" : ""}`}
            aria-selected={activePositionTab === tab.key}
            onClick={() => onPositionTabChange(tab.key)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="planner-filter-bar">
        <label className="field">
          <span>Search</span>
          <input
            value={searchTerm}
            onChange={(event) => onSearchTermChange(event.target.value)}
            placeholder="Search players or clubs"
          />
        </label>
        <label className="field">
          <span>Club</span>
          <select value={clubFilter} onChange={(event) => onClubFilterChange(event.target.value)}>
            <option value="">All clubs</option>
            {clubOptions.map((club) => (
              <option key={club} value={club}>
                {club}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Availability</span>
          <select value={availabilityFilter} onChange={(event) => onAvailabilityFilterChange(event.target.value)}>
            <option value="">All</option>
            <option value="available">Available</option>
            <option value="doubtful">Doubtful</option>
            <option value="unavailable">Unavailable</option>
          </select>
        </label>
        <label className="field">
          <span>Sort by</span>
          <select value={sortKey} onChange={(event) => onSortChange(event.target.value as PlannerSortKey)}>
            <option value="projected_points_next_3">Projected N3</option>
            <option value="projected_points_next_1">Projected N1</option>
            <option value="projected_points_next_5">Projected N5</option>
            <option value="form">Form</option>
            <option value="current_price">Price</option>
            <option value="total_points">Total points</option>
            <option value="ict_index">ICT</option>
            <option value="selected_by_percent">Selected %</option>
          </select>
        </label>
      </div>

      {!filteredPlayers.length ? (
        <div className="empty-state">No players match those filters yet.</div>
      ) : (
        <div className="planner-table-wrap planner-table-wrap--rich">
          <table className="planner-table planner-table--rich">
            <thead>
              <tr>
                <th>Player</th>
                <th>Price</th>
                <th>Sel %</th>
                <th>Form</th>
                <th>PPM</th>
                <th>Last GW</th>
                <th>Total</th>
                <th>Bonus</th>
                <th>ICT</th>
                <th>Influence</th>
                <th>Creativity</th>
                <th>Threat</th>
                <th>N1</th>
                <th>N3</th>
                <th>N5</th>
                <th>Fixtures</th>
                <th>Last 3</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredPlayers.map((player) => {
                const shortlisted = shortlistedPlayerIds.includes(player.player_id);
                return (
                  <tr key={player.player_id}>
                    <td className="planner-table__player-cell">
                      <PlayerPortrait src={player.photo_url ?? null} alt={player.web_name} name={player.web_name} size="sm" />
                      <div className="planner-table__player-meta">
                        <strong title={player.full_name ?? player.web_name}>{player.web_name}</strong>
                        <span>{player.team_short_name ?? "UNK"} · {player.position ?? "UNK"}</span>
                      </div>
                    </td>
                    <td>{formatPrice(player.current_price)}</td>
                    <td>{formatPercent(player.selected_by_percent)}</td>
                    <td>{formatProjection(player.form)}</td>
                    <td>{formatProjection(player.points_per_game)}</td>
                    <td>{player.event_points ?? "N/A"}</td>
                    <td>{player.total_points ?? "N/A"}</td>
                    <td>{player.bonus ?? "N/A"}</td>
                    <td>{formatProjection(player.ict_index)}</td>
                    <td>{formatProjection(player.influence)}</td>
                    <td>{formatProjection(player.creativity)}</td>
                    <td>{formatProjection(player.threat)}</td>
                    <td>{formatProjection(player.projected_points_next_1)}</td>
                    <td>{formatProjection(player.projected_points_next_3)}</td>
                    <td>{formatProjection(player.projected_points_next_5)}</td>
                    <td className="planner-table__fixture-cell" title={fixtureLabel(player)}>
                      {fixtureLabel(player)}
                    </td>
                    <td className="planner-table__fixture-cell" title={historyLabel(player)}>
                      {historyLabel(player)}
                    </td>
                    <td>
                      <div className="planner-row-actions">
                        <button
                          type="button"
                          className={shortlisted ? "chip-toggle chip-toggle--active" : "chip-toggle"}
                          onClick={() => onToggleShortlist(player.player_id)}
                        >
                          {shortlisted ? "Shortlisted" : "Shortlist"}
                        </button>
                        <button
                          type="button"
                          className={player.excluded ? "chip-toggle chip-toggle--danger" : "chip-toggle"}
                          onClick={() => onToggleExclude(player.player_id, player.excluded)}
                        >
                          {player.excluded ? "Included" : "Exclude"}
                        </button>
                        <button
                          type="button"
                          className={player.locked ? "chip-toggle chip-toggle--active" : "chip-toggle"}
                          onClick={() => onToggleLock(player.player_id, player.locked)}
                        >
                          {player.locked ? "Unlock" : "Lock"}
                        </button>
                        <button type="button" className="chip-toggle" onClick={() => onAskAssistant(player)}>
                          Ask assistant
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
