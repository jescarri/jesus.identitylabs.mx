+++
date = '2025-11-01T00:44:38-07:00'
draft = false
title = 'Building a cheap and standalone ESP32 APRS Tracker: Five Years of Iteration'
seoTitle = "Building a Cheap, Standalone ESP32 APRS Tracker"
tags = ['APRS', 'ESP32', 'Amateur Radio', 'PCB Design', 'Embedded', 'VHF']
categories = ['Projects', 'Ham Radio']
summary = "Five years and three iterations of a standalone ESP32 and DRA818V APRS tracker, cheap enough to lose on a high-altitude balloon flight."
keyDesign = "Four layers fixed the noise"
+++

I wanted a radio tracker cheap enough to lose. It had to ride a high-altitude balloon, which might never come back, and report its position by radio with no phone or laptop.

That took five years and three iterations. The first board transmitted, but the signal was noisy because I had ignored electrical interference. The second fixed that with four copper layers, and ran for years without a firmware update. By 2025 the weak part was the code, so I rewrote it.

{{< figure src="final_device.jpg" alt="The assembled tracker board in a red plastic frame, with the DRA818V radio module on the left, the ESP32 at the top and a black antenna" caption="The tracker. The metal box on the left is the radio, and the module at the top is the ESP32." href="final_device.jpg" target="_blank" nozoom=true >}}

## What it had to do

APRS (Automatic Packet Reporting System) is how ham radio operators share positions and short messages over the air. Other stations relay the packets, and sites like aprs.fi put them on a map. My tracker had four requirements:

- Work by itself, with no phone or laptop.
- Cost little, because balloons don't always come back.
- Transmit on VHF, the band APRS uses.
- Send packets that other stations can reliably decode.

Two parts do most of the work. The DRA818V is an inexpensive VHF transceiver module (a transmitter and receiver in one) that handles the radio side. The ESP32, a small microcontroller, builds each packet and turns it into sound. The result is a $20 tracker.

## Four layers fixed the noise

### Iteration 1 transmitted, but it was noisy

This was my second PCB ever. It sent APRS packets, but the noise floor (the background noise a signal has to stand out from) was terrible. I had made every beginner mistake:

- no ground planes
- poor component placement
- no thought given to EMI (electromagnetic interference)
- traces running wherever they felt like it

{{< figure src="first_breakout.jpg" alt="The first DRA818 breakout board, blue with through-hole parts, next to an ESP32 board on perforated prototyping board" caption="Iteration 1: a breakout board for the radio, with the ESP32 on a separate piece of perfboard." href="first_breakout.jpg" target="_blank" nozoom=true >}}

Then I found the book *Electromagnetic Compatibility Engineering*, and the mistakes started to make sense. Every signal needs a path back to its source. A ground plane, a layer of nearly solid copper, keeps that path short. Without one, the return current takes a longer way around, and the loop radiates and picks up noise.

### Iteration 2 got a ground plane

I switched to KiCad and designed a proper four-layer board:

- One inner layer is a ground plane, and the other distributes power.
- Decoupling capacitors, which supply short bursts of current, sit where they should.
- A low-pass filter (LFCN-160) sits between the radio and the antenna connector. It blocks harmonics, the unwanted copies of the signal at multiples of its frequency.

{{< figure src="radio-schematic.png" alt="Schematic of the radio section: the antenna pin of the DRA818V goes through the LFCN-160 low-pass filter to the antenna connector J7" caption="The radio (U1) and the low-pass filter (FL1), on the way to the antenna connector (J7)." href="radio-schematic.png" target="_blank" nozoom=true >}}

I also had to learn to solder surface-mount parts, and I built a reflow oven along the way.

{{< figure src="pcb_assembled_01.jpg" alt="The green four-layer tracker board with its surface-mount parts, radio module and ESP32 soldered in place" caption="Iteration 2, before the connectors and buttons went on." href="pcb_assembled_01.jpg" target="_blank" nozoom=true >}}

This one worked. The signal was clean, the packets were reliable, and the board ran for years on the same firmware.

That firmware used Evan Krall's [LibAPRS-esp32-i2s](https://github.com/EvanKrall/LibAPRS-esp32-i2s), trimmed down to transmit only. A balloon tracker has to report where it is, and nobody needs it to listen.

## Iteration 3 replaced the firmware and kept the board

LibAPRS still works, but its API is cumbersome. Adding telemetry (sensor readings sent by radio) meant assembling packets by hand. In 2025 I rewrote the stack and kept only the essentials: the code that makes the tones and the code that frames the packets.

### Sending a position takes one call

Before, each part of the position was set separately:

