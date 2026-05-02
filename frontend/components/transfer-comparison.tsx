import { OptimizerPlanDetailResponse } from "../lib/types";
import { PlayerPortrait } from "./player-portrait";

type ProjectionLookup = Record<
  number,
  {
    projected_points_next_1: number | null;
    projected_points_next_3: number | null;
    projected_points_next_5: number | null;
  }
>;

type TransferComparisonProps = {
  planDetail: OptimizerPlanDetailResponse | null;
  projectionLookup: ProjectionLookup;
  formatChipLabel: (chip: string | null | undefined) => string;
};

function formatProjection(value: number | null): string {
  return value === null ? "N/A" : value.toFixed(2);
}

export function TransferComparison({ planDetail, projectionLookup, formatChipLabel }: TransferComparisonProps) {
  if (!planDetail) {
    return <div className="empty-state">Select an optimizer plan to compare the current squad with the recommendation.</div>;
  }

  const transfersOut = planDetail.transfers.filter((move) => move.direction === "out");
  const transfersIn = planDetail.transfers.filter((move) => move.direction === "in");

  return (
    <section className="panel comparison-card">
      <div className="section-heading compact-heading">
        <div>
          <span className="eyebrow">Before vs After</span>
          <h2>Transfer comparison</h2>
        </div>
        <p>
          {planDetail.chip_used !== "none"
            ? `Recommended chip: ${formatChipLabel(planDetail.chip_used)}`
            : `${planDetail.transfer_count} transfer${planDetail.transfer_count === 1 ? "" : "s"} · Gain +${planDetail.projected_gain_vs_current.toFixed(2)}`}
        </p>
      </div>

      <div className="comparison-highlights">
        <article className="comparison-stat comparison-stat--positive">
          <span>Net gain</span>
          <strong>+{planDetail.projected_gain_vs_current.toFixed(2)}</strong>
        </article>
        <article className="comparison-stat">
          <span>Captain / Vice</span>
          <strong>
            {planDetail.captain_name ?? "N/A"} / {planDetail.vice_captain_name ?? "N/A"}
          </strong>
        </article>
        <article className="comparison-stat">
          <span>Hit cost</span>
          <strong>{planDetail.transfer_hit_cost}</strong>
        </article>
        <article className="comparison-stat">
          <span>New bank</span>
          <strong>{planDetail.new_bank === null ? "N/A" : `£${(planDetail.new_bank / 10).toFixed(1)}m`}</strong>
        </article>
      </div>

      <div className="comparison-columns">
        <div className="comparison-list">
          <strong>Transfers out</strong>
          {transfersOut.length ? (
            transfersOut.map((move, index) => (
              <div key={`out-${index}`} className="comparison-row comparison-row--negative">
                <PlayerPortrait
                  src={move.player_photo_url ?? null}
                  alt={move.player_name ?? `Player ${move.player_id}`}
                  name={move.player_name ?? `Player ${move.player_id}`}
                  size="sm"
                />
                <span title={move.player_name ?? String(move.player_id)}>{move.player_name ?? move.player_id}</span>
              </div>
            ))
          ) : (
            <span className="empty-pill">No outgoing moves</span>
          )}
        </div>
        <div className="comparison-list">
          <strong>Transfers in</strong>
          {transfersIn.length ? (
            transfersIn.map((move, index) => (
              <div key={`in-${index}`} className="comparison-row comparison-row--positive">
                <PlayerPortrait
                  src={move.player_photo_url ?? null}
                  alt={move.player_name ?? `Player ${move.player_id}`}
                  name={move.player_name ?? `Player ${move.player_id}`}
                  size="sm"
                />
                <span title={move.player_name ?? String(move.player_id)}>{move.player_name ?? move.player_id}</span>
              </div>
            ))
          ) : (
            <span className="empty-pill">No incoming moves</span>
          )}
        </div>
      </div>

      <div className="comparison-lineup">
        <div>
          <strong>Starting XI</strong>
          <div className="tag-list">
            {planDetail.starting_xi.map((player) => (
              <span key={`xi-${player.player_id}`} className="tag">
                {player.player_name} · {formatProjection(projectionLookup[player.player_id]?.projected_points_next_3 ?? null)}
              </span>
            ))}
          </div>
        </div>
        <div>
          <strong>Bench</strong>
          <div className="tag-list">
            {planDetail.bench.map((player) => (
              <span key={`bench-${player.player_id}`} className="tag">
                {player.bench_order}. {player.player_name}
              </span>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
