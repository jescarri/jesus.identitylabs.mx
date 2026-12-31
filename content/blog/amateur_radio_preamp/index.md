---
title: "Minikits 70 cm preamp: assembly, gain and weatherproofing"
date: 2025-08-14T23:00:00-07:00
draft: false
tags: ["UHF", "70cm", "LNA", "preamp", "Minikits", "antennas.us", "QFH", "turnstile", "station-build"]
categories: ["Radio Projects"]
summary: "I built the Minikits 70 cm preamp and measured 19.7 dB of gain at 433 MHz. Then two days of rain got into the enclosure and it stopped working."
keyDesign: "none: a report on assembling and measuring a kit"
repo: "none: a commercial kit, there is no code or design of mine"
---

I built the [Minikits 70 cm preamp](https://www.minikits.com.au/eme237) to boost weak signals before they reach my radio. On the bench it measured 19.7 dB of gain at 433 MHz, about 90 times the power. Then two days of rain got into my enclosure, and it stopped working.

It came back to life once it dried out. The amplifier was fine, but my weatherproofing wasn't.

{{< figure src="antenna_install.jpg" alt="Two black cylindrical antennas mounted on a rooftop railing, with a white plastic box wired to the smaller one" caption="The preamp is in the white box, next to the antenna it amplifies." href="antenna_install.jpg" target="_blank" nozoom=true >}}

A preamp, or LNA (low-noise amplifier), boosts a weak signal while adding as little noise of its own as possible. It works best close to the antenna, before the cable to the radio has weakened the signal. This one covers the 70 cm band, the ham radio frequencies around 430 MHz.

## The kit was easy to build

I had a great time soldering it. Assembly was straightforward, and the documentation was clear and simple.

{{< figure src="pcb_build1.jpg" alt="The blue Minikits EME237 circuit board partway through assembly, with the first resistors soldered" caption="Partway through: the resistors are on, the amplifier chips aren't." href="pcb_build1.jpg" target="_blank" nozoom=true >}}

## It measured 19.7 dB at 433 MHz

I tested it with a Siglent SVA-1032X spectrum analyzer and its tracking generator. The generator sends out a signal that sweeps across a range of frequencies, and the analyzer measures what comes back. Put an amplifier in between, and the difference is its gain.

{{< figure src="test_bench.jpg" alt="The preamp board on a blue bench mat, cabled to the Siglent spectrum analyzer on the shelf above" caption="The preamp under test, with the analyzer on the shelf." href="test_bench.jpg" target="_blank" nozoom=true >}}

- **Signal path:** `TG OUT → LNA IN → (−20 dB internal attenuator) → RF IN`
- **Generator level:** −20 dBm, a hundredth of a milliwatt
- **Power:** clean DC from a bench supply
- **Sweep:** 35 to 835 MHz in the screenshots below

In this screenshot, compare the flat line with the hump at 433 MHz. The flat line is the baseline, and the hump is the amplified signal:

{{< figure src="gain.png" alt="Analyzer screenshot with markers at 433 MHz: −22.02 dBm on the baseline and −2.35 dBm on the amplified trace" caption="Marker 1 is the baseline, marker 2 the amplified signal." href="gain.png" target="_blank" nozoom=true >}}

The markers read −22.02 dBm and −2.35 dBm. The difference is 19.67 dB, in line with the Minikits specs.

The second screenshot marks where the hump meets the baseline, at about 282 and 519 MHz. Between those points the preamp adds gain, with the 70 cm band near the top of the hump. Outside them the two traces overlap. That matters because strong signals on other frequencies can overload a receiver.

{{< figure src="bandwidth_measurement.png" alt="Analyzer screenshot with markers at 281.5 MHz and 519.4 MHz, where the amplified trace returns to the baseline" caption="The markers show where the gain ends on each side." href="bandwidth_measurement.png" target="_blank" nozoom=true >}}

## The antenna is a compromise

I'm using an [antennas.us 2 m / 70 cm QFH kit](https://www.antennas.us/store/p/396-UC-AMSAT-KITP-2-m-/-70-cm-Passive-Amateur-Satellite-Antenna-Kit.html). A QFH (quadrifilar helix) is a satellite antenna made of twisted loops that sees most of the sky without having to be aimed.

I have mixed feelings about it for this job, and about the "Money Back Guarantee". It works with the preamp in line, but I suspect a homemade turnstile (two crossed dipoles) would do better. Looks matter at home, though. The QFH is tidy and keeps the neighborhood happy.

This is the antenna and preamp during a pass of the International Space Station:

{{< youtube u3c8jUWJXho >}}

## Two days of rain got inside the box

British Columbia gave me two rainy days in a row, and water worked its way into the enclosure. The preamp stopped working. I took it down expecting burned chips, but once it dried out it worked again, with no permanent damage.

{{< figure src="enclosure_beta1.jpg" alt="Inside the first enclosure: the preamp board, with its two connectors passing through holes in the plastic wall" caption="The first enclosure, where the moisture got in." href="enclosure_beta1.jpg" target="_blank" nozoom=true >}}

{{< figure src="enclosure_2_beta1.jpg" alt="The revised enclosure from outside, with two black cables leaving through grey plastic cable glands" caption="The revised enclosure, before I resealed it." href="enclosure_2_beta1.jpg" target="_blank" nozoom=true >}}

## What I'm changing

- Add pigtails (short cables) of LMR-240 coax to the antenna and to the preamp's RF output.
- Move the board into the enclosure that comes with the kit.
- Add a Faraday cage, a grounded metal shield, to reduce the noise.
