# Sega System C2 (`171-5992A`) Stereo Audio - Technical Reference & Hardware Blueprint

> **Status:** The emulator core is working; see [`README.md`](../README.md) and [`emu/README.md`](../emu/README.md). Parts 2-4 below cover the in-progress real-hardware mod; real-PCB bench measurements will also be used to verify the emulator's chip mix gains.
>
> **Safety Rule:** Official Sega schematics for `171-5880B` / `171-5992A` are not public. Every pin, IC, and register below is verified from ROM disassembly, MAME `segac2.cpp`, datasheets, and PCB photos. Anything board-revision-dependent is marked **[BENCH-VERIFY]**; confirm with a multimeter before soldering.

---

## Hardware Mod Scope: Filtered vs. Unfiltered Stereo

For background on how stock MAME, real C2 mono, and all four emulated audio modes compare, see [`emu/README.md`](../emu/README.md) and the [audio comparison page](../sample/index.html).

On real hardware, restoring stereo requires tapping raw `YM3438` `MOL` (Pin 21) and `MOR` (Pin 20) **before** Sega's onboard `IC9` filter. That makes filtering a direct hardware choice on the daughterboard with a single DPDT switch to toggle between:
- **Filtered Stereo**: (cloning `IC9`'s `3.39 kHz` FM LPF + `15.4-15.9 kHz` upper cutoff onto both channels)
- **Unfiltered Stereo**: (disconnecting the `1 nF` FM filter caps for crisp, MAME-style full-band FM).

**See reference Schematic:** [`mega_amp_ym3438_system_c2_schematic.png`](./c2-hardware/mega_amp_ym3438_system_c2_schematic.png)

Mega Amp - ASIC YM3438 Version (System C-2)" v1.0 schematic by **Ace & Villahed94** documents the two-stage System C-2 `IC9` filter.

---

## Part 1: ROM Disassembly & Stereo Software Patch

### 1.1 Identical Sound Bank & Exact Driver Diffs (C2 vs. Mega Drive v1.1 JP)
- Both load Compile's 68000 sound driver at `0x046000` (init `0x046000`, tick `0x046004`) and sound bank at `0x048000`–`0x07FFFF` (**0 byte differences** across `0x38000` bytes).
- Pointer table (`0x049284`, 134 big-endian word offsets followed by `0xFFFF`): **25 entries** hard-pan Left (`0x80`) or Right (`0x40`) in headers (23 L, 24 R, 214 C `0xC0`), including BGM #1-12, #14, #15 and SFX #57, #61, #62, #64, #76, #78, #79, #109-112; bytecode command `0x9F` (`0x0464e2` to `0x0466fa`) also pans dynamically mid-song.
- Auditing every `$f(a0)` / `$B4+ch` access reveals **only two mono-downmix instructions** in the C2 driver:
  1. **`0x0470a4` (`ori.b #$c0, d0`):** Forces L+R (`$C0`) before writing `$B4+ch` (MD `0x0470f2` writes `$f(a0)` directly).
  2. **`0x047018` (`addi.b #$20, d4`):** Shifts originally L/R channels (`$f(a0) & $C0 != $C0`) from TL Table 0 (`0x047594`) to Table 1 (`0x0475b4`, `+2` to `+6` TL = `+1.5` to `+4.5 dB` extra attenuation so mono summing doesn't clip; MD `0x047062` uses a single table at `0x047670`).

### 1.2 Patch Table & Verification (`patch_stereo.py`)

| ROM Addr | Original | Instruction | Patched | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `0x047018` | `06 04 00 20` | `addi.b #$20, d4` | `4E 71 4E 71` (`nop; nop`) | Restore normal stereo TL table |
| `0x0470a4` | `00 00 00 C0` | `ori.b #$c0, d0` | `4E 71 4E 71` (`nop; nop`) | Pass original L/R pan bits (`$80`/`$40`/`$C0`) to `$B4+ch` |
| `0x0001f8` | `24 0C EB 1F` *(JP)* | EPROM checksums (`IC32`/`IC31`) | `BA A8 C9 21` *(JP stereo)* | Passes `TEST SYSTEM / MEMORY TEST` (`GOOD`) |

- **Command:** `py patch_stereo.py puyopuy2.zip` writes `puyopuy2s.zip` (`epr-17241.ic32` CRC `6e21458c`, `epr-17240.ic31` CRC `9ab89364`).
- **Live MAME verification (900 frames, 32,656 YM3438 writes on `$840100`–`$840107`):** Stock `$B4`–`$B6` = `L:0, R:0, C:2948`; Patched = `L:611, R:630, C:1707` (total `2,948`). `MEMORY TEST` + VDP SOVR check: `RESULT: PASS`.
> **Safety:** Do **not** run stereo-patched EPROMs (`puyopuy2s`) on an unmodded mono C2 board; hard-right (`0x40`) instruments and sound effects will be silent on JAMMA until `YM3438` Pin 20 (`MOR`) is wired.

---

## Part 2: System C2 Audio Hardware Architecture

| Ref | IC | Pkg | Clock | Verified Pin & Electrical Notes |
| :--- | :--- | :--- | :--- | :--- |
| **`IC6`** | **`YM3438`** (OPN2C) | DIP-24 | `XL2/7` = `7.67045 MHz` | 6-ch CMOS FM. **Pin 20 = `MOR` (R, NC)**, **Pin 21 = `MOL` (L)**, Pin 19 = `A.GND`, Pin 22 = `A.VCC` (+5V), Pin 23 = `VCC` (+5V), Pins 1 & 12 = `GND`. **CMOS push-pull**; never add YM2612 pull-down resistors to GND (causes clipping). |
| **`IC7`** | **`uPD7759C`** | DIP-40 | `XL1` = `640 kHz` | ADPCM speech (mono). `AVO` is a **current-sink output** scaled by `REF`. **[BENCH-VERIFY]** DIP-40 pins (`AVO`=17, `REF`=16 vs. 29/28 on QFP-52) via continuity to `IC9`. |
| **`IC14`** | **`315-5313`** | QFP-128 | `XL2` = `53.693175 MHz` | VDP + SN76489 PSG (mono). **[BENCH-VERIFY]** Cited Pins 95 (`PSG`) / 96 (`AGS`); do not solder to QFP, trace to `IC9` input resistor. |
| **`IC9`** | **`TL084CN`** *(or equiv.)* | DIP-14 | - | Quad op-amp (`TL084CN` on `171-5880B`; **[BENCH-VERIFY]** marking & Pin 4 `VCC+` / Pin 11 `VCC-` rails on `171-5992A`, typically `+12V`/GND or `+12V`/`-5V`). Applies the stock analog filters (`3.39 kHz` FM + `15.92 kHz` out) and sums FM, PSG, and `uPD7759` before `VR1`/`RV1`. |
| **`IC8`** | **`TDA1518` / `BQ`** | SIL-13 | - | Class-B **BTL mono** power amp (24W max) driving JAMMA Pin 10 (`SPK+`) & Pin L (`SPK-`). Pin 10 = `+12V`, Pin 11 = Mute, Pins 5 & 9 = `OUT1`/`OUT2`. **Never ground `OUT1`/`OUT2`.** |

**Community references (Ace & Villahed94, Sega-16 Forums):**
- Local schematic: [`docs/c2-hardware/mega_amp_ym3438_system_c2_schematic.jpg`](./c2-hardware/mega_amp_ym3438_system_c2_schematic.jpg)
- [System C-2 Mega Amp demo & filter breakdown (YouTube)](https://www.youtube.com/watch?v=bYlES9yxoQI)
- [Sega-16 Forums: Introducing the Mega Amp](https://www.sega-16forums.com/forum/general-discussion/tech-aid/25356-introducing-the-mega-amp-the-universal-genesis-audio-circuit?26568=)
- [Sega-16 Forums: Mega Amp 2.0](https://www.sega-16forums.com/forum/general-discussion/tech-aid/30842-take-your-genesis-audio-to-the-next-level-the-mega-amp-2-0-is-here?31989=)

---

## Part 3: Reversible Line-Level Stereo RCA Daughterboards (Two Variants)

Do **not** repurpose JAMMA speaker pins (BTL short risk on mono harnesses). Instead, we maintain two compact, zero-trace-cut Hybrid SMD+THT daughterboard variants (SOIC op-amp + 0805 passives + THT connectors and radial audio electrolytics) sharing the same `+12V` power entry, 6-pin JST-XH harness (`J2`), and dual RCA output (`J1`). Turn `VR1`/`RV1` to minimum while using RCA out.

- **Variant 1 (Switchable Filtered / Unfiltered, 2-stage, `OPA4172IDR` SOIC-14, ~45 x 35 mm):** Includes `SW1` (DPDT) to toggle Stage 1's FM LPF (`3.34 kHz` closed with `1 nF || 15 pF`; `226 kHz` open), with a `15.4 kHz` Stage 2 upper cutoff (`220 pF`, matching C2's `IC9` Stage 2; use `100 pF` = `33.9 kHz` if you want `SW1` Open to match BizHawk's full-band Unfiltered mode).
- **Variant 2 (Simple Unfiltered, 1-stage, `OPA2172IDR` SOIC-8, ~38 x 32 mm):** Single summing stage with `100 pF` C0G (`33.9 kHz`, `-0.5 dB` at `12 kHz`, `-1.3 dB` at `20 kHz`, `-19.6 dB` at the `319.6 kHz` YM3438 carrier). Saves 9 parts (`SW1`, 4 resistors, 4 caps) and shrinks the IC to SOIC-8.
- **Polarity & shared-tap loading note:** Variant 1 inverts FM twice and PSG/`uPD7759` once; Variant 2 inverts all three once (verify tap polarity on the bench). Each shared mono source (`PSG`/`uPD`) sees two `100 kΩ` inputs in parallel (`~50 kΩ` on top of the stock load).

### 3.1 Signal Taps & `J2` Harness Pinout (Complete [`bench-checklist.md`](./bench-checklist.md) First)

Assign `J2` (`B6B-XH-A`) in this order so `GND` shields `+12V` switching hash from all four audio taps (keep harness `<= 15 cm`):
1. **Pin 1 (`+12V`):** JAMMA `+12V` (or `IC9` Pin 4).
2. **Pin 2 (`GND`):** **JAMMA `GND`** (not `IC6` Pin 19 `A.GND`, unless Part 4 confirms `A.GND` is solid-tied with low AC noise, to avoid external RCA ground loops).
3. **Pin 3 (`FM_L`):** `IC6` Pin 21 (`MOL`). *(Verify `MOL` vs `MOR` `Vpp` symmetry in Part 4.)*
4. **Pin 4 (`FM_R`):** `IC6` Pin 20 (`MOR`, verify NC first).
5. **Pin 5 (`PSG`):** **[BENCH-VERIFY]** If `IC9` exposes an FM-free buffered PSG output pin, tap it there; otherwise tap the signal side of the `IC14 -> IC9` PSG resistor via high-impedance `100 kΩ+` summing resistors.
6. **Pin 6 (`uPD`):** **[BENCH-VERIFY]** Buffered `uPD7759` node on `IC9` (after onboard I-to-V stage).

### 3.2 Shared Power Entry, `Vref`, and Output Stage (Both Variants)

`OPA4172IDR` (SOIC-14: `V+` Pin 4, `V-` Pin 11) and `OPA2172IDR` (SOIC-8: `V+` Pin 8, `V-` Pin 4) (`4.5-36V` single supply, true rail-to-rail output, inputs valid down to `GND - 0.1V`, guaranteed no phase reversal) handle the `0 -> +5.5V` `Vref` power-on ramp cleanly without turn-on thump. Adding `R0 = 100 Ω` between `D1` and `C7` (`47 µF`) gives `-11.3 dB` extra `120 Hz` hum rejection and absorbs JAMMA `+12V` / coin-coil spikes (`0.70V` drop at `7 mA` -> `+11.0V` rail, `+5.50V` `Vref`).

```text
+12V --[D1: B140-13-F]--[R0: 100 ohm]--+-- +12V_FLT (to U1 V+, ~+11.0V)
                                       +--[C7: 47 uF 25V]-- GND
                                       +--[C17: 0.1 uF X7R]- GND
                                       +--[R1: 10 kOhm 1%]--+-- Vref (~+5.50V, to all U1 '+' pins)
                                                            +--[C8: 47 uF 25V (+ to Vref)]-- GND (0.68 Hz)
                                                            +--[C18: 0.1 uF X7R]------------ GND
                                                            +--[R2: 10 kOhm 1%]------------- GND
```

**Output Stage (L & R, both variants):** Place `330 Ω` **before** `47 µF` so the `10 MHz` CMOS op-amp output pin is isolated from cap/cable/probe capacitance:
```text
U1 OUT --[330 ohm]--[+ 47 uF -]--+-- RCA (+)
                                 +--[100 kOhm]-- GND  (f_hp ~ 0.36 Hz into 10 kOhm load)
```

### 3.3 Variant 1 Schematic: Switchable Filtered / Unfiltered (`OPA4172IDR` SOIC-14)

Wire `SW1` on the `-` summing side of `Cf1` (with `Cf1` anchored on the low-impedance op-amp output) so opening `SW1` leaves minimal stray capacitance on the `-` pin; permanent `Cc = 15 pF` C0G (`>220 kHz`) guarantees stability when `SW1` is open.

**Stage 1 - FM L & R Active Filter (`|Av1| = 0.47`; `SW1` Closed = `3.34 kHz`, Open = `226 kHz`):**
```text
                                            +--[Rf1 = 47 kOhm]-----+
                                            +--[Cc = 15 pF C0G]----+  (>220 kHz stability comp.)
                                            +--[SW1A]--[Cf1 = 1nF]-+  (SW1 on '-' side; toggle vol. down)
FM_L (Pin 3) -[C1: 10uF NP]-[Rfm: 100kOhm]-+-[2(-)] U1A [1]--------+-- FM_L_OUT (DC-coupled to Stage 2)
                                          Vref-[3(+)]

                                            +--[Rf1 = 47 kOhm]-----+
                                            +--[Cc = 15 pF C0G]----+
                                            +--[SW1B]--[Cf1 = 1nF]-+
FM_R (Pin 4) -[C2: 10uF NP]-[Rfm: 100kOhm]-+-[6(-)] U1B [7]--------+-- FM_R_OUT (DC-coupled to Stage 2)
                                          Vref-[5(+)]
```

**Stage 2 - L & R Output Summers (`Cf2 = 220 pF` = `15.4 kHz`, or `100 pF` = `33.9 kHz`):**
```text
                                         +--[Rf2 = 47 kOhm ]--+
                                         +--[Cf2 = 220 pF]----+
FM_L_OUT ---------------[47 kOhm]-----+--+-[9(-)]  U1C  [8]---+--[330 ohm]--[+ 47uF -]--+-- LEFT RCA (+)
PSG (Pin 5) -[C3: 10uF NP]-[Rpsg_L]---+ Vref-[10(+)]                                    +--[100 kOhm]-- GND
uPD (Pin 6) -[C5: 10uF NP]-[Rupd_L]---+

                                         +--[Rf2 = 47 kOhm ]--+
                                         +--[Cf2 = 220 pF]----+
FM_R_OUT ---------------[47 kOhm]-----+--+-[13(-)] U1D [14]---+--[330 ohm]--[+ 47uF -]--+-- RIGHT RCA (+)
PSG (Pin 5) -[C4: 10uF NP]-[Rpsg_R]---+ Vref-[12(+)]                                    +--[100 kOhm]-- GND
uPD (Pin 6) -[C6: 10uF NP]-[Rupd_R]---+
```

### 3.4 Variant 2 Schematic: Simple Unfiltered (`OPA2172IDR` SOIC-8)

Single summing stage (`|Av| = 0.47` for FM, `f_c = 33.9 kHz` via `47 kΩ || 100 pF` C0G):
```text
                                         +--[Rf = 47 kOhm ]---+
                                         +--[Cf = 100 pF C0G]-+  (33.9 kHz: flat to 20 kHz, rejects 320 kHz DAC)
FM_L (Pin 3) -[C1: 10uF NP]-[100kOhm]-+--+-[2(-)] U1A [1]-----+--[330 ohm]--[+ 47uF -]--+-- LEFT RCA (+)
PSG  (Pin 5) -[C3: 10uF NP]-[Rpsg_L]--+ Vref-[3(+)]                                     +--[100 kOhm]-- GND
uPD  (Pin 6) -[C5: 10uF NP]-[Rupd_L]--+

                                         +--[Rf = 47 kOhm ]---+
                                         +--[Cf = 100 pF C0G]-+
FM_R (Pin 4) -[C2: 10uF NP]-[100kOhm]-+--+-[6(-)] U1B [7]-----+--[330 ohm]--[+ 47uF -]--+-- RIGHT RCA (+)
PSG  (Pin 5) -[C4: 10uF NP]-[Rpsg_R]--+ Vref-[5(+)]                                     +--[100 kOhm]-- GND
uPD  (Pin 6) -[C6: 10uF NP]-[Rupd_R]--+
```

- **Coupling & gain notes:** Six separate `10 µF` bipolar (non-polarized) audio electrolytics block DC without X5R/X7R distortion or L/R bleed. Start `Rfm`/`Rpsg`/`Rupd` at `100 kΩ` and finalize after Part 4 bench `Vpp` checks (if `MOL <= 1.2 Vpp`, lower `Rfm` to `47 kΩ` for `~1.0x` gain while keeping `Rpsg`/`Rupd >= 33 kΩ`).

### 3.5 Verified DigiKey Bill of Materials (Both Variants, Hybrid SMD + THT)

| Qty (V1 / V2) | Ref | Part / Spec | MPN (Manufacturer) | Pkg | Usage |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 / 0 | `U1` (V1) | Quad op-amp (4.5-36V, RRO, GND-sensing, no phase reversal) | `OPA4172IDR` (TI) | SOIC-14 | Variant 1 Stages 1 & 2 |
| 0 / 1 | `U1` (V2) | Dual op-amp (4.5-36V, RRO, GND-sensing, no phase reversal) | `OPA2172IDR` (TI) | SOIC-8 | Variant 2 single summer |
| 1 / 1 | `D1` | 40V 1A Schottky diode | `B140-13-F` (Diodes Inc.) | SMA | `+12V` reverse-polarity guard |
| 6 / 6 | `C1-C6` | `10 µF` 50V **Bipolar (NP)** audio electrolytic | `UES1H100MPM1TD` (Nichicon Muse ES) | Radial THT | `MOL`, `MOR`, `PSG` L/R, `uPD` L/R |
| 4 / 4 | `C7-C10` | `47 µF` 25V low-ESR electrolytic | `EEU-FR1E470` (Panasonic FR) | Radial THT | `+12V_FLT`, `Vref`, RCA L/R out |
| 2 / 0 | `C11-C12` | `1 nF` 50V 5% **C0G/NP0** ceramic | `C0805C102J5GACTU` (KEMET) | 0805 | V1 `Cf1` (`3.39 kHz` FM LPF) |
| 2 / 0 | `C13-C14` | `15 pF` 50V 5% **C0G/NP0** ceramic | `C0805C150J5GACTU` (KEMET) | 0805 | V1 `Cc` (Stage 1 stability) |
| 2 / 0 | `C15-C16` | `220 pF` 50V 5% **C0G/NP0** ceramic | `C0805C221J5GACTU` (KEMET) | 0805 | V1 `Cf2` (`15.4 kHz` out LPF) |
| 0 / 2 | `C15-C16` | `100 pF` 50V 5% **C0G/NP0** ceramic | `C0805C101J5GACTU` (KEMET) | 0805 | V2 `Cf` (`33.9 kHz` unfiltered) |
| 2 / 2 | `C17-C18` | `0.1 µF` 50V 10% X7R ceramic | `CC0805KRX7R9BB104` (Yageo) | 0805 | `+12V_FLT` & `Vref` decoupling |
| 1 / 1 | `R0` | `100 Ω` 1% 1/8W resistor | `AC0805FR-07100RL` (Yageo) | 0805 | `+12V_FLT` RC ripple/spike filter |
| 2 / 2 | `R1-R2` | `10 kΩ` 1% 1/8W resistor | `RC0805FR-0710KL` (Yageo) | 0805 | `Vref` half-supply divider |
| 6 / 2 | `R3-R8` | `47 kΩ` 1% 1/8W resistor | `RC0805FR-0747KL` (Yageo) | 0805 | V1: `2x Rf1, 2x FM, 2x Rf2` / V2: `2x Rf` |
| 8 / 8 | `R9-R16` | `100 kΩ` 1% 1/8W resistor | `RC0805FR-07100KL` (Yageo) | 0805 | `2x Rfm`, `2x Rpsg`, `2x Rupd`, `2x` bleed |
| 2 / 2 | `R17-R18` | `330 Ω` 1% 1/8W resistor | `RC0805FR-07330RL` (Yageo) | 0805 | Op-amp output isolation (before `47 µF`) |
| 1 / 0 | `SW1` | DPDT slide switch | `JS202011CQN` (C&K) | THT | V1 Filtered / Unfiltered toggle |
| 1 / 1 | `J1` | Dual RCA jack (Red=R, White=L), right-angle | `RCJ-2223` (Same Sky / CUI) | THT | Line-level stereo out (shields to `GND`) |
| 1 / 1 | `J2` | 6-pin 2.5 mm shrouded header (+ `XHP-6` + 6x `SXH-001T-P0.6`) | `B6B-XH-A` (JST) | THT | Pluggable C2 tap harness |

---

## Part 4: Bench Verification, Oscilloscope & Supergun Calibration Guide (`171-5992A`)

> **Printable 1-page version:** [`docs/bench-checklist.md`](./bench-checklist.md)

### 4.1 Safety Rules
- **BTL (`IC8` `TDA1518`):** JAMMA Pin 10 (`SPK+`) and Pin L (`SPK-`) are both actively driven out-of-phase. **Never tie `SPK-` to GND or clip an oscilloscope ground lead to `SPK-`.**
- **Oscilloscope:** Always clip probe ground to **JAMMA GND** (Pins 1/2/27/28) after confirming with power off that logic ground can safely share earth with a grounded bench scope clip (keep protective earth intact). Use **10x probes** on `IC6`/`IC9`. To view BTL speaker audio, use **CH1 (`SPK+`) - CH2 (`SPK-`)** math with both grounds on JAMMA GND.
- **Supergun recording:** Use the supergun's **attenuated/isolated line-level RCA out** (not raw BTL). Set `VR1`/`RV1` (~25–40%, verify no clipping on `SOUND 004`, peaks `-12` to `-6 dBFS`) and **do not touch `VR1` or interface gain** across FM, PSG, and `uPD7759` takes.

### 4.2 Power-OFF PCB Verification (Multimeter Continuity / Ω, PCB Unplugged)

| # | Test Point | Expected / Safe | Measured |
| :---: | :--- | :--- | :--- |
| 1 | `IC6` Pin 20 (`MOR`) to `GND`, `+5V`, Pin 21 (`MOL`) | Open / High-Z (NC). *Isolate pin if shorted.* | `________` |
| 2 | `IC6` Pin 19 (`A.GND`) to JAMMA `GND` | Record Ω *(determines RCA shield ground strategy)* | `________` |
| 3 | `IC6` Pin 21 (`MOL`) to `IC9` input network | Trace & record `Rfm`, `Rf1`, `Cf1` designators/values | `________` |
| 4 | `IC9` part marking | Likely `TL084CN` (or `TL074`/`LM324`/`uPC324`) | `________` |
| 5 | `IC7` (`uPD7759C`) `AVO`/`REF` to `IC9` | Confirm DIP-40 pins via continuity | `________` |
| 6 | `IC14` (`315-5313`) PSG to `IC9` | Trace to mixing resistor leg near `IC9` | `________` |
| 7 | Stock `IC9` feedback RC pairs (`R_f` \|\| `C_f`) | Record printed/measured values *(verify `f_c` live in 4.4)* | FM: `___kΩ/___nF`<br>Sum: `___kΩ/___pF` |

### 4.3 Power-ON Rails & `IC9` Node Map via `SOUND TEST`
1. **Rails (DC Volts vs. JAMMA GND):** `IC9` Pin 4 (`VCC+`, expect `+12V`): `____V` | Pin 11 (`VCC-`, `0V` or `-5V`): `____V` | Pins 3/5/10/12 (`Vref`, `~+6V` or `0V`): `____V`.
2. **Enter `TEST SYSTEM / OUTPUT TEST / SOUND TEST`:** Press **Test**, move cursor with **Stick Up/Down** (or **Service**), press **Start** (or **Test**) to open **`OUTPUT TEST`** (4th below `EXIT`), then **`SOUND TEST`** (2nd below `EXIT`). Controls: Stick selects ID, **Start / Btn 1** plays, **Btn 2** clears.
3. **Verified Isolated Chip IDs** *(verified in BizHawk on `puyopuy2`)*:

| Chip | Menu ID | Behavior |
| :--- | :--- | :--- |
| **`YM3438` (FM)** | **`SOUND 004`** | Full-length looping 6-ch stereo FM BGM (`SOUND 000`–`002` are short jingles). **Btn 2** silences. |
| **`315-5313` (PSG)** | **`SOUND 020`** | Isolated pure PSG SFX (raw `0x27`; note `SOUND 049` raw `0x46` is FM, and `025`/`031` mix FM+PSG). Tap **Start / Btn 1**, clear with **Btn 2**. |
| **`uPD7759` (ADPCM)** | **`VOICE 000`** | Isolated ADPCM speech sample. Tap **Start / Btn 1** to trigger. |

4. **Map `IC6` `MOL` and `IC9` outputs** (scope AC-coupled, 10x, `500 mV/div`, `2 ms/div`) while triggering each ID above:

| Pin | `SOUND 004` (FM) | `SOUND 020` (PSG) | `VOICE 000` (uPD) | Role & `Vpp` |
| :---: | :---: | :---: | :---: | :--- |
| **`IC6` Pin 21 (`MOL`)** | Y / N | - | - | Raw FM (`___ Vpp`) |
| **`IC9` Pin 1** | Y / N | Y / N | Y / N | `________` (`___ Vpp`) |
| **`IC9` Pin 7** | Y / N | Y / N | Y / N | `________` (`___ Vpp`) |
| **`IC9` Pin 8** | Y / N | Y / N | Y / N | `________` (`___ Vpp`) |
| **`IC9` Pin 14** | Y / N | Y / N | Y / N | `________` (`___ Vpp`) |

*(PSG-only pin = buffered PSG tap; `uPD`-only pin = buffered `uPD7759` tap; if no `IC9` pin is PSG-only, note the resistor leg where PSG enters `IC9`.)*

### 4.4 Live Oscilloscope Filter Cutoff (`f_c`) Measurement (Zero Desoldering)
1. **CH1** (10x, AC) on `IC6` Pin 21 (`MOL`, raw unfiltered FM); **CH2** (10x, AC) on `IC9` FM-stage output (or `VR1` wiper, filtered by `IC9`).
2. Play **`SOUND 004`** (loops continuously); open scope **FFT** (Hanning, `0–25 kHz`, 16–32 averages).
3. Reference `CH2 − CH1` at **500 Hz – 1 kHz** (`0 dB`), then locate the **`-3.0 dB`** point:
   - Passband ratio (`1 kHz`): `____ dB` | FM `-3 dB` cutoff `f_c`: `____ kHz` *(expect ~3.39 kHz)* | `10 kHz` attenuation vs. `1 kHz`: `____ dB` *(expect `~-9.5 dB` 1st-order / `~-10.9 dB` 2nd-order)*.
4. *(Optional)* Repeat on PSG/`uPD7759` node vs. `VR1` wiper (`SOUND 020` / `VOICE 000`) to confirm upper cutoff (`~15.9 kHz`).

### 4.5 Supergun WAV Recording - FM / PSG / `uPD7759` Balance Calibration
1. Record **one continuous raw 16/24-bit WAV** (`44.1` or `48 kHz`, AGC/EQ off, fixed `VR1` & interface gain) on **stock mono `puyopuy2` EPROMs** (do **not** calibrate from loudness-matched WAVs or demo FLACs):
   - `0:00-0:05` Silence | `0:05-0:15` **`SOUND 004`** (then **Btn 2** Clear, 2s pause) | `0:17-0:25` **`SOUND 020`** x3-5 plays (clear between plays) | `0:27-0:35` **`VOICE 000`** x3-5 plays.
2. Measure active RMS (`dBFS`) of each segment (`L_FM`, `L_PSG`, `L_UPD`) and compute real-board reference ratios:
   - `Ref_PSG_vs_FM = L_PSG - L_FM`, `Ref_UPD_vs_FM = L_UPD - L_FM`.
3. **Daughterboard resistor trim (`Rpsg`, `Rupd`):** Keep **stock mono EPROMs** installed (avoids stereo panning / Table 1 loudness offset) and set `SW1` to **Filtered**, record the same sequence from one RCA channel (`Mod_ratio`), let `Delta_dB = Mod_ratio - Ref_ratio`, and if `|Delta_dB| > 1.0 dB` adjust both L & R resistors:
   `R_new = R_old * 10^(+Delta_dB / 20)`
4. **BizHawk / MAME gain calibration:** Compare `Ref_ratio` against raw BizHawk **Mono Filtered** captures of the same selections (`SOUND 020` is not in the demo suite; capture it separately in Sound Test) and update `m_vdp`/`m_upd7759` `add_route` gains in [`emu/bizhawk-libmame-segac2-stereo.patch`](../emu/bizhawk-libmame-segac2-stereo.patch):
   `gain_new = 0.50 * 10^((Ref_ratio - Mame_ratio) / 20)`

### 4.6 Prototype Bring-Up & Post-Mod EPROM Check
Test the assembled daughterboard standalone on a current-limited `+12V` supply into a dummy line load first (verify `+11.0V` rail, `+5.5V` `Vref`, `0V` DC at RCA, no oscillation or switching pop) before attaching it to the C2 PCB. Then install stereo EPROMs (`epr-17240.ic31` + `epr-17241.ic32`), confirm **`TEST SYSTEM / MEMORY TEST`** (`IC31: GOOD`, `IC32: GOOD`), and verify `SOUND 038` (Right), `SOUND 043` (Left), and centered `VOICE 000` on RCA.
