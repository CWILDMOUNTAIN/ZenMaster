from datetime import date, datetime, time
from typing import Any

import numpy as np
import pytest

from custom_components.zenmaster.const import Phase
from custom_components.zenmaster.playground.bare import bare, plain
from custom_components.zenmaster.solver.boiler import BoilerElectric, BoilerHeatPump
from custom_components.zenmaster.solver.consumers.appliance import Appliance
from custom_components.zenmaster.solver.consumers.ev import ChargeMode, ElectricVehicle
from custom_components.zenmaster.solver.heating import HeatingHeatPump, PoolHeatPump
from live import Hass, frozen


@pytest.mark.parametrize("value", [
    None, True, 3, 2.5, "text", ChargeMode.solar, date(2026, 11, 28), datetime(2026, 11, 28, 12, 0), time(8, 0),
    np.zeros(3), np.float64(1.5), [1, "a", [2.0]], (1, None), {"a": [1], 2: (3,)},
])
def test_plain_data(value: Any) -> None:
    assert plain(value)


@pytest.mark.parametrize("value", [object(), lambda: None, {"a": object()}, {object(): 1}, [1, object()], (object(),)])
def test_not_plain_data(value: Any) -> None:
    assert not plain(value)


@pytest.mark.parametrize(("kind", "settings"), [
    (ElectricVehicle, {"id": "ev", "capacity_kwh": 60.0, "max_power_kw": 11.0, "ev_charge_mode": ChargeMode.solar, "connected": True, "current_soc": 0.4}),
    (Appliance, {"id": "dishwasher", "kind": "dishwasher", "switch_entity": "switch.dishwasher", "armed": True, "armed_at": 1788100000.0, "_profile": [0.5, 1.0, 0.5]}),
    (HeatingHeatPump, {"id": "house", "phase": Phase.l1, "max_power": 3.0, "t_min": 20.0, "day_drop": 1.5, "night_drop": 2.0, "_temp0": 20.5, "_tmin": [18.0] * 96}),
    (PoolHeatPump, {"id": "pool", "phase": Phase.l1, "max_power": 3.22, "t_min": 27.0, "_cops": [3.5] * 96}),
    (BoilerElectric, {"id": "tank", "volume": 200.0, "max_power": 2.0, "tau": 90.0}),
    (BoilerHeatPump, {"id": "boiler", "volume": 500.0, "max_power": 3.14, "level": 0.54, "_layers": np.linspace(32.0, 48.0, 10), "_levels": [0.5, 0.6]}),
])
def test_bare_takes_the_plain_values_and_nothing_real(kind: type, settings: dict[str, Any]) -> None:
    # the live object as the coordinator leaves it: a hass, no entities, its hooks, and values away from the defaults
    live = kind()
    for name, value in settings.items():
        setattr(live, name, value)
    live.hass, live.entities, live.on_setting, live.on_action = Hass(), {}, lambda *args: None, lambda *args: None
    copied = bare(live)

    # the same class with the same plain values
    assert type(copied) is kind
    before, after = frozen([live])[0], frozen([copied])[0]
    assert {name: after[name] for name in before} == before

    # nothing real comes along, and the entities are its own
    assert copied.hass is None and copied.on_setting is None and copied.on_action is None
    assert copied.entities == {} and copied.entities is not live.entities

    # no list, dict or array is shared with the live object
    for name, value in vars(live).items():
        if isinstance(value, (list, dict, np.ndarray)):
            assert getattr(copied, name) is not value, name

    # a value the caller wants different is on the copy only
    changed = bare(live, {"name": "playground"})
    assert changed.name == "playground" and live.name == ""
    assert live.hass.out == []


def test_bare_keeps_the_setpoint_of_the_house() -> None:
    # t_min is a property on the class that reads the setpoint of this quarter
    live = HeatingHeatPump()
    live.t_min, live._target = 21.0, 21.0
    copied = bare(live)
    assert copied.t_min == live.t_min == 21.0 and copied.setpoint == 21.0
