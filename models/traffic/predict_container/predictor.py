"""Vertex AI custom predictor for traffic model serving."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import torch

from models.traffic.model import TrafficForecaster


class TrafficPredictor:
    """Custom predictor for Vertex AI endpoint.

    Loads the trained LSTM+Attention model and serves predictions.
    """

    def __init__(self) -> None:
        self._model: TrafficForecaster | None = None
        self._scaler_info: dict[str, Any] = {}
        self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    def load(self, artifacts_uri: str) -> None:
        """Load model artifacts from GCS or local path.

        Args:
            artifacts_uri: Path to model artifacts directory.
        """
        artifacts_dir = Path(artifacts_uri)

        self._model = TrafficForecaster()
        self._model.load_state_dict(
            torch.load(
                artifacts_dir / "traffic_model_v1.pt",
                map_location=self._device,
            )
        )
        self._model.eval()
        self._model.to(self._device)

        with open(artifacts_dir / "scaler.pkl", encoding="utf-8") as f:
            self._scaler_info = json.load(f)

    def predict(self, instances: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Run inference on input instances.

        Args:
            instances: List of dicts, each with "features" key
                       containing a (60, 12) sequence.

        Returns:
            List of prediction dicts.
        """
        if self._model is None:
            msg = "Model not loaded. Call load() first."
            raise RuntimeError(msg)

        results: list[dict[str, Any]] = []
        for instance in instances:
            features = np.array(instance["features"], dtype=np.float32)
            tensor_input = torch.FloatTensor(features).unsqueeze(0).to(self._device)

            with torch.no_grad():
                prediction = self._model(tensor_input)

            forecast = prediction.cpu().numpy()[0].tolist()
            results.append({
                "forecast": forecast,
                "timesteps_minutes": [10, 20, 30, 40, 50, 60, 70, 80, 90],
                "corridor_id": instance.get("corridor_id", "unknown"),
            })

        return results
