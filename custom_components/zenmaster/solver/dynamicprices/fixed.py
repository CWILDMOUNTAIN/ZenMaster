from __future__ import annotations

import logging
from datetime import datetime

import numpy as np

from ..dynamicprice import DynamicPrice, Provider, ProviderError, _offpeak_spans

_LOGGER = logging.getLogger(__name__)


class FixedProvider(Provider):
    async def fetch(self, dynamic_price: DynamicPrice, now: datetime):
        # a fixed contract: the prices come from the card, nothing is fetched; without a normal price there is nothing to plan on
        if dynamic_price.fixed_price is None:
            raise ProviderError("no fixed price on the price card")
        size = dynamic_price.price_buy.data.size
        base = int(now.timestamp()) // 900 * 900 - 12 * 900  # slot 12 = the quarter containing now

        # the off-peak hours only count with an off-peak price; unreadable hours leave the whole day at the normal price
        text = dynamic_price.fixed_offpeak_hours
        if (spans := _offpeak_spans(text) if dynamic_price.fixed_offpeak_price is not None and text else []) is None:
            _LOGGER.warning("Off-peak hours %r are not readable, using the normal price all day", text)
            spans = []

        # each quarter at the off-peak or the normal price; feed-in at the card's price, nothing paid when it is empty
        buy = np.full(size, dynamic_price.fixed_price)
        for slot in range(size):
            local = datetime.fromtimestamp(base + slot * 900, now.tzinfo)
            minute = local.hour * 60 + local.minute
            if any(a <= minute < b if a < b else minute >= a or minute < b for a, b in spans):
                buy[slot] = dynamic_price.fixed_offpeak_price
        sell = np.full(size, dynamic_price.fixed_feedin_price or 0.0)
        self.known_until = base + size * 900  # every price is real, so complete() asks for no extra refresh
        return buy, sell
