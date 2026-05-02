import { PlayerPortrait } from "./player-portrait";

export type PitchPlayer = {
  id: number;
  key: string;
  playerName: string;
  clubShortName: string;
  position: string;
  projection: string;
  photoUrl?: string | null;
  captainLabel?: string | null;
  transferState?: "in" | "out" | null;
};

type PitchViewProps = {
  title: string;
  subtitle: string;
  starters: PitchPlayer[];
  bench: PitchPlayer[];
  onSelectPlayer?: (playerId: number) => void;
  selectedPlayerId?: number | null;
  emptyMessage?: string;
};

export function normalizePitchPosition(position: string | null | undefined): "GK" | "DEF" | "MID" | "FWD" | "UNK" {
  const normalized = (position ?? "").trim().toUpperCase();
  if (normalized === "GK" || normalized === "GKP" || normalized === "GOALKEEPER") {
    return "GK";
  }
  if (normalized === "DEF" || normalized === "DEFENDER") {
    return "DEF";
  }
  if (normalized === "MID" || normalized === "MIDFIELDER") {
    return "MID";
  }
  if (normalized === "FWD" || normalized === "FORWARD") {
    return "FWD";
  }
  return "UNK";
}

const POSITION_ORDER = ["GK", "DEF", "MID", "FWD"];

export function PitchView({
  title,
  subtitle,
  starters,
  bench,
  onSelectPlayer,
  selectedPlayerId = null,
  emptyMessage = "No lineup available yet.",
}: PitchViewProps) {
  const normalizedStarters = starters.map((player) => ({
    ...player,
    position: normalizePitchPosition(player.position),
  }));
  const grouped = POSITION_ORDER.map((position) => ({
    position,
    players: normalizedStarters.filter((player) => player.position === position),
  })).filter((group) => group.players.length > 0);
  const goalkeeperCount = normalizedStarters.filter((player) => player.position === "GK").length;
  const pitchWarning =
    goalkeeperCount !== 1
      ? `Pitch data warning: expected exactly 1 goalkeeper in the starting XI, received ${goalkeeperCount}.`
      : null;

  if (process.env.NODE_ENV !== "production" && pitchWarning) {
    console.warn("[PitchView]", title, {
      warning: pitchWarning,
      starters: normalizedStarters.map((player) => ({
        id: player.id,
        name: player.playerName,
        position: player.position,
      })),
    });
  }

  return (
    <section className="panel pitch-card premium-pitch-card">
      <div className="pitch-card__header">
        <div>
          <span className="eyebrow">Matchday Pitch</span>
          <h2>{title}</h2>
        </div>
        <p>{subtitle}</p>
      </div>

      {process.env.NODE_ENV !== "production" && pitchWarning ? (
        <div className="pitch-debug-warning" role="status">
          {pitchWarning}
        </div>
      ) : null}

      <div className="pitch-surface">
        <div className="pitch-surface__halo" />
        <div className="pitch-surface__line pitch-surface__line--mid" />
        <div className="pitch-surface__circle" />
        <div className="pitch-surface__box pitch-surface__box--top" />
        <div className="pitch-surface__box pitch-surface__box--bottom" />
        {grouped.length ? (
          grouped.map((group) => (
            <div key={group.position} className={`pitch-row pitch-row--${group.position.toLowerCase()}`}>
              {group.players.map((player) => (
                <button
                  key={player.key}
                  type="button"
                  className={`player-tile ${selectedPlayerId === player.id ? "is-selected" : ""} ${
                    player.transferState ? `player-tile--${player.transferState}` : ""
                  } ${onSelectPlayer ? "is-clickable" : ""}`}
                  onClick={onSelectPlayer ? () => onSelectPlayer(player.id) : undefined}
                >
                  <div className="player-tile__portrait-wrap">
                    <PlayerPortrait src={player.photoUrl} alt={player.playerName} name={player.playerName} size="md" />
                    {player.captainLabel ? <span className="player-tile__badge">{player.captainLabel}</span> : null}
                  </div>
                  <div className="player-tile__body">
                    <span className="player-tile__club" title={player.clubShortName}>
                      {player.clubShortName}
                    </span>
                    <strong title={player.playerName}>{player.playerName}</strong>
                    <span className="player-tile__projection" title={player.projection}>
                      {player.projection}
                    </span>
                  </div>
                </button>
              ))}
            </div>
          ))
        ) : (
          <div className="empty-state compact-empty">{emptyMessage}</div>
        )}
      </div>

      <div className="bench-strip bench-strip--premium">
        <div className="bench-strip__label">Bench</div>
        <div className="bench-strip__players">
          {bench.length ? (
            bench.map((player) => (
              <button
                key={player.key}
                type="button"
                className={`bench-tile ${selectedPlayerId === player.id ? "is-selected" : ""} ${
                  onSelectPlayer ? "is-clickable" : ""
                }`}
                onClick={onSelectPlayer ? () => onSelectPlayer(player.id) : undefined}
              >
                <PlayerPortrait src={player.photoUrl} alt={player.playerName} name={player.playerName} size="sm" />
                  <div className="bench-tile__body">
                    <strong title={player.playerName}>{player.playerName}</strong>
                    <span title={`${player.clubShortName} · ${player.projection}`}>
                      {player.clubShortName} · {player.projection}
                    </span>
                  </div>
                </button>
            ))
          ) : (
            <div className="empty-state compact-empty">Bench will appear here once a lineup is available.</div>
          )}
        </div>
      </div>
    </section>
  );
}
