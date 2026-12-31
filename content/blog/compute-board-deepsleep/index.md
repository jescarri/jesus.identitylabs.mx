---
title: "ESP32 deep sleep: GPIO configuration and measurements"
date: 2026-07-07T23:45:00-07:00
draft: false
tags: ["esp32", "low-power", "deep-sleep", "firmware", "hardware", "gpio", "rtc", "power-profiler", "hal", "iot"]
categories: ["Projects"]
summary: "My ESP32 board took 86.76 µA in deep sleep. A status LED was wasting 38 µA of it. Three firmware fixes brought it down to 20.74 µA with no board changes."
keyDesign: "The firmware makes a plan before it sleeps"
---

My [compute board](/blog/compute-board/) ([design files](https://github.com/jescarri/compute-board)) spends almost all of its life asleep. It wakes for a few seconds, uses Wi-Fi, and goes back to sleep. How long the battery lasts depends almost entirely on the current it takes while asleep.

It was taking 86.76 microamperes. The largest part of the waste was a status LED that kept glowing, very dimly, while the board slept. After three fixes in the firmware, the board takes 20.74 microamperes.

This is one full wake cycle on a Nordic Power Profiler Kit II, which records current over time. The board boots, joins Wi-Fi, makes one HTTPS request and goes back to sleep:

{{< figure src="ppk-no-led-fix.png" alt="Power profiler trace of one wake cycle lasting about three seconds, with peaks of 354 mA, followed by a flat line in deep sleep" href="ppk-no-led-fix.png" target="_blank" nozoom=true caption="One wake cycle. The 354 mA peaks are the radio, and are unavoidable. The flat line on the right is deep sleep. At this scale it looks like zero." >}}

Zoom into that flat line, and it isn't zero:

{{< figure src="ppk-no-led-fix-deep-sleep.png" alt="Power profiler trace of deep sleep before the fixes, averaging 86.76 µA" href="ppk-no-led-fix-deep-sleep.png" target="_blank" nozoom=true caption="Deep sleep before the fixes: 86.76 µA on average." >}}

The ESP32-WROOM-32E module on this board should take 5 to 10 µA in deep sleep, so something was wasting current all day. These are the fixes, in order:

| Fix | Deep sleep current |
|---|---|
| Starting point | 86.76 µA |
| Drive the LED pin low | 48.67 µA |
| Disconnect the unused pins | 31.08 µA |
| Isolate the RTC pins | 20.74 µA |

## The firmware makes a plan before it sleeps

The ESP32 has about 40 pins, and each one needs the right treatment on every sleep. Doing that by hand leads to bugs like the glowing LED. So [the board's HAL](/blog/compute-board-hal/), the library that hides the hardware details from the application, splits the work in two:

- **The decision:** plain code with no hardware calls builds a sleep plan, a list of pins and what to do with each.
- **The action:** a thin driver follows the plan and calls the ESP32 functions.

The plan is only data, so the rules can be tested on a laptop with no board attached:

```cpp
enum class PinAction : std::uint8_t {
    HiZHold,        // set input + float + disable pulls + latch through sleep
    Reset           // gpio_reset_pin (used for strapping / always-on pins)
};

struct PinOp {
    int gpio;
    PinAction action;
};
```

The next sections explain where the rules came from.

## The status LED stayed on during sleep

A GPIO is one of the ESP32's general-purpose pins. Current flows out of it in two situations: when the pin is driving something, or when its internal pull-up is on. A pull-up is a weak resistor between the pin and the 3.3 V supply.

The status LED is powered directly by a pin, GPIO15:

{{< figure src="led-schematic.png" alt="Schematic of the status LED: the LED1 signal goes through the LED and a 1 kilohm resistor to ground" caption="The LED1 signal is GPIO15. Current flows from the pin, through the LED and a 1 kΩ resistor, to ground." href="led-schematic.png" target="_blank" nozoom=true >}}

The board turns off the power to its peripherals before sleeping, but this LED doesn't use that supply. It kept glowing in deep sleep, so the current had to be coming from the pin.

The first version of the HAL called `gpio_reset_pin()` on GPIO15 before sleep. That sounds like turning the pin off. The ESP-IDF documentation says what it does: "select GPIO function, enable pull-up, disable input and output". The pull-up, about 45 kΩ, was feeding the LED for as long as the board slept.

The fix was to drive GPIO15 low, so there is no voltage across the LED. That took the board from 86.76 µA to 48.67 µA. About 38 µA had been going to an LED that was supposed to be off.

GPIO15 is also a strapping pin, one that the ESP32 reads at reset to configure itself. Holding it low is safe: it only silences the boot messages on the next reset.

## Unused pins go to high impedance

Pins that aren't driving anything need a different treatment. High impedance, or Hi-Z, means that the pin is an input with both of its internal pull resistors off. Nothing inside the chip drives it, so there's no path for the current.

Several header pins had been left floating, with no defined state. Setting every unused pin to Hi-Z took the board from 48.67 µA to 31.08 µA. Most of that came from four of them: GPIO4, 14, 32 and 33.

## Pins lose their settings in deep sleep

Setting a pin correctly isn't enough. Deep sleep powers down the part of the chip that holds the setting, so the pin can let go at the moment it matters.

The ESP32 has a hold function for this. The sequence for any pin that must keep its level is:

1. Set the level.
2. Freeze the pin with `gpio_hold_en()`.
3. Keep it frozen during sleep with `gpio_deep_sleep_hold_en()`.
4. On the next boot, release it with `gpio_deep_sleep_hold_dis()` and `gpio_hold_dis()`.

The most important one is GPIO13. It controls the [voltage regulator for `VCC_AUX`](/blog/compute-board/power-schematic.png), the supply for the SD card, the sensors and every other peripheral. Low means off. If the pin lets go, it drifts back high and all of them power up while the board sleeps.

I know because it happened on my [LoRa node](/blog/fixing_deep_sleep/). I reset the pin before sleep, forgot the hold, and the supply stayed at 3 V all night. So the HAL drives GPIO13 low and holds it. The LED and the config button's pin get the same treatment.

## RTC pins kept leaking: the last 10 µA

The board was at 31.08 µA, still too high, and the pins were already in Hi-Z.

Most pins stop taking current in deep sleep, because their part of the chip loses power. Others are RTC pads: they are also wired to the RTC domain, the small part of the chip that stays on to run the wake-up timer. Those pins keep their pull resistors active during sleep.

GPIO4, 14, 32 and 33 are RTC pads. Even after I disabled their pulls, some internal pull stayed on and kept leaking.

The right tool is `rtc_gpio_isolate()`. For one RTC pad, it disables the input, the output and both pulls, and then holds that state. Espressif, who makes the ESP32, recommends the same call for GPIO12 on its WROVER modules.

Isolating the RTC pads took the board from 31.08 µA to 20.74 µA:

{{< figure src="ppk-deep-sleep-fixed.png" alt="Power profiler trace of deep sleep after the fixes, averaging 20.74 µA" href="ppk-deep-sleep-fixed.png" target="_blank" nozoom=true caption="Deep sleep after the three fixes: 20.74 µA on average." >}}

There's one trap. The hold survives the reset when the board wakes up. If you forget to release it, every later `pinMode()`, `Wire.begin()` or `SPI.begin()` on that pin silently does nothing. The peripheral works on the first boot and is dead after the first sleep.

So the HAL calls `rtc_gpio_hold_dis()` on every RTC pad in `begin()`, before anything else touches them.

## What happens to each pin

The three fixes became rules in the sleep plan. This is what happens to each pin:

| Pins | In deep sleep |
|---|---|
| I²C and SPI pins, on `VCC_AUX` | Hi-Z and held |
| Pins the application registers | Hi-Z and held |
| Any Hi-Z pin that is an RTC pad | `rtc_gpio_isolate()` instead, released on wake |
| GPIO13 (supply), GPIO12 (config button), GPIO15 (LED) | Driven low and held |
| GPIO0, GPIO2, and the input-only pins 34 to 39 | `gpio_reset_pin()` |

The last row has two exceptions to "isolate everything":

- **GPIO0** decides at every reset whether the ESP32 runs its program or waits for a new one. On this board, only the internal pull-up keeps it on the right side. If GPIO0 floated, the board could wake up in download mode, so the HAL never isolates it, even if the application asks.
- **GPIO34 to 39** have no output driver and no pull resistors. There's nothing to isolate and nothing to leak.

## Using it

The application registers the pins it uses, does its work and sleeps:

```cpp
#include <ComputeBoardHal.h>

static cbhal::ComputeBoardHal board;

void setup() {
    board.begin();                       // release last sleep's holds, bring up VCC_AUX

    // Pins this app drives -> forced to Hi-Z (and isolated, if RTC-capable) at sleep.
    board.registerPins({4, 14, 16, 17, 25, 26, 27, 32, 33});

    if (board.isConfigAsserted()) return;   // config button held: stay awake

    // ... read sensors / hit the network while VCC_AUX is up ...

    board.deepSleepSeconds(600);         // plan the pins, collapse the rail, sleep 10 min
}

void loop() {}
```

The repo has a complete example that joins Wi-Fi, makes one HTTPS request and sleeps. It takes the Wi-Fi credentials when you compile, so they never end up in the source code:

```bash
make upload-deep-sleep-example WIFI_SSID=MyNet WIFI_PASS=secret PORT=/dev/ttyUSB0
```

### When a pin must not float

Some pins have to keep a level during sleep, for example to keep an external load off or to hold a chip in reset. Don't register those. Apart from the pins in the table, the HAL only touches what you register, so you can drive and hold the pin yourself:

```cpp
// GPIO25 must stay LOW through sleep, not float. Don't register it; drive + latch it.
pinMode(25, OUTPUT);
digitalWrite(25, LOW);
gpio_hold_en(GPIO_NUM_25);      // deepSleep()'s deep-sleep hold keeps it latched
board.deepSleepSeconds(600);   // begin() releases the hold on the next boot
```

This doesn't work on GPIO34 to 39, because they have no output driver.

## Where the remaining 21 µA goes

About 5 µA is the ESP32 module itself. The rest is the two parts that never turn off: the [XC6220 regulator](/blog/compute-board/power-schematic.png) that feeds the ESP32, and the TPS3839 supervisor that watches the supply voltage.

A smaller regulator could save a few microamperes. But the XC6220 also has to deliver the 350 mA Wi-Fi peaks without letting the voltage drop, so I'm keeping it.

The same rules apply to any low-power ESP32 design:

- Give every pin a defined state before sleep: Hi-Z if it's unused, driven if it needs a level.
- Hold anything that must survive sleep, and release it on wake.
- Isolate the RTC pads, and release them on the next boot.
- Know your strapping pins. A wrong level on one can stop the board from booting.

The HAL, its tests and a [longer guide to `rtc_gpio_isolate()`](https://github.com/jescarri/compute-board-hal/blob/main/docs/DEEP_SLEEP.md) are in the [compute-board-hal repo](https://github.com/jescarri/compute-board-hal).
