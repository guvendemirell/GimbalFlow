"""Train the compact 2x detail model on generated edges, gradients, curves and lines."""

import numpy as np
from sklearn.neural_network import MLPRegressor
from pathlib import Path


def samples(n, seed):
    r = np.random.default_rng(seed)

    def u(a, b):
        return r.uniform(a, b, (n, 1, 1))

    x, y = np.meshgrid(np.arange(10) - 4.5, np.arange(10) - 4.5)
    a = u(0, 6.28)
    t = np.sin(a) * x + np.cos(a) * y - u(-3, 3)
    t += u(-0.08, 0.08) * (np.cos(a) * x - np.sin(a) * y) ** 2
    v = np.where(u(0, 1) > 0.6, np.abs(t) - u(0.8, 3), t)
    src = np.tanh(v * u(0.4, 4)) * u(-1, 1) + u(-0.08, 0.08) * x + u(-0.08, 0.08) * y
    low = src.reshape(n, 5, 2, 5, 2).mean((2, 4))
    low += r.normal(size=low.shape) * u(0, 0.045)
    return (low - low[:, 2:3, 2:3]).reshape(n, 25), (
        src[:, 4:6, 4:6] - low[:, 2:3, 2:3]
    ).reshape(n, 4)


if __name__ == "__main__":
    x, y = samples(42000, 123)
    mlp = MLPRegressor(
        hidden_layer_sizes=(20,),
        activation="relu",
        max_iter=120,
        random_state=8,
        learning_rate_init=0.003,
        batch_size=256,
        early_stopping=True,
        tol=1e-5,
    ).fit(x, y)
    a, b = mlp.coefs_
    a[12] -= a.sum(axis=0)
    x, y = samples(2500, 987)
    print(
        "test RMSE, nearest and learned",
        y.std(),
        np.mean((mlp.predict(x) - y) ** 2) ** 0.5,
    )
    np.savez(
        Path(__file__).with_name("detail.npz"),
        *[p.astype("f") for p in (a, b, *mlp.intercepts_)],
    )
