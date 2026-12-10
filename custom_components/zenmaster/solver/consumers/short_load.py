from __future__ import annotations

from ..solver import SolverEntry
from ...config import ConfigField
from ...consumer import HEAD, TAIL, ConsumerDevice


class ShortLoad(SolverEntry, ConsumerDevice):
    # a short, large load (a Quooker on a smart plug) the regulation leaves out: measured only, never planned, and kept in the house load
    CONFIG = [*HEAD, ConfigField("power_entity", {"entity": {"filter": [{"domain": "sensor", "device_class": "power"}, {"domain": "sensor", "device_class": "current"}]}}, cast=str, section_key="link"), *TAIL]

    def __init__(self) -> None:
        super().__init__()
        self.id = ""
