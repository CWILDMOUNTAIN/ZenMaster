# FAQ

<details>
<summary><b>Earlier days in the panel only show hourly values</b></summary>

The recorder keeps 5-minute values for about ten days. For older days the panel falls back to the hourly statistics, spread over the four quarters. See [Recorder](https://github.com/FireSon/ZenMaster/wiki/Recorder).
</details>

<details>
<summary><b>ZenMaster cannot start its Zendure broker</b></summary>

Another broker, most likely the EMQX add-on, already holds port 8883. Stop that broker, or enter it in the Zendure settings. See [Zendure](https://github.com/FireSon/ZenMaster/wiki/Zendure).
</details>

<details>
<summary><b>A new Zendure device only reports and is not steered</b></summary>

A device that connects to the own broker from an address ZenMaster does not know is a newcomer: it only reports until you let the fleet steer it. See [Zendure](https://github.com/FireSon/ZenMaster/wiki/Zendure).
</details>

<details>
<summary><b>My Deye, Marstek, Victron or other battery is not steered</b></summary>

For Deye, Marstek and Victron, control is opt-in per device: switch on **Allow control**. Without it the device only reports.
</details>

<details>
<summary><b>The Deye readings drop out, or the time-of-use programs change by themselves</b></summary>

A logger stick on Modbus TCP serves one client at a time: stop other local readers. The Deye cloud's automatic control (such as Deye Copilot) rewrites the time-of-use programs: switch it off. See [Deye](https://github.com/FireSon/ZenMaster/wiki/Deye).
</details>

<details>
<summary><b>My Deye is ignored with a notification</b></summary>

Only the three-phase hybrid families are supported. A Deye from another family (single-phase, string, micro) is left alone. See [Deye](https://github.com/FireSon/ZenMaster/wiki/Deye).
</details>

<details>
<summary><b>An appliance on a plug does not start in its window</b></summary>

With the switch type **Plug**, the appliance has to resume by itself after a power cut. If it does not, use another switch type. See [Consumers](https://github.com/FireSon/ZenMaster/wiki/Consumers).
</details>

<details>
<summary><b>The models need time before they are good</b></summary>

The base load, the solar calibration, the house model and the appliance cycles are learned from the recorder history. With little history they are rough. See [Recorder](https://github.com/FireSon/ZenMaster/wiki/Recorder) for what each model reads.
</details>

Something else? Open an [issue](https://github.com/FireSon/ZenMaster/issues).
