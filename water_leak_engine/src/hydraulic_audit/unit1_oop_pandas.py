"""Unit I: OOP, File I/O, Exceptions & Pandas night-flow demand alignment."""
from dataclasses import dataclass, field
import json
import pandas as pd


class MassBalanceViolationError(Exception):
    """Raised when nodal or network inflow/outflow mass balance exceeds tolerance."""


@dataclass
class Reservoir:
    node_id: str
    head_m: float
    elevation_m: float = 0.0


@dataclass
class JunctionNode:
    node_id: str
    elevation_m: float
    base_demand_lps: float
    inflows_lps: list[float] = field(default_factory=list)
    outflows_lps: list[float] = field(default_factory=list)

    def check_mass_balance(self, tolerance_lps: float = 0.5) -> float:
        net = sum(self.inflows_lps) - sum(self.outflows_lps) - self.base_demand_lps
        if abs(net) > tolerance_lps:
            raise MassBalanceViolationError(
                f"Node {self.node_id} mass imbalance: {net:.3f} L/s (tol={tolerance_lps})"
            )
        return net


@dataclass
class PipeSegment:
    pipe_id: str
    start_node: str
    end_node: str
    length_m: float
    diameter_mm: float
    roughness_c: float = 120.0
    flow_lps: float = 0.0


@dataclass
class PressureSensor:
    sensor_id: str
    node_id: str
    elevation_m: float
    reading_bar: float | None = None

    def to_head_m(self) -> float:
        if self.reading_bar is None:
            raise ValueError(f"Sensor {self.sensor_id} has no reading")
        # 1 bar ≈ 10.197 m of water head
        return self.elevation_m + self.reading_bar * 10.19716


def load_network_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def align_night_flow_profiles(telemetry_csv: str, night_hours: tuple[int, int] = (1, 4)) -> pd.DataFrame:
    """Load SCADA CSV and align minimum night-flow (MNF) profiles per zone/node."""
    df = pd.read_csv(telemetry_csv, parse_dates=["timestamp"])
    start_h, end_h = night_hours
    aligned = (
        df.sort_values("timestamp")
        .assign(hour=lambda d: d["timestamp"].dt.hour)
        .query("@start_h <= hour <= @end_h")
        .groupby(["zone_id", "node_id", "hour"], as_index=False)
        .agg(
            mean_flow_lps=("flow_lps", "mean"),
            mean_pressure_bar=("pressure_bar", "mean"),
            elevation_m=("elevation_m", "first"),
            temp_c=("temp_c", "mean"),
        )
        .pivot(index=["zone_id", "node_id", "elevation_m"], columns="hour", values="mean_flow_lps")
        .reset_index()
    )
    return aligned
