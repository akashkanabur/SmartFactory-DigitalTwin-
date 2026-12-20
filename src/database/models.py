
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Float,
    UniqueConstraint,
    CheckConstraint,
    Index,
    text
)

from src.database.database import Base


# ==========================================
# MACHINE TELEMETRY MODEL
# ==========================================

class Telemetry(Base):

    __tablename__ = "telemetry"

    # ======================================
    # PRIMARY KEY
    # ======================================

    id = Column(
        Integer,
        primary_key=True
    )

    # ======================================
    # MACHINE IDENTIFICATION
    # ======================================

    machine_id = Column(
        String,
        nullable=False,
        index=True
    )

    machine_name = Column(
        String,
        nullable=False
    )

    timestamp = Column(
        String,
        nullable=False,
        index=True
    )

    # ======================================
    # SENSOR TELEMETRY
    # ======================================

    temperature = Column(
        Float,
        nullable=False
    )

    vibration = Column(
        Float,
        nullable=False
    )

    rpm = Column(
        Float,
        nullable=False
    )

    power_kw = Column(
        Float,
        nullable=False
    )

    # ======================================
    # MACHINE CONDITION
    # ======================================

    degradation = Column(
        Float,
        nullable=False
    )

    operating_cycles = Column(
        Integer,
        nullable=False
    )

    fault = Column(
        String,
        nullable=True
    )

    status = Column(
        String,
        nullable=False
    )

    # ======================================
    # PRODUCTION TELEMETRY
    # ======================================

    planned_seconds = Column(
        Float,
        nullable=False,
        default=0,
        server_default=text("0")
    )

    running_seconds = Column(
        Float,
        nullable=False,
        default=0,
        server_default=text("0")
    )

    total_units = Column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0")
    )

    good_units = Column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0")
    )

    ideal_units = Column(
        Float,
        nullable=False,
        default=0,
        server_default=text("0")
    )

    energy_kwh = Column(
        Float,
        nullable=False,
        default=0,
        server_default=text("0")
    )

    # ======================================
    # DATABASE CONSTRAINTS AND INDEXES
    # ======================================

    __table_args__ = (

        UniqueConstraint(
            "machine_id",
            "timestamp",
            name="unique_machine_reading"
        ),

        CheckConstraint(
            "length(trim(machine_id)) > 0",
            name="valid_telemetry_machine_id"
        ),

        CheckConstraint(
            "length(trim(machine_name)) > 0",
            name="valid_telemetry_machine_name"
        ),

        CheckConstraint(
            "length(trim(timestamp)) > 0",
            name="valid_telemetry_timestamp"
        ),

        CheckConstraint(
            "vibration >= 0",
            name="valid_vibration"
        ),

        CheckConstraint(
            "rpm >= 0",
            name="valid_rpm"
        ),

        CheckConstraint(
            "power_kw >= 0",
            name="valid_power"
        ),

        CheckConstraint(
            "degradation >= 0 AND degradation <= 1",
            name="valid_degradation"
        ),

        CheckConstraint(
            "operating_cycles >= 0",
            name="valid_operating_cycles"
        ),

        CheckConstraint(
            "status IN ('NORMAL', 'WARNING', 'CRITICAL')",
            name="valid_status"
        ),

        CheckConstraint(
            "fault IS NULL OR fault IN "
            "('OVERHEATING', 'BEARING_FAULT', 'OVERLOAD')",
            name="valid_fault"
        ),

        CheckConstraint(
            "planned_seconds >= 0",
            name="valid_planned_time"
        ),

        CheckConstraint(
            "running_seconds >= 0 AND "
            "running_seconds <= planned_seconds",
            name="valid_running_time"
        ),

        CheckConstraint(
            "total_units >= 0",
            name="valid_total_units"
        ),

        CheckConstraint(
            "good_units >= 0 AND "
            "good_units <= total_units",
            name="valid_good_units"
        ),

        CheckConstraint(
            "running_seconds > 0 OR total_units = 0",
            name="valid_stopped_production"
        ),

        CheckConstraint(
            "ideal_units >= 0",
            name="valid_ideal_units"
        ),

        CheckConstraint(
            "energy_kwh >= 0",
            name="valid_energy"
        ),

        Index(
            "idx_machine_history",
            "machine_id",
            "id"
        ),
    )


