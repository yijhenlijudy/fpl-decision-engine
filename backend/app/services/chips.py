from __future__ import annotations

from typing import Any


HALF_SEASON_RESET_EVENT = 20
CHIP_CODES = ("wildcard", "freehit", "3xc", "bboost")


def normalize_chip_code(chip_name: str | None) -> str | None:
    if chip_name is None:
        return None
    normalized = chip_name.strip().lower()
    return normalized or None


def season_half_for_event(event: int | None) -> str:
    if event is None or event < HALF_SEASON_RESET_EVENT:
        return "first_half"
    return "second_half"


def derive_chip_state(
    *,
    current_event: int | None,
    chip_rows: list[dict[str, Any]],
    raw_active_chip: str | None = None,
) -> dict[str, object]:
    chip_history = []
    active_chip = normalize_chip_code(raw_active_chip)
    active_chip_display = None
    used_in_current_half: set[str] = set()
    used_chip_history = []
    current_half = season_half_for_event(current_event)

    for row in chip_rows:
        chip_name = normalize_chip_code(str(row.get("chip_name")) if row.get("chip_name") is not None else None)
        event = row.get("event")
        status = str(row.get("status") or "").lower() or None
        if chip_name is None:
            continue

        normalized_row = {
            "chip_name": chip_name,
            "event": event,
            "status": status,
            "played_time": row.get("played_time"),
            "stop_event": row.get("stop_event"),
            "season_half": season_half_for_event(event if isinstance(event, int) else None),
        }
        chip_history.append(normalized_row)

        if (
            current_event is not None
            and season_half_for_event(event if isinstance(event, int) else None) == current_half
            and status == "played"
        ):
            used_in_current_half.add(chip_name)
            used_chip_history.append(normalized_row)

    if active_chip is not None:
        active_chip_display = {
            "chip_name": active_chip,
            "event": current_event,
            "status": "active",
            "played_time": None,
            "stop_event": current_event,
            "season_half": current_half,
        }

    unavailable_chips = set(used_in_current_half)
    if active_chip is not None:
        unavailable_chips.add(active_chip)
    remaining_chips = [chip for chip in CHIP_CODES if chip not in unavailable_chips]
    return {
        "chip_history": chip_history,
        "used_chip_history": used_chip_history,
        "remaining_chips": remaining_chips,
        "active_chip": active_chip,
        "active_chip_display": active_chip_display,
        "current_chip_half": current_half,
    }
