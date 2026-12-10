# The panel

ZenMaster adds its own panel to the Home Assistant sidebar, with five tabs: **Planning**, **Devices**, **Solar**, **History** and **Settings**.

![The planning tab](https://raw.githubusercontent.com/FireSon/ZenMaster/main/docs/planning.png)

## Header

| Tile | Shows |
|---|---|
| **P1** | Grid import (+, red) or export (-, green) now, in total and per phase (L1, L2, L3), each phase in its own colour |
| **Power** | What the batteries deliver (+) or take (-) now |
| **Solar** | Solar production now |
| **Costs** | What today cost so far, what it is expected to cost (booked plus the plan for the rest of today), and the savings |
| **Consumers** | What the managed consumers draw now |

Both signs read from the house: a plus is power coming into the house, from the grid on the P1 tile and from the batteries on the Power tile.

The round button top right switches the optimisation on or off. On, the battery mode follows the plan every quarter; off, the fleet goes back to its own behaviour.

## Planning chart

The chart shows the plan for the coming 48 hours per quarter:

- **Solar**, **Export**, **House load**, **Consumers** and **Grid import** as bars, in kW.
- **Buy price** and **Sell price** as lines, in EUR/kWh, with the current price marked. Where the day-ahead prices end, the line continues dashed on the [price model](https://github.com/FireSon/ZenMaster/wiki/Price-Model).
- **SoC** (state of charge) of the fleet as a dotted line, between its min and max.
- **Outside temperature** as a line, on the axis on the left in °C.

### Earlier days

With the arrows above the controls you step back through earlier days. The chart and the lanes then show what really happened that day, per quarter, from the Home Assistant recorder: solar, export, house load, consumers, grid import, the prices, the SoC of the fleet and every battery and consumer on its own, with the outside temperature from Open-Meteo. **Today** brings back the live plan.

> [!NOTE]
> The recorder keeps 5-minute values for about ten days; older days show hourly values. See [Recorder](https://github.com/FireSon/ZenMaster/wiki/Recorder).

## Controls

| Control | What it does |
|---|---|
| **Mode** | Off, manual, smart, smart charging, smart discharging, store solar, or individual, where every battery gets its own setpoint from the plan |
| **Manual** | The fleet setpoint in manual mode, in W |
| **Max grid** | The connection limit in kW. The plan keeps every phase under its third of it |
| **Correction** | A fixed offset on the setpoint, in W |

## History

The History tab shows per day the cost, the battery saving and the solar saving, see [Battery model](https://github.com/FireSon/ZenMaster/wiki/Battery-Model#cost-log).

## Device and consumer lanes

Under the chart each battery and each consumer has its own lane with its plan per quarter, or on an earlier day what it really did. Hover a bar to see its time and power. Each row shows its phase, its power now and, for a battery, its state of charge. A battery with its own panels shows their power under its net power. Hover a consumer's name to see its control buttons.

- **Add** opens the Add dialog.
- **All devices** toggles between all and only the online devices.
- **Pair** connects a new Zendure battery over Bluetooth.

## Adding devices

**Add** under the lanes opens the Add dialog, with a tab for consumers, devices and solar panels. On the left are the ones you already have; pick one to edit or remove it. On the right are the tiles of what you can add: pick a tile, fill in the form and press **Add**. Zendure devices are also found automatically, Anker devices over mDNS and Victron GX devices over SSDP; the other brands are added by hand.

![Adding a device](https://raw.githubusercontent.com/FireSon/ZenMaster/main/docs/add-devices.png)

## Languages

The panel and the settings are available in Dutch, English, German, French and Polish.
