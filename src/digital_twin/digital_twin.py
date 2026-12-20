
import json
import os
import math
import logging

from pathlib import Path
from datetime import datetime, timezone

import requests


logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]


class DigitalTwin:

    def __init__(
        self,
        api_url=None,
        stale_after_seconds=10
    ):

        self.api_url = (
            api_url or os.getenv(
                "FACTORY_API_URL",
                "http://127.0.0.1:8000"
            )
        ).rstrip("/")

        self.stale_after_seconds = float(
            stale_after_seconds
        )

        if (
            not math.isfinite(self.stale_after_seconds)
            or self.stale_after_seconds <= 0
        ):

            raise ValueError(
                "Telemetry freshness threshold must "
                "be a finite positive number"
            )

        self.session = requests.Session()

        self.prediction_error = None

        self.alert_error = None

        # Load factory layout.

        with open(
            BASE_DIR / "config" / "factory_layout.json",
            encoding="utf-8"
        ) as file:

            self.layout = json.load(file)

        # Load machine configuration.

        with open(
            BASE_DIR / "config" / "machines.json",
            encoding="utf-8"
        ) as file:

            configs = json.load(file)

        self.configs = {
            machine["machine_id"]: machine
            for machine in configs
        }

        if len(self.configs) != len(configs):

            raise ValueError(
                "Duplicate machine IDs in configuration"
            )

        self.validate_layout()

    # ==========================================
    # FACTORY LAYOUT VALIDATION
    # ==========================================

    def validate_layout(self):

        if not self.layout:

            raise ValueError(
                "Factory layout is empty"
            )

        seen = set()

        for position in self.layout:

            mid = position["machine_id"]

            if mid not in self.configs:

                raise ValueError(
                    f"Unknown machine in layout: {mid}"
                )

            if mid in seen:

                raise ValueError(
                    f"Duplicate machine in layout: {mid}"
                )

            seen.add(mid)

            # Validate machine coordinates.

            for coordinate in ("x", "y", "z"):

                value = position[coordinate]

                if not isinstance(value, (int, float)):

                    raise ValueError(
                        f"Invalid {coordinate} for {mid}"
                    )

                if not math.isfinite(value):

                    raise ValueError(
                        f"Invalid {coordinate} for {mid}"
                    )

            # Validate machine dimensions.

            for dimension in (
                "length", "width", "height"
            ):

                value = position[dimension]

                if (
                    not isinstance(value, (int, float))
                    or not math.isfinite(value)
                    or value <= 0
                ):

                    raise ValueError(
                        f"Invalid {dimension} for {mid}"
                    )

        missing = set(self.configs) - seen

        if missing:

            raise ValueError(
                f"Machines missing from layout: "
                f"{sorted(missing)}"
            )

    # ==========================================
    # BACKEND API COMMUNICATION
    # ==========================================

    def fetch(self, endpoint):

        response = self.session.get(
            f"{self.api_url}/{endpoint.lstrip('/')}",
            timeout=5
        )

        response.raise_for_status()

        return response.json()

    def fetch_records(self, endpoint):

        records = self.fetch(endpoint)

        if not isinstance(records, list):

            raise ValueError(
                f"Expected a list from {endpoint}"
            )

        for record in records:

            if (
                not isinstance(record, dict)
                or not record.get("machine_id")
            ):

                raise ValueError(
                    f"Invalid machine record from {endpoint}"
                )

        return records

    # ==========================================
    # TELEMETRY FRESHNESS
    # ==========================================

    def get_telemetry_age(self, reading):

        timestamp = reading.get("timestamp")

        if not timestamp:

            return None

        try:

            recorded_time = datetime.fromisoformat(
                timestamp.replace("Z", "+00:00")
            )

            if recorded_time.tzinfo is None:

                return None

            current_time = datetime.now(
                timezone.utc
            )

            age = (
                current_time - recorded_time
            ).total_seconds()

            # Reject significant future timestamps.

            if age < -5:

                return None

            return round(max(0, age), 2)

        except (
            ValueError,
            TypeError,
            AttributeError,
            OverflowError
        ):

            return None

    # ==========================================
    # MACHINE LEARNING SYNCHRONIZATION
    # ==========================================

    def fetch_predictions(self):

        self.prediction_error = None

        try:

            return self.fetch_records(
                "/predictions"
            )

        except (
            requests.RequestException,
            ValueError
        ) as error:

            logger.warning(
                "ML predictions unavailable: %s",
                error
            )

            self.prediction_error = str(error)

            return []

    # ==========================================
    # ACTIVE ALERT SYNCHRONIZATION
    # ==========================================

    def fetch_active_alerts(self):

        self.alert_error = None

        try:

            return self.fetch_records(
                "/alerts?status=ACTIVE&limit=1000"
            )

        except (
            requests.RequestException,
            ValueError
        ) as error:

            logger.warning(
                "Active alerts unavailable: %s",
                error
            )

            self.alert_error = str(error)

            return []

    # ==========================================
    # GROUP ALERTS BY MACHINE
    # ==========================================

    def group_alerts(self, alerts):

        alert_map = {}

        for alert in alerts:

            if alert.get("status") != "ACTIVE":

                continue

            mid = alert["machine_id"]

            if mid not in self.configs:

                continue

            alert_map.setdefault(
                mid,
                []
            ).append(alert)

        for machine_alerts in alert_map.values():

            machine_alerts.sort(
                key=lambda alert: (
                    alert.get("severity") != "CRITICAL",
                    -alert.get("id", 0)
                )
            )

        return alert_map

    # ==========================================
    # HIGHEST ACTIVE ALERT SEVERITY
    # ==========================================

    def get_alert_severity(self, alerts):

        if self.alert_error is not None:

            return "UNKNOWN"

        severities = {
            alert.get("severity")
            for alert in alerts
        }

        if "CRITICAL" in severities:

            return "CRITICAL"

        if "WARNING" in severities:

            return "WARNING"

        return "NONE"

    # ==========================================
    # UNIFIED MACHINE STATUS
    # ==========================================

    def calculate_machine_status(
        self,
        reading,
        prediction,
        alert_severity,
        is_online
    ):

        # Priority 1: Offline machine.

        if not is_online:

            return "OFFLINE"

        telemetry_status = reading.get("status")

        risk_level = prediction.get("risk_level")

        is_anomaly = prediction.get(
            "is_anomaly",
            False
        )

        # Priority 2: Critical condition.

        if (
            telemetry_status == "CRITICAL"
            or alert_severity == "CRITICAL"
            or risk_level == "HIGH"
        ):

            return "CRITICAL"

        # Priority 3: Warning condition.

        if (
            telemetry_status == "WARNING"
            or alert_severity == "WARNING"
            or risk_level == "MEDIUM"
            or is_anomaly
        ):

            return "WARNING"

        # Priority 4: Normal condition.

        return "NORMAL"

    # ==========================================
    # MAINTENANCE RECOMMENDATIONS
    # ==========================================

    def get_recommendations(self, alerts):

        recommendations = []

        for alert in alerts:

            recommendation = alert.get(
                "recommendation"
            )

            if (
                recommendation
                and recommendation not in recommendations
            ):

                recommendations.append(
                    recommendation
                )

        return recommendations

    # ==========================================
    # DIGITAL TWIN SYNCHRONIZATION
    # ==========================================

    def synchronize(self):

        # Telemetry is the primary data source.

        telemetry = self.fetch_records(
            "/telemetry/latest"
        )

        # Optional intelligence services.

        predictions = self.fetch_predictions()

        active_alerts = self.fetch_active_alerts()

        # Build lookup maps.

        telemetry_map = {
            machine["machine_id"]: machine
            for machine in telemetry
        }

        prediction_map = {
            machine["machine_id"]: machine
            for machine in predictions
        }

        alert_map = self.group_alerts(
            active_alerts
        )

        machines = []

        # Synchronize every configured machine.

        for position in self.layout:

            mid = position["machine_id"]

            reading = telemetry_map.get(mid, {})

            prediction = prediction_map.get(mid, {})

            alerts = alert_map.get(mid, [])

            age = self.get_telemetry_age(
                reading
            )

            is_online = (
                age is not None
                and age <= self.stale_after_seconds
            )

            prediction_available = (
                is_online
                and bool(prediction)
                and self.prediction_error is None
            )

            alerts_available = (
                self.alert_error is None
            )

            # Do not use stale ML predictions
            # to classify offline machines.

            current_prediction = (
                prediction
                if prediction_available
                else {}
            )

            alert_severity = self.get_alert_severity(
                alerts
            )

            machine_status = self.calculate_machine_status(
                reading=reading,
                prediction=current_prediction,
                alert_severity=alert_severity,
                is_online=is_online
            )

            machine = {

                **reading,

                **current_prediction,

                **position,

                "machine_id": mid,

                "machine_name": self.configs[mid]["name"],

                # Preserve original simulator status.

                "telemetry_status": reading.get("status"),

                # Unified operational status.

                "status": machine_status,

                "is_online": is_online,

                "telemetry_age_seconds": age,

                "prediction_available":
                    prediction_available,

                # Alert intelligence.

                "alerts_available":
                    alerts_available,

                "active_alert_count":
                    len(alerts) if alerts_available else None,

                "alert_severity":
                    alert_severity,

                "active_alerts":
                    alerts,

                "maintenance_recommendations":
                    self.get_recommendations(alerts)
            }

            machines.append(machine)

        return machines

    # ==========================================
    # RESOURCE CLEANUP
    # ==========================================

    def close(self):

        self.session.close()
