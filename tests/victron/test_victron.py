"""Victron driver and system against a fake GX: an asyncio Modbus TCP server that answers per unit id from a register map."""

import asyncio
import struct
import time
import types

import custom_components.zenmaster.victron.driver as driver_module
import custom_components.zenmaster.victron.system as system_module
from custom_components.zenmaster.const import DistributionMode
from custom_components.zenmaster.device import DeviceState
from custom_components.zenmaster.modbus import decode
from custom_components.zenmaster.sensor import HaSensor
from custom_components.zenmaster.victron.driver import VictronDriver
from custom_components.zenmaster.victron.system import MAX_CHARGE_A, MAX_DISCHARGE, MIN_SOC, SETPOINT
from conftest import fake_hass
from test_subentries import _coord

HaSensor.add = staticmethod(lambda *a, **k: None)  # no HA platform in tests

IP = "127.0.0.1"
SN = "HQ2023ABCDEF"

# unit 100: the serial, a battery on 52.0 V discharging 800 W (/Dc/Battery/Power -800) at 63 %, ESS with its own limits: 1000 W discharge (100 x 10 W), 30 A charge, floor 20 %
SYSTEM = {800 + i: ord(SN[2 * i]) << 8 | ord(SN[2 * i + 1]) for i in range(6)}
SYSTEM |= {840: 520, 842: -800 & 0xFFFF, 843: 63, 844: 2, MAX_DISCHARGE: 100, MAX_CHARGE_A: 30, MIN_SOC: 200, SETPOINT: 0, SETPOINT + 1: 0}
# a Multiplus-II GX: the VE.Bus on unit 228 with 2400 W nominal, a CAN-bus BMS on 225 with 200.0 Ah
UNITS = {100: SYSTEM, 228: {130: 0, 131: 2400}, 225: {309: 2000}}


class FakeGx:
    """Function 3 answers from the unit's map, function 16 stores its words; a unit it does not have gets a Modbus exception."""

    def __init__(self, units: dict[int, dict[int, int]]) -> None:
        self.units = {unit: dict(registers) for unit, registers in units.items()}
        self.registers = self.units[100]
        self.asked: set[int] = set()
        self.writes: list[tuple[int, list[int]]] = []

    async def start(self) -> int:
        self.server = await asyncio.start_server(self.serve, IP, 0)
        return self.server.sockets[0].getsockname()[1]

    async def serve(self, reader, writer) -> None:
        try:
            while True:
                tid, _pid, length, unit = struct.unpack(">HHHB", await reader.readexactly(7))
                pdu = await reader.readexactly(length - 1)
                func, address, count = struct.unpack(">BHH", pdu[:5])
                self.asked.add(unit)
                if (registers := self.units.get(unit)) is None:
                    answer = bytes([func | 0x80, 0x0B])  # gateway target device failed to respond
                elif func == 0x10:
                    words = list(struct.unpack(f">{count}H", pdu[6 : 6 + 2 * count]))
                    self.writes.append((address, words))
                    registers.update(zip(range(address, address + count), words))
                    answer = struct.pack(">BHH", 0x10, address, count)
                else:
                    answer = struct.pack(f">BB{count}H", 0x03, 2 * count, *(registers.get(address + i, 0) for i in range(count)))
                writer.write(struct.pack(">HHHB", tid, 0, len(answer) + 1, unit) + answer)
                await writer.drain()
        except asyncio.IncompleteReadError:
            writer.close()


async def start(monkeypatch, allow_control: bool = True, units: dict | None = None, data: dict | None = None):
    # the fake GX on a free port, one system aimed at it; the pause shrunk so a test runs in tenths of a second
    monkeypatch.setattr(system_module, "POLL_S", 0.01)
    gx = FakeGx(units or UNITS)
    port = await gx.start()
    hass = fake_hass()
    hass.async_create_task = asyncio.get_running_loop().create_task  # unload hands back on a task of its own
    distribution = types.SimpleNamespace(devices=[], on_invalidate=lambda: None)
    driver = VictronDriver(hass, "entry", [], distribution)
    d = driver.init_device("sub1", "Multiplus_CDEF", {"sn": SN, "product": "Multiplus", "ip": IP, "port": port, "allow_control": allow_control} | (data or {}))
    for e in d.entities.values():
        if e is not None:
            e.hass = None
    return d, gx, distribution


