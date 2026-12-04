<p align="center">
  <img src="docs/logo.png" alt="ZenMaster" width="200">
</p>

<h1 align="center">ZenMaster · <i>Energy mastered. Zen at home.</i></h1>

<p align="center">
  <a href="https://github.com/FireSon/ZenMaster"><img src="https://img.shields.io/badge/HACS-Custom-orange.svg?style=for-the-badge" alt="HACS"></a>
  <a href="https://github.com/FireSon/ZenMaster/releases"><img src="https://img.shields.io/github/v/release/FireSon/ZenMaster?style=for-the-badge" alt="Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/FireSon/ZenMaster.svg?style=for-the-badge" alt="License"></a>
  <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=zenmaster"><img src="https://img.shields.io/badge/dynamic/json?style=for-the-badge&logo=home-assistant&logoColor=ccc&label=usage&suffix=%20installs&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.zenmaster.total" alt="Installs"></a>
</p>

<p align="center">
  <img src="docs/planning.png" alt="The planning tab" width="900">
</p>

ZenMaster is a Home Assistant integration that plans and steers a home battery fleet, heat pumps and other large loads against the dynamic energy price, the solar forecast and the house's own load. Every quarter of an hour it solves a linear optimisation (LP, with the HiGHS solver) over the next 48 hours and sends each device its setpoint.

## Why ZenMaster