# ==========================================
# INTELLIGENT MACHINE ALERT MODEL
# ==========================================

class Alert(Base):

    __tablename__ = "alerts"

    # ======================================
    # PRIMARY KEY
    # ======================================

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    # ======================================
    # MACHINE IDENTIFICATION
    # ======================================

    machine_id = Column(
        String,
        nullable=False,
        index=True
    )

    machine_name = Column(
        String,
        nullable=False
    )

    # ======================================
    # ALERT CLASSIFICATION
    # ======================================

    alert_type = Column(
        String,
        nullable=False
    )

    severity = Column(
        String,
        nullable=False,
        index=True
    )

    source = Column(
        String,
        nullable=False
    )

    # ======================================
    # ALERT INFORMATION
    # ======================================

    message = Column(
        Text,
        nullable=False
    )

    recommendation = Column(
        Text,
        nullable=False
    )

    # ======================================
    # ALERT LIFECYCLE
    # ======================================

    status = Column(
        String,
        nullable=False,
        default="ACTIVE",
        server_default="ACTIVE",
        index=True
    )

    created_at = Column(
        String,
        nullable=False
    )

    last_seen = Column(
        String,
        nullable=False
    )

    resolved_at = Column(
        String,
        nullable=True
    )

    occurrences = Column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1")
    )

    # ======================================
    # ALERT CONSTRAINTS AND INDEXES
    # ======================================

    __table_args__ = (

        CheckConstraint(
            "length(trim(machine_id)) > 0",
            name="valid_alert_machine_id"
        ),

        CheckConstraint(
            "length(trim(machine_name)) > 0",
            name="valid_alert_machine_name"
        ),

        CheckConstraint(
            "length(trim(alert_type)) > 0",
            name="valid_alert_type"
        ),

        CheckConstraint(
            "severity IN ('WARNING', 'CRITICAL')",
            name="valid_alert_severity"
        ),

        CheckConstraint(
            "status IN ('ACTIVE', 'RESOLVED')",
            name="valid_alert_status"
        ),

        CheckConstraint(
            "length(trim(source)) > 0",
            name="valid_alert_source"
        ),

        CheckConstraint(
            "length(trim(message)) > 0",
            name="valid_alert_message"
        ),

        CheckConstraint(
            "length(trim(recommendation)) > 0",
            name="valid_alert_recommendation"
        ),

        CheckConstraint(
            "occurrences >= 1",
            name="valid_alert_occurrences"
        ),

        CheckConstraint(
            "length(trim(created_at)) > 0 AND "
            "length(trim(last_seen)) > 0",
            name="valid_alert_timestamps"
        ),

        CheckConstraint(
            "(status = 'ACTIVE' AND resolved_at IS NULL) "
            "OR "
            "(status = 'RESOLVED' AND resolved_at IS NOT NULL)",
            name="valid_alert_lifecycle"
        ),

        # Only one active alert of each type
        # is permitted for an individual machine.

        Index(
            "idx_unique_active_alert",
            "machine_id",
            "alert_type",
            unique=True,
            sqlite_where=text("status = 'ACTIVE'")
        ),

        # Optimize machine-specific alert queries.

        Index(
            "idx_alert_machine_status",
            "machine_id",
            "status"
        ),

        # Optimize active alert severity filtering.

        Index(
            "idx_alert_status_severity",
            "status",
            "severity"
        ),

        # Optimize machine alert history.

        Index(
            "idx_alert_machine_history",
            "machine_id",
            "id"
        ),
    )
