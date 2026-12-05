"""VictronDriver: single-phase Multiplus systems, each behind its own GX device; found over SSDP or added by hand."""

from __future__ import annotations

import logging
from typing import Any, NamedTuple
from urllib.parse import urlparse

from ..config import ConfigField
from ..deye.logger import ModbusTcp
from ..driver import Driver
from ..modbus import text
from .system import PORT, SERIAL, UNIT, VictronSystem

_LOGGER = logging.getLogger(__name__)


class Product(NamedTuple):
    family: str  # names the device (family_<serial tail>)


# one row: the power and the capacity come from the GX itself, else from the panel
PRODUCTS: dict[str, Product] = {"Multiplus": Product("Multiplus")}


class VictronDriver(Driver):
    """Takes the GX finds the coordinator's SSDP listener hands over; a new one becomes a subentry, which comes back through init_device."""

    id = "victron"  # the settings section and the subentry type of the devices
    manufacturer = "Victron"
    LOGO = "victron_gx"
    PRODUCTS = PRODUCTS
    DEVICE = VictronSystem
    SSDP = [{"manufacturer": "Victron Energy"}]  # the matcher of Home Assistant's own victron_gx integration
    ADD = [ConfigField("ip", {"text": {}}, cast=str), ConfigField("port", {"number": {"min": 1, "max": 65535, "mode": "box"}}, cast=int, required=False)]  # the serial is asked from the GX

    @classmethod
    def product_row(cls, data: dict[str, Any]) -> Product:
        # every system is a Multiplus: what tells them apart is read from the GX
        return PRODUCTS["Multiplus"]

    async def ssdp_found(self, info: Any, _change: Any = None) -> None:
        # the advertisement names the GX's address; its serial is asked over Modbus
        if not (ip := urlparse(info.ssdp_location or "").hostname) or not (sn := await self.probe(ip, PORT)):
            return
        if (known := self.devices.get(sn)) is not None:
            if known.ip != ip:
                known.moved(ip)
            return
        if self.on_discovered is not None:
            _LOGGER.info("Found Victron GX: %s at %s", sn, ip)
            self.on_discovered({"sn": sn, "product": "Multiplus", "ip": ip, "port": PORT, "family": "Multiplus"})

    @classmethod
    async def probe(cls, ip: str, port: int = PORT) -> str | None:
        # the serial (the VRM id) a GX reports; None when nothing answers there
        client = ModbusTcp(ip, port, UNIT)
        try:
            return text(await client.read(*SERIAL)) or None
        except OSError as err:
            _LOGGER.debug("Victron probe of %s:%s failed: %s", ip, port, err)
            return None
        finally:
            client.close()

    @classmethod
    async def identify(cls, hass, data: dict[str, Any]) -> dict[str, Any] | str:
        # the serial a GX added by hand reports names it; an error key when nothing answers
        if not (sn := await cls.probe(data["ip"], int(data.get("port") or PORT))):
            return "cannot_connect"
        return {"sn": sn, "product": "Multiplus"}
