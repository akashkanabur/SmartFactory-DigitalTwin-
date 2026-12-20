
import time
import logging

from datetime import datetime, timezone

from src.alerts.engine import alert_engine
from src.database.models import Alert
from src.ml.inference import IntelligenceEngine


logger = logging.getLogger(__name__)


# ==========================================
# ALERT SERVICE CONFIGURATION
# ==========================================

# An alert must remain undetected for this
# duration before it is resolved.

ALERT_RESOLUTION_DELAY = 6.0


# Prevent repeated model initialization
# attempts when ML models are unavailable.

ML_RETRY_INTERVAL = 30.0


# ==========================================
# ALERT LIFECYCLE SERVICE
# ==========================================

class AlertService:

    def __init__(self):

        self.intelligence_engine = None

        self.last_ml_failure = None

    # ======================================
    # TIMESTAMP VALIDATION
    # ======================================

    @staticmethod
    def parse_timestamp(timestamp):

        if isinstance(timestamp, datetime):

            parsed = timestamp

        else:

            parsed = datetime.fromisoformat(
                timestamp.replace("Z", "+00:00")
            )

        if parsed.tzinfo is None:

            raise ValueError(
                "Alert timestamp must include timezone"
            )

        return parsed.astimezone(timezone.utc)

    # ======================================
    # MACHINE LEARNING PREDICTION
    # ======================================

    def get_prediction(self, reading):

        current_time = time.monotonic()

        # Avoid repeatedly loading unavailable models.

        if self.last_ml_failure is not None:

            elapsed = (
                current_time - self.last_ml_failure
            )

            if elapsed < ML_RETRY_INTERVAL:

                return None

        try:

            if self.intelligence_engine is None:

                self.intelligence_engine = (
                    IntelligenceEngine()
                )

                logger.info(
                    "Alert service ML engine initialized"
                )

            prediction = (
                self.intelligence_engine.predict(
                    reading
                )
            )

            if not isinstance(prediction, dict):

                raise ValueError(
                    "Invalid ML prediction response"
                )

            if not isinstance(
                prediction.get("is_anomaly"),
                bool
            ):

                raise ValueError(
                    "Invalid anomaly prediction"
                )

            if (
                prediction.get("risk_applicable", True)
                and prediction.get("failure_risk") is None
            ):

                raise ValueError(
                    "Missing applicable ML risk score"
                )

            self.last_ml_failure = None

            return prediction

        except Exception:

            self.last_ml_failure = time.monotonic()

            self.intelligence_engine = None

            logger.exception(
                "ML prediction unavailable for %s",
                reading["machine_id"]
            )

            return None

    # ======================================
    # EVALUATE MACHINE CONDITIONS
    # ======================================

    def evaluate_conditions(self, reading):

        # Sensor, degradation and fault alerts
        # must continue even when ML fails.

        detected_alerts = alert_engine.evaluate(
            reading,
            prediction=None
        )

        prediction = self.get_prediction(reading)

        ml_available = prediction is not None

        if ml_available:

            try:

                ml_alerts = (
                    alert_engine.check_ml_prediction(
                        reading,
                        prediction
                    )
                )

                detected_alerts.extend(
                    ml_alerts
                )

            except Exception:

                ml_available = False

                self.last_ml_failure = time.monotonic()

                logger.exception(
                    "ML alert evaluation failed for %s",
                    reading["machine_id"]
                )

        detected_alerts.sort(

            key=lambda alert: (

                alert["severity"] != "CRITICAL",

                alert["alert_type"]
            )
        )

        return detected_alerts, ml_available

    # ======================================
    # FETCH ACTIVE MACHINE ALERTS
    # ======================================

    def get_active_alerts(self, db, machine_id):

        return (

            db.query(Alert)

            .filter(
                Alert.machine_id == machine_id,
                Alert.status == "ACTIVE"
            )

            .all()
        )

    # ======================================
    # CREATE NEW ALERT
    # ======================================

    def create_alert_record(
        self,
        db,
        detected,
        timestamp
    ):

        new_alert = Alert(

            machine_id=detected["machine_id"],

            machine_name=detected["machine_name"],

            alert_type=detected["alert_type"],

            severity=detected["severity"],

            message=detected["message"],

            recommendation=detected["recommendation"],

            source=detected["source"],

            status="ACTIVE",

            created_at=timestamp,

            last_seen=timestamp,

            occurrences=1
        )

        db.add(new_alert)

        logger.info(
            "ALERT CREATED | %s | %s | %s",
            detected["machine_id"],
            detected["alert_type"],
            detected["severity"]
        )

    # ======================================
    # UPDATE EXISTING ALERT
    # ======================================

    def update_alert_record(
        self,
        existing,
        detected,
        timestamp
    ):

        incoming_time = self.parse_timestamp(
            timestamp
        )

        last_seen = self.parse_timestamp(
            existing.last_seen
        )

        # Ignore duplicate or older observations.

        if incoming_time <= last_seen:

            return False

        previous_severity = existing.severity

        existing.severity = detected["severity"]

        existing.message = detected["message"]

        existing.recommendation = (
            detected["recommendation"]
        )

        existing.last_seen = timestamp

        existing.occurrences = (
            (existing.occurrences or 0) + 1
        )

        if previous_severity != existing.severity:

            logger.info(
                "ALERT SEVERITY CHANGED | "
                "%s | %s | %s -> %s",

                existing.machine_id,

                existing.alert_type,

                previous_severity,

                existing.severity
            )

        return True

    # ======================================
    # CHECK ALERT RESOLUTION ELIGIBILITY
    # ======================================

    def can_resolve_alert(
        self,
        existing,
        timestamp,
        ml_available
    ):

        # Never resolve ML alerts merely because
        # the prediction engine is unavailable.

        if (
            existing.source == "MACHINE_LEARNING"
            and not ml_available
        ):

            return False

        incoming_time = self.parse_timestamp(
            timestamp
        )

        last_seen = self.parse_timestamp(
            existing.last_seen
        )

        elapsed = (
            incoming_time - last_seen
        ).total_seconds()

        # Older telemetry must not resolve
        # a newer alert.

        if elapsed <= 0:

            return False

        # Wait before resolving transient alerts.

        return elapsed >= ALERT_RESOLUTION_DELAY

    # ======================================
    # RESOLVE EXISTING ALERT
    # ======================================

    def resolve_alert_record(
        self,
        existing,
        timestamp
    ):

        existing.status = "RESOLVED"

        existing.resolved_at = timestamp

        logger.info(
            "ALERT RESOLVED | %s | %s",

            existing.machine_id,

            existing.alert_type
        )

    # ======================================
    # PROCESS INCOMING MACHINE TELEMETRY
    # ======================================

    def process_telemetry(self, db, reading):

        machine_id = reading["machine_id"]

        timestamp = reading["timestamp"]

        self.parse_timestamp(timestamp)

        # ==================================
        # EVALUATE ALL ALERT CONDITIONS
        # ==================================

        (
            detected_alerts,
            ml_available

        ) = self.evaluate_conditions(reading)

        # ==================================
        # FETCH CURRENT ACTIVE ALERTS
        # ==================================

        active_alerts = self.get_active_alerts(
            db,
            machine_id
        )

        existing_alerts = {

            alert.alert_type: alert

            for alert in active_alerts
        }

        detected_types = set()

        created = 0

        updated = 0

        resolved = 0

        skipped = 0

        # ==================================
        # CREATE OR UPDATE DETECTED ALERTS
        # ==================================

        for detected in detected_alerts:

            alert_type = detected["alert_type"]

            if alert_type in detected_types:

                continue

            detected_types.add(alert_type)

            existing = existing_alerts.get(
                alert_type
            )

            if existing is not None:

                was_updated = (
                    self.update_alert_record(
                        existing,
                        detected,
                        timestamp
                    )
                )

                if was_updated:

                    updated += 1

                else:

                    skipped += 1

            else:

                self.create_alert_record(
                    db,
                    detected,
                    timestamp
                )

                created += 1

        # ==================================
        # RESOLVE RECOVERED CONDITIONS
        # ==================================

        for existing in active_alerts:

            if existing.alert_type in detected_types:

                continue

            if not self.can_resolve_alert(
                existing,
                timestamp,
                ml_available
            ):

                continue

            self.resolve_alert_record(
                existing,
                timestamp
            )

            resolved += 1

        # ==================================
        # RETURN PROCESSING SUMMARY
        # ==================================

        return {

            "machine_id": machine_id,

            "created": created,

            "updated": updated,

            "resolved": resolved,

            "skipped": skipped,

            "detected": len(detected_types),

            "ml_available": ml_available
        }


# ==========================================
# GLOBAL ALERT SERVICE INSTANCE
# ==========================================

alert_service = AlertService()
