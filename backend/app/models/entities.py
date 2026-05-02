from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class RawBootstrapStatic(Base, TimestampMixin):
    __tablename__ = "raw_bootstrap_static"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)


class RawFixtures(Base, TimestampMixin):
    __tablename__ = "raw_fixtures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)


class RawPlayerSummary(Base, TimestampMixin):
    __tablename__ = "raw_player_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    player_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)


class RawEntryHistory(Base, TimestampMixin):
    __tablename__ = "raw_entry_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)


class RawEntryPicks(Base, TimestampMixin):
    __tablename__ = "raw_entry_picks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    event: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)


class SyncRun(Base, TimestampMixin):
    __tablename__ = "sync_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sync_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    entry_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    detail_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Team(Base, TimestampMixin):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    short_name: Mapped[str | None] = mapped_column(String(32), nullable=True)
    pulse_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    played: Mapped[int | None] = mapped_column(Integer, nullable=True)
    win: Mapped[int | None] = mapped_column(Integer, nullable=True)
    draw: Mapped[int | None] = mapped_column(Integer, nullable=True)
    loss: Mapped[int | None] = mapped_column(Integer, nullable=True)
    points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    form: Mapped[str | None] = mapped_column(String(32), nullable=True)
    strength: Mapped[int | None] = mapped_column(Integer, nullable=True)
    strength_overall_home: Mapped[int | None] = mapped_column(Integer, nullable=True)
    strength_overall_away: Mapped[int | None] = mapped_column(Integer, nullable=True)
    strength_attack_home: Mapped[int | None] = mapped_column(Integer, nullable=True)
    strength_attack_away: Mapped[int | None] = mapped_column(Integer, nullable=True)
    strength_defence_home: Mapped[int | None] = mapped_column(Integer, nullable=True)
    strength_defence_away: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extra_data: Mapped[str | None] = mapped_column(Text, nullable=True)


class ElementType(Base, TimestampMixin):
    __tablename__ = "element_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plural_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    plural_name_short: Mapped[str | None] = mapped_column(String(32), nullable=True)
    singular_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    singular_name_short: Mapped[str | None] = mapped_column(String(32), nullable=True)
    squad_select: Mapped[int | None] = mapped_column(Integer, nullable=True)
    squad_min_play: Mapped[int | None] = mapped_column(Integer, nullable=True)
    squad_max_play: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ui_shirt_specific: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    sub_positions_locked: Mapped[str | None] = mapped_column(Text, nullable=True)
    element_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extra_data: Mapped[str | None] = mapped_column(Text, nullable=True)


class Event(Base, TimestampMixin):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    deadline_time: Mapped[str | None] = mapped_column(String(64), nullable=True)
    release_time: Mapped[str | None] = mapped_column(String(64), nullable=True)
    average_entry_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    finished: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    data_checked: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    highest_scoring_entry: Mapped[int | None] = mapped_column(Integer, nullable=True)
    deadline_time_epoch: Mapped[int | None] = mapped_column(Integer, nullable=True)
    deadline_time_game_offset: Mapped[int | None] = mapped_column(Integer, nullable=True)
    highest_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_previous: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    is_current: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    is_next: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    cup_leagues_created: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    h2h_ko_matches_created: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    can_enter: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    can_manage: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    released: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    ranked_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    most_selected: Mapped[int | None] = mapped_column(Integer, nullable=True)
    most_transferred_in: Mapped[int | None] = mapped_column(Integer, nullable=True)
    top_element: Mapped[int | None] = mapped_column(Integer, nullable=True)
    top_element_info: Mapped[str | None] = mapped_column(Text, nullable=True)
    chip_plays: Mapped[str | None] = mapped_column(Text, nullable=True)
    extra_data: Mapped[str | None] = mapped_column(Text, nullable=True)