```cpp
char lat[9], lon[10];
locationUpdate(gps.location.lat(), gps.location.lng());
APRS_setLat(lat);
APRS_setLon(lon);
APRS_setPower(1);
APRS_setHeight(10);
APRS_sendLoc(comment, strlen(comment));
```

Now the library takes plain coordinates and handles the conversion, the packet format and the checksum:

```cpp
aprs.sendPosition(gps.location.lat(), gps.location.lng(),
                  "ESP32-Tracker", 1, 1, 1, 0);
```

Telemetry changed the same way. Instead of formatting a string, you fill in up to five values and send them:

```cpp
APRS::TelemetryData telem;
telem.analog[1] = temperature;
telem.analog[2] = pressure;
telem.analog[3] = humidity;
aprs.sendTelemetry(telem);
```

### Changing the callsign no longer means recompiling

The tracker now has a settings page. It opens on first boot, or whenever you hold GPIO23 low while the board starts. Connect to its WiFi network and you can set:

- callsign and SSID (a number from 0 to 15 that tells your stations apart)
- map symbol, such as a car or a balloon
- radio frequency
- how often it transmits
- digipeater path, meaning which relay stations should repeat the packet

{{< figure src="wifi_manager_02.png" alt="The tracker's configuration page, with fields for callsign, SSID, symbol, path, frequency, timing and update interval" caption="The settings page, served by the tracker itself." href="wifi_manager_02.png" target="_blank" nozoom=true >}}

The settings are saved in the ESP32's flash, so they survive a power cycle. In normal operation, WiFi and Bluetooth stay off.

## Two tones carry every bit

The rest of this post takes a packet apart, starting with the sound and ending with the bytes.

APRS sends data as audio. It uses Bell 202, a modem standard with two tones: 1200 Hz, called mark, and 2200 Hz, called space. Switching between them is AFSK (audio frequency-shift keying). The ESP32 produces the tones, and the DRA818V transmits them the way it would transmit a voice.

### The step size sets the pitch

The ESP32 sends 105,600 samples per second to its DAC (digital-to-analog converter), which turns each number into a voltage. Computing `sin(x)` that often is expensive, so the firmware reads from a table. It mirrors and inverts 128 stored values to cover the 512 steps of a full cycle.

The pitch depends on how fast the code moves through that cycle. A counter called the phase accumulator keeps the position, from 0 to 4095, and moves forward by a fixed step for every sample:

```cpp
_phaseAcc += _phaseInc;       // Step forward
_phaseAcc %= SIN_LEN;         // Wrap at 4096
return sinSample(_phaseAcc);  // Look up the value
```

A bigger step finishes the cycle sooner, which gives a higher tone. The step is `4096 × frequency / 105600`, rounded to a whole number:

| Tone | Step | Samples per cycle | Calculated frequency |
|---|---|---|---|
| Mark, 1200 Hz | 47 | 87.1 | 1,212 Hz |
| Space, 2200 Hz | 85 | 48.2 | 2,191 Hz |

Rounding puts both tones within about 1% of their target.

### A zero switches the tone, a one keeps it

You might expect one tone to mean 1 and the other 0. Bell 202 packets use NRZI (non-return-to-zero inverted) instead, where the change carries the data. A 0 switches tones, and a 1 stays on the current one. Each switch also gives the receiver a timing reference.

This is the byte `0b10110011`, sent starting from its last bit:

| Bit | 1 | 1 | 0 | 0 | 1 | 1 | 0 | 1 |
|---|---|---|---|---|---|---|---|---|
| Tone | keep | keep | switch | switch | keep | keep | switch | keep |

At 1200 bits per second, each bit lasts 88 samples.

### An extra zero keeps the receiver in step

A long run of ones is a problem, because the tone never changes and the receiver can lose its timing. There's a second problem. Every packet starts and ends with a flag byte, `0x7E`, which is `01111110` in binary. If six ones in a row appeared in the data, the receiver would take them for the end of the packet.

Bit stuffing solves both. After five ones, the transmitter inserts a 0, which forces a tone switch:

```cpp
if (_bitStuff && _bitstuffCount >= 5) {
    _bitstuffCount = 0;
    _phaseInc = SWITCH_TONE(_phaseInc);  // Insert a 0
}
```

The receiver removes the extra zeros. `_bitStuff` is off only while the firmware sends a flag, so a flag is the one place six ones can appear.

## What's inside a packet

APRS packets travel in AX.25 frames, a format designed for amateur packet radio in the 1980s. Get one field wrong and the packet still transmits, but nobody decodes it. The tracker gives no sign that anything failed.

