+++
date = '2026-11-20T09:00:00-07:00'
draft = false
title = 'The Web Interface, Part 2: Satellite Tracking with Doppler'
tags = ['amateur-radio', 'satellites', 'sgp4', 'doppler', 'go', 'svelte', 'orbital-mechanics']
categories = ['projects']
series = ['The RadioCTL Project']
summary = "How RadioCTL steers an Icom IC-910H through a satellite pass: orbit prediction in Go, Doppler correction every second, and a tracker that follows the dial."
keyDesign = "The tracker updates every second and follows the dial"
+++

An amateur radio satellite in low orbit crosses my sky in ten or twelve minutes. Its frequency drifts the whole time, and I have to correct two of them at once, one for listening and one for transmitting. Doing that by hand is stressful.

RadioCTL now does it for me. I pick a satellite in the browser, and my Icom IC-910H follows it across the sky. If I turn the dial in the middle of a pass, the software works out where I meant to be and carries on from there.

{{< figure src="tracking.png" alt="The Tracking page: Doppler preview table, world map ground track, antenna gauge, polar sky plot and upcoming passes" caption="The Tracking page, 29 minutes before a pass of the International Space Station." href="tracking.png" target="_blank" nozoom=true >}}

This is the third post about RadioCTL, my browser-based controller for the IC-910H. The [core post](/blog/radioctl-core/) covers how it talks to the radio, and [how I built it with Claude Code](/blog/radioctl-core/#how-i-worked-with-claude-code). [Part 1 of the web interface](/blog/web-audio-direwolf/) covers the audio. The code is [on GitHub](https://github.com/jescarri/radio-ctl).

## Why the frequency moves

Doppler shift is why a siren sounds higher as it comes toward you and lower as it leaves. Radio does the same, and satellites are fast. On the 70 cm band (around 435 MHz), the signal can move about 10 kHz up and 10 kHz down over one pass.

The two directions need opposite corrections while the satellite approaches:

- **Downlink**, what I hear, arrives higher than it was sent. The receiver has to tune up.
- **Uplink**, what I transmit, would also arrive higher. The transmitter has to tune down, so the satellite hears the frequency it expects.

The [screenshot](tracking.png) shows both. The Space Station sends on 145.80000 MHz, and the radio will listen on 145.80335 as the station rises. The uplink goes the other way, from 145.20000 to 145.19667.

The size of the correction depends on one number, the range rate: how fast the distance between me and the satellite is changing. Most of the software exists to get that number right.

## The tracker updates every second and follows the dial

While tracking, this loop runs every second:

1. Compute where the satellite is and how fast it's approaching.
2. Read both frequencies back from the radio.
3. If I moved a dial, remove the Doppler from my new frequency and continue from there.
4. Correct the downlink and the uplink, and send them if they moved enough to matter.

Step 3 suits linear transponders. These satellites relay a whole slice of spectrum, and you pick your own spot in it. Turn either dial and the other one follows. On an inverting transponder it follows in the opposite direction, because the satellite flips the slice over.

FM satellites have a single channel. I can move the downlink there by up to 20 kHz, in case the satellite has drifted. If something else changes the uplink, another program is probably steering the radio, so tracking pauses and leaves it alone.

Two minutes before the satellite rises, the radio is already tuned for that moment, so I catch the first words of the pass.

The tracker only changes frequencies and applies the satellite's settings at the start. It never switches the radio to transmit. In read-only mode it computes and shows everything and sends nothing, which is a safe way to learn what it would do.

## From orbit data to dial position

Step 1 of that loop needs to know where the satellite is. Follow the data down this diagram, from the two outside sources to the radio and the browser.

{{< figure src="doppler-pipeline.svg" alt="Data flow from TLE and catalog sources through SGP4 propagation and the Doppler tracker to the radio and the browser" caption="Outside data is copied locally, turned into positions, then into frequencies." >}}

Two public sources feed it:

- [CelesTrak](https://celestrak.org) publishes the orbits as TLEs (two-line element sets): two 69-character lines that describe an orbit at one moment. RadioCTL fetches the `amateur` group every twelve hours.
- [SatNOGS DB](https://db.satnogs.org) lists what each satellite transmits, with frequencies and modes. RadioCTL refreshes it weekly.

Both are stored locally, so prediction and tracking work with the network unplugged. The places where I use this radio don't always have a connection.

TLEs go stale. A week-old set can put a low satellite a degree or two off, which is enough to miss a weak signal. If CelesTrak is slow to list a new launch, I can paste a TLE from anywhere into the page.

{{< figure src="satellites.png" alt="The Satellites page: the satellite database with AO-7 selected and its transponder details" caption="AO-7 and its channels. Paste TLE is next to the date of the current orbit data." href="satellites.png" target="_blank" nozoom=true >}}

## The library had the wrong range rate

SGP4 is the standard model for turning a TLE and a time into a position. It includes drag and the uneven pull of the Earth, which both matter in a low orbit. RadioCTL uses it through [`akhenakh/sgp4`](https://github.com/akhenakh/sgp4), a Go library.

If you use that library too, version 1.0.1 has two traps:

- **The range rate is wrong.** The Earth turns, so the ground station is moving too. The library scales that motion by the wrong constant. RadioCTL computes its own range rate from the satellite's velocity and the turning Earth.
- **It expects UTC.** The library reads the clock fields as they are. Give it local time, and the whole sky rotates by your timezone offset.

The results are tested against Vallado's SGP4 code, the usual reference. They agree within 0.02° in direction, 2 m/s in range rate, and 2 seconds in rise and set times. At 435 MHz, 2 m/s is an error of about 3 Hz.

SGP4 stops being accurate for high orbits. If an orbit takes 225 minutes or more, RadioCTL refuses to predict it. I would rather get an error than point the radio at the wrong sky.

## Finding the next pass

A pass has three moments: AOS (acquisition of signal, when the satellite rises), TCA (time of closest approach, the highest point) and LOS (loss of signal, when it sets).

The search works in two stages. First it moves through time in 20-second steps until the satellite crosses the horizon. Then it narrows that crossing down to a tenth of a second. Between AOS and LOS, it searches for the highest point.

If a pass has already started, the search steps backward to find when the satellite rose. Results are kept until the station moves or the orbit data changes, so refreshing the page doesn't recompute a day of passes.

## Hearing my own signal come back

In satellite mode, the IC-910H transmits on one receiver band (SUB) while it listens on the other (MAIN). That makes it possible to hear your own voice return from the satellite as you talk, which tells you that you're getting through.

The browser gets MAIN and SUB as separate audio tracks for this reason. The SAT button plays the downlink and mutes the other. It switches itself on when tracking starts.

## What the page shows

The round chart in the [first screenshot](tracking.png) is the sky seen from my station. The outer ring is the horizon, the center is straight up, and north is at the top. The line runs from green (rise) to red (set), so one look tells me if a pass is worth chasing.

The map shows the satellite's path over the ground and the area that can see it. The table at the top shows each frequency as the satellite uses it and as the radio is tuned. When I'm not tracking, the same table is a preview, so I can check the numbers first.

The server sends a new status every second and the page draws what it receives. The radio is read back each time, so changes from the browser, the front panel and the tracker all show up.

The tracker leaves one job undone: switching the radio to transmit, with my audio on the air. That needed a new circuit, which is the subject of [the next post](/blog/ptt-hardware-interface/).
