"""
services/predictor.py
DiseasePredictor, the offline ML inference service of Figure 6.2.

Runs entirely in process against the serialised XGBoost artifacts, so it needs
no network access and keeps working while the cloud services are unreachable.
This is the offline fallback described in Section 4.3.
"""
import json
import os

import joblib
import numpy as np


class DiseasePredictor:
    """Loads the trained artifacts once and serves symptom vector predictions."""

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

        # Lookup table so a symptom name can be converted to its column position
        self._feature_index = {name: index for index, name in enumerate(self.feature_names)}

    @property
    def feature_count(self) -> int:
        """Number of symptom columns the model was trained on, which is 132."""
        return len(self.feature_names)

    def vector_from_names(self, symptom_names: list[str]) -> list[int]:
        """Build a binary vector from symptom names in the correct column order.

        The frontend sends the names a doctor ticked, which is far safer than
        asking it to assemble a 132 element array in the right order.
        Raises ValueError listing any name the model does not know.
        """
        unknown = [name for name in symptom_names if name not in self._feature_index]
        if unknown:
            raise ValueError(f"Unknown symptom names: {', '.join(unknown)}")

        vector = [0] * self.feature_count
        for name in symptom_names:
            vector[self._feature_index[name]] = 1
        return vector

    def _validate(self, symptom_vector: list[int]) -> None:
        if len(symptom_vector) != self.feature_count:
            raise ValueError(
                f"Expected {self.feature_count} symptom values, received {len(symptom_vector)}."
            )
        if any(value not in (0, 1) for value in symptom_vector):
            raise ValueError("Symptom values must be either 0 or 1.")

    def predict_top_k(self, symptom_vector: list[int], k: int = 3) -> list[dict]:
        """Return the k most likely diseases, highest risk first.

        Section 4.8.2 shows a progress bar per disease risk, so the dashboard
        needs several ranked candidates rather than a single answer.
        """
        self._validate(symptom_vector)

        probabilities = self._model.predict_proba(np.array([symptom_vector]))[0]
        k = max(1, min(k, len(probabilities)))

        # argsort is ascending, so take the last k and reverse them
        top_indices = np.argsort(probabilities)[-k:][::-1]

        return [
            {
                "disease": str(self._label_encoder.inverse_transform([int(index)])[0]),
                "risk_percentage": round(float(probabilities[int(index)]) * 100, 2),
            }
            for index in top_indices
        ]

    def predict(self, symptom_vector: list[int]) -> dict:
        """Return only the single most likely disease."""
        return self.predict_top_k(symptom_vector, k=1)[0]
