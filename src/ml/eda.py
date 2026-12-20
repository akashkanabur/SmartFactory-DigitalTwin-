
from pathlib import Path

import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[2]

DATA_PATH = BASE_DIR / "data" / "training_data.csv"

OUTPUT_DIR = BASE_DIR / "outputs"

FEATURES = [
    "temperature",
    "vibration",
    "rpm",
    "power_kw"
]

REQUIRED_COLUMNS = [
    "machine_id",
    "machine_name",
    "episode",
    "cycle",
    "status",
    "is_anomaly",
    "future_critical",
    *FEATURES
]


# ==========================================
# CLASS DISTRIBUTION
# ==========================================

def class_distribution(series):

    return pd.DataFrame({

        "Count": series.value_counts(),

        "Percentage": (
            series.value_counts(
                normalize=True
            ) * 100
        ).round(2)

    }).sort_index()


# ==========================================
# EXPLORATORY DATA ANALYSIS
# ==========================================

def run_eda():

    if not DATA_PATH.exists():

        raise FileNotFoundError(
            "Training dataset not found. "
            "Run python -m src.ml.generate_dataset"
        )

    df = pd.read_csv(DATA_PATH)

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:

        raise ValueError(
            f"Missing columns: {missing_columns}"
        )

    if df.empty:

        raise ValueError(
            "Training dataset is empty"
        )

    report = []

    def display(title, content):

        section = (
            f"\n{'=' * 60}\n"
            f"{title}\n"
            f"{'=' * 60}\n"
            f"{content}\n"
        )

        print(section)

        report.append(section)

    # ==========================================
    # DATASET OVERVIEW
    # ==========================================

    display(
        "DATASET SHAPE",
        df.shape
    )

    display(
        "DATASET COLUMNS",
        df.columns.tolist()
    )

    display(
        "DATA TYPES",
        df.dtypes.to_string()
    )

    # ==========================================
    # DATA QUALITY
    # ==========================================

    display(
        "MISSING VALUES",
        df.isnull().sum().to_string()
    )

    display(
        "INFINITE SENSOR VALUES",
        df[FEATURES]
        .isin([np.inf, -np.inf])
        .sum()
        .to_string()
    )

    display(
        "DUPLICATE READINGS",
        df.duplicated(
            subset=[
                "episode",
                "machine_id",
                "cycle"
            ]
        ).sum()
    )

    display(
        "INVALID NEGATIVE SENSOR VALUES",
        (
            df[[
                "vibration",
                "rpm",
                "power_kw"
            ]] < 0
        ).sum().to_string()
    )

    # ==========================================
    # SENSOR STATISTICS
    # ==========================================

    display(
        "SENSOR STATISTICS",
        df[FEATURES]
        .describe()
        .round(3)
        .to_string()
    )

    display(
        "SENSOR CORRELATIONS",
        df[FEATURES]
        .corr()
        .round(3)
        .to_string()
    )

    # ==========================================
    # MACHINE DISTRIBUTION
    # ==========================================

    display(
        "MACHINE DISTRIBUTION",
        df["machine_name"]
        .value_counts()
        .to_string()
    )

    display(
        "AVERAGE READINGS BY MACHINE",
        df.groupby("machine_name")[FEATURES]
        .mean()
        .round(3)
        .to_string()
    )

    # ==========================================
    # MACHINE CONDITION
    # ==========================================

    display(
        "STATUS DISTRIBUTION",
        class_distribution(
            df["status"]
        ).to_string()
    )

    display(
        "AVERAGE READINGS BY STATUS",
        df.groupby("status")[FEATURES]
        .mean()
        .round(3)
        .to_string()
    )

    # ==========================================
    # MACHINE LEARNING TARGETS
    # ==========================================

    display(
        "ANOMALY DISTRIBUTION",
        class_distribution(
            df["is_anomaly"]
        ).to_string()
    )

    display(
        "FUTURE CRITICAL DISTRIBUTION",
        class_distribution(
            df["future_critical"]
        ).to_string()
    )

    display(
        "FUTURE CRITICAL BY MACHINE",
        pd.crosstab(
            df["machine_name"],
            df["future_critical"]
        ).to_string()
    )

    # ==========================================
    # TRAINING AND TESTING EPISODES
    # ==========================================

    train = df[df["episode"] < 16]

    test = df[df["episode"] >= 16]

    display(
        "TRAINING AND TESTING SPLIT",
        (
            f"Training records: {len(train)}\n"
            f"Testing records: {len(test)}\n"
            f"Training episodes: "
            f"{train['episode'].nunique()}\n"
            f"Testing episodes: "
            f"{test['episode'].nunique()}"
        )
    )

    display(
        "TRAINING TARGET DISTRIBUTION",
        class_distribution(
            train["future_critical"]
        ).to_string()
    )

    display(
        "TESTING TARGET DISTRIBUTION",
        class_distribution(
            test["future_critical"]
        ).to_string()
    )

    # ==========================================
    # SAVE EDA REPORT
    # ==========================================

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    report_path = OUTPUT_DIR / "eda_report.txt"

    report_path.write_text(
        "\n".join(report),
        encoding="utf-8"
    )

    print("\nEDA completed successfully")

    print(f"Report saved to: {report_path}")


if __name__ == "__main__":

    run_eda()
