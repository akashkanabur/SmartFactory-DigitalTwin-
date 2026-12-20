
import math

from src.ml.features import BASELINES


# ==========================================
# MACHINE HEALTH CONFIGURATION
# ==========================================

HEALTH_WEIGHTS = {

    "temperature": 35,

    "vibration": 30,

    "rpm": 20,

    "power_kw": 15
}


# ==========================================
# REUSABLE DATA ACCESS
# ==========================================

def get_value(record, field, default=None):

    if isinstance(record, dict):

        return record.get(
            field,
            default
        )

    return getattr(
        record,
        field,
        default
    )


# ==========================================
# NUMERICAL VALIDATION
# ==========================================

def safe_number(value):

    if value is None:

        return None

    if isinstance(value, bool):

        return None

    try:

        number = float(value)

    except (
        TypeError,
        ValueError,
        OverflowError
    ):

        return None

    if not math.isfinite(number):

        return None

    return number


# ==========================================
# PERCENTAGE CONVERSION
# ==========================================

def percentage(value):

    if value is None:

        return None

    return round(
        value * 100,
        2
    )


# ==========================================
# MACHINE HEALTH SCORE
# ==========================================

def calculate_health_score(reading):

    machine_id = get_value(
        reading,
        "machine_id"
    )

    baseline = BASELINES.get(
        machine_id
    )

    if baseline is None:

        return None

    penalty = 0.0

    for sensor, weight in HEALTH_WEIGHTS.items():

        value = safe_number(

            get_value(
                reading,
                sensor
            )
        )

        reference = safe_number(

            baseline.get(sensor)
        )

        if (
            value is None
            or reference is None
            or reference <= 0
        ):

            return None

        if (
            sensor != "temperature"
            and value < 0
        ):

            return None

        # Absolute relative deviation
        # from normal operating conditions.

        deviation = abs(

            value - reference

        ) / reference

        penalty += deviation * weight

    # Keep health score between 0 and 100.

    health_score = max(

        0.0,

        min(
            100.0,
            100.0 - penalty
        )
    )

    return round(
        health_score,
        2
    )


# ==========================================
# PRODUCTION RECORD VALIDATION
# ==========================================

def validate_production_record(record):

    planned = safe_number(
        get_value(record, "planned_seconds")
    )

    running = safe_number(
        get_value(record, "running_seconds")
    )

    total = safe_number(
        get_value(record, "total_units")
    )

    good = safe_number(
        get_value(record, "good_units")
    )

    ideal = safe_number(
        get_value(record, "ideal_units")
    )

    energy = safe_number(
        get_value(record, "energy_kwh")
    )

    values = (

        planned,

        running,

        total,

        good,

        ideal,

        energy
    )

    if any(
        value is None
        for value in values
    ):

        return None

    # Planned production time must be positive.

    if planned <= 0:

        return None

    # Running time cannot exceed planned time.

    if not 0 <= running <= planned:

        return None

    # Production counts must be valid.

    if not 0 <= good <= total:

        return None

    # Production counts must be whole numbers.

    if (
        not total.is_integer()
        or not good.is_integer()
    ):

        return None

    # Ideal production must be positive.

    if ideal <= 0:

        return None

    # Energy consumption cannot be negative.

    if energy < 0:

        return None

    # A stopped machine cannot produce units.

    if running == 0 and total > 0:

        return None

    return {

        "planned": planned,

        "running": running,

        "total": int(total),

        "good": int(good),

        "ideal": ideal,

        "energy": energy
    }


# ==========================================
# INDUSTRIAL PRODUCTION ANALYTICS
# ==========================================

def calculate_production_metrics(records):

    planned = 0.0

    running = 0.0

    total = 0

    good = 0

    energy = 0.0

    ideal_running_units = 0.0

    valid_count = 0

    invalid_count = 0

    # ======================================
    # VALIDATE AND AGGREGATE RECORDS
    # ======================================

    for record in records:

        validated = (
            validate_production_record(
                record
            )
        )

        if validated is None:

            invalid_count += 1

            continue

        planned += validated["planned"]

        running += validated["running"]

        total += validated["total"]

        good += validated["good"]

        energy += validated["energy"]

        # Ideal production capacity during
        # actual machine running time.

        ideal_running_units += (

            validated["ideal"]

            * validated["running"]

            / validated["planned"]
        )

        valid_count += 1

    # ======================================
    # AVAILABILITY
    # ======================================

    availability = (

        running / planned

        if planned > 0

        else None
    )

    # ======================================
    # PERFORMANCE
    # ======================================

    raw_performance = (

        total / ideal_running_units

        if ideal_running_units > 0

        else None
    )

    # Simulation rounding can occasionally
    # produce performance above 100%.
    # Preserve raw performance for diagnostics.

    performance = (

        min(1.0, raw_performance)

        if raw_performance is not None

        else None
    )

    # ======================================
    # QUALITY
    # ======================================

    quality = (

        good / total

        if total > 0

        else None
    )

    # ======================================
    # OVERALL EQUIPMENT EFFECTIVENESS
    # ======================================

    if planned == 0:

        oee = None

    elif running == 0 or total == 0:

        oee = 0.0

    elif (
        availability is not None
        and performance is not None
        and quality is not None
    ):

        oee = (

            availability

            * performance

            * quality
        )

    else:

        oee = None

    # ======================================
    # PRODUCTION AND ENERGY METRICS
    # ======================================

    downtime = max(

        0.0,

        planned - running
    )

    rejected = total - good

    energy_per_unit = (

        energy / total

        if total > 0

        else None
    )

    energy_per_good_unit = (

        energy / good

        if good > 0

        else None
    )

    total_samples = (

        valid_count + invalid_count
    )

    data_quality = (

        valid_count / total_samples

        if total_samples > 0

        else None
    )

    # ======================================
    # FINAL ANALYTICS RESPONSE
    # ======================================

    return {

        # Core OEE metrics.

        "availability":
            percentage(availability),

        "performance":
            percentage(performance),

        "quality":
            percentage(quality),

        "oee":
            percentage(oee),

        # Time metrics.

        "uptime_minutes":
            round(running / 60, 2),

        "downtime_minutes":
            round(downtime / 60, 2),

        # Production metrics.

        "total_units":
            total,

        "good_units":
            good,

        "rejected_units":
            rejected,

        # Energy metrics.

        "energy_kwh":
            round(energy, 4),

        # Existing sample count.

        "sample_count":
            valid_count,

        # Additional diagnostic metrics.

        "planned_minutes":
            round(planned / 60, 2),

        "ideal_running_units":
            round(ideal_running_units, 4),

        "raw_performance":
            percentage(raw_performance),

        "energy_per_unit_kwh":
            round(energy_per_unit, 6)
            if energy_per_unit is not None
            else None,

        "energy_per_good_unit_kwh":
            round(energy_per_good_unit, 6)
            if energy_per_good_unit is not None
            else None,

        "invalid_sample_count":
            invalid_count,

        "total_sample_count":
            total_samples,

        "data_quality":
            percentage(data_quality)
    }
