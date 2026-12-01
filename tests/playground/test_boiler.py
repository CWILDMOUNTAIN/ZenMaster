import asyncio

from custom_components.zenmaster.playground.solve import solve
from live import frozen, live_set
from test_solve import by_id

# the boiler with a higher floor, the disinfection due, a smaller unit, and a day drawn since the last block
KNOBS = {"t_min": 45.0, "legionella": True, "legionella_at": 0.0, "max_power": 1.0, "_tapped": 1.0}


def test_nothing_changes_in_the_live_boiler() -> None:
    # the playground decides a fill again in this quarter with knobs on; every live entry, the learned draw, the counters, the block, the layers and the series stay
    live, entries, now, hass = live_set(boiler=True)
    boiler = entries[5]
    before, history, kept = frozen(entries), live.history(), (boiler.draw, boiler._filled, boiler._tapped, boiler.fill_at, boiler._layers.tolist())
    assert asyncio.run(solve(live, entries, now, {"boiler": KNOBS | {"fill_at": now.timestamp()}})) is not None
    assert frozen(entries) == before
    assert live.history() == history
    assert (boiler.draw, boiler._filled, boiler._tapped, boiler.fill_at, boiler._layers.tolist()) == kept


def test_nothing_goes_out() -> None:
    # the live tick wrote the boiler its setpoint; during a solve with knobs on the boiler the hass records nothing
    live, entries, now, hass = live_set(boiler=True)
    assert any(call[0] == "async_call" and call[3]["entity_id"] == "number.boiler_setpoint" for call in hass.out)
    hass.out.clear()
    asyncio.run(solve(live, entries, now, {"boiler": KNOBS | {"fill_at": now.timestamp()}}))
    assert hass.out == []


def test_the_same_plan_without_changed_values() -> None:
    # the live run decided the fill and reset its block; without a knob the playground gives exactly the series of that run, the running fill included
    live, entries, now, hass = live_set(boiler=True)
    boiler = entries[5]
    assert boiler.fill_at == 0.0 and boiler._fill > 38.0 and by_id(live.plan())["boiler_power"][13] == 3.14
    plan = asyncio.run(solve(live, entries, now))
    assert plan is not None
    assert plan["slot"] == live.plan()["slot"]
    assert plan["series"] == live.plan()["series"]


def test_another_t_min_changes_the_fill() -> None:
    # the block of this quarter again as the live run had it gives its plan; with a floor of 28 the top holds until tomorrow, so no fill
    live, entries, now, hass = live_set(boiler=True)
    hass.out.clear()
    again = {"fill_at": now.timestamp(), "_filled": False}
    assert asyncio.run(solve(live, entries, now, {"boiler": again}))["series"] == live.plan()["series"]
    plan = asyncio.run(solve(live, entries, now, {"boiler": again | {"t_min": 28.0}}))
    assert max(by_id(plan)["boiler_power"][13:]) == 0.0
    assert [reason["code"] for reason in plan["explain"]["reasons"]["boiler_power"]] == ["boiler_no_fill"]
    assert entries[5].t_min == 38.0 and hass.out == []


def test_legionella_disinfects() -> None:
    # the disinfection on with the last one a month ago, and this quarter the cheapest of the day: the playground heats to t_max, the live boiler only fills
    live, entries, now, hass = live_set(boiler=True)
    hass.out.clear()
    price = [0.01] + live.history()["data"]["price_buy"][13:]
    plan = asyncio.run(solve(live, entries, now, {"boiler": {"legionella": True, "legionella_at": now.timestamp() - 30 * 86400.0}}, {"price_buy": price}))
    assert {"at": 12, "code": "boiler_disinfect", "v": {"target": 60.0}} in plan["explain"]["reasons"]["boiler_power"]
    assert [reason["code"] for reason in live.plan()["explain"]["reasons"]["boiler_power"]] == ["boiler_fill"]
    assert (entries[5].legionella, entries[5].legionella_at) == (False, 0.0) and hass.out == []


def test_another_max_power_changes_the_block() -> None:
    # a 1 kW unit needs more quarters for the same fill than the 3.14 kW of the live boiler; the live boiler keeps its power
    live, entries, now, hass = live_set(boiler=True)
    hass.out.clear()
    plan, real = by_id(asyncio.run(solve(live, entries, now, {"boiler": {"max_power": 1.0}}))), by_id(live.plan())
    block, live_block = [value for value in plan["boiler_power"][13:] if value], [value for value in real["boiler_power"][13:] if value]
    assert set(block) == {1.0} and set(live_block) == {3.14} and len(block) > len(live_block)
    assert entries[5].max_power == 3.14 and hass.out == []
