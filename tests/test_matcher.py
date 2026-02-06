from datetime import datetime, timedelta
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parents[1]))

from matcher import Event, match_products  # noqa: E402


def test_basic_flow_with_missing_ch3():
    base = datetime(2024, 1, 1, 8, 0, 0)
    events = [
        Event("CH1", base + timedelta(seconds=0)),
        Event("CH1", base + timedelta(seconds=5)),
        Event("CH4", base + timedelta(seconds=1)),
        Event("CH4", base + timedelta(seconds=6)),
        Event("CH2", base + timedelta(seconds=12)),
        Event("CH2", base + timedelta(seconds=20)),
        Event("CH5", base + timedelta(seconds=25)),
        Event("C_CH2", base + timedelta(seconds=30)),
        Event("CH3", base + timedelta(seconds=40)),
    ]

    matches = match_products(events)

    assert len(matches) == 2
    assert matches[0].get_timestamp("CH4") == base + timedelta(seconds=1)
    assert matches[0].get_timestamp("CH3") == base + timedelta(seconds=40)
    assert matches[1].get_timestamp("CH3") is None


def test_ignores_initial_ch3():
    base = datetime(2024, 1, 2, 8, 0, 0)
    events = [
        Event("CH3", base - timedelta(hours=1)),
        Event("CH1", base),
        Event("CH2", base + timedelta(seconds=15)),
        Event("CH3", base + timedelta(seconds=40)),
    ]

    matches = match_products(events)

    assert len(matches) == 1
    assert matches[0].get_timestamp("CH3") == base + timedelta(seconds=40)
