from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.models import UserProjectionProfile


DEFAULT_PROJECTION_PROFILE = {
    "profile_name": "balanced",
    "minutes_weight": 1.0,
    "rotation_risk_penalty": 1.0,
    "fixture_ease_weight": 1.0,
    "horizon_focus_gws": 3,
    "safety_bias": 0.5,
    "notes": None,
    "model_profile_metadata": {
        "preset": "balanced",
        "description": "Balanced blend of output, minutes, fixture context, and availability.",
    },
}

PROFILE_PRESETS: dict[str, dict[str, object]] = {
    "balanced": {
        "minutes_weight": 1.0,
        "rotation_risk_penalty": 1.0,
        "fixture_ease_weight": 1.0,
        "horizon_focus_gws": 3,
        "safety_bias": 0.5,
        "description": "Balanced blend of output, minutes, fixture context, and availability.",
    },
    "safer": {
        "minutes_weight": 1.2,
        "rotation_risk_penalty": 1.35,
        "fixture_ease_weight": 0.95,
        "horizon_focus_gws": 3,
        "safety_bias": 0.85,
        "description": "Leans into secure minutes and punishes rotation risk more aggressively.",
    },
    "aggressive": {
        "minutes_weight": 0.9,
        "rotation_risk_penalty": 0.85,
        "fixture_ease_weight": 1.1,
        "horizon_focus_gws": 3,
        "safety_bias": 0.25,
        "description": "Allows more upside from quality and fixtures even with some volatility.",
    },
    "next_gw_focus": {
        "minutes_weight": 1.0,
        "rotation_risk_penalty": 1.05,
        "fixture_ease_weight": 1.15,
        "horizon_focus_gws": 1,
        "safety_bias": 0.45,
        "description": "Emphasizes the next Gameweek and fixture environment more heavily.",
    },
}


def get_projection_profile(session: Session, entry_id: int) -> dict[str, object]:
    row = session.get(UserProjectionProfile, entry_id)
    if row is None:
        return {
            "entry_id": entry_id,
            **DEFAULT_PROJECTION_PROFILE,
            "created_at": None,
            "updated_at": None,
        }

    metadata = None
    if row.model_profile_metadata_json:
        try:
            metadata = json.loads(row.model_profile_metadata_json)
        except json.JSONDecodeError:
            metadata = None

    return {
        "entry_id": entry_id,
        "profile_name": row.profile_name,
        "minutes_weight": row.minutes_weight,
        "rotation_risk_penalty": row.rotation_risk_penalty,
        "fixture_ease_weight": row.fixture_ease_weight,
        "horizon_focus_gws": row.horizon_focus_gws,
        "safety_bias": row.safety_bias,
        "notes": row.notes,
        "model_profile_metadata": metadata,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def resolve_projection_profile(
    session: Session,
    entry_id: int | None = None,
    overrides: dict[str, object] | None = None,
) -> dict[str, object]:
    base = get_projection_profile(session, entry_id) if entry_id is not None else {**DEFAULT_PROJECTION_PROFILE, "entry_id": 0}
    merged = dict(base)
    if overrides:
        merged.update({key: value for key, value in overrides.items() if value is not None})

    preset_name = str(merged.get("profile_name") or "balanced")
    preset = PROFILE_PRESETS.get(preset_name, PROFILE_PRESETS["balanced"])
    for key in ("minutes_weight", "rotation_risk_penalty", "fixture_ease_weight", "horizon_focus_gws", "safety_bias"):
        merged[key] = overrides.get(key, merged.get(key, preset[key])) if overrides else merged.get(key, preset[key])
    if merged.get("model_profile_metadata") is None:
        merged["model_profile_metadata"] = {"preset": preset_name, "description": preset["description"]}
    return merged


def save_projection_profile(session: Session, entry_id: int, profile: dict[str, object]) -> dict[str, object]:
    row = session.get(UserProjectionProfile, entry_id)
    if row is None:
        row = UserProjectionProfile(entry_id=entry_id)

    row.profile_name = str(profile.get("profile_name") or "balanced")
    row.minutes_weight = float(profile.get("minutes_weight") or 1.0)
    row.rotation_risk_penalty = float(profile.get("rotation_risk_penalty") or 1.0)
    row.fixture_ease_weight = float(profile.get("fixture_ease_weight") or 1.0)
    row.horizon_focus_gws = int(profile.get("horizon_focus_gws") or 3)
    row.safety_bias = float(profile.get("safety_bias") or 0.5)
    row.notes = profile.get("notes") if isinstance(profile.get("notes"), str) or profile.get("notes") is None else None
    row.model_profile_metadata_json = json.dumps(profile.get("model_profile_metadata") or {}, default=str)
    session.add(row)
    session.commit()
    session.refresh(row)
    return get_projection_profile(session, entry_id)

