
from typing import Optional, Literal
from datetime import datetime, timezone

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    field_validator,
    model_validator
)


class TelemetrySchema(BaseModel):

    model_config = ConfigDict(
        allow_inf_nan=False,
        str_strip_whitespace=True
    )

    # ==========================================
    # MACHINE IDENTIFICATION
    # ==========================================

    machine_id: str = Field(min_length=1)

    machine_name: str = Field(min_length=1)

    timestamp: datetime

    # ==========================================
    # SENSOR TELEMETRY
    # ==========================================

    temperature: float

    vibration: float = Field(ge=0)

    rpm: float = Field(ge=0)

    power_kw: float = Field(ge=0)

    # ==========================================
    # MACHINE CONDITION
    # ==========================================

    degradation: float = Field(
        ge=0,
        le=1
    )

    operating_cycles: int = Field(ge=0)

    fault: Optional[Literal[
        "OVERHEATING",
        "BEARING_FAULT",
        "OVERLOAD"
    ]] = None

    status: Literal[
        "NORMAL",
        "WARNING",
        "CRITICAL"
    ]

    # ==========================================
    # PRODUCTION TELEMETRY
    # ==========================================

    planned_seconds: float = Field(
        default=0,
        ge=0
    )

    running_seconds: float = Field(
        default=0,
        ge=0
    )

    total_units: int = Field(
        default=0,
        ge=0
    )

    good_units: int = Field(
        default=0,
        ge=0
    )

    ideal_units: float = Field(
        default=0,
        ge=0
    )

    energy_kwh: float = Field(
        default=0,
        ge=0
    )

    # ==========================================
    # TIMESTAMP VALIDATION
    # ==========================================

    @field_validator("timestamp")
    @classmethod
    def validate_timestamp(cls, value):

        if (
            value.tzinfo is None
            or value.utcoffset() is None
        ):

            raise ValueError(
                "Timestamp must include timezone"
            )

        return value.astimezone(timezone.utc)

    # ==========================================
    # PRODUCTION VALIDATION
    # ==========================================

    @model_validator(mode="after")
    def validate_production(self):

        if self.running_seconds > self.planned_seconds:

            raise ValueError(
                "Running time cannot exceed planned time"
            )

        if self.good_units > self.total_units:

            raise ValueError(
                "Good units cannot exceed total units"
            )

        if (
            self.running_seconds == 0
            and self.total_units > 0
        ):

            raise ValueError(
                "Stopped machines cannot produce units"
            )

        return self