| Field | Bytes | Contents |
|---|---|---|
| Flag | 1 | `0x7E`, start of frame |
| Destination | 7 | In APRS, a code for the software that sent it |
| Source | 7 | Your callsign and SSID |
| Digipeaters | 7 each | Relay stations that should repeat the packet |
| Control | 1 | `0x03`: a one-way packet, no reply expected |
| PID (protocol ID) | 1 | `0xF0`: no other protocol inside |
| Information | varies | The APRS message |
| FCS (frame check sequence) | 2 | Checksum |
| Flag | 1 | `0x7E`, end of frame |

### Callsigns are shifted by one bit

A callsign takes six bytes, padded with spaces, plus one byte for the SSID. Each character is shifted left by one bit, so `V` (`0x56`) becomes `0xAC`. That leaves the lowest bit free.

The SSID byte uses that bit to mark the end of the address list:

| Bits | Meaning |
|---|---|
| 7 | 0 in packets from this tracker |
| 6-5 | Reserved, set to `11` |
| 4-1 | SSID, 0 to 15 |
| 0 | 1 on the last address, 0 on all others |

In a packet that asks for two relays, only the last address has the bit set:

| Address | Role | Last bit |
|---|---|---|
| `APZMDR` | Destination | 0 |
| `VA7RCV-9` | Source | 0 |
| `WIDE1-1` | First relay | 0 |
| `WIDE2-2` | Second relay | 1 |

### The message is plain text

The information field is readable ASCII, laid out as the [APRS spec](http://www.aprs.org/doc/APRS101.PDF) describes. This is a position report:

```
!4903.50N/07201.75W>Test comment
```

| Part | Meaning |
|---|---|
| `!` | Position without a timestamp (my firmware sends `=`, a variant of the same report) |
| `4903.50N` | Latitude, 49° 03.50' North |
| `/` | Which symbol table to use |
| `07201.75W` | Longitude, 072° 01.75' West |
| `>` | The symbol, here a car |
| `Test comment` | Any text you like |

APRS also has a compressed format. It takes fewer bytes, but you can't read it by eye.

### Telemetry needs labels, padded to the character

A telemetry packet carries a sequence number, five analog values and eight digital bits:

```
T#607,199,000,255,073,123,00000000
```

This example has raw counts from 0 to 255. My firmware sends the sensor values themselves, with three decimals.

Nothing in that packet says what the numbers mean. The names and units go in two separate messages:

```
:VA7RCV-9 :PARM.Battery,Temp,Pressure,Humidity,Altitude
:VA7RCV-9 :UNIT.volts,deg.C,mbar,%,meters
```

The callsign between the colons must be exactly nine characters long. `VA7RCV-9` has eight, so it needs one space after it. Without the space, the labels never attach to the data.

### The checksum catches damaged packets

The last field is a 16-bit CRC (cyclic redundancy check) over everything between the flags. It's sent inverted, with the low byte first. The receiver calculates its own, and if the two don't match, it discards the packet.

### The escape byte never goes on the air

The frame waits in a buffer before it becomes sound. In that buffer, `0x7E` means "send a flag", so a data byte with the same value needs a marker. The firmware puts an escape byte, `0x1B`, in front of it. Two other reserved values, `0x7F` and `0x1B` itself, get the same treatment:

```cpp
void Protocol::putByte(uint8_t byte) {
    if (byte == HDLC_FLAG || byte == HDLC_RESET || byte == AX25_ESC) {
        fifoPush(AX25_ESC);
    }
    _crc = updateCRC(byte, _crc);
    fifoPush(byte);
}
```

When the tone generator reads `0x1B`, it drops it and sends the next byte as data, with bit stuffing on. The checksum skips the escape byte too, because the receiver never sees it.

## What works and what's next

The tracker transmits its position and telemetry every five minutes. Aprs.fi shows clean decodes. [Direwolf](https://github.com/wb2osz/direwolf), an open-source packet decoder I used for testing, lists it under "HaMDR trackers" because of the `APZMDR` destination code.

The tracker on video, from November 1, 2025:

{{< youtube CYTMTLHX28Q >}}

It isn't ready for a balloon yet. I still have to:

- transmit more often when it's moving, known as smart beaconing
- manage power so it can run on a battery
- design an enclosure that suits a flight

## Resources

- [Firmware](https://github.com/jescarri/aprs-esp32)
- [PCB and schematics](https://github.com/jescarri/esp32-aprs)
- [LibAPRS-esp32-i2s](https://github.com/EvanKrall/LibAPRS-esp32-i2s), the library I started from
- [APRS protocol spec](http://www.aprs.org/doc/APRS101.PDF)
- [Direwolf](https://github.com/wb2osz/direwolf), essential for testing

If you're building an APRS tracker, get in touch.

73 (ham for "best regards"), VA7RCV
