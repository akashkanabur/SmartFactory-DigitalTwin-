
import math
import random

from datetime import datetime, timezone


class Machine:

    # ==========================================
    # SIMULATION CONFIGURATION
    # ==========================================

    VALID_FAULTS = (
        "OVERHEATING",
        "BEARING_FAULT",
        "OVERLOAD"
    )

    WARNING_THRESHOLD = 0.50

    CRITICAL_THRESHOLD = 0.85

    # ==========================================
    # INITIALIZE MACHINE
    # ==========================================

    def __init__(self, config):

        self.validate_config(config)

        self.machine_id = config["machine_id"]

        self.name = config["name"]

        self.base_temperature = float(
            config["temperature"]
        )

        self.base_vibration = float(
            config["vibration"]
        )

        self.base_rpm = float(
            config["rpm"]
        )

        self.base_power = float(
            config["power_kw"]
        )

        self.degradation = 0.0

        self.fault = None

        self.operating_cycles = 0

        self.maintenance_count = 0

        self.last_maintenance = None

    # ==========================================
    # CONFIGURATION VALIDATION
    # ==========================================

    @staticmethod
    def validate_config(config):

        required_fields = [
            "machine_id",
            "name",
            "temperature",
            "vibration",
            "rpm",
            "power_kw"
        ]

        for field in required_fields:

            if field not in config:

                raise ValueError(
                    f"Missing machine field: {field}"
                )

        for field in ["machine_id", "name"]:

            if (
                not isinstance(config[field], str)
                or not config[field].strip()
            ):

                raise ValueError(
                    f"Invalid machine field: {field}"
                )

        for sensor in [
            "temperature",
            "vibration",
            "rpm",
            "power_kw"
        ]:

            value = config[sensor]

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value <= 0
            ):

                raise ValueError(
                    f"Invalid baseline: {sensor}"
                )

    # ==========================================
    # MACHINE CONDITION
    # ==========================================

    def get_status(self):

        if self.degradation >= self.CRITICAL_THRESHOLD:

            return "CRITICAL"

        if (
            self.degradation >= self.WARNING_THRESHOLD
            or self.fault is not None
        ):

            return "WARNING"

        return "NORMAL"

    # ==========================================
    # SENSOR TELEMETRY GENERATION
    # ==========================================

    def generate_telemetry(self):

        self.operating_cycles += 1

        # Gradual machine degradation
        self.degradation = min(

            1.0,

            self.degradation
            + random.uniform(0.0001, 0.001)
        )

        # Temperature simulation
        temperature = (

            self.base_temperature

            + random.gauss(0, 1.5)

            + self.degradation * 40
        )

        # Vibration simulation
        vibration = (

            self.base_vibration

            + random.gauss(0, 0.2)

            + self.degradation * 6
        )

        # Rotational speed simulation
        rpm = (

            self.base_rpm

            + random.gauss(
                0,
                self.base_rpm * 0.01
            )

            - self.degradation
            * self.base_rpm * 0.15
        )

        # Power consumption simulation
        power = (

            self.base_power

            + random.gauss(
                0,
                self.base_power * 0.03
            )

            + self.degradation
            * self.base_power * 0.4
        )

        # ======================================
        # SIMULATE MACHINE FAULTS
        # ======================================

        if self.fault == "OVERHEATING":

            temperature += 30

        elif self.fault == "BEARING_FAULT":

            vibration += 5

        elif self.fault == "OVERLOAD":

            power *= 1.5

            temperature += 15

        # ======================================
        # RETURN MACHINE TELEMETRY
        # ======================================

        return {

            "machine_id":
                self.machine_id,

            "machine_name":
                self.name,

            "timestamp":
                datetime.now(
                    timezone.utc
                ).isoformat(),

            "temperature":
                round(temperature, 2),

            "vibration":
                round(max(0, vibration), 2),

            "rpm":
                round(max(0, rpm), 2),

            "power_kw":
                round(max(0, power), 2),

            "degradation":
                round(self.degradation, 4),

            "operating_cycles":
                self.operating_cycles,

            "fault":
                self.fault,

            "status":
                self.get_status()
        }

    # ==========================================
    # FAULT INJECTION
    # ==========================================

    def inject_fault(self, fault_type):

        if fault_type not in self.VALID_FAULTS:

            raise ValueError(
                f"Invalid fault type: {fault_type}"
            )

        self.fault = fault_type

    # ==========================================
    # CLEAR TEMPORARY FAULT
    # ==========================================

    def clear_fault(self):

        self.fault = None

    # ==========================================
    # MACHINE MAINTENANCE
    # ==========================================

    def repair(self):

        self.clear_fault()

        self.degradation = 0.0

        self.maintenance_count += 1

        self.last_maintenance = datetime.now(
            timezone.utc
        ).isoformat()
