import asyncio

from custom_components.zenmaster.playground.solve import solve
from live import frozen, live_set
from test_solve import by_id

# the house colder, warmer set and without setback, the pool and the tank colder in a higher band, both capped lower
KNOBS = {
    "house": {"_temp0": 18.0, "setpoint": 22.0, "day_drop": 0.0, "night_drop": 0.0, "headroom": 0.5},
    "pool": {"_temp0": 25.0, "t_min": 29.0, "t_max": 29.5, "max_power": 1.0},
    "tank": {"_temp0": 45.0, "t_min": 55.0, "t_max": 56.0, "max_power": 1.0},
}


def test_nothing_changes_in_the_live_heating() -> None:
    # every live entry with the three stores and every live series are the same before and after a solve with knobs on the stores
    live, entries, now, hass = live_set(heated=True)
    before, history = frozen(entries), live.history()
    assert asyncio.run(solve(live, entries, now, KNOBS)) is not None
    assert frozen(entries) == before
    assert live.history() == history


def test_nothing_goes_out() -> None:
    # the live tick wrote the heat pump its plan; during a solve with knobs on the stores the hass records nothing
    live, entries, now, hass = live_set(heated=True)
    assert any(call[0] == "async_call" and call[3]["entity_id"] == "number.heat_pump" for call in hass.out)
    hass.out.clear()
    asyncio.run(solve(live, entries, now, KNOBS))
    assert hass.out == []


def test_the_same_plan_without_changed_values() -> None:
    # no knob: exactly the series of the last live run, so the playground took the 21 of the thermostat and not the 20 on the device
    live, entries, now, hass = live_set(heated=True)
    house = entries[5]
    assert house._target == 21.0 and house.setpoint == 20.0
    plan = asyncio.run(solve(live, entries, now))
    assert plan is not None
    assert plan["slot"] == live.plan()["slot"]
    assert plan["series"] == live.plan()["series"]
    # the number on the device gives another plan
    assert asyncio.run(solve(live, entries, now, {"house": {"setpoint": 20.0}}))["series"] != live.plan()["series"]


def test_another_measured_temperature_starts_the_plan_there() -> None:
    # the house, the pool and the tank start colder in the playground; the live stores keep their measured temperature
    live, entries, now, hass = live_set(heated=True)
    hass.out.clear()
    plan, real = by_id(asyncio.run(solve(live, entries, now, {"house": {"_temp0": 18.0}, "pool": {"_temp0": 25.0}, "tank": {"_temp0": 45.0}}))), by_id(live.plan())
    assert [plan[f"{name}_temp"][12] for name in ("house", "pool", "tank")] == [18.0, 25.0, 45.0]
    assert [real[f"{name}_temp"][12] for name in ("house", "pool", "tank")] == [20.5, 28.0, 50.0]
    assert [store._temp0 for store in entries[5:]] == [20.5, 28.0, 50.0] and hass.out == []


def test_another_setpoint_warms_the_house() -> None:
    # 22 instead of the 21 of the thermostat keeps the house warmer over the plan; the live house keeps its setpoint
    live, entries, now, hass = live_set(heated=True)
    hass.out.clear()
    plan = by_id(asyncio.run(solve(live, entries, now, {"house": {"setpoint": 22.0}})))
    assert sum(plan["house_temp"][12:]) > sum(by_id(live.plan())["house_temp"][12:])
    assert entries[5].setpoint == 20.0 and entries[5]._target == 21.0 and hass.out == []


def test_no_setback_warms_the_house() -> None:
    # without a drop by day or night the floor is the setpoint all day, so the house stays warmer; the live house keeps its drops
    live, entries, now, hass = live_set(heated=True)
    hass.out.clear()
    plan = by_id(asyncio.run(solve(live, entries, now, {"house": {"day_drop": 0.0, "night_drop": 0.0}})))
    assert sum(plan["house_temp"][12:]) > sum(by_id(live.plan())["house_temp"][12:])
    assert (entries[5].day_drop, entries[5].night_drop) == (1.5, 2.0) and hass.out == []


def test_no_headroom_caps_the_house_at_the_setpoint() -> None:
    # without headroom the plan does not heat the house above the 21 of the thermostat, while the live plan does; the live house keeps its headroom
    live, entries, now, hass = live_set(heated=True)
    hass.out.clear()
    plan = by_id(asyncio.run(solve(live, entries, now, {"house": {"headroom": 0.0}})))
    assert max(plan["house_temp"][12:12 + live.horizon]) <= 21.0 + 1e-6 < max(by_id(live.plan())["house_temp"][12:12 + live.horizon])
    assert entries[5].headroom == 2.0 and hass.out == []


def test_another_band_moves_the_pool_and_the_tank() -> None:
    # a higher band heats the pool and the tank into it and never above it, while the live ones stay under it; the live stores keep their band
    live, entries, now, hass = live_set(heated=True)
    hass.out.clear()
    plan, real = by_id(asyncio.run(solve(live, entries, now, {"pool": {"t_min": 29.0, "t_max": 29.5}, "tank": {"t_min": 55.0, "t_max": 56.0}}))), by_id(live.plan())
    for name, low, high in (("pool", 29.0, 29.5), ("tank", 55.0, 56.0)):
        assert low <= max(plan[f"{name}_temp"][12:12 + live.horizon]) <= high + 1e-6 and max(real[f"{name}_temp"][12:12 + live.horizon]) < low
    assert [(store.t_min, store.t_max) for store in entries[6:]] == [(26.0, 30.0), (40.0, 60.0)] and hass.out == []


def test_another_max_power_caps_the_pool() -> None:
    # the pool capped at 1 kW in the playground draws no more, while the live pool draws its 2.5 kW; the live pool keeps its cap
    live, entries, now, hass = live_set(heated=True)
    hass.out.clear()
    plan = by_id(asyncio.run(solve(live, entries, now, {"pool": {"max_power": 1.0}})))
    assert max(plan["pool_power"][12:]) <= 1.0 and max(by_id(live.plan())["pool_power"][12:]) == 2.5
    assert entries[6].max_power == 2.5 and hass.out == []
