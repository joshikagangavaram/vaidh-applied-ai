"""Small CPU-only logistic reranker implemented with NumPy."""
from __future__ import annotations

import numpy as np


class LogisticReranker:
    def __init__(self, learning_rate=0.05, epochs=1200, l2=0.01):
        self.learning_rate = learning_rate
        self.epochs = epochs
        self.l2 = l2
        self.mean = None
        self.scale = None
        self.weights = None
        self.bias = 0.0

    @staticmethod
    def sigmoid(values):
        values = np.clip(values, -30, 30)
        return 1.0 / (1.0 + np.exp(-values))

    def fit(self, features, labels):
        x = np.asarray(features, dtype=float)
        y = np.asarray(labels, dtype=float)

        if x.ndim != 2 or len(x) != len(y) or len(y) == 0:
            raise ValueError("Invalid training arrays.")
        if set(np.unique(y)) != {0.0, 1.0}:
            raise ValueError("Training requires both binary labels.")

        self.mean = x.mean(axis=0)
        self.scale = x.std(axis=0)
        self.scale[self.scale < 1e-8] = 1.0
        x = (x - self.mean) / self.scale

        self.weights = np.zeros(x.shape[1], dtype=float)
        self.bias = 0.0

        for _ in range(self.epochs):
            probabilities = self.sigmoid(x @ self.weights + self.bias)
            error = probabilities - y

            grad_w = (x.T @ error) / len(y) + self.l2 * self.weights
            grad_b = float(error.mean())

            self.weights -= self.learning_rate * grad_w
            self.bias -= self.learning_rate * grad_b

        return self

    def predict_proba(self, features):
        if self.weights is None:
            raise RuntimeError("Model has not been trained.")

        x = np.asarray(features, dtype=float)
        x = (x - self.mean) / self.scale
        return self.sigmoid(x @ self.weights + self.bias)

    def save(self, path):
        if self.weights is None:
            raise RuntimeError("Cannot save an untrained model.")

        np.savez(
            path,
            mean=self.mean,
            scale=self.scale,
            weights=self.weights,
            bias=np.array([self.bias]),
            learning_rate=np.array([self.learning_rate]),
            epochs=np.array([self.epochs]),
            l2=np.array([self.l2]),
        )

    @classmethod
    def load(cls, path):
        data = np.load(path, allow_pickle=False)
        model = cls(
            learning_rate=float(data["learning_rate"][0]),
            epochs=int(data["epochs"][0]),
            l2=float(data["l2"][0]),
        )
        model.mean = data["mean"]
        model.scale = data["scale"]
        model.weights = data["weights"]
        model.bias = float(data["bias"][0])
        return model
