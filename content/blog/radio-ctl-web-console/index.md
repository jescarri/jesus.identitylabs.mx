+++
date = '2026-11-15T09:00:00-07:00'
draft = false
title = "The RadioCTL web console"
tags = [ 'amateur-radio', 'ic-910', 'web-ui', 'svelte', 'aprs', 'satellites', 'repeaters', 'doppler' ]
categories = ['Projects']
series = ["The RadioCTL Project"]
summary = "A tour of RadioCTL, the web console for my Icom IC-910H: tuning, repeaters, satellite tracking with Doppler, and APRS packets that other stations hear."
keyDesign = "none: a tour, the design decisions are in the earlier posts of the series"
+++

I replaced the front panel of my Icom IC-910H with a web page. From a browser I can tune it, talk through it, follow a satellite and send data packets that other stations pick up.

One of those packets went out over my radio, was heard by a station I have never met, and ended up on a public map. This post is a tour of the page that sent it.

{{< figure src="radio-console.png" alt="The Radio page drawn as an IC-910H front panel, with amber VFO display, mode and band buttons, and physical-style knobs" caption="The Radio page. MAIN is on a local repeater, SUB on 435.583.06 MHz." href="radio-console.png" target="_blank" nozoom=true >}}

This is the last of eight posts about RadioCTL. The first explains [how I built it with Claude Code](/blog/radioctl-core/#how-i-worked-with-claude-code). The code is [on GitHub](https://github.com/jescarri/radio-ctl). The rest cover the parts:

1. [The core that talks to the radio](/blog/radioctl-core/)
2. [Audio in the browser, and the packet decoder](/blog/web-audio-direwolf/)
3. [Satellite tracking](/blog/web-satellite-tracking/)
4. [The transmit circuit](/blog/ptt-hardware-interface/)
5. [benchctl, the tool that runs my test bench](/blog/benchctl-bench-automation/)
6. [Testing the transmit circuit](/blog/ptt-circuit-validation/)
7. [The first packets on the air](/blog/radio-ctl-ptt-on-air/)

## The page follows the real radio

There is one tab per job: Radio, Repeaters, Satellites, Tracking, TNC and Settings. The audio controls stay at the top of all of them, so I can keep listening while I do something else.

The Radio page is drawn to match the front panel, and it's my favorite part of the project. When I turn the real dial, the numbers on the page move with it, because RadioCTL reads the radio back all the time. I still watch it do that with the radio next to the screen.

Here it is playing a repeater through the browser:

{{< youtube ttTYuVLs_y8 >}}

## Transmitting is off until I allow it

The PTT button (push-to-talk, the one that makes the radio transmit) is only on the pages where I operate: Radio, Tracking and TNC. It does nothing until I enable transmitting for that session.

If something gets stuck, a timer stops the radio after 180 seconds of voice or 30 seconds of data.

## The page works out repeater offsets

A repeater is a station, usually on high ground, that listens on one frequency and retransmits on another, so small radios reach further. To use one you need its output frequency, the offset to its input, and usually a tone that opens it.

{{< figure src="repeaters.png" alt="The Repeaters page with an add-a-repeater form and a saved repeater list" caption="A saved repeater: output 146.940 MHz, input 600 kHz lower, tone 88.5 Hz." href="repeaters.png" target="_blank" nozoom=true >}}

I type the output frequency and the page fills in the offset from the band plan. I pick the tone, give it a name and save it. After that, one click on Tune sets everything.

A CSV file can bring in a whole region at once. No more thumbing the dial and trying to remember which way the offset goes.

## Each satellite has its channels listed

Each satellite in my list has its channels, with the frequencies and modes for each direction.

{{< figure src="satellites.png" alt="The Satellites page showing a satellite database with AO-7 selected and its transponder details" caption="AO-7 has one two-way channel and two beacons." href="satellites.png" target="_blank" nozoom=true >}}

AO-7's two-way channel is a linear transponder: it relays a slice of spectrum 50 kHz wide. It listens between 432.125 and 432.175 MHz and repeats what it hears between 145.925 and 145.975 MHz, flipped over. The orbit data comes from CelesTrak on its own, and I can paste in a set for something newly launched.

*Set up radio* puts both receivers on the right frequencies. *Track* does that and follows the pass.

[Gpredict](https://github.com/csete/gpredict), a popular satellite tracker, works too. Point it at RadioCTL's `rigctld` port, 4532, as a duplex radio with the uplink on SUB and the downlink on MAIN. Don't run both trackers at once, or they fight over the dial.

## Following a pass

A satellite moves so fast that its frequency shifts as it passes. The Tracking page shows the correction for each direction, with a countdown to the next pass.

{{< figure src="tracking.png" alt="The Tracking page with a Doppler preview table, world map ground track, antenna gauge, polar sky plot, and upcoming passes" caption="The International Space Station, 29 minutes before it rises. It will peak at 58 degrees." href="tracking.png" target="_blank" nozoom=true >}}

In this shot the Space Station sends on 145.80000 MHz, and the radio will listen 3.345 kHz higher. The uplink moves down by almost the same amount.

The map shows where the satellite is and the area that can see it. The amber gauge says where to point the antenna, and the round plot shows the path across the sky. While it tracks, I can still turn either dial and the other side follows. The [satellite post](/blog/web-satellite-tracking/) explains how.

## Packets on a map

TNC stands for terminal node controller, the modem that turns packets into audio tones and back. Here it's a program, [Direwolf](https://github.com/wb2osz/direwolf), and this page runs it.

{{< figure src="tnc-map.png" alt="The TNC page with Direwolf running and a Leaflet map of decoded APRS stations" caption="Stations my radio heard around the Fraser Valley." href="tnc-map.png" target="_blank" nozoom=true >}}

Starting it also sets up the radio for APRS, the system hams use to share positions and short messages: 144.390 MHz, FM, on MAIN. SUB stays free to listen to something else.

The map shows each station it decodes, with how long ago it was heard and how many packets it sent. It only listens until I check "TNC may transmit", which is the guard rail I want on a transmitter driven by a web page.

Here is APRS running through RadioCTL:

{{< youtube UhKcDbK1C1k >}}

## Another station heard my packet

Decoding other people's packets proves that receiving works. The test for transmitting is whether somebody else hears me.

{{< figure src="aprs-fi.png" alt="aprs.fi showing the VA7RCV station near Langley BC with comment radioctl" caption="VA7RCV is my callsign, and radioctl is the comment I sent with the packet." href="aprs-fi.png" target="_blank" nozoom=true >}}

This is aprs.fi, a public site I have nothing to do with. It shows my station near Langley, BC, at 19:17:20 on November 22, with the path `[APZRCT via ARISS,qAR,VA7GFZ-1]`. The last part is the station that heard me and passed the packet to the internet.

The packet started in a browser. It went through Direwolf, the sound card and the transmit circuit, then over the air. It ended on a server I don't run, relayed by someone I have never met.
