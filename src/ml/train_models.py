
import os
from pathlib import Path

import joblib
import pandas as pd

from sklearn.ensemble import (
    IsolationForest,
    RandomForestClassifier
)

from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    roc_auc_score,
    average_precision_score
)

from src.ml.features import build_features


# ==========================================
# PROJECT CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_PATH = BASE_DIR / "data" / "training_data.csv"

MODEL_DIR = Path(
    os.getenv(
        "FACTORY_MODEL_DIR",
        str(BASE_DIR / "models")
    )
).resolve()

OUTPUT_DIR = BASE_DIR / "outputs"

RANDOM_SEED = 42

TRAIN_EPISODES = 16


# ==========================================
# TRAINING PIPELINE
# ==========================================

def train_models():

    if not DATA_PATH.exists():

        raise FileNotFoundError(
            "Training dataset not found. "
            "Run python -m src.ml.generate_dataset"
        )

    MODEL_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    df = pd.read_csv(DATA_PATH)

    required_columns = [
        "episode",
        "is_anomaly",
        "future_critical",
        "risk_eligible"
    ]

    missing = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing:

        raise ValueError(
            f"Missing dataset columns: {missing}. "
            "Regenerate the training dataset."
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
    # INDEPENDENT EPISODE SPLIT
    # ==========================================

    train = df[
        df["episode"] < TRAIN_EPISODES
    ].copy()

    test = df[
        df["episode"] >= TRAIN_EPISODES
    ].copy()

    if train.empty or test.empty:

        raise ValueError(
            "Training or testing dataset is empty"
        )

    X_train = build_features(train)

    X_test = build_features(test)

    display(
        "DATASET OVERVIEW",
        (
            f"Total records: {len(df)}\n"
            f"Training records: {len(train)}\n"
            f"Testing records: {len(test)}\n"
            f"Training episodes: "
            f"{train['episode'].nunique()}\n"
            f"Testing episodes: "
            f"{test['episode'].nunique()}"
        )
    )

    # ==========================================
    # MODEL 1: ISOLATION FOREST
    # ==========================================

    normal_train = X_train.loc[
        train["is_anomaly"] == 0
    ]

    if normal_train.empty:

        raise ValueError(
            "No normal samples available "
            "for anomaly detection training"
        )

    isolation_model = IsolationForest(

        n_estimators=100,

        contamination=0.02,

        random_state=RANDOM_SEED,

        n_jobs=-1
    )

    print("\nTraining Isolation Forest...")

    isolation_model.fit(normal_train)

    anomaly_predictions = (
        isolation_model.predict(X_test) == -1
    ).astype(int)

    anomaly_scores = (
        -isolation_model.decision_function(X_test)
    )

    display(
        "ISOLATION FOREST TRAINING",
        f"Normal training samples: {len(normal_train)}"
    )

    display(
        "ISOLATION FOREST CLASSIFICATION REPORT",
        classification_report(
            test["is_anomaly"],
            anomaly_predictions,
            labels=[0, 1],
            target_names=[
                "Normal",
                "Anomaly"
            ],
            zero_division=0
        )
    )

    display(
        "ISOLATION FOREST CONFUSION MATRIX",
        confusion_matrix(
            test["is_anomaly"],
            anomaly_predictions,
            labels=[0, 1]
        )
    )

    if test["is_anomaly"].nunique() == 2:

        display(
            "ISOLATION FOREST ROC-AUC",
            round(
                roc_auc_score(
                    test["is_anomaly"],
                    anomaly_scores
                ),
                4
            )
        )

    # ==========================================
    # MODEL 2: FUTURE CRITICAL RISK
    # ==========================================

    risk_train = train.loc[
        (train["risk_eligible"] == 1)
        & train["future_critical"].notna()
    ].copy()

    risk_test = test.loc[
        (test["risk_eligible"] == 1)
        & test["future_critical"].notna()
    ].copy()

    if risk_train.empty or risk_test.empty:

        raise ValueError(
            "Insufficient risk-eligible records"
        )

    X_risk_train = build_features(risk_train)

    X_risk_test = build_features(risk_test)

    y_risk_train = (
        risk_train["future_critical"].astype(int)
    )

    y_risk_test = (
        risk_test["future_critical"].astype(int)
    )

    if set(y_risk_train.unique()) != {0, 1}:

        raise ValueError(
            "Risk training dataset must contain "
            "both target classes: 0 and 1"
        )

    if not set(y_risk_test.unique()).issubset({0, 1}):

        raise ValueError(
            "Invalid risk testing labels"
        )

    display(
        "FUTURE RISK DATASET",
        (
            f"Training samples: {len(risk_train)}\n"
            f"Testing samples: {len(risk_test)}\n\n"
            f"Training class distribution:\n"
            f"{y_risk_train.value_counts()}\n\n"
            f"Testing class distribution:\n"
            f"{y_risk_test.value_counts()}"
        )
    )

    risk_model = RandomForestClassifier(

        n_estimators=100,

        max_depth=12,

        min_samples_leaf=10,

        class_weight="balanced",

        random_state=RANDOM_SEED,

        n_jobs=-1
    )

    print("\nTraining Random Forest...")

    risk_model.fit(
        X_risk_train,
        y_risk_train
    )

    risk_predictions = risk_model.predict(
        X_risk_test
    )

    positive_index = list(
        risk_model.classes_
    ).index(1)

    risk_probabilities = (
        risk_model.predict_proba(
            X_risk_test
        )[:, positive_index]
    )

    display(
        "RANDOM FOREST CLASSIFICATION REPORT",
        classification_report(
            y_risk_test,
            risk_predictions,
            labels=[0, 1],
            target_names=[
                "No future critical condition",
                "Future critical condition"
            ],
            zero_division=0
        )
    )

    display(
        "RANDOM FOREST CONFUSION MATRIX",
        confusion_matrix(
            y_risk_test,
            risk_predictions,
            labels=[0, 1]
        )
    )

    # ==========================================
    # RISK MODEL EVALUATION
    # ==========================================

    if y_risk_test.nunique() == 2:

        roc_auc = roc_auc_score(
            y_risk_test,
            risk_probabilities
        )

        average_precision = average_precision_score(
            y_risk_test,
            risk_probabilities
        )

        display(
            "RISK MODEL PERFORMANCE",
            (
                f"ROC-AUC: {roc_auc:.4f}\n"
                f"Average precision: "
                f"{average_precision:.4f}"
            )
        )

    else:

        display(
            "RISK MODEL PERFORMANCE",
            "ROC-AUC and average precision skipped: "
            "testing dataset contains one class"
        )

    # Evaluate inference risk thresholds
    for threshold in [0.40, 0.75]:

        threshold_predictions = (
            risk_probabilities >= threshold
        ).astype(int)

        display(
            f"RISK THRESHOLD: {threshold:.0%}",
            classification_report(
                y_risk_test,
                threshold_predictions,
                labels=[0, 1],
                zero_division=0
            )
        )

    # ==========================================
    # FEATURE IMPORTANCE
    # ==========================================

    importance_df = pd.DataFrame({

        "feature":
            X_risk_train.columns,

        "importance":
            risk_model.feature_importances_

    }).sort_values(
        "importance",
        ascending=False
    )

    display(
        "RANDOM FOREST FEATURE IMPORTANCE",
        importance_df.round(4).to_string(
            index=False
        )
    )

    # ==========================================
    # SAVE TRAINED MODELS
    # ==========================================

    joblib.dump(

        isolation_model,

        MODEL_DIR / "isolation_forest.joblib"
    )

    joblib.dump(

        risk_model,

        MODEL_DIR / "failure_risk.joblib"
    )

    # ==========================================
    # SAVE EVALUATION REPORTS
    # ==========================================

    importance_df.to_csv(

        OUTPUT_DIR / "feature_importance.csv",

        index=False
    )

    report_path = (
        OUTPUT_DIR / "model_evaluation.txt"
    )

    report_path.write_text(

        "\n".join(report),

        encoding="utf-8"
    )

    print("\n" + "=" * 60)

    print("MODEL TRAINING COMPLETED")

    print("=" * 60)

    print("Models saved to:", MODEL_DIR)

    print("Evaluation saved to:", report_path)


if __name__ == "__main__":

    train_models()
