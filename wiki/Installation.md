# Installation

## Through HACS (recommended)

[![Open your Home Assistant instance and open the ZenMaster repository inside HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=FireSon&repository=ZenMaster&category=integration)

1. Open HACS in Home Assistant and search for **ZenMaster**. Not listed yet? Add `https://github.com/FireSon/ZenMaster` under the three dots, **Custom repositories**, with the type **Integration**.
2. Install **ZenMaster** and restart Home Assistant.
3. Add the integration **ZenMaster** under Settings, Devices and services.
4. Open the ZenMaster panel in the sidebar, set the P1 meter and the dynamic price provider, and add your devices, consumers and solar panels with **Add**.

## By hand

1. Copy `custom_components/zenmaster` into the `custom_components` folder of your Home Assistant configuration.
2. Restart Home Assistant and continue with step 3 above.

## Requirements

> [!IMPORTANT]
> ZenMaster needs the Home Assistant recorder. The base load, the solar calibration, the house model, the appliance cycles and the phase detection are all learned from its history. See [Recorder](https://github.com/FireSon/ZenMaster/wiki/Recorder).

ZenMaster uses `paho-mqtt`, `bleak-retry-connector`, `highspy`, `numpy` and `pymodbus`, which Home Assistant installs from the manifest.

## First setup

1. **P1 meter and price provider.** Set them on the **Settings** tab of the panel. The price options are described on [Price model](https://github.com/FireSon/ZenMaster/wiki/Price-Model).
2. **Devices.** Zendure devices are found automatically, Anker devices over mDNS and Victron GX devices over SSDP; the other brands are added by hand with **Add**. See [Zendure](https://github.com/FireSon/ZenMaster/wiki/Zendure), [Deye](https://github.com/FireSon/ZenMaster/wiki/Deye) and [Experimental brands](https://github.com/FireSon/ZenMaster/wiki/Experimental-Brands).
3. **Solar panels and consumers.** Add them in the same dialog. See [Consumers](https://github.com/FireSon/ZenMaster/wiki/Consumers).
4. **Switch the optimisation on** with the round button top right in the panel. See [The panel](https://github.com/FireSon/ZenMaster/wiki/The-Panel).

![Adding a device](https://raw.githubusercontent.com/FireSon/ZenMaster/main/docs/add-devices.png)
