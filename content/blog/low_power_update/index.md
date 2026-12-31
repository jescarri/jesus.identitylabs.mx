---
title: "Pull-ups, GPIO and deep sleep current on the LoRa node"
date: 2025-08-13T23:00:00-07:00
draft: false
tags: ["LoRa", "low-power", "ESP32", "IoT", "power-optimization", "firmware"]
categories: ["Projects"]
summary: "Larger pull-up resistors and disconnecting the radio's pins in firmware cut an ESP32 LoRa node's deep sleep current from 314 µA to 27 µA."
keyDesign: "The firmware advice found the leak"
---

My soil moisture sensors have been running since February 5, 2025, on v1.0.0 of my own board and firmware. They wake every four hours, send a reading over LoRa (a long-range, low-power radio), and go back to sleep. They've been steady so far.

I wanted them to use less power. After changing some resistors and fixing how the firmware puts its pins to sleep, a node now averages 27.4 µA in deep sleep. The ones in the field take 314 µA, and it was 703 µA after [my first fix](/blog/fixing_deep_sleep/).

{{< figure src="SENSOR_STATUS.png" alt="Grafana dashboard for one node from February to August 2025: soil moisture, battery voltage falling from about 4.2 V to 3.6 V, battery percentage and run time" caption="Six months of one node. The moisture jumps when the plant gets watered." href="SENSOR_STATUS.png" target="_blank" nozoom=true >}}

{{< figure src="home_assistant_panel.png" alt="Home Assistant panel with water level gauges for three plants, and the battery level, voltage, run time and sleep time of each node" caption="The same data in Home Assistant, for three nodes." href="home_assistant_panel.png" target="_blank" nozoom=true >}}

## I asked ChatGPT to review my design

The board and the firmware are mine. For this round, I shared the [schematic](https://github.com/jescarri/lora-node/blob/main/esp32-board/esp32-board.kicad_sch) and the code with ChatGPT (o3) to see what it would suggest. I made the changes and measured the results.

## The hardware advice didn't fit the board

The first suggestions weren't usable. ChatGPT proposed two changes:

- Swap the voltage regulator for another from the same family. That one had an incompatible output voltage.
- Add termination resistors or buffers to the lines between the ESP32 and the radio. That would have required a substantial redesign of the board.

The exercise did prompt a simple test on my side. A pull-up is a resistor that holds a signal high when nothing else is driving it. Whenever something pulls that signal low, current flows through the resistor and is wasted.

I changed all the pull-ups from 10 kΩ to 100 kΩ, except the ones on the I²C bus. Ten times the resistance means a tenth of the wasted current. The static current dropped noticeably. Even so, the node still drew tens of milliamperes awake and hundreds of microamperes in deep sleep.

## The firmware advice found the leak

On a second pass, the analysis was more helpful. It pointed to current leaking through the GPIOs (the ESP32's general-purpose pins) that connect to the radio.

The radio and the sensors have their own [power rail, V_AUX](/blog/fixing_deep_sleep/aux-rail-schematic.png), which is off during sleep. If an ESP32 pin still pushes current into a chip with no power, that current is wasted.

I changed the firmware to do this:

1. Before sleep, set every pin that goes to the radio or a sensor to high impedance. That makes it an input with no pull resistors, so it's electrically disconnected.
2. Keep V_AUX off during deep sleep. This was already in place.
3. On wake, restore each pin's direction, pull resistor and function.

The changes are in [this pull request](https://github.com/jescarri/lora-node/pull/7).

## The measurements

All of these are averages from a Nordic Power Profiler Kit II:

| | After the first fix | v1.0.0, in the field | Now |
|---|---|---|---|
| Awake | 31.06 mA | 14.85 mA | Not measured again |
| Deep sleep | 703.80 µA | 313.98 µA | 27.44 µA |

The awake current had already halved in v1.0.0, which runs the processor at a lower clock speed. Its traces are [in the repo](https://github.com/jescarri/lora-node/tree/main/power-profile/v1.0.0). This round was about sleep.

### Awake

{{< figure src="ACTIVE_MODE_BEFORE_CHANGES.png" alt="Power profiler trace of one wake cycle after the first fix, averaging 31.06 mA with a 304.58 mA peak" caption="After the first fix: 31.06 mA on average." href="ACTIVE_MODE_BEFORE_CHANGES.png" target="_blank" nozoom=true >}}

{{< figure src="ACTIVE_MODE_AFTER_CHANGES.png" alt="Power profiler trace of one wake cycle on v1.0.0, averaging 14.85 mA with a 254.46 mA peak" caption="v1.0.0: 14.85 mA on average. The long flat part is much lower." href="ACTIVE_MODE_AFTER_CHANGES.png" target="_blank" nozoom=true >}}

### Deep sleep

{{< figure src="SLEEP_MODE_BEFORE_CHANGES.png" alt="Power profiler trace of deep sleep after the first fix, averaging 703.80 µA" caption="After the first fix: 703.80 µA on average." href="SLEEP_MODE_BEFORE_CHANGES.png" target="_blank" nozoom=true >}}

{{< figure src="SLEEP_MODE_AFTER_CHANGES.jpg" alt="Power profiler trace of deep sleep after the changes, averaging 27.44 µA with a 28.22 µA peak" caption="Now: 27.44 µA on average, and never above 28.22 µA in this trace." href="SLEEP_MODE_AFTER_CHANGES.jpg" target="_blank" nozoom=true >}}

## The estimated battery life is seven to eight years

An [IoT battery life calculator](https://www.of-things.de/battery-life-calculator.php) estimates about 2,970 days, or 8.1 years, on a 2,600 mAh battery:

{{< figure src="IOT_BATTERY_LIFE.png" alt="Battery life calculator result: 2,970 days, with 6 seconds awake at 14.85 mA, 14,400 seconds asleep at 23 µA and a 2,600 mAh battery" href="IOT_BATTERY_LIFE.png" target="_blank" nozoom=true >}}

I entered 23 µA for sleep. With the 27.44 µA from the trace, the same formula gives about 7 years. Temperature, battery aging and radio conditions will change the number too, so treat it as an estimate.

## What's next

I'm letting the v1.0.0 sensors run their batteries down before I touch them. After that, I'll swap their pull-ups and install the latest firmware. It includes these fixes and remote firmware updates, which will get their own post once all the nodes are running it.
