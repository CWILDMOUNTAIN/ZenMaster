import asyncio
from datetime import timedelta

import numpy as np

from custom_components.zenmaster.playground.solve import solve
from live import frozen, live_set
from test_solve import by_id

# the dishwasher in the playground not armed and due to start at six
KNOBS = {"dishwasher": {"armed": False, "latest_start_time": "06:00"}}


def placed(plan: dict) -> list[int]:
    # the indices from now on where the plan runs the dishwasher
    return [int(index) + 12 for index in np.flatnonzero(by_id(plan)["dishwasher_power"][12:])]


def test_nothing_changes_in_the_live_appliance() -> None:
    # every live entry with the dishwasher and every live series are the same before and after a solve with knobs on the dishwasher
    live, entries, now, hass = live_set(armed=True)
    before, history = frozen(entries), live.history()
    asyncio.run(solve(live, entries, now, KNOBS))
    assert frozen(entries) == before
    assert live.history() == history


def test_nothing_goes_out() -> None:
    # during a solve with knobs on the dishwasher the hass records nothing
    live, entries, now, hass = live_set(armed=True)
    hass.out.clear()
    asyncio.run(solve(live, entries, now, KNOBS))
    assert hass.out == []


def test_the_same_plan_without_changed_values() -> None:
    # no knob: exactly the series of the last live run, with the placed cycle in it
    live, entries, now, hass = live_set(armed=True)
    plan = asyncio.run(solve(live, entries, now))
    assert plan is not None
    assert plan["slot"] == live.plan()["slot"]
    assert plan["series"] == live.plan()["series"]
    assert placed(plan) and placed(plan) == placed(live.plan())


def test_not_armed_in_the_playground_plans_no_cycle() -> None:
    # armed off in the playground: no cycle there, while the live dishwasher stays armed and plans its cycle
    live, entries, now, hass = live_set(armed=True)
    hass.out.clear()
    plan = asyncio.run(solve(live, entries, now, {"dishwasher": {"armed": False}}))
    assert placed(plan) == [] and placed(live.plan())
    assert entries[5].armed is True and hass.out == []


def test_armed_in_the_playground_plans_the_cycle() -> None:
    # the live dishwasher is not armed and plans nothing; armed at this quarter in the playground it plans its cycle
    live, entries, now, hass = live_set(armed=False)
    hass.out.clear()
    plan = asyncio.run(solve(live, entries, now, {"dishwasher": {"armed": True, "armed_at": now.timestamp()}}))
    assert len(placed(plan)) == 6 and placed(live.plan()) == []
    assert entries[5].armed is False and entries[5].armed_at == 0.0 and hass.out == []


def test_another_latest_start_time_moves_the_cycle() -> None:
    # started within a quarter it runs at once; started within a day it moves to the dip of the price wave; the live dishwasher keeps no start time
    live, entries, now, hass = live_set(armed=True)
    hass.out.clear()
    soon = asyncio.run(solve(live, entries, now, {"dishwasher": {"latest_start_time": (now + timedelta(minutes=15)).strftime("%H:%M")}}))
    late = asyncio.run(solve(live, entries, now, {"dishwasher": {"latest_start_time": (now - timedelta(minutes=15)).strftime("%H:%M")}}))
    assert placed(soon)[0] in (12, 13) and placed(late)[0] > 13
    assert entries[5].latest_start_time == "" and hass.out == []
