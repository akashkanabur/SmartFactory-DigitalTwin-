
import random
from pathlib import Path

import pandas as pd

from src.simulation.factory import Factory


BASE_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = BASE_DIR / "data"

OUTPUT_PATH = DATA_DIR / "training_data.csv"


# ==========================================
# SIMULATION CONFIGURATION
# ==========================================

RANDOM_SEED = 42

HORIZON = 100

EPISODES = 20

CYCLES = 2000

FAULT_PROBABILITY = 0.005

FAULT_CLEAR_PROBABILITY = 0.05

FAULT_TYPES = [
    "OVERHEATING",
    "BEARING_FAULT",
    "OVERLOAD"
]


# ==========================================
# RANDOM FAULT SIMULATION
# ==========================================

def simulate_faults(factory):

    for machine in factory.machines.values():

        if machine.fault is None:

            if random.random() < FAULT_PROBABILITY:

                machine.inject_fault(
                    random.choice(FAULT_TYPES)
                )

        elif random.random() < FAULT_CLEAR_PROBABILITY:

            # Clear temporary fault without
            # resetting accumulated degradation
            machine.fault = None


# ==========================================
# GENERATE RAW TELEMETRY
# ==========================================

def generate_telemetry():

    random.seed(RANDOM_SEED)

    rows = []

    for episode in range(EPISODES):

        factory = Factory()

        for cycle in range(CYCLES):

            simulate_faults(factory)

            readings = (
                factory.generate_all_telemetry()
            )

            for reading in readings:

                reading["episode"] = episode

                reading["cycle"] = cycle

                rows.append(reading)

        print(
            f"Episode {episode + 1}/"
            f"{EPISODES} completed"
        )

    return pd.DataFrame(rows)


# ==========================================
# FUTURE CRITICAL CONDITION LABELING
# ==========================================

def calculate_future_critical(status):

    critical = status.eq(
        "CRITICAL"
    ).astype(int)

    future = (
        critical
        .iloc[::-1]
        .rolling(
            HORIZON,
            min_periods=HORIZON
        )
        .max()
        .iloc[::-1]
        .shift(-1)
    )

    return future


# ==========================================
# PREPARE MACHINE LEARNING DATASET
# ==========================================

def prepare_dataset(df):

    if df.empty:

        raise ValueError(
            "No telemetry records generated"
        )

    df = df.sort_values(
        [
            "episode",
            "machine_id",
            "cycle"
        ]
    ).reset_index(drop=True)

    duplicate_count = df.duplicated(
        subset=[
            "episode",
            "machine_id",
            "cycle"
        ]
    ).sum()

    if duplicate_count > 0:

        raise ValueError(
            f"Duplicate records detected: "
            f"{duplicate_count}"
        )

    # Anomaly detection target
    df["is_anomaly"] = (
        df["status"] != "NORMAL"
    ).astype(int)

    # Future critical-condition target
    df["future_critical"] = (
        df.groupby(
            ["episode", "machine_id"]
        )["status"]
        .transform(
            calculate_future_critical
        )
    )

    # Determine which records are suitable
    # for future-risk prediction
    df["risk_eligible"] = (
        df["future_critical"].notna()
        & df["status"].ne("CRITICAL")
    ).astype(int)

    # Risk labels are not applicable to
    # already-critical machines
    df.loc[
        df["risk_eligible"] == 0,
        "future_critical"
    ] = pd.NA

    df["future_critical"] = (
        df["future_critical"].astype("Int64")
    )

    return df


# ==========================================
# DATASET GENERATION PIPELINE
# ==========================================

def main():

    print("=" * 60)
    print("SMART FACTORY ML DATASET GENERATION")
    print("=" * 60)

    print("Episodes:", EPISODES)

    print("Cycles per episode:", CYCLES)

    print("Prediction horizon:", HORIZON)

    print("Random seed:", RANDOM_SEED)

    print("\nGenerating telemetry...\n")

    raw_df = generate_telemetry()

    df = prepare_dataset(raw_df)

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(
        OUTPUT_PATH,
        index=False
    )

    risk_df = df[
        df["risk_eligible"] == 1
    ]

    print("\n" + "=" * 60)

    print("DATASET GENERATION COMPLETED")

    print("=" * 60)

    print("Total records:", len(df))

    print(
        "Total machines:",
        df["machine_id"].nunique()
    )

    print(
        "Total episodes:",
        df["episode"].nunique()
    )

    print(
        "Risk-eligible records:",
        len(risk_df)
    )

    print("\nMachine status distribution:")

    print(
        df["status"].value_counts()
    )

    print("\nAnomaly distribution:")

    print(
        df["is_anomaly"].value_counts()
    )

    print("\nFuture critical distribution:")

    print(
        risk_df["future_critical"]
        .value_counts()
    )

    print("\nDataset saved to:")

    print(OUTPUT_PATH)


if __name__ == "__main__":

    main()
