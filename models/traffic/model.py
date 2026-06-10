"""LSTM+Attention traffic forecasting model.

Architecture: LSTM(256, 2 layers) → MultiheadAttention(4 heads) → Dense → 9 outputs.
Input: (batch_size, 60, 12) — 60 timesteps of 1-min resolution, 12 features.
Output: (batch_size, 9) — predicted density_pct at t+10, t+20, ..., t+90 min.
"""

from __future__ import annotations

import torch
import torch.nn as nn


class TrafficForecaster(nn.Module):
    """LSTM+Attention model for traffic density forecasting."""

    def __init__(
        self,
        input_size: int = 14,
        hidden_size: int = 256,
        num_layers: int = 2,
        num_heads: int = 4,
        output_steps: int = 9,
        dropout: float = 0.2,
    ) -> None:
        super().__init__()

        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout,
        )

        self.attention = nn.MultiheadAttention(
            embed_dim=hidden_size,
            num_heads=num_heads,
            dropout=0.1,
            batch_first=True,
        )

        self.layer_norm = nn.LayerNorm(hidden_size)

        self.fc = nn.Sequential(
            nn.Linear(hidden_size, 128),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Linear(64, output_steps),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Forward pass.

        Args:
            x: Input tensor of shape (batch_size, seq_len, input_size).

        Returns:
            Predictions of shape (batch_size, output_steps).
        """
        # LSTM encoding
        lstm_out, _ = self.lstm(x)  # (batch, seq_len, hidden_size)

        # Self-attention over LSTM hidden states
        attn_out, _ = self.attention(lstm_out, lstm_out, lstm_out)

        # Residual connection + layer norm
        normed = self.layer_norm(attn_out + lstm_out)

        # Use the last timestep's hidden state
        last_hidden = normed[:, -1, :]  # (batch, hidden_size)

        # Dense head
        output: torch.Tensor = self.fc(last_hidden)  # (batch, output_steps)
        return output
