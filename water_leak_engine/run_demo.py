import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
"""Quick end-to-end demo running Units I through IV cleanly."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

from hydraulic_audit.unit1_oop_pandas import (
    Reservoir, JunctionNode, PipeSegment, PressureSensor,
    MassBalanceViolationError, align_night_flow_profiles
)
from hydraulic_audit.unit2_baseline_anomaly import fit_nocturnal_baseline, detect_leak_anomalies
from hydraulic_audit.unit3_numpy_numba import hazen_williams_head_loss, compute_sensitivity_jacobian
from hydraulic_audit.unit4_transients_viz import (
    create_transient_memmap, localize_leak_from_wave_arrivals, plot_pressure_contours
)

out_dir = Path("outputs")
out_dir.mkdir(exist_ok=True)

# Unit I
res = Reservoir("R1", head_m=55.0, elevation_m=50.0)
j1 = JunctionNode("J1", elevation_m=20.0, base_demand_lps=12.0, inflows_lps=[25.0], outflows_lps=[13.0])
print("Unit I mass balance residual:", j1.check_mass_balance())

rng = np.random.default_rng(42)
rows = []
for h in range(0, 24):
    for node_idx, elev in enumerate([15.0, 25.0, 35.0]):
        flow = 8.0 + 6.0 * np.sin((h - 6) * np.pi / 12) + rng.normal(0, 0.4)
        temp = 18.0 + 5.0 * np.sin((h - 9) * np.pi / 12)
        press = 4.5 - 0.03 * elev - 0.08 * max(flow, 0) + 0.01 * temp + rng.normal(0, 0.05)
        rows.append({
            "timestamp": f"2026-12-01 {h:02d}:00:00",
            "zone_id": "Z1",
            "node_id": f"N{node_idx+1}",
            "elevation_m": elev,
            "flow_lps": max(flow, 0.5),
            "temp_c": temp,
            "pressure_bar": press,
        })
df = pd.DataFrame(rows)
# Inject a leak event on N2 at hour 2
mask_leak = (df["node_id"] == "N2") & (df["timestamp"].str.contains("02:00:00"))
df.loc[mask_leak, "pressure_bar"] -= 0.9

csv_path = out_dir / "scada_sample.csv"
df.to_csv(csv_path, index=False)
mnf = align_night_flow_profiles(str(csv_path))
print("Unit I night-flow aligned shape:", mnf.shape)

# Unit II
model, formula = fit_nocturnal_baseline(df.iloc[:-3])
anom_df = detect_leak_anomalies(df, model, formula)
print("Unit II detected anomalies:", int(anom_df["is_leak_anomaly"].sum()))

# Unit III
hf = hazen_williams_head_loss(
    np.array([0.05, 0.03]),
    np.array([200.0, 150.0]),
    np.array([0.2, 0.15]),
    np.array([120.0, 110.0]),
)
print("Unit III Hazen-Williams head loss (m):", hf)
inc_pipes = np.array([[1.0, 0.0], [-1.0, 1.0], [0.0, -1.0]])
inc_sens = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
jac = compute_sensitivity_jacobian(np.array([5.0, 4.0, 4.0]), inc_sens, inc_pipes)
print("Unit III Jacobian shape:", jac.shape)

# Unit IV
mm = create_transient_memmap(str(out_dir / "transients.dat"), 6)
mm["time_s"] = [0.10, 0.19, 0.28, 0.12, 0.21, 0.30]
mm["sensor_idx"] = [0, 1, 2, 0, 1, 2]
mm["pressure_m"] = [31.2, 29.8, 30.5, 31.0, 29.7, 30.4]
mm.flush()

true_x = 340.0
sensor_x = np.array([100.0, 450.0, 800.0])
arrivals = 0.05 + np.abs(sensor_x - true_x) / 1100.0
est_x, err_s = localize_leak_from_wave_arrivals(arrivals, sensor_x, pipe_length_m=1000.0)
print(f"Unit IV estimated leak: {est_x:.1f} m (true: {true_x:.1f} m, err={err_s:.4f} s)")

plot_pressure_contours(
    np.array([0.0, 500.0, 1000.0, 500.0]),
    np.array([0.0, 0.0, 0.0, 600.0]),
    np.array([42.0, 36.5, 33.0, 38.0]),
    str(out_dir / "pressure_contours.png"),
)
print("Unit IV contour plot saved to outputs/pressure_contours.png")
