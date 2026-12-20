
import math

from src.ml.features import BASELINES


# ==========================================
# SENSOR ALERT RULES
# ==========================================

SENSOR_RULES = {

    "temperature": {
        "label": "Temperature",
        "unit": "°C",
        "warning": 0.20,
        "critical": 0.40,
        "code": "HIGH_TEMPERATURE",
        "recommendation": (
            "Inspect cooling system, ventilation "
            "and lubrication."
        )
    },

    "vibration": {
        "label": "Vibration",
        "unit": "mm/s",
        "warning": 0.50,
        "critical": 1.00,
        "code": "HIGH_VIBRATION",
        "recommendation": (
            "Inspect bearings, shaft alignment "
            "and mechanical mounting."
        )
    },

    "rpm": {
        "label": "Rotational speed",
        "unit": "RPM",
        "warning": 0.10,
        "critical": 0.20,
        "code": "RPM_DEVIATION",
        "recommendation": (
            "Inspect motor drive, speed controller "
            "and mechanical load."
        )
    },

    "power_kw": {
        "label": "Power consumption",
        "unit": "kW",
        "warning": 0.20,
        "critical": 0.40,
        "code": "HIGH_POWER",
        "recommendation": (
            "Inspect electrical load, motor efficiency "
            "and possible mechanical resistance."
        )
    }
}


# ==========================================
# MACHINE HEALTH THRESHOLDS
# ==========================================

DEGRADATION_WARNING = 0.50

DEGRADATION_CRITICAL = 0.85


# ==========================================
# MACHINE LEARNING RISK THRESHOLDS
# ==========================================

ML_RISK_WARNING = 40.0

ML_RISK_CRITICAL = 75.0


# ==========================================
# FAULT RECOMMENDATIONS
# ==========================================

FAULT_RECOMMENDATIONS = {

    "OVERHEATING": (
        "Inspect cooling system and identify "
        "the source of excessive heat."
    ),

    "BEARING_FAULT": (
        "Inspect bearing condition, lubrication "
        "and shaft alignment."
    ),

    "OVERLOAD": (
        "Inspect operating load, power consumption "
        "and drive system."
    )
}


SEVERITY_PRIORITY = {

    "CRITICAL": 0,

    "WARNING": 1
}


# ==========================================
# INTELLIGENT ALERT ENGINE
# ==========================================

