
import json
import math
import random

from pathlib import Path


# ==========================================
# PRODUCTION CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

CONFIG_PATH = (
    BASE_DIR / "config" / "production.json"
)


# ==========================================
# QUALITY SIMULATION PARAMETERS
# ==========================================

BASE_DEFECT_PROBABILITY = 0.01

DEGRADATION_DEFECT_WEIGHT = 0.30

FAULT_DEFECT_PENALTY = 0.15

MAX_DEFECT_PROBABILITY = 0.50


VALID_MACHINE_STATUSES = {

    "NORMAL",

    "WARNING",

    "CRITICAL"
}


# ==========================================
# NUMERICAL VALIDATION
# ==========================================

def validate_number(value, field):

    if isinstance(value, bool):

        raise ValueError(
            f"Invalid numerical value: {field}"
        )

    try:

        number = float(value)

    except (
        TypeError,
        ValueError,
        OverflowError
    ) as error:

        raise ValueError(
            f"Invalid numerical value: {field}"
        ) from error

    if not math.isfinite(number):

        raise ValueError(
            f"Non-finite numerical value: {field}"
        )

    return number


# ==========================================
# LOAD PRODUCTION CONFIGURATION
# ==========================================

def load_production_config():

    if not CONFIG_PATH.is_file():

        raise FileNotFoundError(
            f"Production configuration not found: "
            f"{CONFIG_PATH}"
        )

    with open(
        CONFIG_PATH,
        encoding="utf-8"
    ) as file:

        config = json.load(file)

    if (
        not isinstance(config, dict)
        or not config
    ):

        raise ValueError(
            "Production configuration must be "
            "a non-empty dictionary"
        )

    for machine_id, settings in config.items():

        if (
            not isinstance(machine_id, str)
            or not machine_id.strip()
        ):

            raise ValueError(
                "Invalid production machine ID"
            )

        if not isinstance(settings, dict):

            raise ValueError(
                f"Invalid production configuration "
                f"for {machine_id}"
            )

        ideal_rate = validate_number(

            settings.get(
                "ideal_units_per_minute"
            ),

            f"{machine_id} production rate"
        )

        if ideal_rate <= 0:

            raise ValueError(
                f"Production rate must be positive "
                f"for {machine_id}"
            )

        settings["ideal_units_per_minute"] = (
            ideal_rate
        )

    return config


PRODUCTION_CONFIG = load_production_config()


# ==========================================
# GET MACHINE PRODUCTION RATE
# ==========================================

def get_ideal_production_rate(machine_id):

    if machine_id not in PRODUCTION_CONFIG:

        raise ValueError(
            f"No production configuration "
            f"for machine {machine_id}"
        )

    return PRODUCTION_CONFIG[
        machine_id
    ]["ideal_units_per_minute"]


# ==========================================
# PROBABILISTIC PRODUCTION ROUNDING
# ==========================================

def probabilistic_round(value, rng=None):

    if rng is None:

        rng = random

    value = validate_number(
        value,
        "expected production units"
    )

    if value < 0:

        raise ValueError(
            "Expected production cannot be negative"
        )

    whole_units = math.floor(value)

    fractional_units = (
        value - whole_units
    )

    if rng.random() < fractional_units:

        whole_units += 1

    return whole_units


# ==========================================
# DEFECT PROBABILITY CALCULATION
# ==========================================

def calculate_defect_probability(
    degradation,
    fault=None
):

    degradation = validate_number(

        degradation,

        "degradation"
    )

    if not 0 <= degradation <= 1:

        raise ValueError(
            "Degradation must be between 0 and 1"
        )

    probability = (

        BASE_DEFECT_PROBABILITY

        + degradation
        * DEGRADATION_DEFECT_WEIGHT
    )

    if fault:

        probability += FAULT_DEFECT_PENALTY

    return min(

        MAX_DEFECT_PROBABILITY,

        probability
    )


# ==========================================
# ENERGY CONSUMPTION CALCULATION
# ==========================================

