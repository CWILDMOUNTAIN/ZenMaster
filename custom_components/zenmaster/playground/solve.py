from __future__ import annotations

from datetime import datetime
from typing import Any

import homeassistant.util.dt as dt_util

from ..solver.baseload import BaseLoad
from ..solver.battery import DistributionEntry
from ..solver.dynamicprice import DynamicPrice
from ..solver.forecast import Forecast
from ..solver.heating import HeatingHeatPump
from ..solver.solver import LpSolver, SolverData, SolverEntry
from .bare import bare
from .fleet import fleet


async def solve(live: LpSolver, entries: list[SolverEntry], now: datetime, values: dict[str, dict[str, Any]] | None = None, series: dict[str, list[float]] | None = None) -> dict | None:
    values, series = values or {}, series or {}
    # a heat pump computes with the setpoint the live run had this quarter, from its thermostat, unless the caller sets another
    values = values | {entry.id: {"setpoint": entry._target} | values.get(entry.id, {}) for entry in entries if isinstance(entry, HeatingHeatPump)}
    # per entry a bare copy with the values the caller wants different, the fleet on stand-ins; the panels of a forecast are dataclasses that bare leaves behind
    copies = [fleet(entry, values) if isinstance(entry, DistributionEntry) else bare(entry, values.get(getattr(entry, "id", None))) for entry in entries]
    for entry, copied in zip(entries, copies):
        if isinstance(entry, Forecast):
            copied.solar_panels = list(entry.solar_panels)

    # a second solver on the copies, in the same order, with the series of the last live run
    second = LpSolver(track=lambda *a, **k: None, horizon=live.horizon)
    second.hass = None
    second.init(copies)
    second.restore(live.history())

    # what entry_config emptied comes back from the live object; the meters stay in the dict the solver globals hold
    for entry, copied in zip(entries, copies):
        if isinstance(entry, Forecast):
            copied.meters.update({meter: forecast.copy() for meter, forecast in entry.meters.items()})
        elif isinstance(entry, BaseLoad):
            copied.profile, copied._loaded = entry.profile.copy(), dt_util.as_local(now).date()
        elif isinstance(entry, DynamicPrice):
            copied.price_buy.known, copied.price_sell.known = entry.price_buy.known, entry.price_sell.known

    # the series the caller wants different, from now on, looked up by id in the series of the copies
    found = {data.id: data for copied in copies for data in vars(copied).values() if isinstance(data, SolverData)}
    for name, changed in series.items():
        found[name].data[12:12 + len(changed)] = changed

    # one run; no apply, the plan only goes back to the caller
    if await second.run(now) is None:
        return None
    # what the packs hold more at the end than at the start, at the value the plan gives the end level, beside the cost
    plan, h = second.plan(), second.horizon
    units = next(copied for copied in copies if isinstance(copied, DistributionEntry))._units
    stock = sum(float(u.soc.dest.data[11 + h] - u.soc.dest.data[12]) * -float(u.soc.costs[h - 1]) for u in units)
    next(item for item in plan["explain"]["summary"] if item["code"] == "cost")["v"]["stock"] = round(stock, 2)
    return plan
