from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from custom_components.zenmaster.solver.costlog import CostLog, evaluate

BUY, SELL = 0.30, 0.10
TZ = timezone(timedelta(hours=1))


def quarter(pools: list[float], imp=0.0, exp=0.0, chg=0.0, dis=0.0, solar_ac=0.0, dc=0.0, buy=BUY, sell=SELL, stored=None) -> dict:
    record = evaluate(pools, imp, exp, chg, dis, solar_ac, dc, buy, sell, stored)
    # whatever the split, the two savings together are what the house would have cost from the grid alone minus what it cost
    house = imp - exp + solar_ac - chg + dis
    assert record["battery"] + record["solar"] == pytest.approx(house * buy - record["cost"])
    return record


def test_without_battery_and_panels_nothing_is_saved() -> None:
    record = quarter([0.0] * 4, imp=1.0)
    assert (record["cost"], record["battery"], record["solar"]) == pytest.approx((0.30, 0.0, 0.0))


def test_the_panels_save_what_the_house_used_and_earn_what_they_exported() -> None:
    # 1.5 kWh of AC solar: 0.5 for the house, 1.0 exported
    record = quarter([0.0] * 4, exp=1.0, solar_ac=1.5)
    assert (record["cost"], record["battery"], record["solar"]) == pytest.approx((-0.10, 0.0, 0.5 * BUY + 1.0 * SELL))


def test_stored_solar_counts_as_solar_when_it_comes_out() -> None:
    # noon: 1.5 kWh surplus goes into the pack instead of out at 10 cent; evening: 1.2 kWh out at 40 cent
    pools = [0.0] * 4
    noon = quarter(pools, chg=1.5, solar_ac=2.0)
    assert (noon["battery"], noon["solar"]) == pytest.approx((-0.15, 0.30))
    assert pools == pytest.approx([1.5, 0.0, 0.15, 0.0])
    evening = quarter(pools, dis=1.2, buy=0.40)
    # 80% of the solar pool leaves: worth 1.2 x 0.40 against the 0.12 export it gave up
    assert (evening["battery"], evening["solar"]) == pytest.approx((0.12, 0.36))
    assert noon["battery"] + evening["battery"] + noon["solar"] + evening["solar"] == pytest.approx(0.5 * BUY + 1.2 * 0.40)


def test_grid_charging_is_the_battery_saving_alone() -> None:
    # 2 kWh bought at 10 cent at night, delivered at 40 cent
    pools = [0.0] * 4
    night = quarter(pools, imp=2.0, chg=2.0, buy=0.10)
    evening = quarter(pools, dis=2.0, buy=0.40)
    assert (night["battery"], night["solar"], evening["battery"], evening["solar"]) == pytest.approx((-0.20, 0.0, 0.80, 0.0))


def test_dc_solar_feeds_the_inverter_first_and_the_rest_goes_into_the_pack() -> None:
    # 2 kWh on the pack's own panels, 0.5 leaves through its inverter to the house, 1.5 goes into the pack
    pools = [0.0] * 4
    record = quarter(pools, dis=0.5, dc=2.0)
    assert pools == pytest.approx([1.5, 0.0, 0.15, 0.0])
    assert (record["cost"], record["battery"], record["solar"]) == pytest.approx((0.0, -0.15, 0.30))


def test_dc_solar_held_while_the_house_buys_is_solar_valued_at_the_buy_price() -> None:
    # 2 kWh DC into the pack while the house takes 0.5 from the grid: without the battery that 0.5 was solar for the house
    pools = [0.0] * 4
    quarter(pools, imp=0.5, dc=2.0)
    assert pools == pytest.approx([2.0, 0.0, 1.5 * SELL + 0.5 * BUY, 0.0])


def test_the_pools_never_hold_more_than_the_pack_and_the_lost_solar_counts_against_the_solar() -> None:
    pools = [0.0] * 4
    record = quarter(pools, chg=2.0, solar_ac=2.0, stored=1.6)
    assert pools == pytest.approx([1.6, 0.0, 0.16, 0.0])
    assert record["solar"] == pytest.approx(0.2 - 0.04)


async def test_a_second_run_in_the_same_quarter_adds_to_it_and_the_days_count_their_quarters() -> None:
    log = CostLog()
    moment = datetime(2026, 12, 6, 10, 0, tzinfo=TZ)
    await log.add(None, moment, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, BUY, SELL, None)
    await log.add(None, moment, 0.5, 0.0, 0.0, 0.0, 0.0, 0.0, BUY, SELL, None)
    await log.add(None, moment + timedelta(minutes=15), 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, BUY, SELL, None)
    assert [q["import"] for q in log.quarters] == pytest.approx([1.5, 1.0])
    assert log.days["2026-12-06"] == pytest.approx({"cost": 0.75, "battery": 0.0, "solar": 0.0, "quarters": 2})


async def test_a_new_month_starts_its_own_quarters() -> None:
    log = CostLog()
    await log.add(None, datetime(2026, 11, 30, 23, 45, tzinfo=TZ), 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, BUY, SELL, None)
    await log.add(None, datetime(2026, 12, 1, 0, 0, tzinfo=TZ), 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, BUY, SELL, None)
    assert len(log.quarters) == 1 and set(log.days) == {"2026-11-30", "2026-12-01"}


