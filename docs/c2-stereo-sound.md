# Sega System C2 (`171-5992A`) Stereo Audio - Technical Reference & Hardware Blueprint

> **Status:** The emulator core is working - see [`README.md`](../README.md) and [`emu/README.md`](../emu/README.md). Parts 2-4 below cover the in-progress real-hardware mod; real-PCB bench measurements will also be used to verify the emulator's chip mix gains.
>
> **Safety Rule:** Official Sega schematics for `171-5880B` / `171-5992A` are not public. Every pin, IC, and register below is verified from ROM disassembly, MAME `segac2.cpp`, datasheets, and PCB photos. Anything board-revision-dependent is marked **[BENCH-VERIFY]** - confirm with a multimeter before soldering.

**Reference Schematic (`docs/c2-hardware/`):**
- [`mega_amp_ym3438_system_c2_schematic.jpg`](./c2-hardware/mega_amp_ym3438_system_c2_schematic.jpg) - "Mega Amp - ASIC YM3438 Version (System C-2)" v1.0 schematic (2013-01-14) by **Ace & Villahed94** (Sega-16 Forums), documenting the two-stage System C-2 filter (`47 kOhm || 1000 pF = 3.39 kHz` FM LPF + `100 kOhm || 100 pF = 15.92 kHz` output summer).

---

## Part 1: ROM Disassembly & Software Patch

