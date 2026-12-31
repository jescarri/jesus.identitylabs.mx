---
title: "ComputeBoardHal: an ESP32 library for the compute board"
seoTitle: "ESP32 invalid header 0xffffffff and the GPIO12 strapping pin"
date: 2026-07-05T22:47:00-07:00
draft: false
tags: ["esp32", "hal", "firmware", "platformio", "low-power", "debugging", "ai", "hardware", "iot", "open-source"]
categories: ["Projects"]
summary: "My ESP32 board booted only sometimes. The cause was the config button: a resistor and a capacitor on GPIO12, a pin the chip reads to pick its flash voltage."
keyDesign: "I can test the library's logic on a laptop"
---

My new compute board booted only some of the time.

I had sat down to write firmware for the [compute board](/blog/compute-board/), a low-power ESP32 board that other boards stack on. I did most of it with an AI coding agent driving the keyboard. The session produced a small library, and I can test its logic on a laptop with no board attached. It also exposed two hardware bugs.

Both bugs were in the circuit of one push button. A resistor and a capacitor, the usual parts for reading a button, were making the ESP32 use the wrong voltage for its memory.

{{< figure src="featured.png" alt="3D render of the compute board, top view, with the CONF button, resistor R8 and capacitor C7 in the bottom right corner" caption="The CONF button is at the bottom right, next to R8 and C7. Both parts had to come off." href="featured.png" target="_blank" nozoom=true >}}

## How I worked with the AI agent

