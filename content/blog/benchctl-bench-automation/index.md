+++
date = '2026-11-18T09:00:00-07:00'
draft = false
title = "benchctl: a Go CLI for Siglent bench instruments"
tags = ['go', 'scpi', 'vxi-11', 'test-automation', 'cli', 'electronics', 'hexagonal-architecture']
categories = ['electronics', 'software']
series = ["The RadioCTL Project"]
summary = "A Go CLI that drives a Siglent bench over the network. Each instrument is a driver behind an interface, so most tests run in CI with no hardware."
keyDesign = "Every instrument sits behind an interface"
+++

Testing hardware is repetitive. Every time I changed the transmit circuit for my radio project, I went back to the same three instruments. I set a signal, read the scope, wrote the numbers down, changed one thing and did it all again. "350 mV RMS, roughly" is not a measurement I can compare with last week's.

So I built [benchctl](https://github.com/jescarri/benchctl), a command-line program that drives my bench instruments over the network. I can take a measurement with one command. I can also write a whole test as a file, with pass or fail limits, and keep it in git next to the hardware docs.

I can test benchctl without any instruments plugged in. Each instrument sits behind a Go interface, so the tests use fake instruments. To support a new model, I write one new driver.

{{< figure src="scope-crash-release.png" alt="Oscilloscope screen saved over the network, with the green transmit line curving up from about 0.4 V toward 5 V after the program holding it was killed" caption="A scope screen saved during a scripted test. The green trace is my transmit circuit letting go after its program was killed." href="scope-crash-release.png" target="_blank" nozoom=true >}}

This is the fifth post in the RadioCTL series, about controlling an Icom IC-910H radio from a browser. The first post explains [how I built RadioCTL with Claude Code](/blog/radioctl-core/#how-i-worked-with-claude-code).

## Every instrument sits behind an interface

benchctl is built as a hexagonal architecture, also called ports and adapters. The code that takes measurements and checks them calls Go interfaces. Each interface has a driver for the real instrument and a fake one for the tests.

{{< figure src="architecture.svg" alt="benchctl architecture: commands call the measuring logic, which uses interfaces, and four interchangeable parts implement them: scope, generator and multimeter drivers, and fake instruments" caption="The real drivers and the fake instruments implement the same interfaces." href="architecture.svg" target="_blank" nozoom=true >}}

This is part of the interface for a function generator. It lists what a generator can do. The Siglent commands are in the driver, and the network code is in a separate layer:

```go
type Generator interface {
	Instrument
	SetWave(ctx context.Context, ch int, w domain.WaveSpec) error
	Output(ctx context.Context, ch int, on bool) error
	// ...
}
```

I build most things this way now. In benchctl it has three benefits:

- **Tests don't need the bench.** Fake instruments take the place of the real ones. The logic is tested in CI (on a server, at every change) with nothing plugged in. The tests that drive real outputs are behind a build tag and only run when I ask.
- **A new instrument is one new driver.** benchctl asks each box for its model and picks the driver that matches. The measuring logic stays as it is.
- **An unknown model still works.** Without a driver, I can still send it commands with `raw` and `script`, and benchctl still checks for errors.

The network is behind an interface too. That mattered when my scope turned out to have a problem with one of the two protocols it speaks, as you can see [further down](#it-reads-back-every-setting).

## It supports three Siglent instruments

benchctl is one Go binary with nothing else to install. It speaks SCPI, the plain-text command language most lab instruments understand, to three Siglent models:

| Instrument | Model |
|---|---|
| Oscilloscope | SDS1104X-E |
| Function generator | SDG1032X |
| Multimeter | SDM3045X |

Results come out as JSON, so scripts can read them, and `--human` prints tables. The exit code tells a script how it went:

| Exit code | Meaning |
|---|---|
| `0` | OK |
| `1` | The instrument reported an error |
| `2` | Wrong usage |
| `3` | Instrument unreachable |
| `4` | A check failed |

Code `4` matters most. A failed measurement fails the command, so a script or a `make` target stops there.

## It finds instruments by serial number

The first step is to scan the network:

```sh
benchctl discover --subnet 192.168.2.0/24 --save
benchctl --human ping
```

`discover` saves each instrument with its serial number. If the router hands out a new address tomorrow, benchctl still knows which box is the scope.

After that, each instrument has its own commands:

```sh
benchctl fg set 1 --wave sine --freq 1k --amp 1Vpp --offset 0 --load hiz
benchctl fg output 1 on
benchctl scope measure 1 ampl rms pkpk freq
benchctl dmm config vdc && benchctl dmm read --samples 5
```

Setting up the generator doesn't turn it on. That takes the second line, so a signal never starts by surprise.

## It checks my wiring

A cable in the wrong jack is the mistake I make most. benchctl can't plug in a cable, but it can tell me where each one goes and then check the result:

```sh
benchctl wiring show --plan plan.yaml
benchctl wiring verify --plan plan.yaml
```

`verify` sends a different test signal down each generator cable and looks for it on the scope. It names swapped cables, a bad contact, a probe with its 10X switch in the wrong position, or a mismatched load setting. All outputs are off when it finishes.

## Each test is a YAML file

A plan is a YAML file with the wiring, the steps, and what each step should read. This is a shortened version of the example in the repo. It sends a sine wave from the generator to the scope, and checks a 5 V supply with the multimeter:

```yaml
name: fg-scope-smoke
safe_on_exit: true          # switch every output off when the plan ends
wiring:
  - {from: "fg:CH1", to: "scope:C1"}
  - {from: "ext:5V", to: "dmm:V", expect: {function: vdc, value: 5, tolerance: "5%"}}
steps:
  - fg.set:        {ch: 1, wave: sine, freq: 1k, amp: 1Vpp, offset: 0, load: hiz}
  - scope.setup:   {ch: 1, vdiv: 200m, coupling: dc, probe: 1x, on: true}
  - scope.trigger: {source: C1, mode: auto, level: 0, slope: rise}
  - fg.output:     {ch: 1, state: on}
  - wait: 2s
  - scope.measure:
      ch: 1
      params: [ampl, rms, pkpk, freq]
      expect: {ampl: "1 ± 3%", rms: "353.6m ± 3%", freq: "1k ± 0.1%"}
  - dmm.config:    {function: vdc, range: auto}
  - dmm.read:      {samples: 5, expect: "5 ± 5%"}
```

One command runs it:

```sh
benchctl apply plan.yaml
```

benchctl checks the wiring first, then runs the steps and compares every reading with its `expect`. If the RMS value is more than 3% away from 353.6 mV, the command exits with `4`. If the scope can't measure something, it shows `****`, and benchctl reports `null` instead of a wrong number.

## It reads back every setting

Two quirks changed how benchctl works:

- **Out-of-range settings are changed without an error.** Ask the scope for 999 V per division and it uses 10 V. Ask the generator for 1 THz and it gives 30 MHz. benchctl reads every number back after setting it and compares.
- **The scope leaks raw network connections.** Each plain TCP connection it accepts is never fully closed. After enough of them it stops answering until it's power-cycled. benchctl uses VXI-11, the standard network protocol for instruments, and uses raw TCP only if you ask with `--transport raw`.

## Limits, and one command to turn everything off

A generator set to the wrong voltage can cook a circuit. The inventory file holds limits for amplitude, absolute voltage and frequency, checked before anything is sent. A limit it can't read is an error, never "no limit".

`raw` and `script` send SCPI exactly as written and skip the limits. They are for the times I need a command benchctl doesn't know.

When something looks wrong, there's this:

```sh
benchctl safe
```

It turns off every output on every instrument, and it ignores the limits so a bad config can't stop it. Plans with `safe_on_exit` do the same when they end. On a live bench, "everything off, now" should never be more than one word.

benchctl's first real job was testing [the transmit circuit](/blog/ptt-circuit-validation/), which failed.