### 1.1 Identical Sound Bank & Exact Driver Diffs (C2 vs. Mega Drive v1.1 JP)
- Both load Compile's 68000 sound driver at `0x046000` (init `0x046000`, tick `0x046004`) and sound bank at `0x048000`-`0x07FFFF` (**0 byte differences** across `0x38000` bytes).
- Pointer table (`0x049284`, 135 entries): **25 entries** hard-pan Left (`0x80`) or Right (`0x40`) in headers (23 L, 24 R, 214 C `0xC0`), including BGM #1-12, #14, #15 and SFX #57, #61, #62, #64, #76, #78, #79, #109-112; bytecode command `0x9F` (`0x0464e2` to `0x0466fa`) also pans dynamically mid-song.
- Stock C2 only wires `YM3438` Pin 21 (`MOL`); Pin 20 (`MOR`) is NC. Auditing every `$f(a0)` / `$B4+ch` access reveals **only two mono-downmix instructions** in the C2 driver:
  1. **`0x0470a4` (`ori.b #$c0, d0`):** Forces L+R (`$C0`) before writing `$B4+ch` (MD `0x0470f2` writes `$f(a0)` directly).
  2. **`0x047018` (`addi.b #$20, d4`):** Shifts originally L/R channels (`$f(a0) & $C0 != $C0`) from TL Table 0 (`0x047594`) to Table 1 (`0x0475b4`, `+2` to `+6` TL = `+1.5` to `+4.5 dB` extra attenuation so mono summing doesn't clip; MD `0x047062` uses a single table at `0x047670`).

### 1.2 Patch Table & Verification (`patch_stereo.py`)

| ROM Addr | Original | Instruction | Patched | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `0x047018` | `06 04 00 20` | `addi.b #$20, d4` | `4E 71 4E 71` (`nop; nop`) | Restore normal stereo TL table |
| `0x0470a4` | `00 00 00 C0` | `ori.b #$c0, d0` | `4E 71 4E 71` (`nop; nop`) | Pass original L/R pan bits (`$80`/`$40`/`$C0`) to `$B4+ch` |
| `0x0001f8` | `24 0C EB 1F` *(JP)* | EPROM checksums (`IC32`/`IC31`) | `BA A8 C9 21` *(JP stereo)* | Passes `TEST SYSTEM / MEMORY TEST` (`GOOD`) |

- **Command:** `py patch_stereo.py puyopuy2.zip` writes `puyopuy2s.zip` (`epr-17241.ic32` CRC `6e21458c`, `epr-17240.ic31` CRC `9ab89364`).
- **Live MAME verification (900 frames, 32,656 YM3438 writes on `$840100`-`$840107`):** Stock `$B4`-`$B6` = `L:0, R:0, C:2948`; Patched = `L:611, R:630, C:1707` (total `2,948`). `MEMORY TEST` + VDP SOVR check: `RESULT: PASS`.
> **Safety:** Do **not** run stereo-patched EPROMs (`puyopuy2s`) on an unmodded mono C2 board - hard-right (`0x40`) instruments and sound effects will be silent on JAMMA until `YM3438` Pin 20 (`MOR`) is wired.

---

## Part 2: System C2 Audio Hardware Architecture

| Ref | IC | Pkg | Clock | Verified Pin & Electrical Notes |
| :--- | :--- | :--- | :--- | :--- |
| **`IC6`** | **`YM3438`** (OPN2C) | DIP-24 | `XL2/7` = `7.67045 MHz` | 6-ch CMOS FM. **Pin 20 = `MOR` (R, NC)**, **Pin 21 = `MOL` (L)**, Pin 19 = `A.GND`, Pin 22 = `A.VCC` (+5V), Pin 23 = `VCC` (+5V), Pins 1 & 12 = `GND`. **CMOS push-pull** - never add YM2612 pull-down resistors to GND (causes clipping). |
| **`IC7`** | **`uPD7759C`** | DIP-40 | `XL1` = `640 kHz` | ADPCM speech (mono). `AVO` is a **current-sink output** scaled by `REF`. **[BENCH-VERIFY]** DIP-40 pins (`AVO`=17, `REF`=16 vs. 29/28 on QFP-52) via continuity to `IC9`. |
| **`IC14`** | **`315-5313`** | QFP-128 | `XL2` = `53.693175 MHz` | VDP + SN76489 PSG (mono). **[BENCH-VERIFY]** Cited Pins 95 (`PSG`) / 96 (`AGS`) - do not solder to QFP; trace to `IC9` input resistor. |
| **`IC9`** | **`TL084CN`** *(or equiv.)* | DIP-14 | - | Quad op-amp (`TL084CN` on `171-5880B`; **[BENCH-VERIFY]** marking & Pin 4 `VCC+` / Pin 11 `VCC-` rails on `171-5992A`, typically `+12V`/GND or `+12V`/`-5V`). Filters & sums FM, PSG, `uPD7759` before `VR1`/`RV1`. |
| **`IC8`** | **`TDA1518` / `BQ`** | SIL-13 | - | Class-B **BTL mono** power amp (24W max) driving JAMMA Pin 10 (`SPK+`) & Pin L (`SPK-`). Pin 10 = `+12V`, Pin 11 = Mute, Pins 5 & 9 = `OUT1`/`OUT2`. **Never ground `OUT1`/`OUT2`.** |

**Stock Analog Filter Profile:** **FM = ~3.39 kHz** LPF (`47 kOhm || 1000 pF`); **PSG & `uPD7759` = ~15.92 kHz** upper cutoff (`100 kOhm || 100 pF`).
- Primary community references (**Ace & Villahed94**, Sega-16 Forums):
  - Local schematic: [`docs/c2-hardware/mega_amp_ym3438_system_c2_schematic.jpg`](./c2-hardware/mega_amp_ym3438_system_c2_schematic.jpg) ("Mega Amp - ASIC YM3438 Version (System C-2)" v1.0, 2013-01-14)
  - [System C-2 Mega Amp demo & filter breakdown (YouTube)](https://www.youtube.com/watch?v=bYlES9yxoQI)
  - [Sega-16 Forums: Introducing the Mega Amp](https://www.sega-16forums.com/forum/general-discussion/tech-aid/25356-introducing-the-mega-amp-the-universal-genesis-audio-circuit?26568=)
  - [Sega-16 Forums: Mega Amp 2.0](https://www.sega-16forums.com/forum/general-discussion/tech-aid/30842-take-your-genesis-audio-to-the-next-level-the-mega-amp-2-0-is-here?31989=)

---

## Part 3: Reversible Line-Level Stereo RCA Daughterboard

Do **not** repurpose JAMMA speaker pins (BTL short risk on mono harnesses). Instead, build a single-IC (**`TL074CN`**, `+12V`, zero PCB trace cuts) daughterboard matching C2's exact split-filter response (**3.39 kHz** FM L/R + **15.4 kHz** centered PSG & `uPD7759`) to dual RCA jacks. Turn `VR1`/`RV1` to minimum while using RCA out.

### 3.1 Signal Taps (Complete Part 4.2-4.3 Bench Checks First)
1. **FM Left:** `IC6` Pin 21 (`MOL`). *(100 kOhm input resistors make parallel loading negligible; optionally lift one leg of stock `MOL` input R/C for exact L/R load symmetry.)*
2. **FM Right:** `IC6` Pin 20 (`MOR`, verified NC).
3. **PSG (Center):** Buffered PSG node on `IC9` (from Section 4.3).
4. **`uPD7759` (Center):** Buffered `uPD7759` node on `IC9` (after onboard I-to-V stage).
5. **`AGND` & `+12V`:** Tap `AGND` near `IC6` Pin 19 / `IC9`, `+12V` decoupled locally with `0.1 uF` + `47 uF` 25V+. *(Never run `TL074CN` on `+5V` single supply.)*

### 3.2 Schematic (`TL074CN` DIP-14: Pin 4 = `+12V`, Pin 11 = `AGND`)

**Virtual Ground (`Vref = +6.0V`; connect to ALL 4 `+` pins: 3, 5, 10, 12; never tie `+` to GND on single supply):**
```text
+12V --[10 kOhm 1%]--+-- Vref (+6.0V)
                   +--[47 uF 25V+ (+ to Vref)]-- AGND  (f_c = 0.68 Hz)
                   +--[0.1 uF ceramic]---------- AGND
                   +--[10 kOhm 1%]---------------- AGND
```

**Stage 1 - FM L & R Active `3.39 kHz` LPF (`|Av| = 0.47`, `~4 Vpp` CMOS scaled to `~1.9 Vpp` / `~0.67 Vrms` line level):**
```text
                                      +--[Rf1 = 47 kOhm]--+
                                      +--[Cf1 = 1 nF ]--+  (f_c = 3,386 Hz)
YM3438 Pin 21 (MOL) -[10uF NP]-[100kOhm]-+-[2(-)] A [1]---+-- FM_L_FILT (DC-coupled to Stage 2)
                                     Vref-[3(+)]

                                      +--[Rf1 = 47 kOhm]--+
                                      +--[Cf1 = 1 nF ]--+  (f_c = 3,386 Hz)
YM3438 Pin 20 (MOR) -[10uF NP]-[100kOhm]-+-[6(-)] B [7]---+-- FM_R_FILT (DC-coupled to Stage 2)
                                     Vref-[5(+)]
```

**Stage 2 - L & R Output Summers (`15.4 kHz` upper cutoff) + RCA Out:**
```text
                                   +--[Rf2 = 47 kOhm ]--+
                                   +--[Cf2 = 220 pF]--+  (f_c = 15.4 kHz)
FM_L_FILT ------------[47 kOhm]--+---+-[9(-)]  C  [8]---+--[+ 47uF -]--[330 ohm]--+-- LEFT RCA (+)
Buffered PSG -[10uF NP]-[Rpsg]-+  Vref-[10(+)]                                +--[100 kOhm]-- AGND
Buffered uPD -[10uF NP]-[Rupd]-+

                                   +--[Rf2 = 47 kOhm ]--+
                                   +--[Cf2 = 220 pF]--+  (f_c = 15.4 kHz)
FM_R_FILT ------------[47 kOhm]--+---+-[13(-)] D [14]---+--[+ 47uF -]--[330 ohm]--+-- RIGHT RCA (+)
(from PSG 10uF NP) -----[Rpsg]-+  Vref-[12(+)]                                +--[100 kOhm]-- AGND
(from uPD 10uF NP) -----[Rupd]-+
```

- **Coupling notes:** `10 uF NP` (non-polarized) prevents reverse-biasing across `YM3438` (~2.5V) / `IC9` / `Vref` (+6.0V) (`f_hp = 0.16-0.32 Hz`). Output `47 uF` **`+` faces op-amp** (`+6.0V`), **`-` faces `330 ohm`** (`0V` DC via `100 kOhm` bleed; `f_hp = 0.33 Hz` into `10 kOhm` load). Start `Rpsg`/`Rupd` at matched `100 kOhm` pairs and trim via Section 4.5.

### 3.3 Bill of Materials

| Qty | Part | Spec | Usage |
| :---: | :--- | :--- | :--- |
| 1 | Quad JFET op-amp | `TL074CN` (DIP-14) | Stages 1 & 2 (`+12V` / `AGND`) |
| 4 | Input coupling cap | `10 uF` 25V+ **Non-Polarized** | `MOL`, `MOR`, `PSG`, `uPD7759` |
| 2 | Stage 1 LPF cap | `1 nF` 50V C0G/NP0 ceramic | `Cf1` L & R (`3.39 kHz`) |
| 2 | Stage 2 LPF cap | `220 pF` 50V C0G/NP0 ceramic | `Cf2` L & R (`15.4 kHz`) |
| 4 | Electrolytic cap | `47 uF` 25V+ | 2x RCA out, 1x `Vref`, 1x `+12V` bulk |
| 2 | Decoupling cap | `0.1 uF` 50V ceramic | Pin 4 (`+12V`) & `Vref` to `AGND` |
| 2 | Resistor | `10 kOhm` 1% metal film | `Vref` `+6.0V` divider |
| 6 | Resistor | `47 kOhm` 1% metal film | `2x Rf1`, `2x` FM sum, `2x Rf2` |
| 8 | Resistor | `100 kOhm` 1% metal film | `2x Rfm`, `2x Rpsg`, `2x Rupd`, `2x` RCA bleed |
| 2 | Resistor | `330 ohm` 1% metal film | RCA output series protection |
| 1 | Connector | Dual RCA jacks (Red=R, White=L) | Shields to `AGND` |

---

## Part 4: Bench Verification, Oscilloscope & Supergun Calibration Guide (`171-5992A`)

### 4.1 Safety Rules
- **BTL (`IC8` `TDA1518`):** JAMMA Pin 10 (`SPK+`) and Pin L (`SPK-`) are both actively driven out-of-phase. **Never tie `SPK-` to GND or clip an oscilloscope ground lead to `SPK-`.**
- **Oscilloscope:** Always clip probe ground to **JAMMA GND** (Pins 1/2/27/28) or `AGND`. Use **10x probes** on `IC6`/`IC9`. To view BTL speaker audio, use **CH1 (`SPK+`) - CH2 (`SPK-`)** math with both grounds on JAMMA GND.
- **Supergun recording:** Use the supergun's **attenuated/isolated line-level RCA out** (not raw BTL). Set `VR1`/`RV1` (~25-40%, verify no clipping on `SOUND 004`, peaks `-12` to `-6 dBFS`) and **do not touch `VR1` or interface gain** across FM, PSG, and `uPD7759` takes.

### 4.2 Power-OFF PCB Verification (Multimeter Continuity / ohm, PCB Unplugged)

| # | Test Point | Expected / Safe | Measured |
| :---: | :--- | :--- | :--- |
| 1 | `IC6` Pin 20 (`MOR`) to `GND`, `+5V`, Pin 21 (`MOL`) | Open / High-Z (NC). *Isolate pin if shorted.* | `________` |
| 2 | `IC6` Pin 21 (`MOL`) to `IC9` input network | Trace & record `Rfm`, `Rf1`, `Cf1` designators/values | `________` |
| 3 | `IC9` part marking | Likely `TL084CN` (or `TL074`/`LM324`/`uPC324`) | `________` |
| 4 | `IC7` (`uPD7759C`) `AVO`/`REF` to `IC9` | Confirm DIP-40 pins via continuity | `________` |
| 5 | `IC14` (`315-5313`) PSG to `IC9` | Trace to mixing resistor leg near `IC9` | `________` |
| 6 | Stock `IC9` feedback RC pairs (`R_f` || `C_f`) | Record printed/measured values *(verify `f_c` live in 4.4)* | FM: `___kOhm/___nF`<br>Sum: `___kOhm/___pF` |

### 4.3 Power-ON Rails & `IC9` Node Map via `SOUND TEST`
1. **Rails (DC Volts vs. JAMMA GND):** `IC9` Pin 4 (`VCC+`, expect `+12V`): `____V` | Pin 11 (`VCC-`, `0V` or `-5V`): `____V` | Pins 3/5/10/12 (`Vref`, `~+6V` or `0V`): `____V`.
2. **Enter `TEST SYSTEM / OUTPUT TEST / SOUND TEST`:** Press **Test**, move cursor with **Stick Up/Down** (or **Service**), press **Start** (or **Test**) to open **`OUTPUT TEST`** (4th below `EXIT`), then **`SOUND TEST`** (2nd below `EXIT`). Controls: Stick selects ID, **Start / Btn 1** plays, **Btn 2** clears.
3. **Verified Isolated Chip IDs** *(verified in BizHawk on `puyopuy2`)*:

| Chip | Menu ID | Behavior |
| :--- | :--- | :--- |
| **`YM3438` (FM)** | **`SOUND 004`** | Full-length looping 6-ch stereo FM BGM (`SOUND 000`-`002` are short jingles). **Btn 2** silences. |
| **`315-5313` (PSG)** | **`SOUND 049`** | Loud 3-ch pure PSG SFX. Tap **Start / Btn 1** to trigger. |
| **`uPD7759` (ADPCM)** | **`VOICE 000`** | Isolated ADPCM speech sample. Tap **Start / Btn 1** to trigger. |

4. **Map `IC9` outputs** (scope AC-coupled, 10x, `500 mV/div`, `2 ms/div`) while triggering each ID above:

| `IC9` Pin | `SOUND 004` (FM) | `SOUND 049` (PSG) | `VOICE 000` (uPD) | Role & `Vpp` |
| :---: | :---: | :---: | :---: | :--- |
| **Pin 1** | Y / N | Y / N | Y / N | `________` (`___ Vpp`) |
| **Pin 7** | Y / N | Y / N | Y / N | `________` (`___ Vpp`) |
| **Pin 8** | Y / N | Y / N | Y / N | `________` (`___ Vpp`) |
| **Pin 14** | Y / N | Y / N | Y / N | `________` (`___ Vpp`) |

*(PSG-only pin = buffered PSG tap; `uPD`-only pin = buffered `uPD7759` tap; if shared before FM, one matched pair of Stage 2 resistors handles both.)*

### 4.4 Live Oscilloscope Filter Cutoff (`f_c`) Measurement (Zero Desoldering)
1. **CH1** (10x, AC) on `IC6` Pin 21 (`MOL`, raw FM); **CH2** (10x, AC) on `IC9` FM-stage output (or `VR1` wiper).
2. Play **`SOUND 004`** (loops continuously); open scope **FFT** (Hanning, `0-25 kHz`, 16-32 averages).
3. Reference `CH2 - CH1` at **500 Hz - 1 kHz** (`0 dB`), then locate the **`-3.0 dB`** point:
   - Passband ratio (`1 kHz`): `____ dB` | FM `-3 dB` cutoff `f_c`: `____ kHz` *(expect ~3.39 kHz)* | `10 kHz` attenuation vs. `1 kHz`: `____ dB` *(expect `~-9.5 dB` 1st-order / `~-10.9 dB` 2nd-order)*.
4. *(Optional)* Repeat on PSG/`uPD7759` node vs. `VR1` wiper (`SOUND 049` / `VOICE 000`) to confirm upper cutoff (`~15.9 kHz`).

### 4.5 Supergun WAV Recording - FM / PSG / `uPD7759` Balance Calibration
1. Record **one continuous 16/24-bit WAV** (`44.1` or `48 kHz`, AGC/EQ off, fixed `VR1` & interface gain) on **stock mono `puyopuy2` EPROMs**:
   - `0:00-0:05` Silence | `0:05-0:15` **`SOUND 004`** (then **Btn 2** Clear, 2s pause) | `0:17-0:25` **`SOUND 049`** x5 taps (~1.5s apart, 2s pause) | `0:27-0:35` **`VOICE 000`** x5 taps.
2. Measure active RMS (`dBFS`) of each segment (`L_FM`, `L_PSG`, `L_UPD`) and compute real-board reference ratios:
   - `Ref_PSG_vs_FM = L_PSG - L_FM`, `Ref_UPD_vs_FM = L_UPD - L_FM`.
3. **Daughterboard resistor trim (`Rpsg`, `Rupd`):** Keep **stock mono EPROMs** installed (avoids stereo panning / Table 1 loudness offset), record the same 35s sequence from one RCA channel (`Mod_ratio`), let `Delta_dB = Mod_ratio - Ref_ratio`, and if `|Delta_dB| > 1.0 dB` adjust both L & R resistors:
   `R_new = R_old * 10^(+Delta_dB / 20)`
4. **BizHawk / MAME gain calibration:** Compare `Ref_ratio` against BizHawk `puyopuy2` WAV (`Mame_ratio`) and update `m_vdp`/`m_upd7759` `add_route` gains in [`emu/bizhawk-libmame-segac2-stereo.patch`](../emu/bizhawk-libmame-segac2-stereo.patch):
   `gain_new = 0.50 * 10^((Ref_ratio - Mame_ratio) / 20)`

### 4.6 Post-Mod EPROM Check
Install stereo EPROMs (`epr-17240.ic31` + `epr-17241.ic32`) and confirm **`TEST SYSTEM / MEMORY TEST`**: `IC31: GOOD`, `IC32: GOOD`.
