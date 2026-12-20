
import json
from pathlib import Path

import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[2]

CONFIG_PATH = BASE_DIR / "config" / "machines.json"


# ==========================================
# SENSOR AND FEATURE DEFINITIONS
# ==========================================

SENSORS = [
    "temperature",
    "vibration",
    "rpm",
    "power_kw"
]

FEATURE_COLUMNS = [
    "temperature_deviation",
    "vibration_deviation",
    "rpm_deviation",
    "power_deviation"
]


# ==========================================
# LOAD MACHINE BASELINES
# ==========================================

def load_baselines():

    with open(
        CONFIG_PATH,
        encoding="utf-8"
    ) as file:

        configs = json.load(file)

    baselines = {}

    for machine in configs:

        mid = machine["machine_id"]

        if mid in baselines:

            raise ValueError(
                f"Duplicate machine configuration: {mid}"
            )

        for sensor in SENSORS:

            value = machine.get(sensor)

            if (
                not isinstance(value, (int, float))
                or not np.isfinite(value)
                or value <= 0
            ):

                raise ValueError(
                    f"Invalid baseline for "
                    f"{mid}: {sensor}"
                )

        baselines[mid] = machine

    if not baselines:

        raise ValueError(
            "No machine configurations found"
        )

    return baselines


BASELINES = load_baselines()


# ==========================================
# FEATURE ENGINEERING
# ==========================================

def build_features(df):

    required_columns = [
        "machine_id",
        *SENSORS
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:

        raise ValueError(
            f"Missing feature columns: "
            f"{missing_columns}"
        )

    if df["machine_id"].isna().any():

        raise ValueError(
            "Missing machine IDs detected"
        )

    unknown_machines = (
        set(df["machine_id"])
        - set(BASELINES)
    )

    if unknown_machines:

        raise ValueError(
            f"Unknown machines: "
            f"{sorted(unknown_machines)}"
        )

    sensor_data = df[SENSORS].apply(
        pd.to_numeric,
        errors="raise"
    )

    if not np.isfinite(
        sensor_data.to_numpy(dtype=float)
    ).all():

        raise ValueError(
            "Invalid sensor values detected"
        )

    features = pd.DataFrame(
        index=df.index
    )

    # Calculate relative sensor deviations
    for sensor, feature in zip(
        SENSORS,
        FEATURE_COLUMNS
    ):

        baseline = df["machine_id"].map(
            lambda mid: BASELINES[mid][sensor]
        )

        features[feature] = (
            sensor_data[sensor] - baseline
        ) / baseline

    if not np.isfinite(
        features.to_numpy(dtype=float)
    ).all():

        raise ValueError(
            "Invalid engineered features detected"
        )

    return features[FEATURE_COLUMNS]
