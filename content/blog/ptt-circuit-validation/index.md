+++
date = '2026-11-17T09:00:00-07:00'
draft = false
title = "Bench tests of the IC-910H PTT circuit"
tags = ["ptt", "oscilloscope", "siglent", "benchctl", "ic-910", "hardware", "ham-radio", "bench-validation"]
categories = ["Radio Projects"]
series = ["The RadioCTL Project"]
summary = "Bench tests of a two-transistor PTT gate for an Icom IC-910H: a 1 ms glitch keyed the first build, and going from 1 µF to 4.7 µF fixed it."
keyDesign = "I tested it with the radio disconnected"
+++

A glitch of 1 ms on a serial line was enough to switch on my radio's transmit circuit. The schematic looked safe, but the bench test failed. Changing one capacitor fixed it.

This is the circuit from [the PTT post](/blog/ptt-hardware-interface/). PTT (push-to-talk) is what switches a radio from receiving to transmitting.

Two transistors ([schematic](gate-schematic.png)) connect my Icom IC-910H's PTT pin to ground, and that makes it transmit. Hams call this keying the radio. The transistors must do it only when two lines of a USB serial cable, RTS and DTR, are in one exact state.

{{< figure src="glitch.png" alt="Plot of the glitch test: RTS drops to 0 V for 1 ms while the PTT line stays near 5 V" caption="After the fix. RTS (red) drops for 1 ms, and the transmit line (purple) stays near 5 V." href="glitch.png" target="_blank" nozoom=true >}}

