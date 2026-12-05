# Experimental brands

> [!NOTE]
> Every brand other than Zendure and Deye is experimental: written against the vendor's register maps and documentation and tested against simulated devices, but not yet proven on real hardware. Feedback from owners is welcome in the [issues](https://github.com/FireSon/ZenMaster/issues).

| Brand | Models | Connection | Added | Steered with | Handed back to |
|---|---|---|---|---|---|
| **Marstek** | Venus E, A and D | Modbus TCP, directly or through an RS485 gateway | By hand: register generation (v2, v3, A or D), IP address and port | RS485 control mode and a charge or discharge setpoint | The work mode it had before |
| **Anker SOLIX** | Solarbank Max AC, XE AC, Solarbank 4 E5000 Pro | Modbus TCP | Found over mDNS, or by hand with its IP address | Third-Party Control with one signed setpoint | The operating mode it had before |
| **Sessy** | 5 kWh and 10 kWh | The dongle's local HTTP API | By hand: IP address, and the username and password on its sticker | The API power strategy and a setpoint | The strategy it had before |
| **Victron** | Multiplus, one single-phase system per GX | Modbus TCP of the GX | Found over SSDP, or by hand with its IP address | The ESS limits and a grid override; ESS keeps the grid at its setpoint | Its own grid setpoint and minimum SOC, no power limits |

Marstek and Victron control is opt-in per device (**Allow control**) and off by default; without it the device only reports.

## Help test

Each brand has a test procedure for owners:

- [Marstek](https://github.com/FireSon/ZenMaster/blob/main/docs/marstek-test.md)
- [Anker SOLIX](https://github.com/FireSon/ZenMaster/blob/main/docs/anker-test.md)
- [Sessy](https://github.com/FireSon/ZenMaster/blob/main/docs/sessy-test.md)
- [Victron](https://github.com/FireSon/ZenMaster/blob/main/docs/victron-test.md)
