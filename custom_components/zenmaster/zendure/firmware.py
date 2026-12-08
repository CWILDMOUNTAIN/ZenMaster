"""Firmware from the Zendure account: the catalog once a week, the files when an update is installed, served to the device by the local API."""

from __future__ import annotations

import hashlib
import logging
import os
from typing import TYPE_CHECKING, Any

from aiohttp import ClientTimeout
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

if TYPE_CHECKING:
    from .driver import ZendureDriver

_LOGGER = logging.getLogger(__name__)

BASES = {"app": "https://app.zendure.tech/eu", "pre": "http://pre.zendure.tech/eu", "global": "https://app.zendure.tech/v2"}  # EU production, the EU test environment with the betas, and Global production
APP_ID = "121c83f761305d6cf7e"
USER_AGENT = "Zendure/4.3.1 (iPhone; iOS 14.4.2; Scale/3.00)"


def esp_version(version: int) -> str:
    # the firmware number as the device reports it (major << 12 | minor << 8 | patch) as 3.0.21
    return f"{version >> 12}.{version >> 8 & 15}.{version & 255}"


def file_name(module: dict) -> str:
    return str(module["firmwareUrl"]).split("?")[0].rsplit("/", 1)[-1]


def manifest(entry: dict, api_url: str) -> dict:
    # the list a device fetches from ota/preFetch: the catalog's modules, each file at the local API
    modules = [{"module": m["moduleName"], "version": int(m["intVersion"]), "firmwareId": int(m["firmwareId"]), "len": int(m["fileLen"]), "sign": int(m["sign"]), "md5": m["md5"], "firmwareUrl": f"{api_url}/fw/{file_name(m)}"} for m in entry.get("firmwareList") or []]
    return {"id": int(entry["id"]), "protocol": "V_1", "moduleList": modules}


def versions(entry: dict | None, running: int) -> tuple[str | None, str | None, str | None]:
    # installed and latest zenSDK version, and the modules on offer; the cloud no longer knows what runs, the device does
    installed = esp_version(running) if running else None
    modules = (entry or {}).get("firmwareList") or []
    esp = next((int(m["intVersion"]) for m in modules if m.get("moduleName") == "ESP32"), 0)
    latest = esp_version(esp) if esp > running else installed
    return installed, latest, ", ".join(f"{m['moduleName']} {m['version']}" for m in modules) or None


class FirmwareCatalog:
    """The account's firmware list per device serial, and the files fetched with an md5 check."""

    def __init__(self, driver: ZendureDriver) -> None:
        self.driver = driver
        self.entries: dict[str, dict] = {}  # serial -> ota/batch/firmware answer

    async def _post(self, base: str, path: str, body: dict | None, token: str | None) -> Any:
        # every account call is a JSON POST with the bearer token in Blade-Auth, a GET without a body; without appVersion the server refuses
        headers = {"Content-Type": "application/json", "Accept-Language": "en-EN", "appVersion": "4.3.1", "User-Agent": USER_AGENT, "Accept": "*/*", "Blade-Auth": f"bearer {token or '(null)'}"}
        async with async_get_clientsession(self.driver.hass).request("GET" if body is None else "POST", base + path, json=body, headers=headers, timeout=ClientTimeout(total=30)) as response:
            res = await response.json(content_type=None)
        if not res.get("success") or (data := res.get("data")) is None:
            raise HomeAssistantError(f"Zendure account {path}: code {res.get('code')} {res.get('msg')}")
        return data

    async def _login(self) -> tuple[str, str, list]:
        # the server, the token and the account's devices: EU production first; then the EU test environment, then Global, each when the one before refuses the login or lists no devices; none: the last error
        login = {"account": self.driver.account, "password": self.driver.account_psw, "appId": APP_ID, "appType": "iOS", "grantType": "password", "tenantId": ""}
        error = None
        for base in BASES.values():
            try:
                token = (await self._post(base, "/auth/app/token", login, None))["accessToken"]
                if devices := await self._post(base, "/productModule/device/queryDeviceListByConsumerId", {}, token):
                    return base, token, devices
            except Exception as err:
                error = err
        if error is not None:
            raise error
        return base, token, []

    async def ha_secret(self) -> Any:
        # the account's Home Assistant token, the one the app shows under Developer
        base, token, _ = await self._login()
        return await self._post(base, "/api/haSecret", None, token)

    async def refresh(self) -> None:
        # log in, list the account's devices and ask the firmware list for each
        base, token, devices = await self._login()
        entries = {}
        for d in devices:
            if sn := d.get("snNumber"):
                entries[sn] = await self._post(base, "/ota/batch/firmware", {"deviceId": d["id"]}, token)
        self.entries = entries
        _LOGGER.info("Zendure firmware catalog: %d device(s)", len(entries))

    async def fetch(self, entry: dict) -> None:
        # every file of the entry in the firmware folder, downloaded once and checked against the catalog's md5
        session = async_get_clientsession(self.driver.hass)
        for m in entry.get("firmwareList") or []:
            path = os.path.join(self.driver.firmware_dir, file_name(m))
            if not await self.driver.hass.async_add_executor_job(os.path.isfile, path):
                async with session.get(m["firmwareUrl"], timeout=ClientTimeout(total=300)) as response:
                    response.raise_for_status()
                    data = await response.read()
                if hashlib.md5(data).hexdigest() != str(m["md5"]).lower():
                    raise HomeAssistantError(f"Zendure firmware {file_name(m)}: md5 does not match")
                await self.driver.hass.async_add_executor_job(self._write, path, data)

    @staticmethod
    def _write(path: str, data: bytes) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
