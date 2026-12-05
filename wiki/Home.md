<p align="center">
  <img src="https://raw.githubusercontent.com/FireSon/ZenMaster/main/docs/logo.png" alt="ZenMaster" width="140">
</p>

<p align="center"><b><i>Energy mastered. Zen at home.</i></b></p>

# Welcome to the ZenMaster wiki

ZenMaster is a Home Assistant integration that plans and steers a home battery fleet, heat pumps and other large loads against the dynamic energy price, the solar forecast and the house's own load. Every quarter of an hour it solves a linear optimisation (LP, with the HiGHS solver) over the next 48 hours and sends each device its setpoint.

The [README](https://github.com/FireSon/ZenMaster#readme) gives the overview. This wiki explains the details: how to set things up, what each device does, and how ZenMaster calculates.

## Getting started

| Page | What you find there |
|---|---|
| [Installation](https://github.com/FireSon/ZenMaster/wiki/Installation) | HACS or by hand, and the first setup |
| [The panel](https://github.com/FireSon/ZenMaster/wiki/The-Panel) | The tabs, the header tiles, the planning chart, the lanes and the controls |
| [FAQ](https://github.com/FireSon/ZenMaster/wiki/FAQ) | Known limits and what to do when something does not work |

## Devices

| Page | What you find there |
|---|---|
| [Zendure](https://github.com/FireSon/ZenMaster/wiki/Zendure) | Supported models, the connection routes and the own MQTT broker |
| [Deye](https://github.com/FireSon/ZenMaster/wiki/Deye) | Three-phase hybrid inverters through the logger stick |
| [Victron](https://github.com/FireSon/ZenMaster/wiki/Victron) | Single-phase Multiplus systems through the Modbus TCP of the GX |
| [Experimental brands](https://github.com/FireSon/ZenMaster/wiki/Experimental-Brands) | Marstek, Anker SOLIX, Sessy and Victron |
| [Consumers](https://github.com/FireSon/ZenMaster/wiki/Consumers) | Heat pumps, boilers, the pool, appliances, the EV charger and the appliance switch types |

## How it calculates

| Page | What you find there |
|---|---|
| [The planner](https://github.com/FireSon/ZenMaster/wiki/The-Planner) | The linear program over 48 hours: variables, balance, phase limits, objective |
| [Battery model](https://github.com/FireSon/ZenMaster/wiki/Battery-Model) | Losses, wear, end value, calibration and savings |
| [Real-time control](https://github.com/FireSon/ZenMaster/wiki/Real-Time-Control) | How the fleet setpoint is divided between two plans |
| [House model](https://github.com/FireSon/ZenMaster/wiki/House-Model) | The thermal model of the house, the COP and the weekly calibration |
| [Hot water tank](https://github.com/FireSon/ZenMaster/wiki/Hot-Water-Tank) | The tank model, tapping and legionella |
| [Price model](https://github.com/FireSon/ZenMaster/wiki/Price-Model) | Price providers, tariffs and the prices beyond the day-ahead market |
| [Solar, base load and phases](https://github.com/FireSon/ZenMaster/wiki/Solar-Base-Load-and-Phases) | Solar calibration, base load per phase and phase detection |
| [Appliances and EV](https://github.com/FireSon/ZenMaster/wiki/Appliances-and-EV) | Cycle learning, placement and EV charging |
| [Recorder](https://github.com/FireSon/ZenMaster/wiki/Recorder) | What ZenMaster reads from the recorder, how often, and how it keeps that light |

## More

- [Playground](https://github.com/FireSon/ZenMaster/wiki/Playground)
- [Contributing and testing](https://github.com/FireSon/ZenMaster/wiki/Contributing-and-Testing)
- [Roadmap](https://github.com/FireSon/ZenMaster/blob/main/ROADMAP.md)
