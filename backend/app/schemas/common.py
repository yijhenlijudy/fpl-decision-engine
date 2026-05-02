from datetime import datetime

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    app_env: str
    db_path: str


class SyncResponse(BaseModel):
    sync_type: str
    status: str
    counts: dict[str, int]
    synced_at: datetime
    entry_id: int | None = None
    latest_event: int | None = None
