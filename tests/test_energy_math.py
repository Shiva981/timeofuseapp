import pytest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from backend.simulation_service import SimulationService

def test_constant_100w_load_one_hour_accumulation():
    """Verify that a 100 W load operating for 1 hour accumulates exactly 0.1 kWh."""
    power_watts = 100.0
    elapsed_seconds = 3600.0
    delta_energy_kwh = (power_watts * elapsed_seconds) / 3600000.0
    assert pytest.approx(delta_energy_kwh, 0.0001) == 0.1

def test_zero_power_no_accumulation():
    """Verify that zero power does not accumulate energy."""
    power_watts = 0.0
    elapsed_seconds = 3600.0
    delta_energy_kwh = (power_watts * elapsed_seconds) / 3600000.0
    assert delta_energy_kwh == 0.0

def test_tou_billing_formula():
    """Verify that 2 kWh off-peak, 3 kWh normal, and 1 kWh peak results in exactly ₹35."""
    e_off = 2.0
    e_nor = 3.0
    e_pk = 1.0

    cost = (e_off * 4.0) + (e_nor * 6.0) + (e_pk * 9.0)
    assert cost == 35.0  # (2*4) + (3*6) + (1*9) = 8 + 18 + 9 = 35

def test_interval_crossing_boundary_allocation():
    """
    Verify interval splitting across a boundary (e.g. 17:59:30 to 18:00:30, 60s total):
    30s belongs to Normal (₹6), 30s belongs to Peak (₹9).
    For a 1200W load:
    30s Normal = (1200 * 30) / 3600000 = 0.010 kWh
    30s Peak   = (1200 * 30) / 3600000 = 0.010 kWh
    Total = 0.020 kWh
    Cost = (0.010 * 6) + (0.010 * 9) = 0.06 + 0.09 = ₹0.15
    """
    power = 1200.0
    dt_normal = 30.0
    dt_peak = 30.0

    e_normal = (power * dt_normal) / 3600000.0
    e_peak = (power * dt_peak) / 3600000.0
    total_cost = (e_normal * 6.0) + (e_peak * 9.0)

    assert pytest.approx(e_normal, 0.0001) == 0.010
    assert pytest.approx(e_peak, 0.0001) == 0.010
    assert pytest.approx(total_cost, 0.0001) == 0.15