class AlertEngine:

    # ======================================
    # NUMERICAL VALIDATION
    # ======================================

    @staticmethod
    def validate_number(value, field):

        if isinstance(value, bool):

            raise ValueError(
                f"Invalid numerical value for {field}"
            )

        try:

            number = float(value)

        except (TypeError, ValueError) as error:

            raise ValueError(
                f"Invalid numerical value for {field}"
            ) from error

        if not math.isfinite(number):

            raise ValueError(
                f"Non-finite numerical value for {field}"
            )

        return number

    # ======================================
    # SEVERITY CLASSIFICATION
    # ======================================

    @staticmethod
    def classify_severity(
        value,
        warning_threshold,
        critical_threshold
    ):

        if value >= critical_threshold:

            return "CRITICAL"

        if value >= warning_threshold:

            return "WARNING"

        return None

    # ======================================
    # CREATE STANDARD ALERT
    # ======================================

    def create_alert(
        self,
        reading,
        alert_type,
        severity,
        message,
        recommendation,
        source
    ):

        if severity not in SEVERITY_PRIORITY:

            raise ValueError(
                f"Invalid alert severity: {severity}"
            )

        return {

            "machine_id":
                reading["machine_id"],

            "machine_name":
                reading["machine_name"],

            "timestamp":
                reading["timestamp"],

            "alert_type":
                alert_type,

            "severity":
                severity,

            "message":
                message,

            "recommendation":
                recommendation,

            "source":
                source
        }

    # ======================================
    # SENSOR THRESHOLD MONITORING
    # ======================================

    def check_sensor_thresholds(self, reading):

        alerts = []

        machine_id = reading["machine_id"]

        if machine_id not in BASELINES:

            raise ValueError(
                f"Unknown machine: {machine_id}"
            )

        baseline = BASELINES[machine_id]

        for sensor, rule in SENSOR_RULES.items():

            value = self.validate_number(
                reading[sensor],
                sensor
            )

            reference = self.validate_number(
                baseline[sensor],
                f"{sensor} baseline"
            )

            if reference <= 0:

                raise ValueError(
                    f"Invalid baseline for "
                    f"{machine_id}: {sensor}"
                )

            if sensor != "temperature" and value < 0:

                raise ValueError(
                    f"Negative sensor value: {sensor}"
                )

            # Calculate signed relative deviation.

            signed_deviation = (
                (value - reference) / reference
            )

            # RPM can be abnormal in either direction.
            # Other rules detect excessive readings.

            deviation = (
                abs(signed_deviation)
                if sensor == "rpm"
                else signed_deviation
            )

            severity = self.classify_severity(
                deviation,
                rule["warning"],
                rule["critical"]
            )

            if severity is None:

                continue

            direction = (
                "above"
                if signed_deviation >= 0
                else "below"
            )

            label = rule["label"]

            unit = rule["unit"]

            message = (
                f"{label}: "
                f"{value:.2f} {unit}, "
                f"baseline: {reference:.2f} {unit}. "
                f"Deviation: "
                f"{abs(signed_deviation) * 100:.2f}% "
                f"{direction} baseline."
            )

            alerts.append(

                self.create_alert(
                    reading=reading,
                    alert_type=rule["code"],
                    severity=severity,
                    message=message,
                    recommendation=rule["recommendation"],
                    source="THRESHOLD"
                )
            )

        return alerts

    # ======================================
    # MACHINE DEGRADATION MONITORING
    # ======================================

    def check_degradation(self, reading):

        degradation = self.validate_number(
            reading["degradation"],
            "degradation"
        )

        if not 0 <= degradation <= 1:

            raise ValueError(
                "Machine degradation must be "
                "between 0 and 1"
            )

        severity = self.classify_severity(
            degradation,
            DEGRADATION_WARNING,
            DEGRADATION_CRITICAL
        )

        if severity is None:

            return []

        recommendation = (

            "Prioritize equipment inspection "
            "and assess maintenance requirements."

            if severity == "CRITICAL"

            else

            "Schedule equipment inspection "
            "and preventive maintenance."
        )

        return [

            self.create_alert(
                reading=reading,
                alert_type="MACHINE_DEGRADATION",
                severity=severity,
                message=(
                    f"Machine degradation reached "
                    f"{degradation * 100:.2f}%"
                ),
                recommendation=recommendation,
                source="MACHINE_HEALTH"
            )
        ]

    # ======================================
    # SIMULATED MACHINE FAULT DETECTION
    # ======================================

    def check_fault(self, reading):

        fault = reading.get("fault")

        if not fault:

            return []

        recommendation = FAULT_RECOMMENDATIONS.get(

            fault,

            "Inspect the machine for abnormal operation."
        )

        severity = (

            "CRITICAL"

            if reading.get("status") == "CRITICAL"

            else "WARNING"
        )

        fault_label = fault.replace(
            "_",
            " "
        ).title()

        return [

            self.create_alert(
                reading=reading,
                alert_type=f"FAULT_{fault}",
                severity=severity,
                message=(
                    f"Simulated machine fault: "
                    f"{fault_label}"
                ),
                recommendation=recommendation,
                source="SIMULATION"
            )
        ]

    # ======================================
    # MACHINE LEARNING ALERTS
    # ======================================

    def check_ml_prediction(
        self,
        reading,
        prediction
    ):

        alerts = []

        if not prediction:

            return alerts

        prediction_machine = prediction.get(
            "machine_id"
        )

        if (
            prediction_machine is not None
            and prediction_machine != reading["machine_id"]
        ):

            raise ValueError(
                "Prediction machine ID does not "
                "match telemetry machine ID"
            )

        # ==================================
        # ANOMALY DETECTION
        # ==================================

        if prediction.get("is_anomaly"):

            alerts.append(

                self.create_alert(
                    reading=reading,
                    alert_type="ML_ANOMALY",
                    severity="WARNING",
                    message=(
                        "Machine learning detected "
                        "an abnormal sensor pattern."
                    ),
                    recommendation=(
                        "Review recent sensor trends "
                        "and inspect machine condition."
                    ),
                    source="MACHINE_LEARNING"
                )
            )

        # ==================================
        # FUTURE CRITICAL-CONDITION RISK
        # ==================================

        if not prediction.get(
            "risk_applicable",
            True
        ):

            return alerts

        # Future risk is not applicable when
        # the simulator is already critical.

        if reading.get("status") == "CRITICAL":

            return alerts

        risk = prediction.get("failure_risk")

        if risk is None:

            return alerts

        risk = self.validate_number(
            risk,
            "failure_risk"
        )

        if not 0 <= risk <= 100:

            raise ValueError(
                "ML risk score must be "
                "between 0 and 100"
            )

        severity = self.classify_severity(
            risk,
            ML_RISK_WARNING,
            ML_RISK_CRITICAL
        )

        if severity is None:

            return alerts

        recommendation = (

            "Prioritize machine inspection "
            "and assess maintenance requirements."

            if severity == "CRITICAL"

            else

            "Monitor sensor trends and "
            "plan preventive maintenance."
        )

        alerts.append(

            self.create_alert(
                reading=reading,
                alert_type="PREDICTED_CRITICAL_RISK",
                severity=severity,
                message=(
                    "Estimated future critical-condition "
                    f"risk score: {risk:.2f}%"
                ),
                recommendation=recommendation,
                source="MACHINE_LEARNING"
            )
        )

        return alerts

    # ======================================
    # COMPLETE ALERT EVALUATION
    # ======================================

    def evaluate(
        self,
        reading,
        prediction=None
    ):

        alerts = []

        # Rule-based sensor monitoring.

        alerts.extend(
            self.check_sensor_thresholds(reading)
        )

        # Equipment degradation monitoring.

        alerts.extend(
            self.check_degradation(reading)
        )

        # Simulated machine faults.

        alerts.extend(
            self.check_fault(reading)
        )

        # Machine learning intelligence.

        alerts.extend(
            self.check_ml_prediction(
                reading,
                prediction
            )
        )

        # Critical alerts appear first.
        # Alert type provides deterministic ordering.

        alerts.sort(

            key=lambda alert: (

                SEVERITY_PRIORITY[
                    alert["severity"]
                ],

                alert["alert_type"]
            )
        )

        return alerts


# ==========================================
# GLOBAL ALERT ENGINE INSTANCE
# ==========================================

alert_engine = AlertEngine()
