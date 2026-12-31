+++
date = '2026-11-19T09:00:00-07:00'
draft = false
title = "Audio and PTT interface for the Icom IC-910H"
tags = ['Amateur Radio', 'IC-910H', 'FTDI', 'PTT', 'Electronics', 'APRS', 'RadioCTL']
categories = ['Projects', 'Ham Radio']
series = ["The RadioCTL Project"]
summary = "Keying an Icom IC-910H over CI-V sent a carrier with no audio. The fix is a two-transistor PTT gate that stays off through crashes, boots and unplugged cables."
keyDesign = "A gate that needs one line on and the other off"
+++

RadioCTL could switch my Icom IC-910H to transmit, and the log looked perfect every time. My handheld radio, listening on the same frequency, heard a carrier and nothing else. The radio was transmitting silence.

The IC-910H chooses which audio to send by how you tell it to transmit. My software was using a way that ignores the sound card.

The fix is a circuit with two transistors. Most of its design is about when it must not transmit: at boot, after a crash, or when another program opens the serial port.

{{< figure src="full-schematic.png" alt="Full audio and PTT interface schematic for the Icom IC-910H: DATA MAIN and SUB jacks, the transmit audio divider, the two squelch-reader transistors, and the PTT keying gate" caption="The whole interface: the radio's two data jacks at the top, squelch readers in the middle, the transmit gate at the bottom." href="full-schematic.png" target="_blank" nozoom=true >}}

This is the fourth post about RadioCTL, my browser-based controller for the IC-910H. Earlier posts cover [the core](/blog/radioctl-core/), [the web audio](/blog/web-audio-direwolf/) and [satellite tracking](/blog/web-satellite-tracking/). The first one also explains [how I built it with Claude Code](/blog/radioctl-core/#how-i-worked-with-claude-code). The KiCad files are [on GitHub](https://github.com/jescarri/radio-ctl/tree/master/schematics/audio-interface).

## The radio transmitted silence

PTT (push-to-talk) is what switches a radio from receiving to transmitting. Hams call that keying the radio.

RadioCTL already controls the radio over CI-V, Icom's serial protocol, which has a command for it: `1C 00 01` to transmit, `1C 00 00` to stop. No extra wires. That was the plan.

I tested it with APRS, a system hams use to send short data packets as audio tones. I sent packets to my own handheld:

```
tx: granted owner=tnc kind=tnc
tx: released ... keyed_for=0.96s
```

The radio switched to transmit and back cleanly every time. The handheld heard a carrier with no tones on it.

I spent a while convinced it was a level problem. The checks said otherwise:

| Check | Result |
|---|---|
| Audio leaving RadioCTL | Full scale, −3 dBFS rms |
| Sound card mixer | 0 dB, no attenuation |
| Scope at the radio's audio input | About 100 mV rms, as the radio wants |
| Direwolf, listening to the leakage on its other channel | Decoded my own packets |

Everything up to the radio worked. The explanation that fits is that the IC-910H picks its audio source from how it was switched to transmit:

| How you key it | What it transmits |
|---|---|
| Front microphone button | The microphone |
| SEND line on the accessory socket | The accessory audio input |
| PTT pin on the data jack | The data jack's audio input |
| CI-V command | Behaves like the microphone button |

A [later post](/blog/radio-ctl-ptt-on-air/) confirms the data jack row on the air.

With the CI-V command, the radio listens to a microphone nobody is using. APRS goes out as silence on a shared channel, which is about the rudest thing you can do on 144.390.

I also asked another AI assistant while I was debugging this. It told me that "the IC-910H does not support PTT via CI-V." That is wrong. It does, but it sends the wrong audio. I believed what I measured on the radio.

## A gate that needs one line on and the other off

To send the sound card's audio, I have to connect [pin 3 of the radio's data jack](audio-schematic.png) to ground. One transistor can do that. The difficult part is deciding what controls the transistor.

My CI-V cable has an FTDI FT232R chip, which turns USB into serial. It has two spare outputs, RTS and DTR. They were meant for modems, and programs still switch them without asking. Opening the port in the usual way asserts both, and closing it releases both.

If RTS alone keyed the radio, any program that opened the port would transmit. On my computer that includes ModemManager, which probes serial ports looking for modems. Direwolf's interface guide calls plain RTS "NOT a very good approach" for this reason.

Accidents move both lines together. For a program to turn RTS on and leave DTR off, someone has to set it up that way on purpose. So the gate keys only on that combination.

