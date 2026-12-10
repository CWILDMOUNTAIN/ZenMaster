# Deye

ZenMaster steers Deye three-phase hybrid inverters (SG04LP3 / SG05LP3 family and the HV models) with an LV (low voltage) or HV (high voltage) battery, through their logger stick. Tested on a real installation.

## Connection

- Plain Modbus TCP on port 502, or the Solarman V5 protocol on any other port.
- Added by hand with the logger's serial number and IP address. ZenMaster reads the device type and picks LV or HV itself.
- A Deye from another family (single-phase, string, micro) is left alone with a notification.

## What you get

- Every battery pack behind the BMS (battery management system) appears as a device of its own: SoC, voltage, current, temperature, SOH (state of health), capacity, cycles and cell voltages. An LV battery's capacity follows from its packs.
- The grid meter is a device that can be picked as the P1 meter, with phase voltages, frequency, import and export.
- PV production and the battery's charge and discharge totals are ready for the energy dashboard.

## Control

- A discharge setpoint on **Export First**, with the discharge current and the time-of-use program powers.
- A grid charge through the grid charge current.
- Its own settings are put back, and only forgotten once a read back shows it took them.
- The inverter's own shutdown SOC is read and shown as `soc_min`; when it changes, the plan is built again.
- Control is opt-in per device (**Allow control**) and off by default. Without it the device only reports.

> [!CAUTION]
> A logger stick on Modbus TCP serves one client at a time: stop other local readers, such as a Solarman integration. The Deye cloud's automatic control (such as Deye Copilot) rewrites the time-of-use programs: switch it off.

## Testing a new model

The procedure to read a Deye once and test its time-of-use behaviour is in [deye-test.md](https://github.com/FireSon/ZenMaster/blob/main/docs/deye-test.md).
