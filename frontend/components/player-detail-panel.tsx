import { PlayerPortrait } from "./player-portrait";

type PlayerDetail = {
  playerId: number;
  name: string;
  club: string;
  position: string;
  price: string;
  photoUrl?: string | null;
  projectionNext1: string;
  projectionNext3: string;
  projectionNext5: string;
  status: string;
  availability: string;
  captainLabel: string | null;
  excluded: boolean;
  locked: boolean;
};

type PlayerDetailPanelProps = {
  open: boolean;
  player: PlayerDetail | null;
  onClose: () => void;
  onToggleExclude: (playerId: number, excluded: boolean) => void;
  onToggleLock: (playerId: number, locked: boolean) => void;
};

export function PlayerDetailPanel({
  open,
  player,
  onClose,
  onToggleExclude,
  onToggleLock,
}: PlayerDetailPanelProps) {
  if (!open || !player) {
    return null;
  }

  return (
    <div className="drawer-shell" role="dialog" aria-modal="true">
      <button type="button" className="drawer-backdrop" aria-label="Close player details" onClick={onClose} />
      <aside className="drawer player-detail-panel">
        <div className="drawer__header">
          <div>
            <span className="eyebrow">Player Profile</span>
            <h2>{player.name}</h2>
          </div>
          <button type="button" className="drawer__close" onClick={onClose}>
            Close
          </button>
        </div>

        <div className="player-detail-panel__hero">
          <PlayerPortrait src={player.photoUrl} alt={player.name} name={player.name} size="lg" />
          <div className="player-detail-panel__meta">
            <strong>{player.club}</strong>
            <span>{player.position}</span>
            <span>{player.price}</span>
          </div>
        </div>

        <div className="detail-stat-grid">
          <article className="detail-stat">
            <span>N1</span>
            <strong>{player.projectionNext1}</strong>
          </article>
          <article className="detail-stat">
            <span>N3</span>
            <strong>{player.projectionNext3}</strong>
          </article>
          <article className="detail-stat">
            <span>N5</span>
            <strong>{player.projectionNext5}</strong>
          </article>
          <article className="detail-stat">
            <span>Status</span>
            <strong>{player.status}</strong>
          </article>
          <article className="detail-stat">
            <span>Availability</span>
            <strong>{player.availability}</strong>
          </article>
          <article className="detail-stat">
            <span>Captaincy</span>
            <strong>{player.captainLabel ?? "None"}</strong>
          </article>
        </div>

        <div className="drawer__actions">
          <button
            type="button"
            className={player.excluded ? "chip-toggle chip-toggle--danger" : "chip-toggle"}
            onClick={() => onToggleExclude(player.playerId, player.excluded)}
          >
            {player.excluded ? "Remove exclusion" : "Exclude"}
          </button>
          <button
            type="button"
            className={player.locked ? "chip-toggle chip-toggle--active" : "chip-toggle"}
            onClick={() => onToggleLock(player.playerId, player.locked)}
          >
            {player.locked ? "Remove lock" : "Lock"}
          </button>
        </div>
      </aside>
    </div>
  );
}
