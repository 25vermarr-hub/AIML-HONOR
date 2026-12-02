"""Unit II: Patsy, statsmodels baseline & scikit-learn leak anomaly detection."""
import numpy as np
import pandas as pd
import patsy
import statsmodels.api as sm
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def fit_nocturnal_baseline(df: pd.DataFrame):
    """Fit OLS baseline with elevation and temperature interaction terms via Patsy."""
    formula = "pressure_bar ~ flow_lps + elevation_m + temp_c + flow_lps:elevation_m + elevation_m:temp_c"
    y, X = patsy.dmatrices(formula, data=df, return_type="dataframe")
    model = sm.OLS(y, X).fit()
    return model, formula


def detect_leak_anomalies(df: pd.DataFrame, model, formula: str, contamination: float = 0.05) -> pd.DataFrame:
    """Compute baseline residuals and flag leak anomalies with IsolationForest."""
    _, X_eval = patsy.dmatrices(formula, data=df, return_type="dataframe")
    expected_pressure = model.predict(X_eval)
    residual = df["pressure_bar"].to_numpy() - np.asarray(expected_pressure)

    features = np.column_stack([
        residual,
        np.gradient(residual),
        df["flow_lps"].to_numpy(),
    ])
    clf = make_pipeline(StandardScaler(), IsolationForest(contamination=contamination, random_state=42))
    preds = clf.fit_predict(features)  # -1 = anomaly, 1 = normal
    scores = -clf.named_steps["isolationforest"].decision_function(
        clf.named_steps["standardscaler"].transform(features)
    )

    out = df.copy()
    out["expected_pressure_bar"] = np.asarray(expected_pressure)
    out["residual_bar"] = residual
    out["anomaly_score"] = scores
    out["is_leak_anomaly"] = preds == -1
    return out
