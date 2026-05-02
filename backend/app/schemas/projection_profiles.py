from datetime import datetime

from pydantic import BaseModel, Field


class ProjectionProfileResponse(BaseModel):
    entry_id: int
    profile_name: str
    minutes_weight: float = Field(ge=0.5, le=2.0)
    rotation_risk_penalty: float = Field(ge=0.5, le=2.0)
    fixture_ease_weight: float = Field(ge=0.5, le=2.0)
    horizon_focus_gws: int = Field(ge=1, le=5)
    safety_bias: float = Field(ge=0.0, le=1.0)
    notes: str | None = None
    model_profile_metadata: dict[str, object] | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

