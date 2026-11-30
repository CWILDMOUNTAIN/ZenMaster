import asyncio
from datetime import timedelta

import numpy as np

from custom_components.zenmaster.playground.solve import solve
from custom_components.zenmaster.solver.consumers.ev import ChargeMode
from live import frozen, live_set
from test_solve import by_id

# the car in the playground unplugged, emptier and on another mode
KNOBS = {"ev": {"connected": False, "current_soc": 0.2, "ev_charge_mode": ChargeMode.solar}}


def charged(plan: dict) -> list[int]:
    # the indices from now on where the plan charges the car
    return [int(index) + 12 for index in np.flatnonzero(by_id(plan)["ev_power"][12:])]


def test_nothing_changes_in_the_live_car() -> None:
    # every live entry with the car and every live series are the same before and after a solve with knobs on the car
    live, entries, now, hass = live_set()
    before, history = frozen(entries), live.history()
    asyncio.run(solve(live, entries, now, KNOBS))
    assert frozen(entries) == before
    assert live.history() == history


def test_nothing_goes_out() -> None:
    # the live tick wrote the charger its 11 kW as 15.88 A; during a solve with knobs on the car the hass records nothing
    live, entries, now, hass = live_set()
    assert ("async_call", "number", "set_value", {"entity_id": "number.charge_current", "value": 15.88}) in hass.out
    hass.out.clear()
    asyncio.run(solve(live, entries, now, KNOBS))
    assert hass.out == []


def test_the_same_plan_without_changed_values() -> None:
    # no knob: exactly the series of the last live run, with the charging car in it
    live, entries, now, hass = live_set()
    plan = asyncio.run(solve(live, entries, now))
    assert plan is not None
    assert plan["slot"] == live.plan()["slot"]
    assert plan["series"] == live.plan()["series"]
    assert charged(plan) and charged(plan) == charged(live.plan())


def test_unplugged_in_the_playground_plans_no_charging() -> None:
    # the cable out in the playground: no charging there, while the live car charges and stays plugged
    live, entries, now, hass = live_set()
    hass.out.clear()
    plan = asyncio.run(solve(live, entries, now, {"ev": {"connected": False}}))
    assert charged(plan) == [] and charged(live.plan())
    assert entries[4].connected is True and hass.out == []


def test_plugged_in_the_playground_plans_charging() -> None:
    # the live cable is out and the live car plans nothing; plugged in the playground it charges at once
    live, entries, now, hass = live_set(plugged=False)
    hass.out.clear()
    plan = asyncio.run(solve(live, entries, now, {"ev": {"connected": True}}))
    assert charged(plan)[0] == 12 and charged(live.plan()) == []
    assert entries[4].connected is False and hass.out == []


def test_another_soc_changes_the_charging() -> None:
    # at 75 % only 3 kWh is left: one full quarter of 2.75 kWh, the remainder is under the charger minimum; the live car keeps its 50 %
    live, entries, now, hass = live_set()
    hass.out.clear()
    plan = asyncio.run(solve(live, entries, now, {"ev": {"current_soc": 0.75}}))
    assert charged(plan) == [12] and len(charged(live.plan())) > 1
    assert entries[4].current_soc == 0.5 and hass.out == []


def test_another_mode_changes_the_charging() -> None:
    # Solar needs 4.2 kW of surplus and the sun peaks at 4 kW: no charging in the playground, while the live car on Maximum charges
    live, entries, now, hass = live_set()
    hass.out.clear()
    plan = asyncio.run(solve(live, entries, now, {"ev": {"ev_charge_mode": ChargeMode.solar}}))
    assert charged(plan) == [] and charged(live.plan())
    assert entries[4].ev_charge_mode is ChargeMode.maximum and hass.out == []


def test_the_mode_as_a_plain_int_gives_the_same_plan() -> None:
    # JSON delivers the mode as a plain int, 4 is solar: the same plan series as ChargeMode.solar, and the live car keeps Maximum
    live, entries, now, hass = live_set()
    plain_mode = asyncio.run(solve(live, entries, now, {"ev": {"ev_charge_mode": 4}}))
    enum_mode = asyncio.run(solve(live, entries, now, {"ev": {"ev_charge_mode": ChargeMode.solar}}))
    assert plain_mode["series"] == enum_mode["series"]
    assert entries[4].ev_charge_mode is ChargeMode.maximum


def test_another_departure_changes_the_charging() -> None:
    # leaving in half an hour leaves two quarters to charge in the playground; the live car keeps its departure
    live, entries, now, hass = live_set()
    hass.out.clear()
    plan = asyncio.run(solve(live, entries, now, {"ev": {"departure_time": (now + timedelta(minutes=30)).strftime("%H:%M")}}))
    assert charged(plan) == [12, 13]
    assert entries[4].departure_time == "08:00" and hass.out == []
