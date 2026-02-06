from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Iterable, Sequence


@dataclass(frozen=True)
class Event:
    sensor: str
    timestamp: datetime


@dataclass
class ProductMatch:
    ch1: datetime
    timestamps: dict[str, datetime] = field(default_factory=dict)

    def set_timestamp(self, sensor: str, timestamp: datetime) -> None:
        if sensor in self.timestamps:
            raise ValueError(f"Duplicate assignment for {sensor}")
        self.timestamps[sensor] = timestamp

    def get_timestamp(self, sensor: str) -> datetime | None:
        return self.timestamps.get(sensor)


@dataclass(frozen=True)
class MatchingConfig:
    ch4_window: timedelta = timedelta(seconds=7)
    ch2_expected_window: timedelta = timedelta(seconds=10)


SENSOR_GROUPS = {
    "ch4": "CH4",
    "ch1": "CH1",
    "ch2": "CH2",
    "ch5": "CH5",
    "ch6": "CH6",
    "ch7": "CH7",
    "ch8": "CH8",
    "c_ch2": "C_CH2",
    "ch3": "CH3",
}


def _ensure_monotonic(events: Sequence[datetime], sensor: str) -> None:
    for prev, curr in zip(events, events[1:]):
        if curr < prev:
            raise ValueError(f"{sensor} timestamps are not non-decreasing")


def _sorted_events(events: Iterable[Event], sensor: str) -> list[datetime]:
    filtered = [event.timestamp for event in events if event.sensor == sensor]
    filtered.sort()
    _ensure_monotonic(filtered, sensor)
    return filtered


def _assign_by_order(
    sensor: str,
    timestamps: Sequence[datetime],
    products: list[ProductMatch],
    anchor_getter,
) -> None:
    index = 0
    for timestamp in timestamps:
        while index < len(products):
            anchor = anchor_getter(products[index])
            if anchor is None or timestamp < anchor:
                index += 1
                continue
            products[index].set_timestamp(sensor, timestamp)
            index += 1
            break
        else:
            raise ValueError(f"Unmatched {sensor} timestamp: {timestamp}")


def match_products(
    events: Iterable[Event],
    config: MatchingConfig | None = None,
) -> list[ProductMatch]:
    config = config or MatchingConfig()

    ch1_times = _sorted_events(events, SENSOR_GROUPS["ch1"])
    if not ch1_times:
        return []

    products = [ProductMatch(ch1=timestamp) for timestamp in ch1_times]

    ch4_times = _sorted_events(events, SENSOR_GROUPS["ch4"])
    _assign_ch4(ch4_times, products, config)

    ch2_times = _sorted_events(events, SENSOR_GROUPS["ch2"])
    _assign_by_order("CH2", ch2_times, products, lambda product: product.ch1)

    for sensor_key in ("ch5", "ch6", "ch7", "ch8", "c_ch2"):
        sensor_name = SENSOR_GROUPS[sensor_key]
        timestamps = _sorted_events(events, sensor_name)
        _assign_by_order(
            sensor_name,
            timestamps,
            products,
            lambda product, name=sensor_name: product.get_timestamp("CH2"),
        )

    ch3_times = _sorted_events(events, SENSOR_GROUPS["ch3"])
    _assign_ch3(ch3_times, products)

    return products


def _assign_ch4(
    ch4_times: Sequence[datetime],
    products: list[ProductMatch],
    config: MatchingConfig,
) -> None:
    used = set()
    for product in products:
        window_start = product.ch1 - config.ch4_window
        window_end = product.ch1 + config.ch4_window
        candidates = [
            (idx, timestamp)
            for idx, timestamp in enumerate(ch4_times)
            if idx not in used and window_start <= timestamp <= window_end
        ]
        if not candidates:
            continue
        idx, timestamp = min(candidates, key=lambda pair: abs(pair[1] - product.ch1))
        used.add(idx)
        product.set_timestamp("CH4", timestamp)


def _assign_ch3(ch3_times: Sequence[datetime], products: list[ProductMatch]) -> None:
    if not ch3_times:
        return

    first_ch1 = products[0].ch1
    remaining = [time for time in ch3_times if time >= first_ch1]

    index = 0
    for timestamp in remaining:
        while index < len(products):
            anchor = products[index].get_timestamp("C_CH2") or products[index].ch1
            if timestamp < anchor:
                index += 1
                continue
            products[index].set_timestamp("CH3", timestamp)
            index += 1
            break
        else:
            raise ValueError(f"Unmatched CH3 timestamp: {timestamp}")
