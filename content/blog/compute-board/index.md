---
title: "A stackable ESP32 compute board for low-power projects"
date: 2026-07-02T13:00:00-07:00
draft: false
tags: ["esp32", "pcb", "kicad", "low-power", "hardware", "iot", "open-source"]
categories: ["Projects"]
summary: "A four-layer ESP32 board with two power rails and an SD card slot. Other boards plug into it, so each project reuses the same low-power core."
keyDesign: "One core board, and a second board for each project"
---

Two projects in a row needed the same thing: a small computer that can run for months on a battery. For the first one, I ended up soldering that part by hand, and it took far longer than it should have.

So I designed it once, as a board that other boards plug into. The compute board has the microcontroller, the power supply and an SD card slot. Whatever is specific to a project goes on a second board stacked on top.

{{< figure src="full01.jpg" alt="The assembled compute board, front side, with the ESP32 module, three buttons, two white connectors and the holes for the stacking header" caption="The assembled board. The two rows of holes on the right are for the stacking header." href="full01.jpg" target="_blank" nozoom=true >}}

## One core board, and a second board for each project

The stacking works like PC/104, an industrial standard where boards plug on top of each other through a tall connector. There are two designs:

- [compute-board](https://github.com/jescarri/compute-board) is the core. It has an ESP32-WROOM-32E, two XC6220 voltage regulators, a TPS3839 and a microSD slot. The TPS3839 is a supervisor: it watches the supply voltage and resets the ESP32 if it drops too low.
- [baseboard](https://github.com/jescarri/baseboard) is the template for a board that stacks on top.

The [full schematic of the compute board](https://jescarri.github.io/compute-board/main/schematic/compute-board-schematic.pdf) is a PDF.

{{< figure src="board_top.png" alt="3D render of the top of the compute board, with the 40-pin stacking header along the top edge, the ESP32 on the left and the battery terminal on the right" caption="Top: the 40-pin header at the top edge carries power and signals to the next board." href="board_top.png" target="_blank" nozoom=true >}}

{{< figure src="board_bottom.png" alt="3D render of the bottom of the compute board, with the microSD slot and the pin names printed next to the header" caption="Bottom: the microSD slot, and a name for every pin." href="board_bottom.png" target="_blank" nozoom=true >}}

One of those two projects is a radar logger. It becomes a baseboard with a GPS module and an SD breakout. The next low-power idea becomes another baseboard, and the microcontroller and power sections stay as they are.

## The SD card costs nothing in deep sleep

The board keeps the two power rails from my [LoRa ESP32 board](/blog/lora-esp32-board/), a moisture sensor with a long-range radio. One always feeds the ESP32. The other only turns on when the ESP32 wakes up.

{{< figure src="power-schematic.png" alt="Schematic of the two XC6220 regulators: the Main PSU has its enable pin tied to the battery, and the enable pin of the Aux PSU is connected to the VCC_AUX_ENA signal" caption="The two regulators. The main one (right) is always on. The ESP32 turns the other one (left) on and off with the VCC_AUX_ENA signal." href="power-schematic.png" target="_blank" nozoom=true >}}

The SD card slot and everything stacked on top use the second rail, so they have no power at all during sleep. The slot's only other parts are resistors, so adding it doesn't change the deep sleep current.

## The e-ink display needed a low-power core

The first project was an e-ink display that reports soil moisture. It needed low power, but not the LoRa radio.

I reached for the LoRa board anyway, because it was the only low-power platform I had. But it didn't expose the ESP32's remaining GPIOs (general-purpose pins). I ended up hand-soldering a copy of its compute section onto a protoboard: the ESP32 microcontroller and its two voltage regulators.

Off-the-shelf boards weren't an option either. A NodeMCU or a generic ESP32 board will get you running in ten minutes. None of them get anywhere near my LoRa nodes in deep sleep, the mode where the ESP32 shuts down almost everything between readings.

My own design now runs 7 months on a single LiPo charge over Wi-Fi. With the latest firmware and [larger pull-up resistors](/blog/low_power_update/), my LoRa boards run for a year. I wasn't willing to trade that for convenience.

## The radar logger needed the same core

The second project records data from a Garmin Varia, a bicycle radar that detects approaching cars. It's still a proof of concept on a protoboard, but the requirements were clear:

1. Low power. It'll sit on a pole or at an intersection, logging vehicle speeds.
2. Save the data to an SD card.
3. Send the data over different channels. I want to experiment with LoRa, APRS (data over ham radio), LTE and others.
4. GPS, to tag readings with a location.

It was the same story: a low-power core with data logging, and room to bolt on whatever the current experiment needs.

## A mistake: no thermal reliefs

On a circuit board, the ground pins connect to a large area of copper. Normally each pin joins it through a few thin spokes, called thermal reliefs. They keep the copper from pulling the heat away while you solder.

I forgot to add them. Every ground pad connects straight into the copper, which takes the heat away faster than my iron can put it in. Hand-soldering it was miserable, especially the bigger ground pins.

For the boards I already have, the plan is to preheat them and then run my normal lead-free profile in my Controleo reflow oven. The design in the repo now has the thermal reliefs.

## Every change is checked and rendered automatically

Each pull request that touches the schematic, the PCB or the design rules starts a GitHub Actions workflow. It runs [KiBot](https://github.com/INTI-CMNB/KiBot), which automates KiCad, the program I use to design boards. The workflow does this:

1. Runs KiCad's two checks. ERC looks for electrical mistakes in the schematic, and DRC looks for layouts that can't be manufactured.
2. Exports the schematic and each PCB layer as PDF.
3. Renders the board in 3D and generates a STEP file, the format mechanical CAD programs use.
4. Publishes everything to the repo's GitHub Pages, in a folder for that pull request.
5. Posts a comment on the pull request with the error counts and links to the images.

I can see whether a change to a footprint or a trace looks right without cloning the repo or opening KiCad. Merging to `main` publishes the same files at a fixed address, which feeds the badges and pictures in the README.

## Thanks to my sponsor, PCBWay

[PCBWay](https://www.pcbway.com) sponsored this PCB build. They make and assemble PCBs, and also do CNC, 3D printing and injection molding. Their prices and turnaround times make hobby projects like this one feasible.

In July 2026 they're running a month-long campaign for their 12th anniversary, with around $435 in coupons and free premium purple and pink solder mask. The details are on their [anniversary page](https://www.pcbway.com/activity/anniversary12th.html).

My boards came out perfectly, as you can see in these pictures:

{{< figure src="pcb02.jpg" alt="Front of the bare green PCB, with empty pads for the ESP32, the buttons and the connectors" caption="Front, before assembly." href="pcb02.jpg" target="_blank" nozoom=true >}}

{{< figure src="pcb01.jpg" alt="Back of the bare green PCB, with the outline of the microSD slot and the pin names" caption="Back, before assembly." href="pcb01.jpg" target="_blank" nozoom=true >}}

{{< figure src="full02.jpg" alt="Back of the assembled board, with a card in the microSD slot" caption="Back, assembled, with an SD card in the slot." href="full02.jpg" target="_blank" nozoom=true >}}

## What's next

The radar logger will come off the protoboard and become a baseboard, with GPS, LoRa, APRS and the other channels. The compute board also needs firmware that knows its pins. [Writing it](/blog/compute-board-hal/) uncovered two more hardware bugs.
