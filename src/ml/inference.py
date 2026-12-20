
import os
import logging

from pathlib import Path
from threading import Lock

import joblib
import pandas as pd
import numpy as np

from src.ml.features import (
    build_features,
    FEATURE_COLUMNS
)


logger = logging.getLogger(__name__)


# ==========================================
# MODEL CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

MODEL_DIR = Path(
    os.getenv(
        "FACTORY_MODEL_DIR",
        str(BASE_DIR / "models")
    )
).resolve()

ANOMALY_MODEL_PATH = (
    MODEL_DIR / "isolation_forest.joblib"
)

RISK_MODEL_PATH = (
    MODEL_DIR / "failure_risk.joblib"
)


# ==========================================
# RISK CLASSIFICATION THRESHOLDS
# ==========================================

MEDIUM_RISK_THRESHOLD = 0.40

HIGH_RISK_THRESHOLD = 0.75


# ==========================================
# MACHINE INTELLIGENCE ENGINE
# ==========================================

class IntelligenceEngine:

    # ======================================
    # INITIALIZE ML MODELS
    # ======================================

    def __init__(self):

        self.prediction_lock = Lock()

        for path in (
            ANOMALY_MODEL_PATH,
            RISK_MODEL_PATH
        ):

            if not path.is_file():

                raise FileNotFoundError(
                    f"Trained model not found: {path}. "
                    "Run python -m src.ml.train_models"
                )

        # Load only trusted local model artifacts.

        self.anomaly_model = joblib.load(
            ANOMALY_MODEL_PATH
        )

        self.risk_model = joblib.load(
            RISK_MODEL_PATH
        )

        # Validate anomaly model.

        self.validate_model(

            self.anomaly_model,

            "Isolation Forest",

            required_methods=(
                "predict",
                "decision_function"
            )
        )

        # Validate future-risk model.

        self.validate_model(

            self.risk_model,

            "Random Forest",

            required_methods=(
                "predict_proba",
            )
        )

        classes = list(
            getattr(
                self.risk_model,
                "classes_",
                []
            )
        )

        if (
            len(classes) != 2
            or 0 not in classes
            or 1 not in classes
        ):

            raise ValueError(
                "Risk model must contain exactly "
                "two target classes: 0 and 1"
            )

        self.positive_class_index = (
            classes.index(1)
        )

        logger.info(
            "Machine intelligence models loaded "
            "from %s",
            MODEL_DIR
        )

    # ======================================
    # MODEL COMPATIBILITY VALIDATION
    # ======================================

    def validate_model(
        self,
        model,
        name,
        required_methods=()
    ):

        expected_count = len(
            FEATURE_COLUMNS
        )

        actual_count = getattr(
            model,
            "n_features_in_",
            None
        )

        if actual_count != expected_count:

            raise ValueError(
                f"{name}: incompatible feature count. "
                f"Expected {expected_count}, "
                f"received {actual_count}"
            )

        model_features = getattr(
            model,
            "feature_names_in_",
            None
        )

        if model_features is not None:

            if (
                list(model_features)
                != list(FEATURE_COLUMNS)
            ):

                raise ValueError(
                    f"{name}: incompatible feature order"
                )

        for method in required_methods:

            if not callable(
                getattr(model, method, None)
            ):

                raise ValueError(
                    f"{name}: missing required "
                    f"method {method}"
                )

    # ======================================
    # TELEMETRY VALIDATION
    # ======================================

    @staticmethod
    def validate_telemetry(telemetry):

        if not isinstance(telemetry, dict):

            raise TypeError(
                "Telemetry must be a dictionary"
            )

        required_fields = (

            "machine_id",

            "temperature",

            "vibration",

            "rpm",

            "power_kw"
        )

        missing_fields = [

            field

            for field in required_fields

            if field not in telemetry
        ]

        if missing_fields:

            raise ValueError(
                f"Missing telemetry fields: "
                f"{missing_fields}"
            )

        machine_id = telemetry["machine_id"]

        if (
            not isinstance(machine_id, str)
            or not machine_id.strip()
        ):

            raise ValueError(
                "Invalid machine ID"
            )

        status = telemetry.get("status")

        if (
            status is not None
            and status not in (
                "NORMAL",
                "WARNING",
                "CRITICAL"
            )
        ):

            raise ValueError(
                f"Invalid telemetry status: {status}"
            )

        for sensor in required_fields[1:]:

            value = telemetry[sensor]

            if isinstance(value, bool):

                raise ValueError(
                    f"Invalid sensor value: {sensor}"
                )

            try:

                value = float(value)

            except (TypeError, ValueError) as error:

                raise ValueError(
                    f"Invalid sensor value: {sensor}"
                ) from error

            if not np.isfinite(value):

                raise ValueError(
                    f"Non-finite sensor value: {sensor}"
                )

            if sensor != "temperature" and value < 0:

                raise ValueError(
                    f"Negative sensor value: {sensor}"
                )

    # ======================================
    # FEATURE ENGINEERING
    # ======================================

    def prepare_features(self, telemetry):

        self.validate_telemetry(
            telemetry
        )

        df = pd.DataFrame(
            [telemetry]
        )

        features = build_features(df)

        if not isinstance(
            features,
            pd.DataFrame
        ):

            raise TypeError(
                "Feature engineering must return "
                "a pandas DataFrame"
            )

        if list(features.columns) != list(
            FEATURE_COLUMNS
        ):

            raise ValueError(
                "Unexpected inference feature order"
            )

        expected_shape = (
            1,
            len(FEATURE_COLUMNS)
        )

        if features.shape != expected_shape:

            raise ValueError(
                f"Invalid feature shape: "
                f"{features.shape}"
            )

        values = features.to_numpy(
            dtype=float
        )

        if not np.isfinite(values).all():

            raise ValueError(
                "Inference features contain "
                "invalid numerical values"
            )

        return features

    # ======================================
    # RISK CLASSIFICATION
    # ======================================

    @staticmethod
    def classify_risk(risk):

        if risk >= HIGH_RISK_THRESHOLD:

            return "HIGH"

        if risk >= MEDIUM_RISK_THRESHOLD:

            return "MEDIUM"

        return "LOW"

    # ======================================
    # ISOLATION FOREST ANOMALY DETECTION
    # ======================================

    def detect_anomaly(self, features):

        predictions = np.asarray(
            self.anomaly_model.predict(
                features
            )
        )

        scores = np.asarray(
            self.anomaly_model.decision_function(
                features
            )
        )

        if (
            predictions.shape != (1,)
            or scores.shape != (1,)
        ):

            raise ValueError(
                "Unexpected anomaly model output shape"
            )

        prediction = predictions[0]

        if prediction not in (-1, 1):

            raise ValueError(
                f"Invalid anomaly prediction: "
                f"{prediction}"
            )

        anomaly_score = float(
            scores[0]
        )

        if not np.isfinite(anomaly_score):

            raise ValueError(
                "Invalid anomaly score"
            )

        return {

            "is_anomaly":
                bool(prediction == -1),

            "anomaly_score":
                round(anomaly_score, 4)
        }

    # ======================================
    # RANDOM FOREST RISK PREDICTION
    # ======================================

    def predict_failure_risk(
        self,
        features,
        telemetry
    ):

        # Future critical-condition prediction
        # is not applicable if the machine
        # is already in a critical condition.

        if telemetry.get("status") == "CRITICAL":

            return {

                "failure_risk": None,

                "risk_level": "HIGH",

                "risk_applicable": False
            }

        probabilities = np.asarray(

            self.risk_model.predict_proba(
                features
            ),

            dtype=float
        )

        if probabilities.shape != (1, 2):

            raise ValueError(
                "Unexpected risk model output shape"
            )

        if not np.isfinite(probabilities).all():

            raise ValueError(
                "Non-finite risk probabilities"
            )

        if (
            (probabilities < 0).any()
            or (probabilities > 1).any()
        ):

            raise ValueError(
                "Risk probabilities outside valid range"
            )

        if not np.isclose(
            probabilities[0].sum(),
            1.0
        ):

            raise ValueError(
                "Risk probabilities do not sum to one"
            )

        risk = float(

            probabilities[0][
                self.positive_class_index
            ]
        )

        risk_score = round(
            risk * 100,
            2
        )

        # Classify using the reported score
        # so alerts and dashboard risk levels
        # remain consistent at threshold boundaries.

        risk_level = self.classify_risk(
            risk_score / 100
        )

        return {

            "failure_risk":
                risk_score,

            "risk_level":
                risk_level,

            "risk_applicable":
                True
        }

    # ======================================
    # COMPLETE MACHINE INTELLIGENCE INFERENCE
    # ======================================

    def predict(self, telemetry):

        features = self.prepare_features(
            telemetry
        )

        # Protect concurrent access to the
        # same loaded model instance.

        with self.prediction_lock:

            anomaly_result = (
                self.detect_anomaly(
                    features
                )
            )

            risk_result = (
                self.predict_failure_risk(
                    features,
                    telemetry
                )
            )

        return {

            "machine_id":
                telemetry["machine_id"],

            **anomaly_result,

            **risk_result
        }
