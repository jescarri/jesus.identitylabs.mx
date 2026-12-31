+++
date = '2026-11-16T09:00:00-07:00'
draft = false
title = "Hardware PTT support in RadioCTL for the Icom IC-910H"
tags = [ 'amateur-radio', 'golang', 'ptt', 'ic-910', 'aprs', 'ftdi', 'serial', 'direwolf' ]
categories = ['Projects']
series = ["The RadioCTL Project"]
summary = "How RadioCTL drives a hardware PTT circuit from Go: the design, bench tests with the radio unplugged, the first APRS packets and the bugs fixed on the way."
keyDesign = "Every transmit request goes through one method"
+++

I sent a message from my browser, my Icom IC-910H transmitted it, and my handheld radio answered that it got it. The answer matters because my first attempts at this put out a silent carrier.

This post covers how RadioCTL drives the new PTT circuit, how I tested it, and the bugs I fixed. The bench tests caught one that the unit tests had missed.

{{< figure src="tnc-decodes.png" alt="The radio-ctl TNC page with Direwolf running and an APRS map of decoded stations" caption="The page I sent from. VA7RCV-7, at the top of the list, is my handheld." href="tnc-decodes.png" target="_blank" nozoom=true >}}

This is the seventh post about RadioCTL, my browser-based controller for the IC-910H. The first one explains [how I built it with Claude Code](/blog/radioctl-core/#how-i-worked-with-claude-code). The code is [on GitHub](https://github.com/jescarri/radio-ctl).

## The circuit so far

PTT (push-to-talk) switches a radio from receiving to transmitting, which hams call keying it.

The IC-910H accepts a PTT command over CI-V, its serial control protocol. But then it ignores the audio from my sound card. To send that audio, a pin on the rear data jack has to be pulled to ground. The [hardware post](/blog/ptt-hardware-interface/) explains how I found that out.

[Two transistors](/blog/ptt-circuit-validation/gate-schematic.png) do that. They are driven by RTS and DTR, two spare output lines of the USB serial cable. The radio transmits only when RTS is on and DTR is off, a state that no crash, reboot or stray program produces. The circuit [passed its bench tests](/blog/ptt-circuit-validation/) in the last post.

Now RadioCTL has to drive it, without ever reaching that state by accident.

## Every transmit request goes through one method

Four things can make the radio transmit: the packet modem, the button in the browser, programs that speak Hamlib's `rigctld` protocol, and the REST API. All four already went through one method, [`Session.SetPTT`](https://github.com/jescarri/radio-ctl/blob/master/internal/rig/cmd_core.go). The new code sits behind it, so none of them had to change. This is that method, shortened:

```go
func (s *Session) SetPTT(on bool) error {
	if !s.r.allowTX {
		return errf(ERJCTED, "set_ptt", "transmit is disabled on this daemon ...")
	}
	// ...
	if s.r.keyer != nil {
		// hardware: switch RTS
		if err := s.setPTTLine(on); err != nil {
			return err
		}
	} else {
		// no circuit configured: send the CI-V command
	}
	// ...
}
```

The check for permission comes first, whatever the request came from and however the radio is keyed.

Starting RadioCTL with `--ptt rts-dtr` turns it on. Three rules apply from there:

- **The radio has to agree.** After switching RTS, RadioCTL asks the radio over CI-V if it's transmitting. Without a yes within 250 ms, it drops the line and reports an error. If a wire is broken, I get an error.
- **Two locks have to open.** The engine refuses PTT without `--allow-transmit`. The serial port also refuses to switch RTS unless it was opened for that purpose.
- **Nobody else gets the port.** RadioCTL opens it with `TIOCEXCL`, which keeps other programs out. It also sets `HUPCL`, so Linux releases both lines if RadioCTL dies.

## Tested first with the radio unplugged

The bench stands in for the radio with a 10 kΩ resistor to 5 V. The point marked PTTP drops to near 0 V when the circuit would transmit.

{{< figure src="bench-jig.svg" alt="Bench jig with the radio unplugged: host and FTDI cable drive RTS and DTR into the PTT gate, PTTP is pulled up to 5 V through 10 kilohms, and four scope channels probe RTS, DTR, the Q4 base and PTTP" href="bench-jig.svg" target="_blank" nozoom=true >}}

The [tests](https://github.com/jescarri/radio-ctl/blob/master/internal/transport/ptt_hw_test.go) run RadioCTL's own serial code against the real cable. They sit behind a Go build tag, so a normal test run never touches the hardware:

```sh
go test -c -tags hardware ./internal/transport
RADIOCTL_HW_PTT_DEVICE=/dev/ttyUSB0 ./transport.test
```

The first test walks through eight steps:

| Step | Action | PTTP | Result |
|---|---|---|---|
| 1 | Open the port, hardware PTT off | 5.00 V | Idle |
| 2 | Try to transmit | 5.00 V | Refused |
| 3 | Open the port, hardware PTT on | 5.00 V | Idle |
| 4 | Transmit | 0.427 V | **On** |
| 5 | Stop | 5.00 V | Off |
| 6 | Transmit again | 0.427 V | **On** |
| 7 | Close the port while transmitting | 5.00 V | Off |
| 8 | Reopen in the same process | 5.00 V | Idle |

Step 2 matters most to me. RadioCTL refused to transmit because I hadn't allowed it.

{{< figure src="ptt-sequence-states.png" alt="Measured RTS, DTR and PTTP across the eight-step open, key, unkey, close, reopen sequence: PTTP holds at 5 V for every open, close and reopen and drops to 0.43 V only on the two deliberate keys" caption="The same eight steps as a plot. PTTP drops only in steps 4 and 6." href="ptt-sequence-states.png" target="_blank" nozoom=true >}}

The "on" reading is 0.43 V and not 0 V. RTS, which should also be at 0 V, reads the same. That points to a small offset in the measurement and not to the circuit.

{{< figure src="scope-keyed.png" alt="Four-channel scope capture of the gate in the keyed state: RTS pulled low, DTR high, Q4 base up, PTTP down near 0.43 V" caption="Step 4 on the scope. PTTP (green) sits just above its zero mark at the left edge." href="scope-keyed.png" target="_blank" nozoom=true >}}

Two more tests cover the risky moments:

- **Opening and closing.** The scope was set to trigger if PTTP dropped even briefly. After 20 cycles of opening and closing the port, it had never fired.
- **A crash.** The test starts transmitting and then kills itself with `SIGKILL`. Linux released both lines, and PTTP returned to 5.00 V.

{{< figure src="scope-crash-release.png" alt="Scope capture of the crash-release edge: PTTP rising from about 0.43 V back to 5 V as the kernel drops the lines" caption="After the kill, PTTP (green) climbs back over several milliseconds as the circuit's capacitor empties." href="scope-crash-release.png" target="_blank" nozoom=true >}}

## Bug 1: the serial port didn't close

Those are the results after a fix. The first bench run failed at step 3: reopening the port returned `EBUSY`, "device busy". The program keeping it busy was RadioCTL.

The cause is a detail of Go. Calling `Fd()` on an open file switches it to blocking mode.

RadioCTL has a goroutine that waits for data from the radio. In blocking mode, that wait keeps the file open even after `Close()`, until a byte arrives. The radio was unplugged, so none did.

This also broke a safety feature. `HUPCL` releases the lines when the port closes, and this port never closed. That protection wasn't working.

The fix is to reach the file through `SyscallConn().Control()`, which leaves it non-blocking. `TestReopenAfterClose` now covers it. The unit tests had missed it because they used a pseudo-terminal. That doesn't behave like a real serial cable with a reader waiting on it.

## On the air

The same day I connected the radio, with a dummy load first. That is a resistor in place of the antenna, so test transmissions stay in the room.

```
./bin/radio-ctl --device /dev/ttyUSB0 --squelch hardware --allow-transmit --ptt rts-dtr --audio-capture hw:CARD=CODEC --audio-playback hw:CARD=CODEC
```

I sent a message over APRS, a system hams use for short data packets. This is the log:

```
18:37:21 tx: granted owner=tnc kind=tnc
18:37:22 tx: released owner=tnc reason=released keyed_for=1.12s
18:37:26 direwolf: [0.4] VA7RCV-7>APY03D,ARISS,WIDE2-1::VA7RCV   :ack8
```

The last line is my handheld confirming message 8. It could only do that if it heard the audio, which the CI-V command never managed. A second message came back as `ack9`. Then the browser's talk button switched the radio on and off seven times in a row, for 283 to 945 ms each.

{{< figure src="aprs-fi.png" alt="aprs.fi showing the VA7RCV station put on the air by radio-ctl, near Langley BC in grid CN89QC" caption="My station on aprs.fi. The packet came in through VA7GFZ-1, a station I don't control." href="aprs-fi.png" target="_blank" nozoom=true >}}

The independent proof is on aprs.fi, a public map of APRS stations. RadioCTL's position report appears there at 19:17:20 on November 22. Another station, VA7GFZ-1, heard it over the radio and passed it to the internet.

## Bug 2: the radio sent an empty carrier for 30 seconds

An earlier attempt that day, at 18:31:58, had a typo: `hw:CARD=CODE`, without the last C. No sound card has that name, so the packet's audio had nowhere to play. RadioCTL stops transmitting when the audio runs out, and this audio never did.

The radio sent an empty carrier until the 30-second limit cut it off.

The typo was mine, but the bug was in the code. RadioCTL checked that a sound card was configured, and not that it was working. Now it refuses to transmit while the output device is down. A wrong device name now gives an error message.

## Bug 3: the browser sometimes played no audio

The third bug had nothing to do with PTT. While I was testing voice, the browser would sometimes play silence until I switched listening off and on. It looked tied to the microphone button, which sent me down the wrong path for a while.

RadioCTL sends the radio's two receivers, MAIN and SUB, as two audio tracks. Both arrived in the browser inside a single stream. The page handed that stream to each receiver's player, and the browser's `createMediaStreamSource` uses only one track: the one whose ID sorts first.

Those IDs are random. About half the time, both players got SUB, which had no signal and was muted. Each new session picked new IDs.

An automated Chromium test measured it, with an analyser on every audio node. Before the fix, 2 of 5 sessions were silent, at -120 dB. The fix is one line that gives each player its own stream, `new MediaStream([e.track])`. After it, 10 of 10 sessions had sound, with MAIN and SUB separate.

Everything now works together. The last post is [a tour of the web console](/blog/radio-ctl-web-console/).
