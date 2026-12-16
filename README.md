# Puyo Puyo 2 (Sega System C2) - Stereo Audio Restoration

Restoring *Puyo Puyo 2*'s original stereo soundtrack on Sega System C2 (`puyopuy2`). This project is in-progress and split into two:

1. **Emulator (BizHawk):** Works directly on **stock `puyopuy2.zip`** via a single-file `segac2.cpp` core patch (`libmamearcade.wbx.zst`).
    - Toggle between hardware-faithful stereo (`3.39 kHz` FM + `15.92 kHz` output) and unfiltered output with automatic runtime driver patching.
2. **Real Hardware:** Standalone EPROM patcher (`patch_stereo.py` for `puyopuy2s.zip` / `IC31`+`IC32` burning) and a reversible line-level stereo RCA daughterboard.
    - This is still **VERY** in-progress.

## Why Stereo Exists in the Arcade ROM
C2 and Mega Drive share a **byte identical** sound bank authored in stereo. Because stock C2 only wires the JAMMA edge, Compile's C2 driver forces mono and attenuates panned channels. NOPing those two instructions + routing `MOL`/`MOR` through C2's two-stage RC filter (`3.39 kHz` FM + `15.92 kHz` output) restores true stereo.

## BizHawk Support
`emu/bizhawk-libmame-segac2-stereo.patch` updates BizHawk's MAME core (`segac2.cpp`) so you can independently toggle **Mono vs. Stereo** and **Filtered (`IC9` 3.39/15.92 kHz) vs. Unfiltered** in BizHawk's Settings using the stock `puyopuy2.zip` ROM.

- Build, setup, and verification instructions live in **[`emu/README.md`](./emu/README.md)**.
- **Status:**
  - [x] Single-file BizHawk core patch with 4 `Audio Output` Sync Settings (`Mono Unfiltered`, `Mono Filtered`, `Stereo Unfiltered`, `Stereo Filtered`) and runtime driver patching
  - [x] Automated Mono vs. Stereo WAV verification on stock `puyopuy2.zip`
  - [x] 17-signal Sound Test comparison suite across all 4 C2 modes vs. Mega Drive Model 1
  - [ ] Expand to other emulators once the audio model is finalized

## Audio Samples

**[Demo Page](./sample/index.html)**: Interactive A/B listening table (C2 Mono, C2 Stereo, Mega Drive Model 1) across 80 loudness-matched lossless FLAC clips.

## Real Hardware (In Progress)
**Let me be upfront**: I am not an audio engineer and am not qualified to finish the hardware side alone. Any feedback or review on this work is greatly appreciated, and all contributors will be properly credited.

- **EPROM patcher** ([`patch_stereo.py`](./patch_stereo.py), [`test_patch_stereo.py`](./test_patch_stereo.py))
  - Generates a stereo-patched `puyopuy2s.zip` for burning physical `IC31` and `IC32` EPROMs.
- **Hardware guide & calibration plan** ([`docs/c2-stereo-sound.md`](./docs/c2-stereo-sound.md))
  - **WARNING**: This is fully AI-generated and needs a complete proofread.
  - Covers the ROM patch, System C2 audio path, reversible stereo RCA daughterboard plan, and oscilloscope/supergun measurement guide.
  - Real-board audio measurements will also be used to double-check the emulator's chip mix levels.
- **Reference schematic** ([`docs/c2-hardware/mega_amp_ym3438_system_c2_schematic.png`](./docs/c2-hardware/mega_amp_ym3438_system_c2_schematic.png))
  - Ace & Villahed94 System C-2 Mega Amp schematic (`YM3438` two-stage RC filter).

## License & Attribution
Original code, scripts, and documentation in this repository are licensed under the **[BSD-3-Clause License](./LICENSE)**. Third-party materials below are **not** covered by this license and remain the property of their respective copyright holders:
- **`sample/*.flac`:** Short excerpts of *Puyo Puyo 2* audio. *Puyo Puyo* IP owned by SEGA, included strictly for non-commercial technical A/B comparison and research.
- **`mega_amp_ym3438_system_c2_schematic.png`:** "Mega Amp - ASIC YM3438 Version (System C-2)" schematic by **Ace & Villahed94** (Sega-16 Forums), included for hardware reference.