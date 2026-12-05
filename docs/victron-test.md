# Testing a Victron Multiplus with ZenMaster

ZenMaster steers a single-phase Multiplus system through the Modbus TCP of its GX device. ESS keeps regulating the
grid itself; ZenMaster sets its limits per fleet mode and, for a setpoint, a grid override that ESS cannot reach with
the power capped at the setpoint. The registers come from Victron's register list; the driver is tested against a
simulated GX only. These steps check it on a real one.

Three Multiplus units with their own batteries, one per phase, are three systems: each has its own GX and is added
as its own device.

## Preparation

1. On every GX: **Settings, Services, Modbus TCP**: on. Note the GX's IP address and give it a fixed address in the
   router.
2. ESS in its normal mode (optimized, with or without BatteryLife), with an energy meter on the grid connection, so
   ESS keeps the grid at its setpoint. Venus OS 3.50 or newer.
3. Install ZenMaster and turn on debug logging for the Victron part in `configuration.yaml`:

   ```yaml
   logger:
     default: warning
     logs:
       custom_components.zenmaster.victron: debug
   ```

4. Restart Home Assistant. Each GX should appear by itself (SSDP); if one does not, add it under the ZenMaster panel,
   **Add, Victron**, with its IP address and port (502). Check in the panel that `pwr_max` and `kwh` were read from the
   GX; if one is 0, enter it. Set its phase (`power_phase`) to the phase its Multiplus is on, or let **Detect phases**
   find it.
5. Note the GX's own settings before the test: the grid setpoint, the minimum SOC, the maximum inverter power and
   the maximum charge current (ESS and DVCC menus).

## What to check

1. **Readings.** Without ZenMaster steering, compare state of charge, battery voltage and `home_output` /
   `home_input` with the GX, and `pwr_max` and `kwh` with the Multiplus and the battery.
2. **Sign of the power.** While the battery charges on its own, `home_input` must rise and `home_output` stay 0. If
   it is the other way round, the sign of the battery power is wrong.
3. **Setpoint.** Turn on **Allow control**, set the ZenMaster mode to **Manual**, set **Manual** to `+500` W, then to
   `-500` W. At `+500` the battery should discharge about 500 W, at `-500` charge about 500 W. Note the seconds until
   the battery power reaches it.
4. **Smart modes.** In a smart mode ESS should keep the grid near its setpoint as before. In smart charging the
   battery must not discharge, in smart discharging it must not charge.
5. **Hand back.** Switch the ZenMaster optimisation off. The grid setpoint and the minimum SOC should be as noted in
   step 5 of the preparation; the maximum inverter power and the maximum charge current go back to no limit.
6. **Restart.** With a setpoint of `+500` W running, restart Home Assistant. The system should be handed back when
   Home Assistant stops.

## What to send back

- The answers to points 1 to 6, whether the GX was found by itself, and anything a register refused (log lines
  `refused` or `not held yet`).
- The log from the restart through point 6 (the lines with `zenmaster.victron`).
- The Multiplus type, the GX type and its Venus OS version, the battery and the energy meter.
