"""FFT analysis for vibration frequency anomaly detection.

Runs on every 256-sample vibration window (~4 min at 1Hz).
Detects structural fatigue via dominant frequency drops.
"""

from __future__ import annotations

import numpy as np
from scipy.fft import fft, fftfreq


def detect_frequency_anomaly(
    signal: np.ndarray,
    baseline_hz: float,
    sampling_rate: float = 1.0,
    fatigue_threshold: float = 0.05,
) -> dict[str, float | bool]:
    """Detect vibration frequency anomalies using FFT.

    Args:
        signal: Vibration signal array (minimum 256 samples).
        baseline_hz: Expected natural frequency of the structure.
        sampling_rate: Sampling rate in Hz.
        fatigue_threshold: Drop percentage threshold for fatigue risk (default 5%).

    Returns:
        Dictionary with dominant frequency, drop percentage, and fatigue risk flag.
    """
    n = len(signal)
    freqs = fftfreq(n, d=1.0 / sampling_rate)
    magnitudes = np.abs(fft(signal))

    # Only look at positive frequencies, skip DC component
    positive_mask = freqs > 0
    positive_freqs = freqs[positive_mask]
    positive_mags = magnitudes[positive_mask]

    if len(positive_freqs) == 0:
        return {
            "dominant_hz": 0.0,
            "baseline_hz": baseline_hz,
            "drop_pct": 0.0,
            "fatigue_risk": False,
            "peak_magnitude": 0.0,
        }

    # Find dominant frequency
    peak_idx = int(np.argmax(positive_mags))
    dominant_hz = float(abs(positive_freqs[peak_idx]))
    peak_magnitude = float(positive_mags[peak_idx])

    # Calculate frequency drop from baseline
    drop_pct = (baseline_hz - dominant_hz) / baseline_hz if baseline_hz > 0 else 0.0

    return {
        "dominant_hz": round(dominant_hz, 4),
        "baseline_hz": baseline_hz,
        "drop_pct": round(drop_pct, 4),
        "fatigue_risk": drop_pct > fatigue_threshold,
        "peak_magnitude": round(peak_magnitude, 4),
    }
