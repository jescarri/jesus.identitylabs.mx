+++
date = '2026-11-22T09:00:00-07:00'
draft = false
title = "RadioCTL: web and rigctld control for the Icom IC-910H"
tags = ['Amateur Radio', 'Golang', 'Icom', 'CI-V', 'Hamlib', 'Reverse Engineering', 'CAT']
categories = ['Projects', 'Ham Radio']
series = ["The RadioCTL Project"]
summary = "A Go service that puts my Icom IC-910H in the browser, follows Hamlib's rigctld byte for byte, and won't transmit unless I allow it."
keyDesign = "One engine between the apps and the radio"
+++

My Icom IC-910H is a great radio with a tired front panel. The display is dim, and the settings I change most are buried under too many button presses. I wanted to keep the radio and replace the panel with a web page.

[RadioCTL](https://github.com/jescarri/radio-ctl) is the result. It's a single Go program that talks to the radio over a serial cable and shows it in a browser. My existing radio software keeps working. While testing it against Hamlib, the standard tool for this job, I found that Hamlib changes one of my radio's settings on every mode switch.

{{< figure src="radio-console.png" alt="The RadioCTL web console, drawn like the IC-910H front panel, with both frequencies in amber digits, mode buttons, knobs and tuning dials" caption="The finished console. Turn the dial on the real radio and this one follows." href="radio-console.png" target="_blank" nozoom=true >}}

This is the first of eight posts about the project. It covers the core: how RadioCTL talks to the radio, how I checked it, and how I kept it from transmitting by accident.

## How I worked with Claude Code

I built RadioCTL with Claude Code, partly to find out how far an AI assistant could take a real hardware and software project. I set the goals and three rules for the core:

- Never transmit unless I allow it, and enforce that in two independent places.
- Match the standard tool byte for byte, so existing programs keep working.
- Prove the match by running both side by side and comparing every message.

Claude Code did the detailed design and wrote the code. I checked the results on the bench and on the air.

## Why I replaced the standard tool

Most programs that control ham radios can use [Hamlib](https://hamlib.github.io/), an open-source library that supports hundreds of radios. Its network service, `rigctld`, sits between the radio and programs like Gpredict, which tracks satellites. It already supports the IC-910.

I still wanted my own, for two reasons:

1. Live updates: when I turn the dial on the radio, the browser should follow. `rigctld` answers questions, but I needed a service that announces every change.
2. A transmit lock: while I'm testing software, a stray command must not put the radio on the air.

Any program that works with `rigctld` also has to work with RadioCTL, so I decided it had to match byte for byte.

## One engine between the apps and the radio

In this diagram, follow the two paths at the top down to the single box in the middle.

{{< figure src="architecture.svg" alt="RadioCTL core architecture: rigctld and REST/WebSocket surfaces over a shared rig state engine, transport, and the serial port" href="architecture.svg" target="_blank" nozoom=true >}}

Radio programs come in through a port that behaves like `rigctld`. The browser uses a web API. Both reach the radio through the same engine ([`internal/rig`](https://github.com/jescarri/radio-ctl/tree/master/internal/rig)), which remembers the radio's state and runs one operation at a time.

That last part matters because the IC-910H has two receivers, and one change can take several commands: select a receiver, set it, switch back. If two programs mixed those steps, one of them could tune the wrong receiver.

Below the engine, the serial layer ([`internal/transport`](https://github.com/jescarri/radio-ctl/tree/master/internal/transport)) sends each command and matches it with its reply. It also listens for messages the radio sends by itself, such as a turn of the dial. That is how the browser stays in step.

## What a command looks like

CI-V is Icom's serial protocol for controlling a radio. This command tunes to 145.000 MHz:

```
FE FE 60 E0 05 00 00 00 45 01 FD
```

| Bytes | Meaning |
|---|---|
| `FE FE` | Start of message |
| `60` | To: the radio |
| `E0` | From: the controller |
| `05` | Set frequency |
| `00 00 00 45 01` | The frequency |
| `FD` | End of message |

The frequency is packed two decimal digits per byte, with the last digits first. Read those five bytes from right to left and you get `01 45 00 00 00`, or 145,000,000 Hz. The radio answers `FB` for accepted, `FA` for rejected, or sends the data you asked for.

The message format is regular, but the values are not. Tones, levels and memory numbers use the opposite byte order. Some IC-910 units also swap the codes for two modes, FM and RTTY. RadioCTL takes its byte values from Hamlib's IC-910 driver, because it holds years of knowledge about this radio.

## Hamlib was changing my VOX delay

To prove the match, `rigctld` (Hamlib 4.6.2) and RadioCTL each controlled an identical emulated radio. A test sent both the same commands and compared every byte that came out. It exposed three problems in the original:

- **Mode changes overwrote another setting.** After each mode change, `rigctld` sends `1A 03` and a filter width. On the IC-910, `1A 03` sets the VOX delay: how long the radio keeps transmitting after you stop talking in voice-activated mode. RadioCTL sets the filter as part of the mode command and leaves VOX alone.
- **Connecting changed the radio.** `rigctld` selects the MAIN receiver when it starts, even if you only want to read. RadioCTL has a `--read-only` mode that skips this.
- **One command crashed it.** `L KEYSPD 25`, which sets the Morse keyer speed, killed the `rigctld` process.

These are details of one radio among the hundreds Hamlib supports. They only showed up when I compared the bytes.

I also captured the USB traffic to the real radio with Linux's `usbmon` and Wireshark. That confirmed the message format on the actual cable.

## Testing the real radio without transmitting

An emulator only knows what you tell it, so I still had to ask my own radio what it supports. The risk was that one wrong command would put it on the air.

`civ-guard`, a small tool Claude Code wrote, is a firewall for the serial port. It opens the real port and creates a virtual one, and every program connects to the virtual one:

```bash
civ-guard -device /dev/ttyUSB0 -baud 19200 -link /tmp/ic910-ro
rigctl -m 3044 -r /tmp/ic910-ro -s 19200 f
```

Only commands that ask a question get through. The guard blocks everything else and answers with a rejection, just as the radio would. During the tests it stopped a transmit command that was in one of the batches. No write of any kind reached the radio.

The answers also showed what this radio can't do over CI-V. It won't report SWR (how well the antenna is matched) or its tuning step, and it can't switch antennas. The emulator now rejects those commands too, so a test fails if the code starts to depend on one.

## Two locks on the transmitter

PTT (push-to-talk) is the command that switches a radio from receiving to transmitting. Unless I start RadioCTL with `--allow-transmit`, two separate layers refuse it:

1. The engine rejects PTT, Morse and voice-activated transmit.
2. The serial layer checks each message just before it's written, and drops any that would transmit.

If a bug gets past the first lock, the second still holds. A program that tries to transmit (`T 1`) gets Hamlib's own "command rejected" code back, and nothing reaches the radio:

```
T 1
RPRT -9
```

Two locks may sound like a lot for a hobby project. The alternative is a live transmitter while you're debugging a parser.

The [next post](/blog/web-audio-direwolf/) adds sound: hearing the radio in the browser, and decoding data packets from the same audio.