{{< figure src="ptt-schematic.png" alt="The RTS-AND-NOT-DTR PTT keying gate" caption="The gate as first built. C2 is 1 µF here, and 4.7 µF in the final version above." href="ptt-schematic.png" target="_blank" nozoom=true >}}

These outputs are active-low, so "asserted" means 0 V and "released" means 5 V. The two transistors split the work:

- **Q3 makes the decision.** It takes its power from DTR and conducts only when DTR is high and RTS is low.
- **Q4 does the switching.** When Q3 turns on, Q4 connects the radio's PTT pin to ground.

Because Q3 is powered from DTR, an unplugged cable leaves the gate with no supply, and it can't key.

The small parts cover the edge cases:

- R10 and R12 hold the transistors off when nothing drives them.
- D1 protects Q3 when RTS is high and DTR is low. That puts 5 V backward across a junction rated for 5 V. Any silicon diode works there.
- C1 keeps out radio interference, since this sits next to a 100 W transmitter.
- C2 absorbs short glitches on RTS. It mattered more than I expected.

This table is what the circuit promises:

| State | RTS | DTR | Transmits? |
|---|---|---|---|
| Cable unplugged | 0 V | 0 V | No, there's no supply |
| Port closed, boot, after a reboot | High | High | No |
| A program opens the port | Low | Low | No |
| RadioCTL keys the radio | Low | High | **Yes** |
| RadioCTL crashes or is killed while transmitting | High | High | No, it stops |

The crash row works because Linux closes the port of a dead program, and closing it releases both lines.

The FT232R can also be configured to invert these outputs, which would flip the whole table. A read-only script checked the chip's settings before I trusted any of this. Neither line was inverted.

## If the software hangs

The gate can't detect a program that is alive but stuck with the line on. Timers cover that case:

- RadioCTL's [transmit arbiter](/blog/web-audio-direwolf/#voice-and-data-share-one-transmitter) stops after 500 ms without word from the browser, and after 30 seconds of data or 180 seconds of voice.
- The radio's own time-out timer is set to 3 minutes on the front panel. It works even if the computer doesn't.

## One stereo sound card covers both receivers

The IC-910H has two receivers, MAIN and SUB, each with its own data jack on the back. MAIN can also transmit.

I wanted the two on separate channels. That way Direwolf, the program that decodes data packets, can tell me which receiver heard one. This rules out any USB dongle with a mono input.

I chose the Behringer UCA202 (the UCA222 is the same hardware in another color). Linux supports it with nothing to install, and the numbers fit:

| | Radio or requirement | UCA202 |
|---|---|---|
| Receive level | 100 to 300 mV rms | Accepts up to 1.26 V rms |
| MAIN and SUB kept apart | Two channels | −77 dB crosstalk at 1 kHz |

Receive audio needs no parts at all. Each jack connects straight to one input of the card.

## Two resistors limit the transmit audio

Transmit audio needs one precaution. The radio expects about 100 mV rms, and the sound card can put out more than ten times that. R1 and R2 (10 kΩ and 1 kΩ) divide the card's output by 11.

{{< figure src="audio-schematic.png" alt="Schematic of the MAIN data jack: the sound card output goes through R1 to pin 1 of the jack, and R2 connects that pin to ground" caption="R1 and R2, between the sound card output (J3) and the MAIN data jack (J1)." href="audio-schematic.png" target="_blank" nozoom=true >}}

With the software at full volume, the radio gets 115 mV rms at most. The finished cable measured 108 mV on the bench. That is close to the level the radio wants, and below the point where it cancels the transmission.

No software bug can overdrive the radio. I like limits that are built into the hardware.

The two transistors in the middle of the [full schematic](full-schematic.png), Q1 and Q2, tell the computer whether each receiver is hearing a signal. This post doesn't cover them.

## Every row of the table needs a test

I had to measure every row of the gate's table, including the rows where nothing should happen. A circuit that transmits by accident interferes with everyone on the band.

The first build failed. With [C2](ptt-schematic.png) at 1 µF, a 1 ms glitch on RTS keyed the transmitter. You only find that by creating the glitch and watching the output on a scope.

Doing that by hand means setting up each state, triggering the scope, taking a screenshot, writing it down and starting again. So first I built [a tool to drive the bench from the command line](/blog/benchctl-bench-automation/). Then I used it to [test this circuit](/blog/ptt-circuit-validation/).
