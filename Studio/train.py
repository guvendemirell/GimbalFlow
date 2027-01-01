"""Rebuild the temporal camera model with numpy and scikit-learn."""

from pathlib import Path
import numpy as np
from sklearn.neural_network import MLPRegressor


def examples(n, seed):
    rng = np.random.default_rng(seed)
    t = np.linspace(-0.55, 0.55, 33)[None, :]

    def r(a, b):
        return rng.uniform(a, b, (n, 1))

    def osc(lo, hi):
        return np.sin(2 * np.pi * r(lo, hi) * t + r(-np.pi, np.pi))

    # Smooth pans, pan starts/stops and gradual turns
    clean = (
        r(-16, 16) * t
        + r(-6, 6) * t * t
        + r(-17, 17) * np.logaddexp(0, (t - r(-0.45, 0.45)) * 20) / 20
    )
    clean += r(0, 4) * osc(0.1, 0.72)
    # Footfalls, recoil, irregular hand shake, vibration
    shake = (
        r(0, 2) * osc(1.38, 2.65) + r(0, 0.6) * osc(2.7, 4.8) + r(0, 0.4) * osc(5, 12)
    )
    noise = rng.normal(size=(n, 33))
    shake += noise * r(0, 0.38) + noise.cumsum(axis=1) * r(0, 0.18)
    shake *= np.where(r(0, 1) < 0.12, 0.0, r(0.2, 1.6))
    obs = clean + shake
    x = obs - obs.mean(1, keepdims=True)
    x -= ((x * t).sum(1, keepdims=True) / (t * t).sum()) * t
    scale = x.std(1).clip(0.01)
    return x / scale[:, None], -shake[:, 16] / scale


if __name__ == "__main__":
    x, y = examples(36000, 73)
    model = MLPRegressor(
        hidden_layer_sizes=(48, 24),
        activation="tanh",
        learning_rate_init=0.002,
        batch_size=256,
        max_iter=100,
        early_stopping=True,
        random_state=17,
    ).fit(x, y)
    test, target = examples(5000, 101)
    print(
        "Test RMSE in normalized units",
        np.mean((model.predict(test) - target) ** 2) ** 0.5,
        "uncorrected",
        np.mean(target**2) ** 0.5,
        flush=True,
    )
    np.savez(
        Path(__file__).with_name("motion.npz"),
        *[a.astype("float32") for a in model.coefs_ + model.intercepts_],
    )
