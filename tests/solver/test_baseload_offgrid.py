import asyncio
from datetime import datetime
from types import SimpleNamespace

import numpy as np

from custom_components.zenmaster.const import Phase
from custom_components.zenmaster.solver.baseload import BaseLoad


def profile(link: str) -> float:
    # house 0.5 kW, the car 1.0 kW on the socket while the battery charges 0.2 kW (smartMode 0): gridInputPower 1.2, P1 2.0 with a dryer of 0.3 kW
    means = {"p1": 2.0, "out": 0.0, "in": 1.2, "car": 1.0, "dryer": 0.3}
    battery = SimpleNamespace(entities={"home_output": SimpleNamespace(entity_id="out"), "home_input": SimpleNamespace(entity_id="in")}, power_phase=None, off_grid_consumer=link)
    consumers = [SimpleNamespace(id="ev", power_entity="car", phase=Phase.all), SimpleNamespace(id="dryer", power_entity="dryer", phase=Phase.all)]
    lp = SimpleNamespace(globals={"p1": {"total": [("p1", 1)]}, "phases": 1, "batteries": [battery], "consumers": consumers})
    load = BaseLoad()
    load.profile = np.zeros((3, 7, 24))

    async def buckets(lp, p1_ids, all_ids):
        return {sid: {(wd, h): [means[sid], 1] for wd in range(7) for h in range(24)} for sid in all_ids}

    load.history_buckets = buckets
    asyncio.run(load.load_history(lp, datetime(2026, 12, 5)))
    return float(load.profile[0, 0, 0])


def test_a_consumer_on_the_off_grid_socket_is_not_taken_off() -> None:
    # its power is already out of P1 plus the battery's grid side; taken off again the house would be a kW too low
    assert abs(profile("ev") - 0.5) < 1e-9
    assert profile("") == 0.0
