import asyncio

import numpy as np

from custom_components.zenmaster.playground.solve import solve
from live import live_set
from test_solve import by_id

EPS = 1e-6


def flows(link: str) -> tuple:
    # the car and per battery what it delivers and charges, with an 800 W cap and the car on battery a's off-grid socket or not
    live, entries, now, hass = live_set()
    batteries, h = entries[3].distribution.devices, live.horizon
    plan = by_id(asyncio.run(solve(live, entries, now, {"distribution": {"max_output": 800}, batteries[0].device_id: {"off_grid_consumer": link}})))
    series = lambda key: np.array(plan[key][12:12 + h])
    out = [series(f"{b.device_id}_discharge") + series(f"{b.device_id}_solar_out") for b in batteries]
    return series("ev_power"), out, series(f"{batteries[0].device_id}_charge"), batteries[0]


def test_the_linked_battery_feeds_the_car_above_the_cap() -> None:
    # charging the car it delivers more than 800 W, never more than 800 W plus the car or than its own maximum; into the house the cap holds
    car, out, charge, battery = flows("ev")
    own, others = out[0], sum(out[1:])
    assert (own[car > 0] > 0.8 + EPS).any()
    assert (own <= 0.8 + car + EPS).all() and (own <= abs(battery.power_profile[False].power) / 1000 + EPS).all()
    assert (own + others - car <= 0.8 + EPS).all() and (others <= 0.8 + EPS).all()
    # the socket goes before charging over the same AC input
    assert (charge <= np.maximum(0.0, abs(battery.power_profile[True].power) / 1000 - car) + EPS).all()


def test_without_a_link_the_cap_holds_for_every_battery() -> None:
    # no consumer on a socket: all batteries together stay within 800 W
    car, out, charge, battery = flows("")
    assert (sum(out) <= 0.8 + EPS).all()
