# Assignment 48: Water Distribution Network Hydraulic Pressure & Leak Localization Engine

Simple, modular project organized by unit:
- `src/hydraulic_audit/unit1_oop_pandas.py`: OOP network entities (`Reservoir`, `JunctionNode`, `PipeSegment`, `PressureSensor`), `MassBalanceViolationError`, CSV/JSON I/O, and Pandas night-flow alignment.
- `src/hydraulic_audit/unit2_baseline_anomaly.py`: Patsy formulas + `statsmodels` OLS nocturnal pressure-demand baseline with elevation/temperature interactions + `scikit-learn` residual anomaly detector.
- `src/hydraulic_audit/unit3_numpy_numba.py`: Sensor-sensitivity Jacobian (`np.block` / `np.linalg`) + Numba `@guvectorize` Hazen-Williams head-loss ufunc.
- `src/hydraulic_audit/unit4_transients_viz.py`: Structured `np.memmap` transient storage + Numba `@njit` wave-arrival leak localization + Matplotlib/Seaborn contour plot.
- `src/hydraulic_audit/unit5_spark_dl.py`: PySpark municipal SCADA aggregation (with fallback summary if Spark isn't installed) + PyTorch/Keras autoencoder & leak-pipe classifier.

## Build Wheel (.whl)
```bash
pip install build
python -m build
```