| | |
|---|---|
| 🧮 **A real optimum, not rules** | One linear program over 192 quarters plans the batteries, the space heating, the pool and the electric boiler together; appliances, the EV and the hot water heat pump are placed in the cheapest windows around it, within the same phase limits. [The planner](https://github.com/FireSon/ZenMaster/wiki/The-Planner) |
| 🔋 **Every battery on its own** | Capacity, power limits, own solar input, round-trip loss and wear per pack. A pack that worked more than the fleet average costs a little more, so the work is spread. [Battery model](https://github.com/FireSon/ZenMaster/wiki/Battery-Model) |
| 🏠 **A heat pump that knows your house** | A two-store thermal model of air and building mass, calibrated every week from a year of recorder history. Night setback only when it pays. [House model](https://github.com/FireSon/ZenMaster/wiki/House-Model) |
| ⚡ **Phase aware** | Every device is planned on its phase and every phase stays under its share of the connection. Phases are detected from the power jumps in the recorder. [Solar, base load and phases](https://github.com/FireSon/ZenMaster/wiki/Solar-Base-Load-and-Phases) |
| 📈 **48 hours, also past the day-ahead prices** | A price model fitted on the price history fills in the hours the day-ahead market has not published yet. [Price model](https://github.com/FireSon/ZenMaster/wiki/Price-Model) |
| 🔌 **Local and multi-brand** | Zendure, Deye, Marstek, Anker SOLIX and Sessy, steered over their local APIs, with discovery over MQTT, mDNS and Bluetooth. [Devices](https://github.com/FireSon/ZenMaster/wiki/Zendure) |

## How it works

```mermaid
flowchart LR
    P[Dynamic prices<br/>and price model] --> S
    F[Solar forecast<br/>Open-Meteo] --> S
    B[Base load<br/>per phase] --> S
    R[(Recorder history)] -->|calibrations| S
    S{{LP over 48 h<br/>every quarter hour}} --> D[Batteries]
    S --> H[Heat pump and boiler]
    S --> A[Appliances and EV]
    D -.->|power, SoC| R
    H -.-> R
    A -.-> R
```

Each quarter hour ZenMaster collects the prices, the solar forecast and the expected base load, solves one plan for all devices and sends the setpoints. Between two plans a real-time controller divides the fleet setpoint over the batteries and guards the phase limits. The models behind it calibrate themselves from the Home Assistant recorder. [Read more](https://github.com/FireSon/ZenMaster/wiki/The-Planner)

## What it controls

| Device | Brands and types | Status |
|---|---|---|
| 🔋 Batteries | Zendure SolarFlow 800, 1600, 2400, 4000, Hyper 2000, Hub 1200, 2000, AIO 2400, Ace 1500 | ✅ [Zendure](https://github.com/FireSon/ZenMaster/wiki/Zendure) |
| 🔋 Hybrid inverters | Deye three-phase hybrid (SG04LP3 / SG05LP3 family and HV models) | ✅ [Deye](https://github.com/FireSon/ZenMaster/wiki/Deye) |
| 🔋 Batteries | Marstek Venus, Anker SOLIX Solarbank, Sessy | 🧪 [Experimental brands](https://github.com/FireSon/ZenMaster/wiki/Experimental-Brands) |
| 🌡️ Space heating | Heat pump, steered by power, capacity, temperature or temperature difference | ✅ [House model](https://github.com/FireSon/ZenMaster/wiki/House-Model) |
| 🚿 Hot water | Hot water heat pump, electric boiler, pool heat pump | ✅ [Hot water tank](https://github.com/FireSon/ZenMaster/wiki/Hot-Water-Tank) |
| 🧺 Appliances | Dishwasher, washing machine, dryer, custom appliances | ✅ [Consumers](https://github.com/FireSon/ZenMaster/wiki/Consumers) |
| 🚗 EV charger | Off, solar, plan (target SoC before departure) or fast | ✅ [Appliances and EV](https://github.com/FireSon/ZenMaster/wiki/Appliances-and-EV) |
| 📊 Meters | The P1 meter you pick in the panel, the Zendure P1 and CT smart meters, the Deye grid meter | ✅ |

Prices come from Zonneplan, Tibber, Frank Energie, EnergyCharts or NextEnergy, or the wholesale price with the tariffs of a supplier in the Netherlands, Belgium, Germany, France or Austria.

## Quick start

[![Open your Home Assistant instance and open the ZenMaster repository inside HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=FireSon&repository=ZenMaster&category=integration)

1. Install **ZenMaster** through HACS and restart Home Assistant.
2. Add the integration **ZenMaster** under Settings, Devices and services.
3. Open the ZenMaster panel in the sidebar, set the P1 meter and the price provider, and add your devices with **Add**.

Manual installation and the first setup step by step: [Installation](https://github.com/FireSon/ZenMaster/wiki/Installation).

## Documentation

| Getting started | Devices | How it calculates |
|---|---|---|
| [Installation](https://github.com/FireSon/ZenMaster/wiki/Installation) | [Zendure](https://github.com/FireSon/ZenMaster/wiki/Zendure) | [The planner](https://github.com/FireSon/ZenMaster/wiki/The-Planner) |
| [The panel](https://github.com/FireSon/ZenMaster/wiki/The-Panel) | [Deye](https://github.com/FireSon/ZenMaster/wiki/Deye) | [Battery model](https://github.com/FireSon/ZenMaster/wiki/Battery-Model) |
| [FAQ](https://github.com/FireSon/ZenMaster/wiki/FAQ) | [Experimental brands](https://github.com/FireSon/ZenMaster/wiki/Experimental-Brands) | [House model](https://github.com/FireSon/ZenMaster/wiki/House-Model) |
| [Playground](https://github.com/FireSon/ZenMaster/wiki/Playground) | [Consumers](https://github.com/FireSon/ZenMaster/wiki/Consumers) | [Price model](https://github.com/FireSon/ZenMaster/wiki/Price-Model) |
| [Contributing and testing](https://github.com/FireSon/ZenMaster/wiki/Contributing-and-Testing) | | [Recorder](https://github.com/FireSon/ZenMaster/wiki/Recorder) |

## Support

If you find this project helpful and want to support its development, consider buying me a coffee!

[![Buy Me a Coffee](https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png)](https://www.buymeacoffee.com/fireson)

## Languages

The panel and the settings are available in Dutch, English, German, French and Polish.

## License

ZenMaster is licensed under the GNU General Public License v3.0. See [LICENSE](LICENSE).
