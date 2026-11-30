from __future__ import annotations

import copy
from datetime import date, time
from enum import Enum
from typing import Any

import numpy as np


def plain(value: Any) -> bool:
    # scalars, enums, moments and numpy values are plain data
    if value is None or isinstance(value, (bool, int, float, str, Enum, date, time, np.ndarray, np.generic)):
        return True
    # a list or tuple is plain when every item is, a dict when every key and every item is
    if isinstance(value, (list, tuple)):
        return all(plain(item) for item in value)
    return isinstance(value, dict) and all(plain(key) and plain(item) for key, item in value.items())


def bare(live: Any, values: dict[str, Any] | None = None) -> Any:
    # a new object of the same class with every plain attribute of the live one as a deep copy; a reference to anything real stays behind
    instance = type(live)()
    for name, value in vars(live).items():
        if plain(value):
            setattr(instance, name, copy.deepcopy(value))
    # no entities, so a status change publishes nothing
    instance.entities = {}
    # the values the caller wants different come last
    for name, value in (values or {}).items():
        setattr(instance, name, value)
    return instance
