from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations


@dataclass(slots=True)
class PlayerProjectionView:
    player_id: int
    player_name: str
    team_id: int | None
    team_name: str | None
    position: str
    price: int
    projected_points_next_1: float
    projected_points_next_3: float
    projected_points_next_5: float
    age: int | None = None
    next_event_fixture_count: int = 1


@dataclass(slots=True)
class TransferDraft:
    transfers: list[tuple[int, int]]
    estimated_gain: float


def generate_transfer_drafts(
    *,
    current_squad_ids: list[int],
    player_views: dict[int, PlayerProjectionView],
    locked_player_ids: set[int],
    excluded_player_ids: set[int],
    banned_team_ids: set[int],
    bank: int,
    player_sell_prices: dict[int, int],
    transfer_count: int,
    horizon: int,
    max_plans: int = 120,
) -> list[TransferDraft]:
    if transfer_count not in {1, 2}:
        return []

    position_pool: dict[str, list[PlayerProjectionView]] = {}
    for player in player_views.values():
        if player.team_id is not None and player.team_id in banned_team_ids:
            continue
        if player.player_id in excluded_player_ids:
            continue
        position_pool.setdefault(player.position, []).append(player)

    for position in position_pool:
        position_pool[position].sort(key=lambda item: _projection_by_horizon(item, horizon), reverse=True)
        position_pool[position] = position_pool[position][:36]

    current_set = set(current_squad_ids)
    transferable_out = [pid for pid in current_squad_ids if pid not in locked_player_ids and pid in player_views]
    # Excluded players already in the squad must be sold in every draft.
    must_sell = set(owned_excluded_player_ids(current_squad_ids, excluded_player_ids))
    if len(must_sell) > transfer_count:
        return []
    drafts: list[TransferDraft] = []

    if transfer_count == 1:
        if must_sell:
            transferable_out = [pid for pid in transferable_out if pid in must_sell]
        for out_id in transferable_out:
            out_player = player_views[out_id]
            for in_player in position_pool.get(out_player.position, []):
                if in_player.player_id in current_set:
                    continue
                if not _is_affordable(bank, [out_id], [in_player.player_id], player_views, player_sell_prices):
                    continue
                gain = _projection_by_horizon(in_player, horizon) - _projection_by_horizon(out_player, horizon)
                drafts.append(TransferDraft(transfers=[(out_id, in_player.player_id)], estimated_gain=round(gain, 4)))
    else:
        for out_a, out_b in combinations(transferable_out, 2):
            if not must_sell.issubset({out_a, out_b}):
                continue
            out_a_player = player_views[out_a]
            out_b_player = player_views[out_b]
            in_pool_a = position_pool.get(out_a_player.position, [])
            in_pool_b = position_pool.get(out_b_player.position, [])
            for in_a in in_pool_a:
                if in_a.player_id in current_set:
                    continue
                for in_b in in_pool_b:
                    if in_b.player_id == in_a.player_id or in_b.player_id in current_set:
                        continue
                    if not _is_affordable(
                        bank,
                        [out_a, out_b],
                        [in_a.player_id, in_b.player_id],
                        player_views,
                        player_sell_prices,
                    ):
                        continue
                    gain = (
                        _projection_by_horizon(in_a, horizon)
                        + _projection_by_horizon(in_b, horizon)
                        - _projection_by_horizon(out_a_player, horizon)
                        - _projection_by_horizon(out_b_player, horizon)
                    )
                    drafts.append(
                        TransferDraft(
                            transfers=[(out_a, in_a.player_id), (out_b, in_b.player_id)],
                            estimated_gain=round(gain, 4),
                        )
                    )

    drafts.sort(key=lambda item: item.estimated_gain, reverse=True)
    return drafts[:max_plans]


def owned_excluded_player_ids(current_squad_ids: list[int], excluded_player_ids: set[int]) -> list[int]:
    return [pid for pid in current_squad_ids if pid in excluded_player_ids]


def apply_transfers_to_squad(current_squad_ids: list[int], transfers: list[tuple[int, int]]) -> list[int]:
    squad = set(current_squad_ids)
    for out_id, in_id in transfers:
        squad.discard(out_id)
        squad.add(in_id)
    return list(squad)


def _projection_by_horizon(player: PlayerProjectionView, horizon: int) -> float:
    if horizon == 1:
        return effective_next_1_projection(player)
    if horizon == 5:
        return player.projected_points_next_5
    return player.projected_points_next_3


def effective_next_1_projection(player: PlayerProjectionView) -> float:
    fixture_count = max(player.next_event_fixture_count, 1)
    if fixture_count <= 1:
        return player.projected_points_next_1
    # Projections may already partially reflect fixture quality, so we use a light boost
    # instead of fully doubling the value for Double Gameweeks.
    return round(player.projected_points_next_1 * (1 + 0.8 * (fixture_count - 1)), 4)


def _is_affordable(
    bank: int,
    outs: list[int],
    ins: list[int],
    player_views: dict[int, PlayerProjectionView],
    player_sell_prices: dict[int, int],
) -> bool:
    outgoing = sum(player_sell_prices.get(pid, player_views[pid].price) for pid in outs if pid in player_views)
    incoming = sum(player_views[pid].price for pid in ins if pid in player_views)
    return (bank + outgoing - incoming) >= 0