def calculate_energy(
    power_kw,
    running_seconds
):

    power_kw = validate_number(

        power_kw,

        "power_kw"
    )

    running_seconds = validate_number(

        running_seconds,

        "running_seconds"
    )

    if power_kw < 0:

        raise ValueError(
            "Power consumption cannot be negative"
        )

    if running_seconds < 0:

        raise ValueError(
            "Running time cannot be negative"
        )

    # Energy (kWh) = Power (kW) × Time (hours)

    energy = (

        power_kw

        * running_seconds / 3600
    )

    return round(
        energy,
        8
    )


# ==========================================
# INDUSTRIAL PRODUCTION SIMULATION
# ==========================================

def generate_production(
    reading,
    baseline_rpm,
    interval_seconds=2,
    rng=None
):

    if rng is None:

        rng = random

    if not isinstance(reading, dict):

        raise TypeError(
            "Machine reading must be a dictionary"
        )

    machine_id = reading["machine_id"]

    # ======================================
    # VALIDATE MACHINE PARAMETERS
    # ======================================

    baseline_rpm = validate_number(

        baseline_rpm,

        "baseline_rpm"
    )

    interval_seconds = validate_number(

        interval_seconds,

        "interval_seconds"
    )

    rpm = validate_number(

        reading["rpm"],

        "rpm"
    )

    power_kw = validate_number(

        reading["power_kw"],

        "power_kw"
    )

    degradation = validate_number(

        reading["degradation"],

        "degradation"
    )

    status = reading["status"]

    if baseline_rpm <= 0:

        raise ValueError(
            "Baseline RPM must be positive"
        )

    if interval_seconds <= 0:

        raise ValueError(
            "Production interval must be positive"
        )

    if rpm < 0:

        raise ValueError(
            "RPM cannot be negative"
        )

    if power_kw < 0:

        raise ValueError(
            "Power consumption cannot be negative"
        )

    if not 0 <= degradation <= 1:

        raise ValueError(
            "Degradation must be between 0 and 1"
        )

    if status not in VALID_MACHINE_STATUSES:

        raise ValueError(
            f"Invalid machine status: {status}"
        )

    # ======================================
    # IDEAL PRODUCTION CAPACITY
    # ======================================

    ideal_rate = get_ideal_production_rate(
        machine_id
    )

    ideal_units = (

        ideal_rate

        * interval_seconds / 60
    )

    if (
        not math.isfinite(ideal_units)
        or ideal_units <= 0
    ):

        raise ValueError(
            "Invalid ideal production capacity"
        )

    # ======================================
    # MACHINE OPERATING CONDITION
    # ======================================

    running = (

        status != "CRITICAL"

        and rpm > 0
    )

    # ======================================
    # SIMULATED MACHINE STOPPAGE
    # ======================================

    if not running:

        return {

            "planned_seconds":
                interval_seconds,

            "running_seconds":
                0.0,

            "total_units":
                0,

            "good_units":
                0,

            "ideal_units":
                ideal_units,

            "energy_kwh":
                0.0
        }

    # ======================================
    # PRODUCTION SPEED CALCULATION
    # ======================================

    speed_ratio = max(

        0.0,

        min(
            1.0,
            rpm / baseline_rpm
        )
    )

    expected_units = (

        ideal_units

        * speed_ratio
    )

    # ======================================
    # SIMULATE ACTUAL PRODUCTION
    # ======================================

    total_units = probabilistic_round(

        expected_units,

        rng=rng
    )

    # ======================================
    # QUALITY INSPECTION
    # ======================================

    defect_probability = (
        calculate_defect_probability(

            degradation,

            reading.get("fault")
        )
    )

    good_units = sum(

        rng.random() >= defect_probability

        for _ in range(total_units)
    )

    # ======================================
    # ENERGY CONSUMPTION
    # ======================================

    energy_kwh = calculate_energy(

        power_kw,

        interval_seconds
    )

    # ======================================
    # FINAL PRODUCTION TELEMETRY
    # ======================================

    return {

        "planned_seconds":
            interval_seconds,

        "running_seconds":
            interval_seconds,

        "total_units":
            total_units,

        "good_units":
            good_units,

        "ideal_units":
            ideal_units,

        "energy_kwh":
            energy_kwh
    }
