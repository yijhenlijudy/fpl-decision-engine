from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Player,
    Team,
    UserBannedTeam,
    UserExcludedPlayer,
    UserLockedPlayer,
    UserPreference,
    UserPreferredTeam,
)
from app.schemas.preferences import BasePreferenceUpdate


DEFAULT_PREFERENCES = {
    "max_hit": 4,
    "planning_horizon_gws": 3,
    "allow_chip_usage": True,
    "allow_hits": True,
    "notes": None,
}


def _ensure_preferences_row(session: Session, entry_id: int) -> UserPreference:
    preference = session.get(UserPreference, entry_id)
    if preference is None:
        preference = UserPreference(entry_id=entry_id, **DEFAULT_PREFERENCES)
        session.add(preference)
        session.commit()
        session.refresh(preference)
    return preference


def _player_exists(session: Session, player_id: int) -> None:
    if session.get(Player, player_id) is None:
        raise HTTPException(status_code=404, detail=f"Player {player_id} does not exist.")


def _team_exists(session: Session, team_id: int) -> None:
    if session.get(Team, team_id) is None:
        raise HTTPException(status_code=404, detail=f"Team {team_id} does not exist.")


def get_preferences(session: Session, entry_id: int) -> dict[str, object | None]:
    preference = session.get(UserPreference, entry_id)

    excluded_player_ids = list(
        session.scalars(
            select(UserExcludedPlayer.player_id)
            .where(UserExcludedPlayer.entry_id == entry_id)
            .order_by(UserExcludedPlayer.player_id)
        ).all()
    )
    locked_player_ids = list(
        session.scalars(
            select(UserLockedPlayer.player_id)
            .where(UserLockedPlayer.entry_id == entry_id)
            .order_by(UserLockedPlayer.player_id)
        ).all()
    )
    preferred_team_ids = list(
        session.scalars(
            select(UserPreferredTeam.team_id)
            .where(UserPreferredTeam.entry_id == entry_id)
            .order_by(UserPreferredTeam.team_id)
        ).all()
    )
    banned_team_ids = list(
        session.scalars(
            select(UserBannedTeam.team_id)
            .where(UserBannedTeam.entry_id == entry_id)
            .order_by(UserBannedTeam.team_id)
        ).all()
    )

    if preference is None:
        return {
            "entry_id": entry_id,
            **DEFAULT_PREFERENCES,
            "excluded_player_ids": excluded_player_ids,
            "locked_player_ids": locked_player_ids,
            "preferred_team_ids": preferred_team_ids,
            "banned_team_ids": banned_team_ids,
            "created_at": None,
            "updated_at": None,
        }

    return {
        "entry_id": entry_id,
        "max_hit": preference.max_hit,
        "planning_horizon_gws": preference.planning_horizon_gws,
        "allow_chip_usage": preference.allow_chip_usage,
        "allow_hits": preference.allow_hits,
        "notes": preference.notes,
        "excluded_player_ids": excluded_player_ids,
        "locked_player_ids": locked_player_ids,
        "preferred_team_ids": preferred_team_ids,
        "banned_team_ids": banned_team_ids,
        "created_at": preference.created_at,
        "updated_at": preference.updated_at,
    }


def replace_preferences(session: Session, entry_id: int, payload: BasePreferenceUpdate) -> dict[str, object | None]:
    preference = _ensure_preferences_row(session, entry_id)
    preference.max_hit = payload.max_hit
    preference.planning_horizon_gws = payload.planning_horizon_gws
    preference.allow_chip_usage = payload.allow_chip_usage
    preference.allow_hits = payload.allow_hits
    preference.notes = payload.notes
    session.add(preference)
    session.commit()
    return get_preferences(session, entry_id)


def add_excluded_player(session: Session, entry_id: int, player_id: int) -> dict[str, object | None]:
    _ensure_preferences_row(session, entry_id)
    _player_exists(session, player_id)
    if session.scalar(
        select(UserLockedPlayer.id).where(UserLockedPlayer.entry_id == entry_id, UserLockedPlayer.player_id == player_id)
    ):
        raise HTTPException(status_code=409, detail=f"Player {player_id} is already locked.")
    existing = session.scalar(
        select(UserExcludedPlayer.id).where(
            UserExcludedPlayer.entry_id == entry_id,
            UserExcludedPlayer.player_id == player_id,
        )
    )
    if existing is None:
        session.add(UserExcludedPlayer(entry_id=entry_id, player_id=player_id))
        session.commit()
    return get_preferences(session, entry_id)