class Player(Base, TimestampMixin):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    team_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    element_type_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    second_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    web_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str | None] = mapped_column(String(8), nullable=True)
    now_cost: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost_change_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost_change_event: Mapped[int | None] = mapped_column(Integer, nullable=True)
    selected_by_percent: Mapped[str | None] = mapped_column(String(32), nullable=True)
    minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    points_per_game: Mapped[str | None] = mapped_column(String(32), nullable=True)
    form: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ict_index: Mapped[str | None] = mapped_column(String(32), nullable=True)
    influence: Mapped[str | None] = mapped_column(String(32), nullable=True)
    creativity: Mapped[str | None] = mapped_column(String(32), nullable=True)
    threat: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ep_next: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ep_this: Mapped[str | None] = mapped_column(String(32), nullable=True)
    chance_of_playing_next_round: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chance_of_playing_this_round: Mapped[int | None] = mapped_column(Integer, nullable=True)
    goals_scored: Mapped[int | None] = mapped_column(Integer, nullable=True)
    assists: Mapped[int | None] = mapped_column(Integer, nullable=True)
    clean_sheets: Mapped[int | None] = mapped_column(Integer, nullable=True)
    goals_conceded: Mapped[int | None] = mapped_column(Integer, nullable=True)
    own_goals: Mapped[int | None] = mapped_column(Integer, nullable=True)
    penalties_saved: Mapped[int | None] = mapped_column(Integer, nullable=True)
    penalties_missed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    yellow_cards: Mapped[int | None] = mapped_column(Integer, nullable=True)
    red_cards: Mapped[int | None] = mapped_column(Integer, nullable=True)
    saves: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bonus: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bps: Mapped[int | None] = mapped_column(Integer, nullable=True)
    starts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    expected_goals: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expected_assists: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expected_goal_involvements: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expected_goals_conceded: Mapped[str | None] = mapped_column(String(32), nullable=True)
    influence_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    influence_rank_type: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creativity_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creativity_rank_type: Mapped[int | None] = mapped_column(Integer, nullable=True)
    threat_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    threat_rank_type: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ict_index_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ict_index_rank_type: Mapped[int | None] = mapped_column(Integer, nullable=True)
    direct_freekicks_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    corners_and_indirect_freekicks_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    penalties_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    news: Mapped[str | None] = mapped_column(Text, nullable=True)
    news_added: Mapped[str | None] = mapped_column(String(64), nullable=True)
    extra_data: Mapped[str | None] = mapped_column(Text, nullable=True)


class Fixture(Base, TimestampMixin):
    __tablename__ = "fixtures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    finished: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    finished_provisional: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    kickoff_time: Mapped[str | None] = mapped_column(String(64), nullable=True)
    minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provisional_start_time: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    started: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    team_a: Mapped[int | None] = mapped_column(Integer, nullable=True)
    team_a_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    team_h: Mapped[int | None] = mapped_column(Integer, nullable=True)
    team_h_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    team_h_difficulty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    team_a_difficulty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pulse_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stats_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    extra_data: Mapped[str | None] = mapped_column(Text, nullable=True)


