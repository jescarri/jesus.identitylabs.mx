+++
date = '2025-02-01T23:19:25-08:00'
draft = false
title = "Low-power ESP32 LoRa board for soil moisture sensing"
summary = "I designed a low-power ESP32 LoRa board that measures soil moisture and reports to Home Assistant. Includes the PCB, setup, calibration and enclosure."
keyDesign = "Two power rails, so the radio and sensors can be switched off"
+++

We have a few plants at home, and because we are always busy and running around, we sometimes forget to water them. In summer, the trees outside need water too. Some municipalities here in BC prohibit automated irrigation systems. My strata (the owners' association) still requires us to keep the trees and grass in good condition.

I needed something to remind me when it was time to water. What better excuse could I find to start an almost year-long project to develop a low-power ESP32 board with LoRa?

The result is a battery-powered board that measures soil moisture, sends the reading by radio, and shows it in Home Assistant. The PCB design, firmware and enclosure files are [on GitHub](https://github.com/jescarri/lora-node).

![The assembled sensor node: the board wired up in a yellow 3D printed holder that slides into a red tube](https://github.com/jescarri/lora-node/blob/main/images/final-assembley/board-holder-front.jpg?raw=true "The finished node")

## Why I didn't buy one

There are plenty of ready-made boards that combine an ESP32 (a cheap microcontroller with Wi-Fi) and LoRa (a long-range, low-power radio). None of them had good battery life. Most importantly, buying them is not as fun as building a low-power board from scratch.

## Two power rails, so the radio and sensors can be switched off

The node spends most of its life in deep sleep, a mode where the ESP32 shuts down almost everything except a timer. That only saves the battery if the parts around the ESP32 are off too.

So the board has two power rails. Each is fed by its own LDO, a small voltage regulator, set to 3.0 V:

| Rail | Powers | In deep sleep |
|---|---|---|
| 1 | The ESP32 | On |
| 2 | The radio and the sensors | Off |

These are the main parts on the 4-layer PCB ([schematic](https://github.com/jescarri/lora-node/blob/main/esp32-board/esp32-board.kicad_sch)):

| Part | Job |
|---|---|
| ESP-WROOM-32D | Microcontroller |
| RFM95W | LoRa radio |
| Two XC6220B301MR-G | One LDO for each rail |
| MAX17048 | Fuel gauge: reports how much charge is left in the LiPo battery |
| WS2812B | Status LED |

![3D render of the front of the board, with the ESP32 on the left, the LoRa radio on the right and three buttons: RESET, PROGRAM and WEB_CONF](https://raw.githubusercontent.com/jescarri/lora-node/refs/heads/main/images/board/3d-model-front.png "Board front")

![3D render of the back of the board, with the pin names printed next to the two headers](https://github.com/jescarri/lora-node/blob/main/images/board/3d-model-back.png?raw=true "Board back")

It's a general-purpose board. For this project, I connected a capacitive soil moisture sensor to it.

## What the LED means

The LED stays off unless it has something to say:

- **Red:** the node has no valid configuration, or it's in configuration mode.
- **Green:** the node joined the network after being configured.
- **Orange:** the node failed to join the network.

## The firmware remembers its session while it sleeps

The node talks to [The Things Network](https://www.thethingsnetwork.org/) (TTN), a public LoRaWAN network. LoRaWAN is the protocol that runs on top of LoRa radios. It keeps a session with the network, and the node needs to save that session before it sleeps.

The deep sleep code is based on [Andreas Spiess's LoRa mailbox](https://github.com/SensorsIot/MailboxNotifier/tree/main). That project saves the state of LMIC, the LoRaWAN library, to EEPROM. I used the ESP32's [Preferences library](https://docs.espressif.com/projects/arduino-esp32/en/latest/tutorials/preferences.html) instead.

Readings are packed with CayenneLPP, a compact format for sensor data. I used the [ElectronicCats implementation](https://github.com/ElectronicCats/CayenneLPP) because it supports extra data fields.

The firmware is a proof of concept with a lot of debug code. It has been running for about 3 months without any issue. This is still on my list:

1. Add downlink (messages from the network to the node), to make it join Wi-Fi and update its own firmware.
2. Investigate how to verify firmware cryptographically.
3. Reorganize the code. The Wi-Fi menu and configuration are a mess.
4. Remove the debug code.
5. Standardize the LED colors.

## Set up The Things Network

1. Create an application.
2. Add the payload decoder from [ElectronicCats/CayenneLPP](https://github.com/ElectronicCats/CayenneLPP).
3. Create a device. Use LoRaWAN Specification 1.0.3 and RP001 Regional Parameters 1.0.3 revision A.

## Configure the node

1. Build the firmware and upload it to the board. The board enters configuration mode and creates a Wi-Fi access point named `lora-node`.
2. Connect to that access point.
3. Open `192.168.4.1` in your browser. You should see this menu:

   ![The WiFiManager page for lora-node, with Setup and Restart buttons](https://github.com/jescarri/lora-node/blob/main/images/setup/WifiManager.png?raw=true "The configuration menu")

4. Enter the node's parameters: the TTN identifiers and key, the calibration values, and the sleep time in hours. The next section covers the calibration values.

   ![The settings form, with fields for AppEUI, DevEUI, APP Key, calibration air value, calibration water value and sleep time in hours](https://github.com/jescarri/lora-node/blob/main/images/setup/TTN_settings.png?raw=true "TTN and calibration settings")

5. Save. The LED turns green when the node joins the network, or orange if it can't.

## Calibrate the soil sensor

The sensor returns a raw number, so the firmware needs to know what dry and wet look like. Do this once the node has joined your TTN application.

1. Hold the dry sensor in the air.
2. Reset the board.
3. Write down the raw sensor reading. It appears in the serial console and in TTN.
4. Submerge the soil sensor in water.
5. Reset the board again.
6. Write down the new raw reading.
7. Hold down the WEB_CONF button and reset the board, without letting go of WEB_CONF. The board enters configuration mode and the `lora-node` access point appears.
8. Connect to it and open `192.168.4.1` in your browser.
9. Enter the air and water values from steps 3 and 6.

## Show the readings in Home Assistant

[Home Assistant](https://www.home-assistant.io/) is an open-source home automation server. It receives the readings over MQTT, a lightweight messaging protocol, so you need an MQTT bridge between TTN and your local MQTT server. There's plenty of information online on how to set one up.

The repo's `node-red` folder has a flow for Node-RED, a visual tool for connecting services. It announces each node to Home Assistant, and you can use it as a starting point. It also has a Telegram bot that tells you when a node has not been seen in 24 hours.

![Node-RED flow: messages go through an AutoDiscovery function to Home Assistant, and a watchdog sends Telegram notifications](https://github.com/jescarri/lora-node/blob/main/images/home-assistant/mqtt-auto-discovery.png?raw=true "The Node-RED flow")

The node then shows up as a device, with its battery level, voltage and soil moisture:

![Home Assistant device page for a node, listing battery 100%, soil moisture 96%, sleep time 43,200 s and voltage 4.19 V](https://github.com/jescarri/lora-node/blob/main/images/home-assistant/mqtt-device.png?raw=true "The node as an MQTT device")

And this is the panel that tells me whether to water:

![Home Assistant dashboard with a water level gauge at 96% and graphs of water level and battery voltage](https://github.com/jescarri/lora-node/blob/main/images/home-assistant/dashboard.png?raw=true "The plant dashboard")

## Print the enclosure

The `enclosure` folder has the STL files. The board holder fits a PVC pipe with an internal diameter of 2.5 inches. For indoor use, there's also a pipe you can print.

![3D model of the board holder, a half-open cylinder with slots and mounting clips](https://github.com/jescarri/lora-node/blob/main/images/3dmodel/board-mount-front.png?raw=true "The board holder")

The battery and the antenna go on the back of the holder:

![Back of the assembled holder, with the battery compartment and a small antenna next to it](https://github.com/jescarri/lora-node/blob/main/images/final-assembley/board-holder-back.jpg?raw=true "The back of the finished node")

Battery life was the reason to design my own board, and the first measurements were far from what I had calculated. The [next post](/blog/fixing_deep_sleep/) is about finding out why.