def remove_excluded_player(session: Session, entry_id: int, player_id: int) -> dict[str, object | None]:
    row = session.scalar(
        select(UserExcludedPlayer).where(
            UserExcludedPlayer.entry_id == entry_id,
            UserExcludedPlayer.player_id == player_id,
        )
    )
    if row is not None:
        session.delete(row)
        session.commit()
    return get_preferences(session, entry_id)


def add_locked_player(session: Session, entry_id: int, player_id: int) -> dict[str, object | None]:
    _ensure_preferences_row(session, entry_id)
    _player_exists(session, player_id)
    if session.scalar(
        select(UserExcludedPlayer.id).where(
            UserExcludedPlayer.entry_id == entry_id,
            UserExcludedPlayer.player_id == player_id,
        )
    ):
        raise HTTPException(status_code=409, detail=f"Player {player_id} is already excluded.")
    existing = session.scalar(
        select(UserLockedPlayer.id).where(UserLockedPlayer.entry_id == entry_id, UserLockedPlayer.player_id == player_id)
    )
    if existing is None:
        session.add(UserLockedPlayer(entry_id=entry_id, player_id=player_id))
        session.commit()
    return get_preferences(session, entry_id)


def remove_locked_player(session: Session, entry_id: int, player_id: int) -> dict[str, object | None]:
    row = session.scalar(
        select(UserLockedPlayer).where(
            UserLockedPlayer.entry_id == entry_id,
            UserLockedPlayer.player_id == player_id,
        )
    )
    if row is not None:
        session.delete(row)
        session.commit()
    return get_preferences(session, entry_id)


def add_preferred_team(session: Session, entry_id: int, team_id: int) -> dict[str, object | None]:
    _ensure_preferences_row(session, entry_id)
    _team_exists(session, team_id)
    if session.scalar(
        select(UserBannedTeam.id).where(UserBannedTeam.entry_id == entry_id, UserBannedTeam.team_id == team_id)
    ):
        raise HTTPException(status_code=409, detail=f"Team {team_id} is already banned.")
    existing = session.scalar(
        select(UserPreferredTeam.id).where(UserPreferredTeam.entry_id == entry_id, UserPreferredTeam.team_id == team_id)
    )
    if existing is None:
        session.add(UserPreferredTeam(entry_id=entry_id, team_id=team_id))
        session.commit()
    return get_preferences(session, entry_id)


def remove_preferred_team(session: Session, entry_id: int, team_id: int) -> dict[str, object | None]:
    row = session.scalar(
        select(UserPreferredTeam).where(
            UserPreferredTeam.entry_id == entry_id,
            UserPreferredTeam.team_id == team_id,
        )
    )
    if row is not None:
        session.delete(row)
        session.commit()
    return get_preferences(session, entry_id)


def add_banned_team(session: Session, entry_id: int, team_id: int) -> dict[str, object | None]:
    _ensure_preferences_row(session, entry_id)
    _team_exists(session, team_id)
    if session.scalar(
        select(UserPreferredTeam.id).where(UserPreferredTeam.entry_id == entry_id, UserPreferredTeam.team_id == team_id)
    ):
        raise HTTPException(status_code=409, detail=f"Team {team_id} is already preferred.")
    existing = session.scalar(
        select(UserBannedTeam.id).where(UserBannedTeam.entry_id == entry_id, UserBannedTeam.team_id == team_id)
    )
    if existing is None:
        session.add(UserBannedTeam(entry_id=entry_id, team_id=team_id))
        session.commit()
    return get_preferences(session, entry_id)


def remove_banned_team(session: Session, entry_id: int, team_id: int) -> dict[str, object | None]:
    row = session.scalar(
        select(UserBannedTeam).where(
            UserBannedTeam.entry_id == entry_id,
            UserBannedTeam.team_id == team_id,
        )
    )
    if row is not None:
        session.delete(row)
        session.commit()
    return get_preferences(session, entry_id)
