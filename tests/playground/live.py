import asyncio
import copy
from collections.abc import Coroutine
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

import homeassistant.util.dt as dt_util
import numpy as np

from custom_components.zenmaster.const import Phase
from custom_components.zenmaster.playground.bare import plain
from custom_components.zenmaster.solver.baseload import BaseLoad
from custom_components.zenmaster.solver.boiler import BoilerElectric, BoilerHeatPump
from custom_components.zenmaster.solver.consumers.appliance import Appliance
from custom_components.zenmaster.solver.consumers.ev import ChargeMode, ElectricVehicle
from custom_components.zenmaster.solver.dynamicprice import DynamicPrice
from custom_components.zenmaster.solver.forecast import Forecast
from custom_components.zenmaster.solver.heating import Heating, HeatingHeatPump, PoolHeatPump
from custom_components.zenmaster.solver.solver import LpSolver, SolverEntry
from tests.distribution.test_distribution import FakeDevice, make_distribution

# the test shell fabricates dt_util like conftest does for now; the base load reads its coming quarters with utc_from_timestamp
dt_util.utc_from_timestamp = lambda timestamp: datetime.fromtimestamp(timestamp, timezone.utc)

# the playground runs on a fixed quarter, so a plan never depends on the moment the tests run; conftest holds the clock on it
NOW = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)


class Hass:
    # a hass that records every call that would leave the process in out; states.get reads the states the test puts in entity_states
    def __init__(self) -> None:
        self.out: list[tuple] = []
        self.entity_states: dict[str, Any] = {}
        self.states = self.services = self.config_entries = self

    def get(self, entity_id: str) -> Any:
        return self.entity_states.get(entity_id)

    def async_call(self, domain: str, service: str, data: dict, blocking: bool = False) -> Coroutine[Any, Any, None]:
        # recorded at once; the coroutine it returns can be awaited or handed to async_create_task
        self.out.append(("async_call", domain, service, data))
        return asyncio.sleep(0)

    def async_create_task(self, coroutine: Coroutine[Any, Any, Any]) -> None:
        # recorded and closed, never run
        self.out.append(("async_create_task", coroutine.__qualname__))
        coroutine.close()

    def async_update_subentry(self, entry: Any, subentry: Any, **kwargs: Any) -> None:
        self.out.append(("async_update_subentry", entry, subentry, kwargs))