This is the sixth post about RadioCTL, my browser-based controller for the IC-910H. The first one explains [how I built it with Claude Code](/blog/radioctl-core/#how-i-worked-with-claude-code).

## I tested it with the radio disconnected

Pulling the PTT pin to ground makes the radio transmit, so the radio wasn't connected at all. A 10 kΩ resistor to 5 V took its place. If the circuit keys, that point drops to 0 V. If not, it stays near 5 V.

[benchctl](/blog/benchctl-bench-automation/), my command-line tool for the bench, drove everything:

| Instrument | Job |
|---|---|
| SDG1032X function generator | Plays the part of RTS and DTR, 0 to 5 V |
| SDS1104X-E oscilloscope | Watches RTS, DTR, the output transistor's base, and the PTT line (PTTP) |
| SDM3045X multimeter | Checks the 5 V supply |
| Bench power supply | Feeds the 10 kΩ resistor |

The test plans and raw captures are [in the repo](https://github.com/jescarri/radio-ctl/tree/master/docs/hardware/ptt-bench). Before the first test, `benchctl wiring verify` checked the cables and read the supply at 4.998 V.

Every pass or fail below comes from the PTT line, which swings cleanly from 0 to 5 V. The trace for the transistor's base drifted up and down between runs. I read it for its shape within one capture, never as an absolute number.

## It keys in one state out of four

The first test holds RTS and DTR steady in each combination:

| RTS | DTR | PTT line | Transmits? |
|---|---|---|---|
| 5 V | 5 V | 4.98 V | No |
| 5 V | 0 V | 4.98 V | No |
| 0 V | 0 V | 4.98 V | No |
| 0 V | 5 V | 0.008 V | **Yes** |

The last row is the state RadioCTL sets on purpose. The third is what most programs cause just by opening the serial port, and the radio stays quiet. Both builds of the circuit passed this test.

## It switches on in about a millisecond

Next, RTS drops while DTR stays high, and the scope measures how long the PTT line takes to follow.

{{< figure src="turnon.png" alt="Plot of the turn-on test: RTS drops at 0 ms and the PTT line falls from 5 V to 0 V just over a millisecond later" caption="RTS (red) drops at 0 ms. The PTT line (purple) crosses 2.5 V at 1.1 ms." href="turnon.png" target="_blank" nozoom=true >}}

The delay is 1.1 ms. For a transmitter that's nothing.

## A 1 ms glitch keyed it

A serial line can glitch, and a glitch must not key a 100 W transmitter on a shared channel. That is the job of C2, a capacitor on the base of the output transistor (Q4). It has to charge before Q4 turns on, so a short pulse should end before anything happens.

{{< figure src="gate-schematic.png" alt="Schematic of the PTT gate with four parts marked: resistor R11 feeds the base of transistor Q4, and resistor R12 and capacitor C2 connect that base to ground" caption="The gate, with the parts this post talks about marked. R11 charges C2, R12 empties it, and Q4 connects PTTP, the radio's PTT pin, to ground." href="gate-schematic.png" target="_blank" nozoom=true >}}

I sent a 1 ms pulse on RTS. The PTT line dropped all the way to 0 V. With C2 at 1 µF, the pulse charged the capacitor far enough to turn Q4 on. Had I trusted the schematic, this bug would have shown up on the air.

I changed C2 to 4.7 µF and sent the same pulse:

{{< figure src="scope-glitch.png" alt="Raw scope capture of the 1 ms glitch rejection test" caption="The same test on the scope. RTS (yellow) drops for 1 ms. The base (blue) barely rises, and the PTT line (green) doesn't move." href="scope-glitch.png" target="_blank" nozoom=true >}}

The PTT line holds at 4.90 V. The base rises only about 0.1 V, well short of turning Q4 on. A bigger capacitor charges more slowly, so 1 ms isn't enough.

## The bigger capacitor makes release slower

The last test goes the other way: RTS returns to high, and the scope measures how long the circuit takes to let go.

{{< figure src="tail.png" alt="Plot of the release test: RTS goes high at 0 ms and the PTT line curves up slowly, crossing 2.5 V at 9.1 ms" caption="RTS (red) goes high at 0 ms. The PTT line (purple) crosses 2.5 V at 9.1 ms." href="tail.png" target="_blank" nozoom=true >}}

It takes 9.1 ms, up from 2.1 ms with the smaller capacitor. At the end of a transmission, nobody will notice.

Here are both builds side by side:

| Test | 1 µF | 4.7 µF | Ratio |
|---|---|---|---|
| Four steady states | Pass | Pass | |
| Turn-on | 0.84 ms | 1.1 ms | About 1.3× |
| 1 ms glitch | **Fail** | **Pass** | |
| Release | 2.1 ms | 9.1 ms | About 4.4× |

The release grew by almost the same factor as the capacitor, which is 4.7 times bigger. During release, [C2 empties through one resistor, R12](gate-schematic.png), so its time follows the capacitor's value. That also confirms the part I soldered in really is about 4.7 µF, a check I trust more than the number printed on it.

## Why turn-on barely changed

Turn-on should have grown by the same factor, and it didn't. The answer is in the [turn-on plot](turnon.png). The base (green) doesn't start at zero. It starts at about 0.5 V, most of the way to the 0.7 V where it ends up.

The test repeats ten times a second, which leaves 50 ms between pulses. [C2 needs much longer than that to empty through R12](gate-schematic.png), so each pulse starts with it still partly charged.

With 1 µF, the base had fallen to about 0.2 V. With 4.7 µF it had less distance to cover, which hid most of the slower charging.

So 1.1 ms is the turn-on time for repeated pulses. From a fully discharged start it will be longer, and this test didn't measure that.

## How much margin there is

By these numbers, the circuit turns on after 1.1 ms and ignores a 1 ms glitch, which leaves about 10%. The glitch test repeats too, so its base also starts partly charged. A single glitch should have more room than that.

It's enough while glitches stay at or under a millisecond, and thin if they can run longer. If I ever need more, the part to change is [R11, the resistor that feeds the base](gate-schematic.png). A larger R11 slows the charging without making the release slower, at the cost of a little less drive for Q4. Then I'd test it again.

For now, C2 stays at 4.7 µF. The [next post](/blog/radio-ctl-ptt-on-air/) connects the circuit to RadioCTL and sends the first packet that carries audio.
