# BizHawk Libmame Stereo System C2 Core

Emulator implementation for *Puyo Puyo 2* stereo on Sega System C2 (`TASEmulators/mame@mamehawk0252`). Works directly on **stock `puyopuy2.zip`**.

## Patch Summary ([`bizhawk-libmame-segac2-stereo.patch`](./bizhawk-libmame-segac2-stereo.patch))
Modifies only `src/mame/sega/segac2.cpp`. Adds **`PORT_START("AUDIO_MOD")`** exposed under **MAME / Sync Settings / `Audio Output`**:

- **`Mono (Stock MAME)`** *(default)*
  - `FILTER_RC` bypassed (`C = 0`)
  - `YM3438` `MOL` routed to both speakers (`0.50`)
  - `MOR` muted (`0.0`)
- **`Stereo (C2 3.39/15.92 kHz)`** *(hardware-faithful)*
  - Models the two-stage System C2 filter documented by **Ace & Villahed94** ([`mega_amp_ym3438_system_c2_schematic.jpg`](../docs/c2-hardware/mega_amp_ym3438_system_c2_schematic.jpg))
  - Stage 1: routes `MOL` to L and `MOR` to R (`0.50` each) through `3.39 kHz` RC LPF (`47 kOhm`, `1 nF`)
  - `MIXER`: sums Stage 1 FM with centered `315-5313` PSG and `uPD7759` voices (`0.50` each)
  - Stage 2: passes mixed L/R outputs through `15.92 kHz` RC LPF (`10 kOhm`, `1 nF`, matching `100 kOhm || 100 pF`)
  - Automatically applies the 8-byte stereo driver patch and `0x1f8`/`0x1fa` `MEMORY TEST` checksum delta to `puyopuy2` in memory
- **`Stereo (Unfiltered)`**
  - Same runtime stereo driver patch and `MOL`/`MOR` stereo routing
  - Raw digital stereo with both RC filters bypassed (`C = 0`)

## Build & Verify (Windows + Docker Desktop)
BizHawk's MAME core (`libmamearcade.wbx.zst`) is a Waterbox binary built against Linux/musl, so it must be compiled on Linux even when running on Windows BizHawk. `build_bizhawk_wbx.ps1` handles this automatically inside an `ubuntu:24.04` Docker container:

```powershell
# 1. Build libmamearcade.wbx.zst (segac2-only; pass -Full for all arcade drivers)
powershell -ExecutionPolicy Bypass -File .\emu\build_bizhawk_wbx.ps1

# 2. Extract BizHawk to workspace/ and install the stereo core
powershell -ExecutionPolicy Bypass -File .\emu\setup_workspace.ps1 -BizHawkZip <path-to-BizHawk-2.11.1-win-x64.zip>
```

Place your ROMs in `workspace\roms\`:
- `puyopuy2.zip` - stock Sega System C2 MAME ROM (required)
- `Puyo Puyo Tsuu (Japan) (Rev A).md` - No-Intro Mega Drive v1.1 JP ROM (required for `analyze_audio.py`)

```powershell
# 3. Verify bit-exact Mono vs. Stereo on stock puyopuy2.zip, then run 17-signal audio analysis
py .\emu\verify_bizhawk_stereo.py
py .\emu\analyze_audio.py
```

## Running in BizHawk
After the workspace from is set up:

1. Open `workspace\BizHawk\EmuHawk.exe`.
2. Load stock `workspace\roms\puyopuy2.zip`.
3. Open **MAME / Sync Settings / `Audio Output`** to switch between `Mono (Stock MAME)`, `Stereo (C2 3.39/15.92 kHz)`, and `Stereo (Unfiltered)`.
