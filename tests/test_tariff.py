import pytest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from backend.simulation_service import get_sim_tariff

@pytest.mark.parametrize("hour,minute,expected_period,expected_rate", [
    (0, 0, "offpeak", 4.0),
    (5, 59, "offpeak", 4.0),
    (6, 0, "normal", 6.0),
    (11, 30, "normal", 6.0),
    (17, 59, "normal", 6.0),
    (18, 0, "peak", 9.0),
    (20, 15, "peak", 9.0),
    (21, 59, "peak", 9.0),
    (22, 0, "offpeak", 4.0),
    (23, 59, "offpeak", 4.0),
])
def test_tariff_schedule_boundaries(hour, minute, expected_period, expected_rate):
    period, rate = get_sim_tariff(hour, minute)
    assert period == expected_period
    assert rate == expected_rate
