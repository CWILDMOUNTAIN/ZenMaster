# Roadmap

Planned features, with the issue they come from.

## Planned

- **Calibration on a sunny day** ([#68](https://github.com/FireSon/ZenMaster/issues/68)). A battery starts a calibration by itself after 30 days without reaching 100 % SoC, and reaching 100 % resets that count. ZenMaster raises `soc_max` to 100 % and charges the battery full on a day with enough solar, before those 30 days have passed.
