+++
date = '2026-11-21T09:00:00-07:00'
draft = false
title = 'The Web Interface, Part 1: Ham Radio Audio over WebRTC'
tags = ['amateur-radio', 'golang', 'webrtc', 'direwolf', 'aprs', 'audio', 'tnc', 'icom', 'pion', 'svelte']
categories = ['Projects']
series = ['The RadioCTL Project']
summary = "How one USB sound card feeds a browser and a packet decoder at once, why it uses WebRTC and not WebSocket, and why the transmit button can't get stuck."
keyDesign = "One program owns the sound card"
+++

I wanted to hear my radio in a browser tab and talk back through a laptop microphone. At the same time, I wanted to decode data packets from the same audio. All of that has to share one sound card and one transmitter.

In RadioCTL, a slow browser can't disturb the packet decoder, and voice and data can't transmit over each other. If the browser disappears while I'm talking, the transmitter turns itself off half a second later.

{{< figure src="audio-pipeline.svg" alt="Block diagram of the RadioCTL audio pipeline: radio to audio hub, fanned out to Direwolf over UDP and to the browser over WebRTC, with the transmit arbiter feeding audio back to the radio" caption="Received audio fans out from the hub. Everything that transmits goes back through one arbiter." href="audio-pipeline.svg" target="_blank" nozoom=true >}}

This is the second post about RadioCTL, my browser-based controller for an Icom IC-910H. The [first post](/blog/radioctl-core/) covers how it controls the radio, and [how I built it with Claude Code](/blog/radioctl-core/#how-i-worked-with-claude-code). The code is [on GitHub](https://github.com/jescarri/radio-ctl).

## One program owns the sound card

The radio's audio comes in through a cheap Behringer UCA20x USB sound card. The IC-910H has two receivers, MAIN and SUB. MAIN arrives on the left channel and SUB on the right, so one stereo stream carries both.

Two programs fighting over one Linux sound card ends badly, so only RadioCTL opens it. It reads 48,000 stereo samples per second in blocks of 10 ms, and every other program gets its audio from RadioCTL.

## A slow listener doesn't affect the others

Each block goes to a hub, which copies it to everyone who is listening: the packet decoder, the browser, the recorder. Each listener has its own short queue. If a queue is full, the hub drops that block for that listener, counts it, and moves on.

Dropping audio sounds wrong, but waiting is worse. If the hub waited for one slow listener, the sound card's own buffer would overflow and everyone would lose audio.

Blocks are numbered, so a listener can tell when it missed one. The recorder fills the gap with silence, which keeps the recording in time.

## Direwolf decodes the packets

APRS is a system hams use to share positions and short messages over the radio. Each message is a data packet sent as a burst of audio tones, and it takes a modem to turn the tones back into data.

[Direwolf](https://github.com/wb2osz/direwolf) is an open-source modem that has done this well for years. I decided to run it as a child process of RadioCTL instead of writing a decoder.

Direwolf normally opens the sound card itself. These two lines of its configuration change that:

```
ADEVICE UDP:7355 file:FILE=tx.fifo
ACHANNELS 2
```

The first makes Direwolf read audio from a local network port, where RadioCTL sends every 10 ms block. It also sends Direwolf's own transmit audio to a file, which comes up again below. The second line makes it treat left and right as separate radios, so it decodes both receivers.

Direwolf always gets the original samples. Compressing the audio, or muting the noise between transmissions, makes weak packets harder to decode. The browser's copy gets both treatments, because there they save bandwidth and spare my ears.

## Why WebRTC and not WebSocket

RadioCTL already used a WebSocket for live updates, and sending audio the same way looked simpler. I asked Claude Code why it should be WebRTC instead, and we compared the two before settling on it.

The difference shows when Wi-Fi loses a packet:

| | WebSocket | WebRTC |
|---|---|---|
| Runs over | TCP | UDP |
| After a lost packet | Later audio waits for the resend | Playback continues and hides the gap |
| Delay on bad Wi-Fi | Keeps growing | Managed by the browser |
| Playback buffer | You write it | Built into the browser |

On a repeater, people take turns talking. If the delay only grows, you start talking over them. The design target was under 300 ms each way on my home network.

On the server, [Pion](https://github.com/pion/webrtc) provides WebRTC as a Go library, so there's no separate media server to run. The browser asks for two receive-only tracks:

```js
const main = pc.addTransceiver('audio', { direction: 'recvonly' });
const sub  = pc.addTransceiver('audio', { direction: 'recvonly' });
```

Keeping MAIN and SUB apart lets me set the volume, mute and left-right position of each receiver.

The audio is encoded as G.711, the 64 kbit/s format used by digital phone lines. Radio voice only spans about 300 to 3000 Hz, so phone quality is enough. Opus would need less bandwidth, but the pure-Go versions were still immature when I needed one.

## The transmit button can't get stuck

PTT (push-to-talk) switches the radio from receiving to transmitting. A PTT button on a web page is a risk, because the page can vanish while the button is down.

So the button has to keep proving it's pressed. While I hold it, the browser sends a message like this every 100 ms:

```json
{"ptt":true,"seq":42}
```

If the server hears nothing for 500 ms, it stops transmitting. Closing the tab, losing Wi-Fi or shutting the laptop all end the same way. The server makes the decision, because the browser may be the part that failed.

## Voice and data share one transmitter

Direwolf needs to transmit too, and never at the same time as my voice. Both go through the arbiter, a piece of code that lets one source transmit at a time.

Direwolf can't switch the radio to transmit. Its configuration has no PTT setting, and a unit test keeps it that way. All it can do is write audio to `tx.fifo`, a named pipe that RadioCTL reads.

When audio appears in the pipe, RadioCTL asks the arbiter for the transmitter. The answer is yes only if all of these are true:

- RadioCTL was started with `--allow-transmit`
- packet transmission is turned on
- a callsign is configured
- nobody is transmitting already
- the frequency is inside the allowed range, if I set one

If any check fails, the packet is discarded, so it can't go out late. If they all pass, RadioCTL does this:

1. Switches the radio to transmit and waits for it to confirm.
2. Waits 30 ms for the radio to change over.
3. Plays the audio from the first sample.
4. When the audio runs out, waits 20 ms and switches back to receive.
5. Asks the radio to confirm that it stopped.

With a single path to the transmitter, tests can check that order against an emulated radio.

The first version had a flaw the emulator couldn't show. When the IC-910H is switched to transmit over its control cable, it ignores the audio from the sound card and sends silence. The [PTT hardware post](/blog/ptt-hardware-interface/) covers how I found that, and the circuit that fixed it.

Next is [satellite tracking](/blog/web-satellite-tracking/): correcting both frequencies as a satellite passes, and hearing my own signal come back while I transmit.
