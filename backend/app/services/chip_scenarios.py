from __future__ import annotations


def determine_chip_scenarios(
    *,
    allow_chip_usage: bool,
    remaining_chips: list[str],
) -> list[str]:
    scenarios = ["none"]
    if not allow_chip_usage:
        return scenarios

    normalized_chips = {chip.lower() for chip in remaining_chips}
    if "3xc" in normalized_chips:
        scenarios.append("triple_captain")
    if "bboost" in normalized_chips:
        scenarios.append("bench_boost")
    if "freehit" in normalized_chips:
        scenarios.append("free_hit")
    if "wildcard" in normalized_chips:
        scenarios.append("wildcard")
    return scenarios


def plan_type_for_transfer_count(transfer_count: int) -> str:
    if transfer_count <= 0:
        return "hold"
    if transfer_count == 1:
        return "one_transfer"
    return "two_transfers"