def test_the_recorder_hours_fill_only_the_days_without_a_measurement() -> None:
    # 5 December has two hours in the recorder, one without a price; 6 December is already in the log and stays as it is
    log = CostLog()
    log.days["2026-12-06"] = {"cost": 1.0, "battery": 0.0, "solar": 0.0, "quarters": 3}
    hour = lambda day, h: datetime(2026, 12, day, h, 0, tzinfo=TZ).timestamp()
    ids = {"import": ["imp"], "export": ["exp"], "charge": ["chg"], "discharge": ["dis"], "solar": ["sol"], "dc": ["pack"], "overlap": ["pack"], "buy": ["buy"], "sell": ["sell"]}
    rows = lambda field, *values: [{"start": hour(day, h), field: v} for (day, h), v in values]
    stats = {
        "imp": rows("change", ((5, 10), 2.0), ((5, 11), 1.0), ((6, 10), 9.0)),
        "exp": rows("change", ((5, 10), 0.0), ((5, 11), 0.0), ((6, 10), 0.0)),
        "chg": rows("change", ((5, 10), 0.0), ((5, 11), 0.0), ((6, 10), 0.0)),
        "dis": rows("change", ((5, 10), 0.0), ((5, 11), 0.0), ((6, 10), 0.0)),
        "sol": rows("change", ((5, 10), 1.0), ((5, 11), 0.0), ((6, 10), 0.0)),
        "pack": rows("change", ((5, 10), 0.0), ((5, 11), 0.0), ((6, 10), 0.0)),
        "buy": rows("mean", ((5, 10), BUY), ((6, 10), BUY)),
        "sell": rows("mean", ((5, 10), SELL), ((5, 11), SELL), ((6, 10), SELL)),
    }
    log.book_hours(stats, ids, TZ)
    assert log.days["2026-12-05"] == pytest.approx({"cost": 2.0 * BUY, "battery": 0.0, "solar": 1.0 * BUY, "quarters": 4})
    assert log.days["2026-12-06"] == {"cost": 1.0, "battery": 0.0, "solar": 0.0, "quarters": 3}


def test_a_pack_under_its_soc_min_empties_the_pools_without_failing() -> None:
    # empty pools and a negative content: nothing to scale; full pools and a negative content: they empty
    pools = [0.0] * 4
    quarter(pools, imp=1.0, stored=-0.5)
    assert pools == [0.0] * 4
    pools = [1.0, 1.0, 0.1, 0.3]
    quarter(pools, imp=1.0, stored=-0.5)
    assert pools == pytest.approx([0.0] * 4)


def test_a_counter_that_steps_back_in_the_recorder_is_no_energy() -> None:
    # 19-11 on production: a pack's solar counter stepped back 170 kWh in one hour; it must not reach the pools
    log = CostLog()
    start = datetime(2026, 11, 19, 14, 0, tzinfo=TZ).timestamp()
    row = lambda field, value: [{"start": start, field: value}]
    stats = {"imp": row("change", 1.0), "exp": row("change", 0.0), "chg": row("change", 0.0), "dis": row("change", 2.0), "pack": row("change", -170.0), "buy": row("mean", BUY), "sell": row("mean", SELL)}
    log.book_hours(stats, {"import": ["imp"], "export": ["exp"], "charge": ["chg"], "discharge": ["dis"], "dc": ["pack"], "buy": ["buy"], "sell": ["sell"]}, TZ)
    assert log.days["2026-11-19"] == pytest.approx({"cost": 1.0 * BUY, "battery": 2.0 * BUY, "solar": 0.0, "quarters": 4})


async def test_a_newer_backfill_rebuilds_the_days_before_the_first_live_quarter(monkeypatch) -> None:
    # the days of an older backfill go, the live day stays, and the recorder's hours fill the days again
    import custom_components.zenmaster.solver.costlog as costlog

    async def job(func, *args):
        return {"imp": [{"start": datetime(2026, 12, 5, 10, 0, tzinfo=TZ).timestamp(), "change": 1.0}], "zero": [{"start": datetime(2026, 12, 5, 10, 0, tzinfo=TZ).timestamp(), "change": 0.0}], "buy": [{"start": datetime(2026, 12, 5, 10, 0, tzinfo=TZ).timestamp(), "mean": BUY}]}

    monkeypatch.setattr(costlog, "get_instance", lambda hass: SimpleNamespace(async_add_executor_job=job))
    log = CostLog()
    log._loaded, log.backfilled, log.since = True, 1, int(datetime(2026, 12, 6, 15, 15, tzinfo=TZ).timestamp())
    log.days = {"2026-11-19": {"cost": 1.31, "battery": 75.85, "solar": -67.16, "quarters": 96}, "2026-12-06": {"cost": 0.03, "battery": 0.0, "solar": 0.0, "quarters": 3}}
    midnight = datetime(2026, 12, 6, 0, 0, tzinfo=TZ)
    ids = {"import": ["imp"], "export": ["zero"], "charge": ["zero"], "discharge": ["zero"], "buy": ["buy"], "sell": ["buy"]}
    await log.backfill(object(), ids, midnight - timedelta(days=30), midnight)
    assert set(log.days) == {"2026-12-05", "2026-12-06"} and log.backfilled == costlog.BACKFILL
    assert log.days["2026-12-05"]["cost"] == pytest.approx(BUY)