class PlayerGwHistory(Base, TimestampMixin):
    __tablename__ = "player_gw_history"
    __table_args__ = (
        UniqueConstraint("player_id", "round", "fixture", name="uq_player_gw_history_player_round_fixture"),
        Index("ix_player_gw_history_player_round", "player_id", "round"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    player_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    element: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fixture: Mapped[int | None] = mapped_column(Integer, nullable=True)
    opponent_team: Mapped[int | None] = mapped_column(Integer, nullable=True)
    round: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    goals_scored: Mapped[int | None] = mapped_column(Integer, nullable=True)
    assists: Mapped[int | None] = mapped_column(Integer, nullable=True)
    clean_sheets: Mapped[int | None] = mapped_column(Integer, nullable=True)
    goals_conceded: Mapped[int | None] = mapped_column(Integer, nullable=True)
    own_goals: Mapped[int | None] = mapped_column(Integer, nullable=True)
    penalties_saved: Mapped[int | None] = mapped_column(Integer, nullable=True)
    penalties_missed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    yellow_cards: Mapped[int | None] = mapped_column(Integer, nullable=True)
    red_cards: Mapped[int | None] = mapped_column(Integer, nullable=True)
    saves: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bonus: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bps: Mapped[int | None] = mapped_column(Integer, nullable=True)
    influence: Mapped[str | None] = mapped_column(String(32), nullable=True)
    creativity: Mapped[str | None] = mapped_column(String(32), nullable=True)
    threat: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ict_index: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expected_goals: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expected_assists: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expected_goal_involvements: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expected_goals_conceded: Mapped[str | None] = mapped_column(String(32), nullable=True)
    kickoff_time: Mapped[str | None] = mapped_column(String(64), nullable=True)
    was_home: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    team_h_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    team_a_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    transfers_balance: Mapped[int | None] = mapped_column(Integer, nullable=True)
    selected: Mapped[int | None] = mapped_column(Integer, nullable=True)
    transfers_in: Mapped[int | None] = mapped_column(Integer, nullable=True)
    transfers_out: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extra_data: Mapped[str | None] = mapped_column(Text, nullable=True)


class PlayerUpcomingFixture(Base, TimestampMixin):
    __tablename__ = "player_upcoming_fixtures"
    __table_args__ = (
        UniqueConstraint("player_id", "fixture", name="uq_player_upcoming_fixture_player_fixture"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    player_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    fixture: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event: Mapped[int | None] = mapped_column(Integer, nullable=True)
    opponent_team: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_home: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    difficulty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    kickoff_time: Mapped[str | None] = mapped_column(String(64), nullable=True)
    team_h: Mapped[int | None] = mapped_column(Integer, nullable=True)
    team_a: Mapped[int | None] = mapped_column(Integer, nullable=True)
    code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extra_data: Mapped[str | None] = mapped_column(Text, nullable=True)


class PlayerPastSeasonHistory(Base, TimestampMixin):
    __tablename__ = "player_past_season_history"
    __table_args__ = (
        UniqueConstraint("player_id", "season_name", name="uq_player_past_season_player_season"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    player_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    season_name: Mapped[str] = mapped_column(String(32), nullable=False)
    start_cost: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_cost: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    goals_scored: Mapped[int | None] = mapped_column(Integer, nullable=True)
    assists: Mapped[int | None] = mapped_column(Integer, nullable=True)
    clean_sheets: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bonus: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bps: Mapped[int | None] = mapped_column(Integer, nullable=True)
    influence: Mapped[str | None] = mapped_column(String(32), nullable=True)
    creativity: Mapped[str | None] = mapped_column(String(32), nullable=True)
    threat: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ict_index: Mapped[str | None] = mapped_column(String(32), nullable=True)
    extra_data: Mapped[str | None] = mapped_column(Text, nullable=True)


class UsersFplEntry(Base, TimestampMixin):
    __tablename__ = "users_fpl_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_first_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    player_last_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    player_region_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    player_region_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    player_region_short_iso: Mapped[str | None] = mapped_column(String(16), nullable=True)
    name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    summary_overall_points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary_overall_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary_event_points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    current_event: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    extra_data: Mapped[str | None] = mapped_column(Text, nullable=True)


class UserEntryHistory(Base, TimestampMixin):
    __tablename__ = "user_entry_history"
    __table_args__ = (
        UniqueConstraint("entry_id", "event", name="uq_user_entry_history_entry_event"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    event: Mapped[int] = mapped_column(Integer, nullable=False)
    points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rank_sort: Mapped[int | None] = mapped_column(Integer, nullable=True)
    overall_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event_transfers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event_transfers_cost: Mapped[int | None] = mapped_column(Integer, nullable=True)
    points_on_bench: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extra_data: Mapped[str | None] = mapped_column(Text, nullable=True)


class UserPick(Base, TimestampMixin):
    __tablename__ = "user_picks"
    __table_args__ = (
        UniqueConstraint("entry_id", "event", "element", name="uq_user_pick_entry_event_element"),
        Index("ix_user_picks_entry_event", "entry_id", "event"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    event: Mapped[int] = mapped_column(Integer, nullable=False)
    element: Mapped[int] = mapped_column(Integer, nullable=False)
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    multiplier: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_captain: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    is_vice_captain: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    purchase_price: Mapped[int | None] = mapped_column(Integer, nullable=True)
    selling_price: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extra_data: Mapped[str | None] = mapped_column(Text, nullable=True)


class UserChipState(Base, TimestampMixin):
    __tablename__ = "user_chip_state"
    __table_args__ = (
        UniqueConstraint("entry_id", "event", "chip_name", name="uq_user_chip_entry_event_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    event: Mapped[int] = mapped_column(Integer, nullable=False)
    chip_name: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    played_time: Mapped[str | None] = mapped_column(String(64), nullable=True)
    stop_event: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extra_data: Mapped[str | None] = mapped_column(Text, nullable=True)


class UserPreference(Base, TimestampMixin):
    __tablename__ = "user_preferences"

    entry_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    max_hit: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    planning_horizon_gws: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    allow_chip_usage: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    allow_hits: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class UserExcludedPlayer(Base, TimestampMixin):
    __tablename__ = "user_excluded_players"
    __table_args__ = (
        UniqueConstraint("entry_id", "player_id", name="uq_user_excluded_player_entry_player"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    player_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)


class UserLockedPlayer(Base, TimestampMixin):
    __tablename__ = "user_locked_players"
    __table_args__ = (
        UniqueConstraint("entry_id", "player_id", name="uq_user_locked_player_entry_player"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    player_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)


class UserPreferredTeam(Base, TimestampMixin):
    __tablename__ = "user_preferred_teams"
    __table_args__ = (
        UniqueConstraint("entry_id", "team_id", name="uq_user_preferred_team_entry_team"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    team_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)


class UserBannedTeam(Base, TimestampMixin):
    __tablename__ = "user_banned_teams"
    __table_args__ = (
        UniqueConstraint("entry_id", "team_id", name="uq_user_banned_team_entry_team"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    team_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)


class UserProjectionProfile(Base, TimestampMixin):
    __tablename__ = "user_projection_profiles"

    entry_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile_name: Mapped[str] = mapped_column(String(32), nullable=False, default="balanced")
    minutes_weight: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    rotation_risk_penalty: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    fixture_ease_weight: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    horizon_focus_gws: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    safety_bias: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    model_profile_metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)


class ProjectionRun(Base, TimestampMixin):
    __tablename__ = "projection_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_event: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    projection_horizons_available: Mapped[str] = mapped_column(Text, nullable=False)


class PlayerFeatureSnapshot(Base):
    __tablename__ = "player_feature_snapshots"
    __table_args__ = (
        UniqueConstraint("projection_run_id", "player_id", name="uq_player_feature_snapshot_run_player"),
        Index("ix_player_feature_snapshot_run_player", "projection_run_id", "player_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    projection_run_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    player_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    current_event: Mapped[int | None] = mapped_column(Integer, nullable=True)
    price: Mapped[int | None] = mapped_column(Integer, nullable=True)
    selected_by_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    form: Mapped[float | None] = mapped_column(Float, nullable=True)
    points_per_game: Mapped[float | None] = mapped_column(Float, nullable=True)
    influence: Mapped[float | None] = mapped_column(Float, nullable=True)
    creativity: Mapped[float | None] = mapped_column(Float, nullable=True)
    threat: Mapped[float | None] = mapped_column(Float, nullable=True)
    ict_index: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_points_last_3: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_points_last_5: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_points_last_8: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_minutes_last_3: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_minutes_last_5: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_minutes_last_8: Mapped[float | None] = mapped_column(Float, nullable=True)
    starts_last_3: Mapped[int | None] = mapped_column(Integer, nullable=True)
    starts_last_5: Mapped[int | None] = mapped_column(Integer, nullable=True)
    starts_last_8: Mapped[int | None] = mapped_column(Integer, nullable=True)
    next_fixture_is_home: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    next_fixture_difficulty: Mapped[float | None] = mapped_column(Float, nullable=True)
    next_3_fixture_difficulty_avg: Mapped[float | None] = mapped_column(Float, nullable=True)
    next_5_fixture_difficulty_avg: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str | None] = mapped_column(String(8), nullable=True)
    chance_of_playing_next_round: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chance_of_playing_this_round: Mapped[int | None] = mapped_column(Integer, nullable=True)
    team_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    element_type_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class PlayerProjection(Base):
    __tablename__ = "player_projections"
    __table_args__ = (
        UniqueConstraint("projection_run_id", "player_id", name="uq_player_projection_run_player"),
        Index("ix_player_projection_run_player", "projection_run_id", "player_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    projection_run_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    player_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    projected_points_next_1: Mapped[float | None] = mapped_column(Float, nullable=True)
    projected_points_next_3: Mapped[float | None] = mapped_column(Float, nullable=True)
    projected_points_next_5: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence_label: Mapped[str | None] = mapped_column(String(16), nullable=True)
    availability_flag: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class OptimizerRun(Base, TimestampMixin):
    __tablename__ = "optimizer_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    projection_run_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    planning_horizon_gws: Mapped[int] = mapped_column(Integer, nullable=False)
    max_hit: Mapped[int] = mapped_column(Integer, nullable=False)
    allow_hits: Mapped[bool] = mapped_column(Boolean, nullable=False)
    allow_chip_usage: Mapped[bool] = mapped_column(Boolean, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class OptimizerPlanResult(Base, TimestampMixin):
    __tablename__ = "optimizer_plan_results"
    __table_args__ = (
        Index("ix_optimizer_plan_result_run_rank", "optimizer_run_id", "plan_rank"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    optimizer_run_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    plan_rank: Mapped[int] = mapped_column(Integer, nullable=False)
    plan_type: Mapped[str] = mapped_column(String(32), nullable=False)
    chip_used: Mapped[str] = mapped_column(String(32), nullable=False, default="none")
    transfer_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    transfer_hit_cost: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    projected_points_next_1: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    projected_points_next_3: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    projected_points_next_5: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    projected_gain_vs_current: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    captain_player_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    vice_captain_player_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    constraint_notes_json: Mapped[str | None] = mapped_column(Text, nullable=True)


class OptimizerPlanTransfer(Base, TimestampMixin):
    __tablename__ = "optimizer_plan_transfers"
    __table_args__ = (
        Index("ix_optimizer_plan_transfer_plan", "optimizer_plan_result_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    optimizer_plan_result_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    direction: Mapped[str] = mapped_column(String(8), nullable=False)
    player_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    related_player_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)


class OptimizerPlanLineup(Base, TimestampMixin):
    __tablename__ = "optimizer_plan_lineups"
    __table_args__ = (
        Index("ix_optimizer_plan_lineup_plan_role", "optimizer_plan_result_id", "lineup_role"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    optimizer_plan_result_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    player_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    lineup_role: Mapped[str] = mapped_column(String(32), nullable=False)
    bench_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    multiplier: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
