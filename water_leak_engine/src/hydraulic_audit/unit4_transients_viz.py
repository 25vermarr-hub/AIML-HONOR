"""Unit IV: Structured np.memmap transients, @njit wave localization & contour plot."""
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

try:
    from numba import njit as _njit
except ImportError:
    def _njit(func):
        return func

TRANSIENT_DTYPE = np.dtype([
    ("time_s", np.float64),
    ("sensor_idx", np.int32),
    ("pressure_m", np.float64),
])


def create_transient_memmap(path: str, n_records: int) -> np.memmap:
    """Create or open a structured np.memmap file for high-frequency SCADA transients."""
    return np.memmap(path, dtype=TRANSIENT_DTYPE, mode="w+", shape=(n_records,))


@_njit
def localize_leak_from_wave_arrivals(
    arrival_times_s: np.ndarray,
    sensor_positions_m: np.ndarray,
    pipe_length_m: float,
    wave_speed_mps: float = 1100.0,
) -> tuple[float, float]:
    """
    Estimate leak position x_leak along a pipe [0, L] from arrival times t_i at
    sensor positions x_i: t_i = t_0 + |x_i - x_leak| / c.
    Returns (best_x_leak_m, min_residual_s).
    """
    candidates = np.linspace(0.0, pipe_length_m, 1001)
    best_x = 0.0
    best_err = 1e18

    for idx in range(candidates.shape[0]):
        x_cand = candidates[idx]
        travel = np.abs(sensor_positions_m - x_cand) / wave_speed_mps
        t0 = np.mean(arrival_times_s - travel)
        pred = t0 + travel
        err = np.sqrt(np.mean((arrival_times_s - pred) ** 2))
        if err < best_err:
            best_err = err
            best_x = x_cand

    return best_x, best_err


def plot_pressure_contours(x_coords: np.ndarray, y_coords: np.ndarray, heads_m: np.ndarray, out_png: str) -> None:
    """Plot 2D interpolated pressure head contours with sensor locations."""
    sns.set_theme(style="whitegrid")
    xi = np.linspace(x_coords.min(), x_coords.max(), 80)
    yi = np.linspace(y_coords.min(), y_coords.max(), 80)
    grid_x, grid_y = np.meshgrid(xi, yi)

    dist = np.sqrt((grid_x[..., None] - x_coords) ** 2 + (grid_y[..., None] - y_coords) ** 2) + 1e-6
    weights = 1.0 / (dist ** 2)
    grid_z = np.sum(weights * heads_m, axis=-1) / np.sum(weights, axis=-1)

    fig, ax = plt.subplots(figsize=(7, 5))
    cf = ax.contourf(grid_x, grid_y, grid_z, levels=15, cmap="Blues")
    fig.colorbar(cf, ax=ax, label="Hydraulic Head (m)")
    ax.scatter(x_coords, y_coords, c="crimson", edgecolors="white", s=70, label="Sensors")
    ax.set_title("Network Hydraulic Pressure Head Contours")
    ax.set_xlabel("Easting (m)")
    ax.set_ylabel("Northing (m)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_png, dpi=150)
    plt.close(fig)