async def wait_for(predicate, timeout: float = 3.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        await asyncio.sleep(0.01)
    return False


def held(gx: FakeGx) -> tuple[int, int, int, float]:
    # the grid override, the discharge limit in W, the charge current, the floor in %, as signed values
    r = gx.registers
    return decode([r[SETPOINT], r[SETPOINT + 1]], "int32"), decode([r[MAX_DISCHARGE]], "int16") * 10, decode([r[MAX_CHARGE_A]], "int16"), r[MIN_SOC] / 10


def test_a_system_we_may_not_steer_only_reads(monkeypatch) -> None:
    async def scenario() -> None:
        # control off: out of the fleet, regulating itself, never written to
        d, gx, distribution = await start(monkeypatch, allow_control=False)
        assert await wait_for(lambda: d.state == DeviceState.CONTROLLER and d.info_read and d.kwh)
        assert (d.soc, d.entities["battery_voltage"].state, d.power_actual, d.entities["home_output"].state) == (63, 52.0, 800, 800)
        # the power from the VE.Bus unit that answers (227 is no Cerbo here, 228 is), the capacity from the BMS: 200.0 Ah at 52.0 V
        assert (d.pwr_max, d.power_profile[1].power, d.kwh) == (2400, -2400, 10.4)
        assert gx.writes == [] and gx.asked == {100, 227, 228, 225} and distribution.devices == []
        assert d.subentry_data() | {"port": 0} == {"product": "Multiplus", "sn": SN, "ip": IP, "port": 0, "kwh": 10.4, "pwr_max": 2400, "allow_control": False}
        d.unload()
        gx.server.close()

    asyncio.run(scenario())


def test_what_the_gx_does_not_tell_keeps_the_panels_value(monkeypatch) -> None:
    async def scenario() -> None:
        # no VE.Bus unit and no BMS answer: the power and the capacity stay as the panel set them
        d, gx, _distribution = await start(monkeypatch, allow_control=False, units={100: SYSTEM}, data={"pwr_max": 2000, "kwh": 5.0})
        assert await wait_for(lambda: d.info_read and d.soc == 63)
        assert (d.pwr_max, d.kwh) == (2000, 5.0)

        # a panel edit sets both directions
        d.pwr_max = 1800
        assert (d.power_profile[0].power, d.power_profile[1].power, d.power_profile[0].band_high) == (1800, -1800, 1710)
        d.unload()
        gx.server.close()

    asyncio.run(scenario())


def test_the_start_hands_back_and_counts_as_external(monkeypatch) -> None:
    async def scenario() -> None:
        # control on: a start may follow a crash under our control, so the override goes off and the limits open; its floor stays
        d, gx, distribution = await start(monkeypatch)
        assert await wait_for(lambda: d.state == DeviceState.EXTERNAL and not d.control)
        assert held(gx) == (0, -10, -1, 20.0) and distribution.devices == [d]
        d.unload()
        gx.server.close()

    asyncio.run(scenario())


def test_individual_setpoints_go_through_the_ess_limits(monkeypatch) -> None:
    async def scenario() -> None:
        d, gx, _distribution = await start(monkeypatch)
        assert await wait_for(lambda: not d.control and d.pwr_max == 2400)

        # discharge 1000 W: a grid setpoint of -2400 W ESS cannot reach, the discharge capped at 1000 W, the charge open
        d.power(1000, DistributionMode.INDIVIDUAL)
        assert await wait_for(lambda: d.sent == (1000, DistributionMode.INDIVIDUAL))
        assert held(gx)[:3] == (-2400, 1000, -1) and d.state == DeviceState.ACTIVE

        # charge 1040 W: +2400 W, 1040 W at 52.0 V is 20 A, the discharge closed
        d.power(-1040, DistributionMode.INDIVIDUAL)
        assert await wait_for(lambda: d.sent == (-1040, DistributionMode.INDIVIDUAL))
        assert held(gx)[:3] == (2400, 0, 20)

        # 0 W: rest, both closed and the override off
        d.power(0, DistributionMode.INDIVIDUAL)
        assert await wait_for(lambda: d.sent == (0, DistributionMode.INDIVIDUAL))
        assert held(gx)[:3] == (0, 0, 0)
        d.unload()
        gx.server.close()

    asyncio.run(scenario())


def test_smart_modes_leave_the_grid_to_ess_and_the_hand_back_puts_its_floor_back(monkeypatch) -> None:
    async def scenario() -> None:
        d, gx, _distribution = await start(monkeypatch)
        assert await wait_for(lambda: not d.control)
        d.soc_min = 15

        # smart charging: no discharge, the charge open, our floor, the GX's own grid setpoint; ESS regulates, so external
        d.power(0, DistributionMode.SMART_CHARGING)
        assert await wait_for(lambda: d.sent == (0, DistributionMode.SMART_CHARGING))
        assert held(gx) == (0, 0, -1, 15.0) and d.state == DeviceState.EXTERNAL

        # smart discharging: the other way round
        d.power(0, DistributionMode.SMART_DISCHARGING)
        assert await wait_for(lambda: d.sent == (0, DistributionMode.SMART_DISCHARGING))
        assert held(gx) == (0, -10, 0, 15.0)

        # the hand back: limits open, its own floor of 20 % back, no longer ours
        d.power_off()
        assert await wait_for(lambda: not d.control)
        assert held(gx) == (0, -10, -1, 20.0)
        d.unload()
        gx.server.close()

    asyncio.run(scenario())


def test_an_unreachable_gx_leaves_the_system_offline(monkeypatch) -> None:
    async def scenario() -> None:
        # a port nobody listens on: every poll fails, the third marks the system offline; Windows takes about a second to refuse a connection
        monkeypatch.setattr(system_module, "POLL_S", 0.01)
        hass = fake_hass()
        hass.async_create_task = asyncio.get_running_loop().create_task
        driver = VictronDriver(hass, "entry", [], types.SimpleNamespace(devices=[], on_invalidate=lambda: None))
        d = driver.init_device("sub1", "Multiplus_CDEF", {"sn": SN, "ip": IP, "port": 1})
        assert await wait_for(lambda: d.state == DeviceState.OFFLINE, timeout=10.0)
        assert d.power_actual == 0
        d.unload()

    asyncio.run(scenario())


def test_a_gx_added_by_hand_is_named_by_its_serial() -> None:
    async def scenario() -> None:
        gx = FakeGx(UNITS)
        port = await gx.start()
        assert await VictronDriver.identify(None, {"ip": IP, "port": port}) == {"sn": SN, "product": "Multiplus"}
        assert await VictronDriver.identify(None, {"ip": IP, "port": 1}) == "cannot_connect"
        assert VictronDriver.device_family({}) == "Multiplus"
        gx.server.close()

    asyncio.run(scenario())


def test_ssdp_finds_a_new_gx_and_follows_a_known_one(monkeypatch) -> None:
    async def scenario() -> None:
        gx = FakeGx(UNITS)
        port = await gx.start()
        monkeypatch.setattr(driver_module, "PORT", port)
        found = []
        driver = VictronDriver(fake_hass(), "entry", [], types.SimpleNamespace(devices=[], on_invalidate=lambda: None))
        driver.on_discovered = found.append

        # a new GX: its address from the advertisement, its serial over Modbus
        await driver.ssdp_found(types.SimpleNamespace(ssdp_location=f"http://{IP}:80/description.xml"))
        assert found == [{"sn": SN, "product": "Multiplus", "ip": IP, "port": port, "family": "Multiplus"}]

        # a known GX on a new address follows it; one without an address is ignored
        moved = []
        driver.devices[SN] = types.SimpleNamespace(ip="10.0.0.9", moved=moved.append)
        await driver.ssdp_found(types.SimpleNamespace(ssdp_location=f"http://{IP}/"))
        await driver.ssdp_found(types.SimpleNamespace(ssdp_location=None))
        assert moved == [IP] and len(found) == 1
        gx.server.close()

    asyncio.run(scenario())


def test_coordinator_builds_a_victron_in_the_fleet() -> None:
    async def scenario() -> None:
        coord, entry = _coord()
        coord.discovered({"sn": SN, "product": "Multiplus", "ip": IP, "port": 1, "pwr_max": 2400, "kwh": 5.0, "allow_control": True, "family": "Multiplus"}, kind="victron")
        (sub,) = [s for s in entry.subentries.values() if s.subentry_type != "energy_manager"]  # the coordinator files its own manager subentry
        assert sub.subentry_type == "victron"
        assert coord.sync_devices() is True
        d = coord.drivers["victron"].devices[SN]
        assert d in coord.devices and d in coord.distribution.devices and (d.kwh, d.pwr_max) == (5.0, 2400)
        coord.hass.async_create_task = asyncio.get_running_loop().create_task  # unload hands back on a task of its own
        entry.subentries = {sid: s for sid, s in entry.subentries.items() if sid != sub.subentry_id}
        assert coord.sync_devices() is True and not coord.drivers["victron"].devices and d not in coord.devices

    asyncio.run(scenario())
