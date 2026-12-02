"""Unit III: Sensor-sensitivity Jacobian & Numba @guvectorize Hazen-Williams head loss."""
import numpy as np

try:
    from numba import guvectorize as _guvectorize
except ImportError:
    def _guvectorize(signatures, layout, nopython=True):
        def decorator(func):
            def wrapper(*args):
                n = len(args[0])
                out = np.zeros(n, dtype=np.float64)
                func(args[0], args[1], args[2], args[3], out)
                return out
            return wrapper
        return decorator


@_guvectorize(
    ["(float64[:], float64[:], float64[:], float64[:], float64[:])"],
    "(n),(n),(n),(n)->(n)",
    nopython=True,
)
def hazen_williams_head_loss(flow_m3s, length_m, diameter_m, roughness_c, out_hf_m):
    """Vectorized Hazen-Williams head loss (m): hf = 10.67 * L * (Q / C)^1.852 * D^-4.87."""
    for i in range(flow_m3s.shape[0]):
        q = abs(flow_m3s[i])
        c = max(roughness_c[i], 1.0)
        d = max(diameter_m[i], 1e-4)
        hf = 10.67 * length_m[i] * ((q / c) ** 1.852) * (d ** -4.87)
        out_hf_m[i] = hf if flow_m3s[i] >= 0.0 else -hf


def compute_sensitivity_jacobian(
    conductance: np.ndarray,
    incidence_sensors: np.ndarray,
    incidence_pipes: np.ndarray,
    eps: float = 1e-6,
) -> np.ndarray:
    """
    Build a block system matrix via np.block and compute sensor-to-leak sensitivity
    d(p_sensor) / d(leak_flow) using np.linalg.solve.
    """
    n_nodes = conductance.shape[0]
    n_pipes = incidence_pipes.shape[1]

    G = np.diag(conductance)
    B = incidence_pipes.astype(float)
    neg_I = -np.eye(n_pipes)
    zero_block = np.zeros((n_pipes, n_nodes))

    system_mat = np.block([
        [G, B],
        [zero_block, neg_I],
    ]) + np.eye(n_nodes + n_pipes) * 1e-9

    base_rhs = np.zeros(n_nodes + n_pipes)
    base_rhs[0] = 10.0
    sol_base = np.linalg.solve(system_mat, base_rhs)[:n_nodes]
    sensor_base = incidence_sensors @ sol_base

    sens_cols = []
    for j in range(n_nodes):
        rhs_pert = base_rhs.copy()
        rhs_pert[j] -= eps
        sol_pert = np.linalg.solve(system_mat, rhs_pert)[:n_nodes]
        sens_cols.append((incidence_sensors @ sol_pert - sensor_base) / eps)

    return np.column_stack(sens_cols)