I designed the board. The agent, Claude, did most of the typing: it traced the [schematic](https://github.com/jescarri/compute-board/blob/b336f07/compute-board.kicad_sch), wrote the boilerplate and kept the tests passing. It was also quick to form a theory from a boot log and check it against the datasheet.

I had the board on the bench, and I corrected the agent when a theory didn't match the real hardware.

## I can test the library's logic on a laptop

The result is a HAL (hardware abstraction layer), a library that knows the board so the application doesn't have to. It has two parts:

- **The decisions** are plain C++ with no hardware calls: which pins to disconnect, what a button reading means, how to prepare for sleep.
- **The driver** is a thin layer that carries out those decisions on the chip.

A wrong decision can stop the board from booting, so the decisions have unit tests. This one checks that the library never disconnects GPIO0, the pin that chooses between running the program and waiting for a new one:

```cpp
void test_plan_never_hiz_boot_pin(void) {
    // GPIO0 must keep its pull-up for the boot strap, so registering it must NOT
    // promote it to Hi-Z; it stays a reset pin (never isolated by the driver).
    const int regs[] = {kPinBoot};
    SleepPlan plan   = SleepPlan::build(regs, 1);
    TEST_ASSERT_FALSE(plan.hasHiZ(kPinBoot));
    TEST_ASSERT_TRUE(plan.hasReset(kPinBoot));
}
```

The tests run on every push, with no board attached and no simulated hardware.

## What the library does for you

It handles four things:

- **Pin names:** every pin has a name in one header file, so there are no magic numbers in your sketch.
- **Power rail:** `begin()` turns on the second rail, which feeds the peripherals, and `enableAuxRail()` and `disableAuxRail()` control it afterwards.
- **Config button:** `isConfigAsserted()` returns true while the button is pressed.
- **Deep sleep:** one call disconnects the pins, turns the rail off, powers down the parts of the chip that aren't needed, and sleeps. You can choose to keep the RTC memory, which survives sleep.

A complete program looks like this:

```cpp
#include <ComputeBoardHal.h>

static cbhal::ComputeBoardHal board;

void setup() {
  board.begin();                     // rail up, config pin ready
  board.registerPins({25, 26, 27});  // your peripheral pins

  if (board.isConfigAsserted()) {
    // button held at boot: run your config flow
    return;
  }

  // read sensors, transmit, whatever the app does...

  board.deepSleepSeconds(60);        // pins disconnected, rail off, sleep
}

void loop() {}
```

The code is on GitHub: [compute-board-hal](https://github.com/jescarri/compute-board-hal).

## The agent read the schematic for me

Firmware needs to know what each pin of the microcontroller connects to. Working that out usually means following lines on a schematic, one pin at a time.

The agent read the [design file](https://github.com/jescarri/compute-board/blob/b336f07/compute-board.kicad_sch) from KiCad, the program I used to draw the board. It extracted the netlist, which is the list of every connection, and traced each one back to the ESP32. These are the pins that matter in this post:

| Pin | Connected to |
|---|---|
| GPIO13 | Turns the second power rail on and off |
| GPIO12 | The config button |
| GPIO15 | The LED |

It mapped the buses and the header pins too. That saved me an hour of squinting at a schematic PDF.

The second power rail, `VCC_AUX`, feeds the peripherals. It's only on while the ESP32 is awake, so they take no power in deep sleep.

## Bug one: a resistor picked the wrong voltage

With the first firmware on the board, this appeared in the serial console at power-up:

```
rst:0x1 (POWERON_RESET)
invalid header: 0xffffffff
invalid header: 0xffffffff
...
rst:0x10 (RTCWDT_RTC_RESET)
```

The ESP32 tried to read its program from flash memory seven times and got garbage. Then the watchdog, a timer that restarts the chip when it gets stuck, stepped in.

After that it sometimes booted. Intermittent bugs are the worst kind.

The config button is on GPIO12, and that pin has a second job. It's a strapping pin: the ESP32 reads it for an instant at reset to configure itself. GPIO12 selects the voltage for the flash memory:

| GPIO12 at reset | Flash voltage |
|---|---|
| Low | 3.3 V |
| High | 1.8 V |

My flash is a 3.3 V part. The button circuit had a 10 kΩ pull-up (R8), a resistor that keeps the pin high until somebody presses the button. So on every reset, that resistor was asking for 1.8 V.

{{< figure src="config-button-schematic.png" alt="Schematic of the config button: R8, 10 kilohms, pulls CONFIG_ENA up to VCC_AUX, and C7, 1 microfarad, connects it to ground next to the button" caption="The button circuit with the two bugs marked. CONFIG_ENA is GPIO12, R8 is the pull-up, and C7 is the capacitor from bug two." href="config-button-schematic.png" target="_blank" nozoom=true >}}

The fix was to remove it. The ESP32 has its own pull-down on GPIO12, active during reset, that selects 3.3 V. The button still needs a pull-up to be readable, so the firmware turns on the one inside the chip after the ESP32 has booted.

Cold boots were clean after that.

## Bug two: a capacitor kept its charge after a reset

Warm resets, where the board restarts without losing power, still failed now and then. The log showed the same invalid header and the same watchdog.

This one took longer to see. The button also had a [debounce capacitor, C7](config-button-schematic.png), which smooths out the electrical noise of a button press. A capacitor stores charge, and that was the problem:

1. While the board runs, the internal pull-up holds GPIO12 high and charges the capacitor to 3.3 V.
2. On a warm reset, the power stays on and the capacitor keeps its charge.
3. For a few milliseconds, GPIO12 still reads high, and the ESP32 selects 1.8 V.
4. The boot fails until the weak internal pull-down drains the capacitor.

I removed the capacitor too. The button is clean enough without it, and the firmware can filter the noise if it ever needs to. After that, every boot worked the first time, with no invalid headers.

Waking from deep sleep is also a reset, so the firmware protects that case as well. Before sleeping, it drives GPIO12 low and holds it there.

## Bug three: I used the wrong GPIO functions

For a while, the second power rail would not turn on at all. GPIO13 measured low even though the code set it high.

I had used the low-level functions from ESP-IDF, the chip maker's own framework. GPIO13 is an RTC pad, a pin that is also wired to the part of the chip that stays on during sleep. Those functions did not reliably take it high.

The agent found the answer by comparing the code with my LoRa node firmware. That one drives the same pin with Arduino's plain `pinMode` and `digitalWrite`, and has run for a year. I switched to those, and the rail came up.

## Where the agent was wrong

It was confidently wrong more than once. It spent a while blaming a misbehaving LED on the 3.3 V rail being too low. Then I pointed out that the same LED runs fine on my LoRa board.

I treated it like a sharp junior engineer who has read every datasheet but has never held the board. It searched the documents quickly, and I checked its theories on the real hardware.

One number is still missing here: how much current the board takes in deep sleep. The [next post](/blog/compute-board-deepsleep/) measures it, and it was too high.
