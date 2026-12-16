# BizHawk Libmame Stereo System C2 Core

Emulator implementation for *Puyo Puyo 2* stereo on Sega System C2 (`TASEmulators/mame@mamehawk0252`). Works directly on **stock `puyopuy2.zip`**.

## A Note on C2 Audio and Emulation

There are two independent things going on in System C2 audio: **Mono vs. Stereo** and **Unfiltered vs. Filtered**.

Stock System C2 hardware downmixes FM audio to mono (only wiring `YM3438` `MOL`) and passes it through a two-stage RC low-pass filter on `IC9` (`3.39 kHz` on FM, `15.92 kHz` on the combined output). Upstream MAME (`segac2.cpp`) does not emulate `IC9`'s analog filters, so stock MAME plays raw unfiltered mono. Because these two axes are independent, this core exposes all four combinations:

| Mode | Channel Routing | `IC9` Analog Filter | Reference / Hardware Equivalent |
| :--- | :--- | :--- | :--- |
| **C2 Mono (Unfiltered)** | Mono (`MOL` only) | Off (raw chip output) | Stock MAME (`segac2.cpp`) |
| **C2 Mono (Filtered)** | Mono (`MOL` only) | On (`3.39 / 15.92 kHz`) | Stock real System C2 arcade PCB (warm cabinet mono) |
| **C2 Stereo (Unfiltered)** | Stereo (`MOL` + `MOR`) | Off | Patched ROM + daughterboard (`SW1` open); crisp MAME-style stereo |
| **C2 Stereo (Filtered)** | Stereo (`MOL` + `MOR`) | On (`3.39 / 15.92 kHz` on L & R) | Patched ROM + daughterboard (`SW1` closed); factory-faithful warm C2 stereo |

The [audio comparison page](../sample/index.html) pairs **Unfiltered** and **Filtered** under **C2 Mono** and **C2 Stereo**, alongside **Mega Drive (Model 1, v1.1 JP)** as reference.

## Patch Summary
`bizhawk-libmame-segac2-stereo.patch` modifies only `src/mame/sega/segac2.cpp`. It adds the above four modes under **MAME / Sync Settings / `Audio Output`**:

- **`Mono (Unfiltered / Stock MAME)`** *(default)*
  - `FILTER_RC` bypassed (`C = 0`), matching upstream MAME's unfiltered output
  - `YM3438` `MOL` routed to both speakers (`0.50`); `MOR` muted (`0.0`)
- **`Mono (Filtered / C2 3.39/15.92 kHz)`** *(mode `3`, mimics stock real C2 `IC9`)*
  - Same mono `MOL`-only routing as stock C2 hardware, passed through the two-stage `IC9` RC filter (`3.39 kHz` FM + `15.92 kHz` output)
- **`Stereo (Unfiltered)`**
  - Automatically applies the 8-byte stereo driver patch and `0x1f8`/`0x1fa` `MEMORY TEST` checksum delta to `puyopuy2` in memory
  - Routes `MOL` to L and `MOR` to R (`0.50` each) with both RC filters bypassed (`C = 0`)
- **`Stereo (Filtered / C2 3.39/15.92 kHz)`** *(hardware-faithful stereo)*
  - Same runtime stereo driver patch and `MOL`/`MOR` stereo routing

The filtered audio settings are modeled on the two-stage System C2 `IC9` filter documented by **Ace & Villahed94** ([`mega_amp_ym3438_system_c2_schematic.png`](../docs/c2-hardware/mega_amp_ym3438_system_c2_schematic.png)). Note that `3.39 / 15.92 kHz` are nominal analog references: at 44.1 kHz, MAME's discrete `flt_rc.cpp` reaches `-3 dB` near `3.45 kHz` on Stage 1 and `-1.81 dB` at Nyquist (`22.05 kHz`) on Stage 2. The runtime ROM patch is scoped strictly to `puyopuy2`, leaving other System C/C2 games untouched.

## Build & Verify (Windows + Docker Desktop)
BizHawk's MAME core (`libmamearcade.wbx.zst`) is a Waterbox binary built against Linux/musl, so it must be compiled on Linux even when running on Windows BizHawk. `build_bizhawk_wbx.ps1` handles this automatically inside an `ubuntu:24.04` Docker container:

```powershell
# 1. Build libmamearcade.wbx.zst (segac2-only; pass -Full for all arcade drivers)
powershell -ExecutionPolicy Bypass -File .\emu\build_bizhawk_wbx.ps1

# 2. Extract BizHawk to workspace/ and install the stereo core (-Clean backs up any existing install)
powershell -ExecutionPolicy Bypass -File .\emu\setup_workspace.ps1 -BizHawkZip <path-to-BizHawk-2.11.1-win-x64.zip>
```

Place your ROMs in `workspace\roms\`:
- `puyopuy2.zip` - stock Sega System C2 MAME ROM (required)
- `Puyo Puyo Tsuu (Japan) (Rev A).md` - No-Intro Mega Drive v1.1 JP ROM (required for `analyze_audio.py`)


## Running in BizHawk
After the workspace is set up:

1. Open `workspace\BizHawk\EmuHawk.exe`.
2. Load stock `workspace\roms\puyopuy2.zip`.
3. Play!

To run the audio verification scripts:
```powershell
# 3. Verify bit-exact Mono vs. Stereo on stock puyopuy2.zip, then run 17-signal audio analysis
py .\emu\verify_bizhawk_stereo.py
py .\emu\analyze_audio.py
```