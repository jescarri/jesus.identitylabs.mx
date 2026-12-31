+++
date = '2025-02-03T22:42:08-08:00'
draft = false
title = "Fixing deep sleep power usage on the ESP32 LoRa board"
summary = "My low-power LoRa board drew 60 to 70 mA in deep sleep. I was resetting the pin that turns off its second power rail. Holding it low cut that to about 700 µA."
keyDesign = "none: a debugging story about one firmware mistake"
+++

My low-power LoRa board was burning the battery real fast. I had estimated about 100 microamperes in deep sleep, and the profiler showed 60 to 70 milliamperes.

The cause was one line of my own firmware. It undid the command that switches off the radio and the sensors, right before going to sleep. The fix brought deep sleep down to about 700 microamperes.

![Home Assistant history graph of the node's battery voltage, falling from 4.19 V to 4.07 V between February 2 and February 3](battery_burn_rate.png "Battery voltage over less than two days")

The board is the soil moisture sensor from the [previous post](/blog/lora-esp32-board/).

## It wasn't the battery

I didn't expect much battery life from the first prototype, because I used breakout boards and inexpensive components from AliExpress. After confirming that the circuit worked, I sent the PCB for manufacturing, with genuine parts from LCSC and Mouser. The battery life was still far from my calculations.

I suspected the cheap LiPo batteries first, so I replaced them with original Sony 18650 cells from a reputable supplier. The charge still dropped from 100% to 86% in about 48 hours. Something wasn't right.

## A power rail stayed on during sleep

I connected my Nordic Power Profiler Kit II, an instrument that records how much current a circuit draws over time. In this trace, the average in the bottom left is the number that should have been near 100 microamperes:

![Power profiler trace before the fix, averaging 60.69 mA with peaks of 75 mA](https://github.com/jescarri/lora-node/blob/main/power-profile/sleep_before_gpio_hold.png?raw=true "Before the fix")

The board has two power rails. One feeds the ESP32 all the time. The other, V_AUX, feeds the radio and the sensors, and should be off during sleep. I measured it at 3 volts while the board slept.

V_AUX comes from an XC6220, an LDO (a small voltage regulator) with an enable pin called CE. A small note in its datasheet says: "The voltage output of the Series A/B becomes unstable when the CE pin is left floating." Floating means that nothing is driving the pin high or low.

{{< figure src="aux-rail-schematic.png" alt="Schematic of the V_AUX regulator, an XC6220, with its enable pin CE marked and connected to the VCC_AUX_ENA signal" caption="The regulator for V_AUX. VCC_AUX_ENA comes from GPIO13 and drives the enable pin, CE." href="aux-rail-schematic.png" target="_blank" nozoom=true >}}

The CE pin is connected to a GPIO, one of the ESP32's general-purpose pins. Under the oscilloscope, it was always high. The rail never switched off.

## My firmware turned the rail back on

The [code](https://github.com/jescarri/lora-node/blob/b964c58d307a0410fe1cc0311fdbbc63e602e620/src/main.cpp#L57-L59) sets the pin high at boot, and sets it low before going to sleep. But a few lines later, I [mistakenly reset the same GPIO](https://github.com/jescarri/lora-node/blob/98108ed68285c180558b520b54b7e0e91f35ea60/src/main.cpp#L171):

```cpp
digitalWrite(VCC_ENA_PIN, LOW);   // V_AUX off
...
gpio_reset_pin(GPIO_NUM_13);      // the same pin, released again
```

On the ESP32, `gpio_reset_pin()` stops driving the pin and turns on its internal pull-up, a weak resistor to the positive supply. That pulls the enable pin high again.

I also forgot a second step. A pin doesn't keep its level through deep sleep unless the firmware tells the ESP32 to hold it.

The [fix](https://github.com/jescarri/lora-node/pull/1) removes the reset and adds the hold:

```cpp
digitalWrite(VCC_ENA_PIN, LOW);
gpio_hold_en((gpio_num_t)VCC_ENA_PIN);   // freeze this pin
delay(100);
gpio_deep_sleep_hold_en();               // keep it frozen in deep sleep
```

## From 60 milliamperes to 700 microamperes

With the pin held low, deep sleep averaged 703.80 microamperes:

![Power profiler trace after the fix, averaging 703.80 µA in deep sleep with one 4 mA spike](https://github.com/jescarri/lora-node/blob/main/power-profile/sleep_after_gpio_hold.png?raw=true "After the fix")

I put that number into an [IoT battery life calculator](https://www.of-things.de/battery-life-calculator.php), with one 10-second wake every 12 hours and a 2,600 mAh battery. It estimates about 121 days:

![Battery life calculator result: 121 days and 3 hours, with 704 µA in sleep, 50 mA while awake and a 2,600 mAh battery](battery.png "The estimate after the fix")

That's a model, and 700 microamperes is still seven times what I had calculated at the start. A [later post](/blog/low_power_update/) gets it down to 27.
