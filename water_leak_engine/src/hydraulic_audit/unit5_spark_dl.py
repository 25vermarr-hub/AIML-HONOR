"""Unit V: PySpark SCADA aggregation & PyTorch/Keras autoencoder + pipe leak classifier."""
import numpy as np
import pandas as pd


def aggregate_scada_parquet(parquet_path: str) -> pd.DataFrame:
    """Aggregate municipal SCADA Parquet logs using PySpark (with Pandas fallback)."""
    try:
        from pyspark.sql import SparkSession, functions as F

        spark = SparkSession.builder.appName("HydraulicAudit").master("local[*]").getOrCreate()
        df = spark.read.parquet(parquet_path)
        agg = (
            df.groupBy("zone_id", "pipe_id")
            .agg(
                F.avg("pressure_bar").alias("avg_pressure_bar"),
                F.min("pressure_bar").alias("min_pressure_bar"),
                F.avg("flow_lps").alias("avg_flow_lps"),
                F.stddev("pressure_bar").alias("std_pressure_bar"),
            )
            .toPandas()
        )
        spark.stop()
        return agg
    except Exception:
        pdf = pd.read_parquet(parquet_path)
        return (
            pdf.groupby(["zone_id", "pipe_id"], as_index=False)
            .agg(
                avg_pressure_bar=("pressure_bar", "mean"),
                min_pressure_bar=("pressure_bar", "min"),
                avg_flow_lps=("flow_lps", "mean"),
                std_pressure_bar=("pressure_bar", "std"),
            )
        )


def train_leak_autoencoder_classifier(X: np.ndarray, pipe_labels: np.ndarray, epochs: int = 15):
    """Train a simple PyTorch Autoencoder + Pipe Classifier (with Keras/NumPy fallback)."""
    try:
        import torch
        import torch.nn as nn
        from torch.utils.data import TensorDataset, DataLoader

        torch.manual_seed(42)
        n_features = X.shape[1]
        n_pipes = int(pipe_labels.max()) + 1

        class LeakNet(nn.Module):
            def __init__(self):
                super().__init__()
                self.encoder = nn.Sequential(nn.Linear(n_features, 16), nn.ReLU(), nn.Linear(16, 6))
                self.decoder = nn.Sequential(nn.Linear(6, 16), nn.ReLU(), nn.Linear(16, n_features))
                self.classifier = nn.Sequential(nn.ReLU(), nn.Linear(6, n_pipes))

            def forward(self, x):
                z = self.encoder(x)
                recon = self.decoder(z)
                logits = self.classifier(z)
                return recon, logits

        ds = TensorDataset(torch.tensor(X, dtype=torch.float32), torch.tensor(pipe_labels, dtype=torch.long))
        loader = DataLoader(ds, batch_size=32, shuffle=True)
        model = LeakNet()
        opt = torch.optim.Adam(model.parameters(), lr=1e-2)
        mse = nn.MSELoss()
        ce = nn.CrossEntropyLoss()

        for _ in range(epochs):
            for bx, by in loader:
                opt.zero_grad()
                recon, logits = model(bx)
                loss = mse(recon, bx) + ce(logits, by)
                loss.backward()
                opt.step()

        model.eval()
        with torch.no_grad():
            recon, logits = model(torch.tensor(X, dtype=torch.float32))
            recon_err = ((recon.numpy() - X) ** 2).mean(axis=1)
            pred_pipes = logits.argmax(dim=1).numpy()
        return {"backend": "pytorch", "recon_error": recon_err, "pred_pipes": pred_pipes}
    except Exception:
        # Lightweight Keras fallback if PyTorch isn't installed
        import tensorflow as tf

        n_features = X.shape[1]
        n_pipes = int(pipe_labels.max()) + 1
        inp = tf.keras.Input(shape=(n_features,))
        z = tf.keras.layers.Dense(6, activation="relu")(tf.keras.layers.Dense(16, activation="relu")(inp))
        recon = tf.keras.layers.Dense(n_features)(tf.keras.layers.Dense(16, activation="relu")(z))
        logits = tf.keras.layers.Dense(n_pipes)(z)
        model = tf.keras.Model(inp, [recon, logits])
        model.compile(
            optimizer="adam",
            loss=[tf.keras.losses.MeanSquaredError(), tf.keras.losses.SparseCategoricalCrossentropy(from_logits=True)],
        )
        model.fit(X, [X, pipe_labels], epochs=epochs, batch_size=32, verbose=0)
        rec_pred, cls_pred = model.predict(X, verbose=0)
        return {
            "backend": "keras",
            "recon_error": ((rec_pred - X) ** 2).mean(axis=1),
            "pred_pipes": cls_pred.argmax(axis=1),
        }
