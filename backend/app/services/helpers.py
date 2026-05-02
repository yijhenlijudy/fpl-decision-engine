from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import func
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.models import SyncRun


def json_dumps(data: Any) -> str:
    return json.dumps(data, default=str, separators=(",", ":"))


def split_known_fields(record: dict[str, Any], known_keys: set[str]) -> str | None:
    extra = {key: value for key, value in record.items() if key not in known_keys}
    return json_dumps(extra) if extra else None


def upsert_rows(
    session: Session,
    model: Any,
    rows: list[dict[str, Any]],
    conflict_columns: list[str],
    update_columns: list[str] | None = None,
) -> int:
    if not rows:
        return 0
    update_columns = update_columns or [
        column.name
        for column in model.__table__.columns
        if column.name not in {"created_at", "updated_at", *conflict_columns}
    ]

    # SQLite has a bound-variable limit, so wide tables like `players` need batched upserts.
    max_sqlite_variables = 900
    columns_per_row = max(len(row) for row in rows)
    batch_size = max(1, max_sqlite_variables // max(1, columns_per_row))

    for start in range(0, len(rows), batch_size):
        batch = rows[start : start + batch_size]
        stmt = insert(model).values(batch)
        update_mapping = {column: getattr(stmt.excluded, column) for column in update_columns}
        if "updated_at" in model.__table__.columns:
            update_mapping["updated_at"] = func.now()
        stmt = stmt.on_conflict_do_update(index_elements=conflict_columns, set_=update_mapping)
        session.execute(stmt)

    return len(rows)


def create_sync_run(session: Session, sync_type: str, entry_id: int | None = None) -> SyncRun:
    sync_run = SyncRun(
        sync_type=sync_type,
        status="running",
        entry_id=entry_id,
        started_at=datetime.utcnow(),
    )
    session.add(sync_run)
    session.commit()
    session.refresh(sync_run)
    return sync_run


def finish_sync_run(session: Session, sync_run: SyncRun, status: str, detail: dict[str, Any]) -> None:
    sync_run.status = status
    sync_run.finished_at = datetime.utcnow()
    sync_run.detail_json = json_dumps(detail)
    session.add(sync_run)
    session.commit()
