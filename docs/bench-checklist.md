# System C2 (`171-5992A`) Stereo Daughterboards - Complete One-Shot Bench Checklist

Full reference: `docs/c2-stereo-sound.md` (Parts 3-4). Covers everything needed for **both** Variant 1 (Switchable Filtered/Unfiltered) and Variant 2 (Simple Unfiltered) in one bench session.

> **SAFETY:** Never clip an oscilloscope or meter ground lead to JAMMA `SPK-` (Pin L); `IC8` (`TDA1518`) is a BTL speaker amp. Always clip ground to **JAMMA GND** (Pins 1, 2, 27, or 28) after confirming with power off that logic ground can safely share earth with your scope clip (keep protective earth intact).

---

## Step 1: Power-OFF Checks (Multimeter, Board Unplugged)

- [ ] **PCB revision silkscreen** (`171-5992A` / `171-5880B`): `____________` | `IC6` socketed? Y/N | `IC9` socketed? Y/N
- [ ] **`IC6` (`YM3438`, DIP-24) Pin 20 (`MOR`)** (expect Open / High-Z, NC):
  - Pin 20 to JAMMA `GND`: `________` | to `+5V`: `________` | to Pin 21 (`MOL`): `________`
  - Any PCB trace, via, or unpopulated pad connected to Pin 20? `____________________________`
- [ ] **`IC6` Pin 19 (`A.GND`) to JAMMA `GND` resistance:** `________ Ω`
- [ ] **`IC9` (DIP-14 quad op-amp) exact part marking:** `____________________`
- [ ] **Trace `IC6` Pin 21 (`MOL`) -> `IC9`:** series/shunt R & C markings/values: `____________________________`
- [ ] **Trace `IC9` feedback RC pairs (`Rf || Cf`):** FM stage: `___ kΩ / ___ nF` | Sum stage: `___ kΩ / ___ pF`
- [ ] **Continuity trace `IC7` (`uPD7759C`, DIP-40) -> `IC9`:** Pin 16 (`REF`) & Pin 17 (`AVO`) destination: `________________`
- [ ] **Continuity trace `IC14` (`315-5313`) PSG -> `IC9`:** mixing resistor designator & value: `________________`

---

## Step 2: Power-ON DC Rails, Tap Biases & Rail Ripple (Ground on JAMMA GND)

- [ ] **DC Rails (Multimeter):** `+5V`: `______ V` | `IC9` Pin 4 (`VCC+`, ~`+12V`): `______ V` | `IC9` Pin 11 (`VCC-`, `0V`/`-5V`): `______ V` | `IC9` `+` Pins 3/5/10/12 (`Vref`): `______ V`
- [ ] **Tap DC Bias (Multimeter, idle):** `IC6` Pin 21 (`MOL`): `____ V` | Pin 20 (`MOR`): `____ V` | `IC9` Pins 1/7/8/14: `____ / ____ / ____ / ____ V` | PSG resistor (signal side): `____ V`
- [ ] **Rail AC Ripple & `A.GND` Noise (Scope, 10x, AC-coupled):**
  - JAMMA `+12V` ripple (`VR1` min / normal): `______ mVpp` / `______ mVpp` @ `______ Hz`
  - JAMMA `+5V` ripple: `______ mVpp` @ `______ Hz`
  - `IC6` Pin 19 (`A.GND`) vs JAMMA `GND` during `SOUND 004`: `______ mVpp`

---

## Step 3: Power-ON Signal Map, `MOL`/`MOR` Symmetry & `IC9` Filter `f_c` (Scope, 10x, AC-Coupled)

Enter **`TEST SYSTEM -> OUTPUT TEST -> SOUND TEST`** (stock mono `puyopuy2` EPROMs):
- **FM (`YM3438`):** `SOUND 004` *(loops; Btn 2 silences; stock mono sends centered `$C0` to both `MOL` and `MOR`)*
- **PSG (`315-5313`):** `SOUND 020` *(raw `0x27`, pure PSG; tap Start / Btn 1, clear with Btn 2)*
- **ADPCM (`uPD7759`):** `VOICE 000` *(tap Start / Btn 1)*

| Node | `SOUND 004` (FM) | `SOUND 020` (PSG) | `VOICE 000` (uPD) | Peak-to-Peak (`Vpp`) |
| :--- | :---: | :---: | :---: | :--- |
| **`IC6` Pin 21 (`MOL`)** | Y / N | - | - | `________ Vpp` |
| **`IC6` Pin 20 (`MOR`)** | Y / N | - | - | `________ Vpp` |
| **`IC9` Pin 1** | Y / N | Y / N | Y / N | `________ Vpp` |
| **`IC9` Pin 7** | Y / N | Y / N | Y / N | `________ Vpp` |
| **`IC9` Pin 8** | Y / N | Y / N | Y / N | `________ Vpp` |
| **`IC9` Pin 14** | Y / N | Y / N | Y / N | `________ Vpp` |
| **PSG R leg A / leg B** *(if no PSG-only `IC9` pin)* | - | Y / N | - | A: `____ Vpp` / B: `____ Vpp` |
| **`VR1` wiper** | Y / N | Y / N | Y / N | FM: `___` PSG: `___` uPD: `___` |

- [ ] **`MOL` vs `MOR` Loading Symmetry (`SOUND 004` FFT):** `MOL` vs `MOR` delta at `1 kHz`: `____ dB` | at `10 kHz`: `____ dB`
- [ ] **Live `IC9` FM Filter `f_c` (`SOUND 004` FFT, CH1=`MOL`, CH2=`IC9` FM out or `VR1` wiper):**
  - `1 kHz` passband delta: `____ dB` | `-3.0 dB` cutoff `f_c`: `______ kHz` *(expect ~`3.39 kHz`)* | `10 kHz` vs `1 kHz`: `____ dB`
- [ ] **Raw Supergun Baseline WAV** (`44.1`/`48 kHz`, AGC/EQ off, fixed `VR1` & interface gain, stock mono EPROMs):
  - `0:00-0:05` Silence | `0:05-0:15` `SOUND 004` (Btn 2 Clear, 2s pause) | `0:17-0:25` `SOUND 020` x3-5 (clear between plays) | `0:27-0:35` `VOICE 000` x3-5.

---

## Step 4: Mechanical, Harness & Prototype Bring-Up

- [ ] **Target mounting spot / standoff area:** `______ x ______ mm` | **Z-clearance** (near `IC8` heatsink / `C43`): `____ mm`
- [ ] **C2 PCB mounting hole diameter & spacing** (if standoff-mounting on PCB): `____ mm` dia, `____ x ____ mm` pitch
- [ ] **Harness wire length** (`IC6`/`IC9`/JAMMA `+12V` to daughterboard `J2`, target `<= 150 mm`): `______ mm`
- [ ] **Prototype standalone test (before connecting to C2):** current-limited `+12V` supply -> `+11.0V` rail / `+5.5V` `Vref` / `0V` RCA DC / no oscillation or switch pop
- [ ] **Post-EPROM check (`puyopuy2s`):** `MEMORY TEST` `IC31`/`IC32` GOOD | `SOUND 038` (Right) | `SOUND 043` (Left) | `VOICE 000` (Centered)