def listed(value: Any) -> Any:
    # arrays as lists at every depth, everything else as a deep copy
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, dict):
        return {key: listed(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(listed(item) for item in value)
    return copy.deepcopy(value)


def frozen(objects: list[Any]) -> list[dict[str, Any]]:
    # per object every plain attribute with its arrays as lists, so two snapshots compare with ==
    return [{name: listed(value) for name, value in vars(item).items() if plain(value)} for item in objects]


def live_set(plugged: bool = True, armed: bool | None = None, heated: bool = False, boiler: bool = False) -> tuple[LpSolver, list[SolverEntry], datetime, Hass]:
    # a live solver without HA on a real price, forecast and base load entry, the fleet and a car, at the fixed quarter the playground's clock stands on
    now = NOW
    price, forecast, load = DynamicPrice(), Forecast(), BaseLoad()

    # a 60 kWh car half full on an 11 kW charger in amperes, set up like the consumer tests; its cable and charger are in the hass the solver reads
    hass, vehicle = Hass(), ElectricVehicle()
    hass.entity_states["binary_sensor.plug"] = SimpleNamespace(state="on" if plugged else "off", attributes={})
    hass.entity_states["number.charge_current"] = SimpleNamespace(state="0", attributes={"unit_of_measurement": "A"})
    vehicle.id, vehicle.capacity_kwh, vehicle.max_power_kw, vehicle.ev_max_soc, vehicle.charge_compensation_eur_kwh = "ev", 60.0, 11.0, 80.0, 0.20
    vehicle.departure_time, vehicle.connected_entity, vehicle.charge_power_entity = "08:00", "binary_sensor.plug", "number.charge_current"
    vehicle.ev_charge_mode, vehicle.current_soc, vehicle.hass, vehicle.entities = ChargeMode.maximum, 0.5, hass, {}

    # three batteries on their own phase with their own wear, built the way the distribution tests build a fleet; the first has its own panels on the meter below
    batteries = [FakeDevice("a", 30.0, power=2400, kwh=4.0), FakeDevice("b", 60.0, power=800, kwh=2.0), FakeDevice("c", 80.0)]
    for battery, phase, wear in zip(batteries, (Phase.l1, Phase.l2, Phase.l3), (1.0, 2.0, 0.5)):
        battery.power_phase, battery.wear = phase, wear
    batteries[0].entities["solar"] = SimpleNamespace(entity_id="sensor.battery_solar")
    distribution = make_distribution(batteries)

    # a dishwasher with a learned profile on its plug, set up like the consumer tests, armed at this quarter or not; without armed it stays out of the set
    appliances: list[Appliance] = []
    if armed is not None:
        appliance = Appliance()
        hass.entity_states["switch.dishwasher"] = SimpleNamespace(state="off", attributes={})
        appliance.id, appliance.kind, appliance.switch_entity, appliance._profile = "dishwasher", "dishwasher", "switch.dishwasher", [0.4, 1.8, 0.3, 0.2, 1.9, 0.5]
        appliance.armed, appliance.armed_at, appliance._last_cal = armed, now.timestamp() if armed else 0.0, now
        appliances.append(appliance)

    # with heated the house on a heat pump whose thermostat in the hass says 21 against 20 on the device, a pool and a 200 l tank, set up like the heating tests
    stores: list[Heating] = []
    if heated:
        house, pool, tank = HeatingHeatPump(), PoolHeatPump(), BoilerElectric()
        hass.entity_states["number.thermostat"] = SimpleNamespace(state="21.0", attributes={}, domain="number")
        hass.entity_states["number.heat_pump"] = SimpleNamespace(state="20.0", attributes={"step": 0.5, "min": 15.0, "max": 25.0}, domain="number")
        house.max_power, house.t_min, house.day_drop, house.night_drop, house.headroom = 3.0, 20.0, 1.5, 2.0, 2.0
        house.setpoint_entity, house.control_entity, house._temp0 = "number.thermostat", "number.heat_pump", 20.5
        pool._temp0, tank.volume, tank._temp0 = 28.0, 200.0, 50.0
        # each on its own phase, and calibrated just now so the live run starts no calibration
        for store, name, phase in zip((house, pool, tank), ("house", "pool", "tank"), (Phase.l1, Phase.l2, Phase.l3)):
            store.id = store.name = name
            store.phase, store._last_cal = phase, now
        stores = [house, pool, tank]

    # with boiler the measured 500 l tank of the heating tests on a heat pump, mixed at 38, with its setpoint in the hass
    if boiler:
        tank = BoilerHeatPump()
        hass.entity_states["number.boiler_setpoint"] = SimpleNamespace(state="20.0", attributes={"min": 20.0, "step": 1.0})
        tank.id = tank.name = "boiler"
        tank.phase, tank.volume, tank.max_power, tank.level, tank.setpoint_entity, tank.hass = Phase.l1, 500.0, 3.14, 0.54, "number.boiler_setpoint", hass
        # its block is this quarter and the day is already planned, so the live run decides the fill at any hour; calibrated just now, so it starts no calibration
        tank.fill_at, tank._fill_on, tank._last_cal = now.timestamp(), now.date(), now
        tank.on_temp(38.0)
        stores.append(tank)
    entries = [price, forecast, load, distribution.solver_entry, vehicle, *appliances, *stores]
    live = LpSolver(track=lambda *a, **k: None)
    live.hass = hass
    live.init(entries)

    # prices with a daily wave and the moment the real ones end
    quarters = np.arange(len(price.price_buy.data))
    price.price_buy.data[:] = 0.25 + 0.1 * np.sin(quarters * 2 * np.pi / 96)
    price.price_sell.data[:] = price.price_buy.data - 0.12
    price.price_buy.known = price.price_sell.known = int(now.timestamp()) + 24 * 3600

    # the sun, the outdoor temperature and one meter of a battery's own panels, a quarter of the sun
    sun = np.clip(np.sin((np.arange(len(forecast.solar.data)) - 30) * 2 * np.pi / 96), 0.0, None)
    forecast.solar.data[:] = 4.0 * sun
    forecast.temp.data[:] = 8.0 + 4.0 * sun
    forecast.meters["sensor.battery_solar"] = forecast.solar.data[12:12 + live.horizon] * 0.25

    # a base load per phase, weekday and hour, higher in the evening
    load.profile[:] = 0.3 + 0.2 * (np.arange(24) >= 17)
    asyncio.run(live.run(now))

    # the live tick hands the plan to the batteries and the charger right after the run; the charger write stays in hass.out
    asyncio.run(live.apply())

    # from here every entry, the distribution and every battery hold the hass too, so it records each call that would leave the process
    for item in [*entries, distribution, *batteries]:
        item.hass = hass
    return live, entries, now, hass
