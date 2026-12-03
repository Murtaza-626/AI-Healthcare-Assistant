"""
services/predictor.py
DiseasePredictor - the offline ML inference service of Figure 6.2.

Runs entirely in-process against the serialised XGBoost artifacts, so it needs
no network access and keeps working while the cloud services are unreachable.
This is the offline fallback described in Section 4.3.
"""
import json
import os

import joblib
import numpy as np


class DiseasePredictor:
    """Loads the trained artifacts once and serves symptom-vector predictions."""

    def __init__(self, artifacts_dir: str = "artifacts"):
        model_path = os.path.join(artifacts_dir, "disease_model.pkl")
        encoder_path = os.path.join(artifacts_dir, "label_encoder.pkl")
        features_path = os.path.join(artifacts_dir, "symptom_features.json")

        for path in (model_path, encoder_path, features_path):
            if not os.path.exists(path):
                raise RuntimeError(
                    f"Missing model artifact: {path}. Run 'python model_training.py' first."
                )

        self._model = joblib.load(model_path)
        self._label_encoder = joblib.load(encoder_path)
        with open(features_path, "r", encoding="utf-8") as f:
            self.feature_names: list[str] = json.load(f)

    @property
    def feature_count(self) -> int:
        """Number of symptom columns the model was trained on (132)."""
        return len(self.feature_names)

    def predict(self, symptom_vector: list[int]) -> dict:
        """Predict the most likely disease from a binary symptom vector.

        Raises ValueError when the vector does not match the trained feature
        order, which the API layer reports as HTTP 400 rather than HTTP 500.
        """
        if len(symptom_vector) != self.feature_count:
            raise ValueError(
                f"Expected {self.feature_count} symptom values, received {len(symptom_vector)}."
            )
        if any(value not in (0, 1) for value in symptom_vector):
            raise ValueError("Symptom values must be either 0 or 1.")

        features = np.array([symptom_vector])
        probabilities = self._model.predict_proba(features)[0]

        best_index = int(np.argmax(probabilities))
        disease = self._label_encoder.inverse_transform([best_index])[0]

        return {
            "disease": str(disease),
            "risk_percentage": round(float(probabilities[best_index]) * 100, 2),
        }
