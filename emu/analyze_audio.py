#!/usr/bin/env python3
"""Multi-signal BizHawk Sound Test audio suite across all 5 comparison modes:
  1. c2_mono          - C2 Mono (Unfiltered / Stock MAME)
  2. c2_mono_filtered - C2 Mono (Filtered / IC9 3.39/15.92 kHz)
  3. c2_unfiltered    - C2 Stereo (Unfiltered)
  4. c2_stereo        - C2 Stereo (Filtered / IC9 3.39/15.92 kHz)
  5. md_stereo        - Mega Drive (Model 1, v1.1 JP)

Captures 17 in-ROM test signals in one deterministic Sound Test session per system:
  - 6 looping stereo FM BGMs: raw 0x05, 0x06, 0x08, 0x0a, 0x0b, 0x0f
  - 2 centered PSG/SFX:       raw 0x2c, 0x32
  - 4 hard-panned FM SFX:     raw 0x39 (Hard-R), 0x3d (Hard-R 3ch), 0x40 (Hard-L), 0x4c (Hard-R)
  - 5 C2 uPD7759 voices:      C2 VOICE 000, 001, 002, 005, 010 (C2 modes only)

Outputs raw WAVs (tracks/), loudness-matched WAVs (tracks_matched/), and plots to workspace/analysis/.
"""
import argparse
import os
import subprocess
import tempfile
import wave

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from verify_bizhawk_stereo import write_mame_config

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EMUHAWK = os.path.join(REPO, "workspace", "BizHawk", "EmuHawk.exe")
ROMS = os.path.join(REPO, "workspace", "roms")
OUT_DIR = os.path.join(REPO, "workspace", "analysis")

# (key, label, c2_menu_id, md_raw_id, play_frames, analyze_start_offset, analyze_frames)
# Ordered ascending by both c2_menu_id and md_raw_id so navigation is strictly Right taps.
# BGM lengths: 30.0s (1798 frames at 59.9227 Hz) for tracks >30s; 27.8s (1666 frames) full loop for bgm_0a.
BGM_KEYS = ("bgm_05", "bgm_06", "bgm_08", "bgm_0a", "bgm_0b", "bgm_0f")

SOUND_ITEMS = [
    ("bgm_05",   "BGM 0x05 (C2 003 / MD 05)",  3, 0x05, 1820,  0, 1798),
    ("bgm_06",   "BGM 0x06 (C2 004 / MD 06)",  4, 0x06, 1820,  0, 1798),
    ("bgm_08",   "BGM 0x08 (C2 005 / MD 08)",  5, 0x08, 1820,  0, 1798),
    ("bgm_0a",   "BGM 0x0a (C2 007 / MD 10)",  7, 0x0a, 1690,  0, 1666),
    ("bgm_0b",   "BGM 0x0b (C2 008 / MD 11)",  8, 0x0b, 1820,  0, 1798),
    ("bgm_0f",   "BGM 0x0f (C2 012 / MD 15)", 12, 0x0f, 1820,  0, 1798),
    ("psg_2c",   "SFX 0x2c (C2 025 / MD 44)", 25, 0x2c,  120, -2,   90),
    ("psg_32",   "SFX 0x32 (C2 031 / MD 50)", 31, 0x32,  210, -2,  190),
    ("sfx_39_r", "SFX 0x39 Hard-R (C2 038)",  38, 0x39,  100, -2,   60),
    ("sfx_3d_s", "SFX 0x3d Stereo (C2 041)",  41, 0x3d,  140, -2,  120),
    ("sfx_40_l", "SFX 0x40 Hard-L (C2 043)",  43, 0x40,  100, -2,   60),
    ("sfx_4c_s", "SFX 0x4c Stereo (C2 055)",  55, 0x4c,  100, -2,   60),
]

VOICE_ITEMS = [
    ("voice_00", "C2 VOICE 000 (uPD7759)",  0, 110, -2, 90),
    ("voice_01", "C2 VOICE 001 (uPD7759)",  1, 110, -2, 90),
    ("voice_02", "C2 VOICE 002 (uPD7759)",  2, 110, -2, 90),
    ("voice_05", "C2 VOICE 005 (uPD7759)",  5, 110, -2, 90),
    ("voice_10", "C2 VOICE 010 (uPD7759)", 10, 110, -2, 90),
]


def _emit_lua(events):
    lines = ["local frame = 0", "while true do", "    frame = frame + 1", "    local t = {}"]
    for sf, dur, btn in events:
        lines.append(f'    if frame >= {sf} and frame < {sf + dur} then t["{btn}"] = true end')
    lines += ["    joypad.set(t)", "    emu.frameadvance()", "end"]
    return "\n".join(lines)


def build_c2_lua():
    """Generate deterministic C2 TEST SYSTEM / OUTPUT TEST / SOUND TEST Lua script."""
    events = []  # list of (start_frame, dur, btn)
    # Enter TEST SYSTEM -> OUTPUT TEST -> SOUND TEST -> SOUND row
    events.append((120, 10, "Service Mode"))
    f = 155
    for _ in range(4):
        events.append((f, 3, "P1 Down"))
        f += 8
    events.append((f + 4, 3, "1 Player Start"))
    f += 28
    for _ in range(2):
        events.append((f, 3, "P1 Down"))
        f += 8
    events.append((f + 4, 3, "1 Player Start"))
    f += 24
    events.append((f, 3, "P1 Down"))  # cursor on SOUND 000
    f += 14

    windows = {}
    cur_id = 0
    for key, _, c2_id, _, play_f, off_f, dur_f in SOUND_ITEMS:
        for _ in range(c2_id - cur_id):
            events.append((f, 2, "P1 Right"))
            f += 5
        cur_id = c2_id
        f += 4
        events.append((f, 3, "1 Player Start"))
        windows[key] = (f + off_f, f + off_f + dur_f)
        f += play_f
        events.append((f, 3, "P1 Button 2"))  # Clear
        f += 18

    # Move down to VOICE 000
    events.append((f, 3, "P1 Down"))
    f += 14
    cur_v = 0
    for key, _, v_id, play_f, off_f, dur_f in VOICE_ITEMS:
        for _ in range(v_id - cur_v):
            events.append((f, 2, "P1 Right"))
            f += 5
        cur_v = v_id
        f += 4
        events.append((f, 3, "1 Player Start"))
        windows[key] = (f + off_f, f + off_f + dur_f)
        f += play_f

    return _emit_lua(events), f + 20, windows


def build_md_lua():
    """Generate deterministic stock MD GAME OPTION / I/O TEST / SOUND TEST Lua script."""
    events = []
    events.append((200, 4, "P1 Start"))
    events.append((330, 4, "P1 Right"))
    events.append((360, 4, "P1 Right"))
    events.append((420, 4, "P1 Start"))
    f = 505
    for _ in range(10):
        events.append((f, 4, "P1 Down"))
        f += 8
    events.append((f + 10, 4, "P1 Start"))
    f += 60
    for _ in range(2):
        events.append((f, 4, "P1 Down"))
        f += 15
    events.append((f, 4, "P1 Start"))
    f += 50
    events.append((f, 4, "P1 Down"))  # cursor on SOUND 00
    f += 15

    windows = {}
    cur_id = 0
    for key, _, _, md_id, play_f, off_f, dur_f in SOUND_ITEMS:
        for _ in range(md_id - cur_id):
            events.append((f, 3, "P1 Right"))
            f += 6
        cur_id = md_id
        f += 6
        events.append((f, 4, "P1 Start"))
        windows[key] = (f + off_f, f + off_f + dur_f)
        f += play_f
        events.append((f, 4, "P1 B"))  # Clear sound cleanly before next item
        f += 18

    return _emit_lua(events), f + 20, windows


def capture_wav(rom_path, lua_code, wav_path, length, mame_audio_mode=None):
    with tempfile.TemporaryDirectory(prefix="puyo2c2_cap_") as tmp:
        lua_path = os.path.join(tmp, "drive.lua")
        with open(lua_path, "w", encoding="utf-8") as f:
            f.write(lua_code)
        cfg_path = os.path.join(tmp, "config.ini")
        write_mame_config(cfg_path, mame_audio_mode)
        cmd = [
            EMUHAWK,
            rom_path,
            f"--config={cfg_path}",
            f"--lua={lua_path}",
            "--dump-type=wave",
            f"--dump-name={wav_path}",
            f"--dump-length={length}",
            "--dump-close",
            "--chromeless",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if res.returncode != 0 or not os.path.exists(wav_path):
            raise RuntimeError(f"BizHawk capture failed for {rom_path} (rc={res.returncode})\n{res.stderr}")


def load_wav(path):
    with wave.open(path, "rb") as w:
        nch, sw, sr, nf = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(nf)
    assert nch == 2 and sw == 2, f"expected 16-bit stereo WAV, got ch={nch} sw={sw}"
    data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    return sr, data[0::2], data[1::2]


def save_wav(path, sr, left, right):
    interleaved = np.empty(len(left) * 2, dtype="<i2")
    interleaved[0::2] = np.clip(np.round(left * 32768.0), -32768, 32767).astype("<i2")
    interleaved[1::2] = np.clip(np.round(right * 32768.0), -32768, 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(interleaved.tobytes())


def dbfs(val):
    return 20.0 * np.log10(max(val, 1e-12))


def compute_psd_linear(sig, sr, nfft=4096):
    hop = nfft // 2
    win = np.hanning(nfft)
    win_norm = np.sum(win ** 2)
    acc = np.zeros(nfft // 2 + 1)
    count = 0
    for i in range(0, len(sig) - nfft + 1, hop):
        seg = sig[i:i + nfft] * win
        acc += np.abs(np.fft.rfft(seg)) ** 2 / win_norm
        count += 1
    if count == 0:
        acc = np.abs(np.fft.rfft(sig, n=nfft)) ** 2 / max(len(sig), 1)
        count = 1
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    return freqs, acc / count


def analyze_slice(left, right, sr, f0, f1):
    # Map emulator frames (59.9227 Hz NTSC/C2) to sample indices
    fps = 59.9227
    s0 = int(f0 / fps * sr)
    s1 = int(f1 / fps * sr)
    assert 0 <= s0 < s1 <= len(left), f"WAV too short for frames {f0}..{f1} (len={len(left)}); re-run without --skip-capture"
    la, ra = left[s0:s1], right[s0:s1]
    rms_l = float(np.sqrt(np.mean(la ** 2)))
    rms_r = float(np.sqrt(np.mean(ra ** 2)))
    mid = 0.5 * (la + ra)
    side = 0.5 * (la - ra)
    rms_mid = float(np.sqrt(np.mean(mid ** 2)))
    rms_side = float(np.sqrt(np.mean(side ** 2)))
    std_l, std_r = float(np.std(la)), float(np.std(ra))
    if std_l > 1e-9 and std_r > 1e-9:
        corr = float(np.corrcoef(la, ra)[0, 1])
    elif std_l <= 1e-9 and std_r <= 1e-9:
        corr = 1.0
    else:
        corr = 0.0
    max_diff = float(np.max(np.abs(la - ra)))

    freqs, psd_l = compute_psd_linear(la, sr)
    _, psd_r = compute_psd_linear(ra, sr)
    psd_lin = 0.5 * (psd_l + psd_r)
    psd_db = 10.0 * np.log10(np.maximum(psd_lin, 1e-15))
    low_band = (freqs >= 200) & (freqs <= 2000)
    hi_band = (freqs >= 4000) & (freqs <= 16000)
    ultra_band = (freqs >= 16000) & (freqs <= 20000)
    hf_tilt = float(np.mean(psd_db[hi_band]) - np.mean(psd_db[low_band]))
    ultra_tilt = float(np.mean(psd_db[ultra_band]) - np.mean(psd_db[low_band]))

    return {
        "sr": sr,
        "left": la,
        "right": ra,
        "rms_l_db": dbfs(rms_l),
        "rms_r_db": dbfs(rms_r),
        "lr_bal_db": dbfs(rms_l) - dbfs(rms_r),
        "side_mid_db": dbfs(rms_side) - dbfs(rms_mid),
        "corr": corr,
        "max_diff": max_diff,
        "freqs": freqs,
        "psd_lin": psd_lin,
        "psd_db": psd_db,
        "hf_tilt_db": hf_tilt,
        "ultra_tilt_db": ultra_tilt,
    }


def plot_suite(metrics, out_png):
    fig = plt.figure(figsize=(16, 12), dpi=130)
    gs = fig.add_gridspec(3, 3, height_ratios=[1.0, 1.0, 1.35], hspace=0.40, wspace=0.28)
    gonio_keys = ["c2_mono_filtered", "c2_stereo", "md_stereo"]
    gonio_labels = ["C2 Mono Filtered (IC9 3.39/15.92kHz)", "C2 Stereo Filtered (IC9 3.39/15.92kHz)", "Mega Drive Model 1 (v1.1 JP)"]
    gonio_colors = ["#2c3e50", "#1f77b4", "#d62728"]

    # Row 1: Stereo Goniometers averaged across all 6 BGM tracks (RMS-normalized for visual shape comparison)
    for idx, (sk, sl) in enumerate(zip(gonio_keys, gonio_labels)):
        ax = fig.add_subplot(gs[0, idx])
        ls = np.concatenate([metrics[sk][k]["left"] for k in BGM_KEYS])
        rs = np.concatenate([metrics[sk][k]["right"] for k in BGM_KEYS])
        rms = float(np.sqrt(0.5 * (np.mean(ls ** 2) + np.mean(rs ** 2)))) + 1e-12
        scale = 0.12 / rms  # normalize all three clouds to the same visual RMS
        step = max(1, len(ls) // 30000)
        ax.scatter(ls[::step] * scale, rs[::step] * scale, s=0.5, alpha=0.16, color=gonio_colors[idx])
        ax.plot([-0.5, 0.5], [-0.5, 0.5], "--", color="black", lw=0.7, alpha=0.4)
        ax.set_xlim(-0.5, 0.5)
        ax.set_ylim(-0.5, 0.5)
        ax.set_aspect("equal", "box")
        avg_r = np.mean([metrics[sk][k]["corr"] for k in BGM_KEYS])
        avg_sm = np.mean([metrics[sk][k]["side_mid_db"] for k in BGM_KEYS])
        ax.set_title(f"{sl}\n6-BGM Goniometer (RMS-matched) | r={avg_r:.3f}, Side/Mid={avg_sm:+.1f} dB", fontsize=8.5, fontweight="bold")
        ax.set_xlabel("Left", fontsize=8)
        if idx == 0:
            ax.set_ylabel("Right")
        ax.grid(alpha=0.25)

    # Row 2 Left (2 cols): L-R Channel Isolation across all 17 signals
    ax_bar = fig.add_subplot(gs[1, :2])
    bar_keys = [k for k, *_ in SOUND_ITEMS] + [k for k, *_ in VOICE_ITEMS]
    bar_names = [
        "05", "06", "08", "0a", "0b", "0f",
        "2c", "32", "39\n(R)", "3d\n(St)", "40\n(L)", "4c\n(St)",
        "V0", "V1", "V2", "V5", "V10",
    ]
    x = np.arange(len(bar_keys))
    w = 0.27
    for idx, (sk, sl) in enumerate(zip(gonio_keys, gonio_labels)):
        vals = [metrics[sk][k]["lr_bal_db"] if k in metrics[sk] else np.nan for k in bar_keys]
        ax_bar.bar(x + (idx - 1) * w, vals, width=w, color=gonio_colors[idx], label=sl)
    ax_bar.axhline(0, color="black", lw=0.8)
    ax_bar.set_xticks(x)
    ax_bar.set_xticklabels(bar_names, fontsize=7.5)
    ax_bar.set_ylabel("L - R Balance (dB)\n(+ = Left, - = Right)")
    ax_bar.set_title("Axis 1 (Mono vs. Stereo): Channel Balance & Hard-Pan Isolation Across All 17 Signals", fontsize=10, fontweight="bold")
    ax_bar.set_ylim(-40, 40)
    ax_bar.grid(axis="y", alpha=0.25)
    ax_bar.legend(loc="upper left", fontsize=7.5)

    # Row 2 Right (1 col): C2 uPD7759 5-Voice Averaged Spectrum
    ax_v = fig.add_subplot(gs[1, 2])
    vkeys = [k for k, *_ in VOICE_ITEMS]
    for sk, sl, col, ls in [
        ("c2_mono", "C2 Mono Unfiltered (Stock MAME)", "#7f8c8d", "--"),
        ("c2_mono_filtered", "C2 Mono Filtered (IC9)", "#2c3e50", "-"),
        ("c2_stereo", "C2 Stereo Filtered (IC9)", "#1f77b4", ":"),
    ]:
        f = metrics[sk][vkeys[0]]["freqs"]
        p_lin = np.mean([metrics[sk][k]["psd_lin"] for k in vkeys], axis=0)
        mask = (f >= 100) & (f <= 20000)
        y = 10.0 * np.log10(np.maximum(p_lin[mask], 1e-15))
        y = np.convolve(np.pad(y, 3, mode="edge"), np.ones(7) / 7.0, mode="valid")
        fm = f[mask]
        ref = np.mean(y[(fm >= 200) & (fm <= 2000)])
        ax_v.semilogx(fm, y - ref, lw=1.4, color=col, ls=ls, label=sl)
    ax_v.axvline(3386, color="#2ca02c", ls="--", lw=1.0, label="3.39 kHz (FM only)")
    ax_v.axvline(15915, color="#8c564b", ls=":", lw=1.1, label="15.92 kHz (Out LPF)")
    ax_v.set_xlim(100, 20000)
    ax_v.set_ylim(-45, 15)
    ax_v.set_xlabel("Frequency (Hz)", fontsize=8)
    ax_v.set_ylabel("Rel. dB", fontsize=8)
    ax_v.set_title("uPD7759 5-Voice Spectrum\n(Bypasses 3.39 kHz FM LPF)", fontsize=9, fontweight="bold")
    ax_v.grid(True, which="both", alpha=0.25)
    ax_v.legend(loc="lower left", fontsize=6.5)

    # Row 3 (full width): 6-BGM Averaged Normalized Total-Power Spectrum (all 5 modes)
    ax_spec = fig.add_subplot(gs[2, :])
    spec_modes = [
        ("c2_mono",          "C2 Mono Unfiltered (Stock MAME)",        "#7f8c8d", "--", 1.5),
        ("c2_mono_filtered", "C2 Mono Filtered (IC9 3.39/15.92 kHz)",  "#2c3e50", "-",  1.5),
        ("c2_unfiltered",    "C2 Stereo Unfiltered",                   "#ff7f0e", "--", 1.5),
        ("c2_stereo",        "C2 Stereo Filtered (IC9 3.39/15.92 kHz)","#1f77b4", "-",  1.6),
        ("md_stereo",        "Mega Drive Model 1 (v1.1 JP)",           "#d62728", "-",  1.5),
    ]
    for sk, sl, col, ls, lw in spec_modes:
        f = metrics[sk]["bgm_06"]["freqs"]
        p_avg = np.mean([metrics[sk][k]["psd_lin"] for k in BGM_KEYS], axis=0)
        mask = (f >= 30) & (f <= 20000)
        y = 10.0 * np.log10(np.maximum(p_avg[mask], 1e-15))
        y_smooth = np.convolve(np.pad(y, 3, mode="edge"), np.ones(7) / 7.0, mode="valid")
        fm = f[mask]
        ref = np.mean(y_smooth[(fm >= 200) & (fm <= 2000)])
        t4 = np.mean([metrics[sk][k]["hf_tilt_db"] for k in BGM_KEYS])
        t16 = np.mean([metrics[sk][k]["ultra_tilt_db"] for k in BGM_KEYS])
        ax_spec.semilogx(fm, y_smooth - ref, lw=lw, ls=ls, color=col,
                         label=f"{sl} (4-16k: {t4:+.1f} dB, 16-20k: {t16:+.1f} dB)")
    ax_spec.axvline(3386, color="#2ca02c", ls="--", lw=1.2, label="3.39 kHz C2 FM LPF (47k || 1nF)")
    ax_spec.axvline(15915, color="#8c564b", ls=":", lw=1.1, label="15.92 kHz C2 Upper Cutoff (10k || 1nF)")
    ax_spec.set_xlim(30, 20000)
    ax_spec.set_ylim(-55, 20)
    ax_spec.set_xlabel("Frequency (Hz)")
    ax_spec.set_ylabel("Relative Level (dB, normalized to 200-2000 Hz)")
    ax_spec.set_title("Axis 2 (IC9 Filter vs. Unfiltered): 6-BGM Averaged Spectrum Across All 5 Modes", fontsize=10, fontweight="bold")
    ax_spec.grid(True, which="both", alpha=0.25)
    ax_spec.legend(loc="lower left", fontsize=7.5, ncol=2)

    fig.suptitle("Puyo Puyo 2 Multi-Signal Audio Verification: Mono/Stereo x Filtered/Unfiltered vs. Mega Drive Model 1", fontsize=12, fontweight="bold")
    fig.savefig(out_png, bbox_inches="tight")
    plt.close(fig)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--skip-capture", action="store_true", help="Reuse existing WAVs in workspace/analysis/")
    args = p.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    lua_c2, len_c2, win_c2 = build_c2_lua()
    lua_md, len_md, win_md = build_md_lua()

    runs = [
        ("c2_mono",          "C2 Mono Unfiltered (Stock MAME)",        os.path.join(ROMS, "puyopuy2.zip"),    lua_c2, len_c2, win_c2, None, os.path.join(OUT_DIR, "c2_mono.wav")),
        ("c2_mono_filtered", "C2 Mono Filtered (IC9 3.39/15.92 kHz)",  os.path.join(ROMS, "puyopuy2.zip"),    lua_c2, len_c2, win_c2, 3,    os.path.join(OUT_DIR, "c2_mono_filtered.wav")),
        ("c2_unfiltered",    "C2 Stereo Unfiltered",                   os.path.join(ROMS, "puyopuy2.zip"),    lua_c2, len_c2, win_c2, 2,    os.path.join(OUT_DIR, "c2_unfiltered.wav")),
        ("c2_stereo",        "C2 Stereo Filtered (IC9 3.39/15.92 kHz)",os.path.join(ROMS, "puyopuy2.zip"),    lua_c2, len_c2, win_c2, 1,    os.path.join(OUT_DIR, "c2_stereo.wav")),
        ("md_stereo",        "Mega Drive Model 1 (v1.1 JP)",           os.path.join(ROMS, "Puyo Puyo Tsuu (Japan) (Rev A).md"), lua_md, len_md, win_md, None, os.path.join(OUT_DIR, "md_stereo.wav")),
    ]
    sys_order = [r[0] for r in runs]

    if not args.skip_capture:
        for _, label, rom, lua, length, _, audio_mode, wav in runs:
            assert os.path.exists(rom), f"Missing ROM: {rom}"
            print(f"Capturing {label} ({length} frames)...")
            capture_wav(rom, lua, wav, length, mame_audio_mode=audio_mode)

    tracks_dir = os.path.join(OUT_DIR, "tracks")
    matched_dir = os.path.join(OUT_DIR, "tracks_matched")
    os.makedirs(tracks_dir, exist_ok=True)
    os.makedirs(matched_dir, exist_ok=True)
    target_rms = 10.0 ** (-22.0 / 20.0)  # -22 dBFS listening level (matches MD BGM)
    metrics = {}
    for sk, _, _, _, _, wins, _, wav in runs:
        sr, l, r = load_wav(wav)
        metrics[sk] = {}
        for k, (f0, f1) in wins.items():
            m = analyze_slice(l, r, sr, f0, f1)
            metrics[sk][k] = m
            save_wav(os.path.join(tracks_dir, f"{k}_{sk}.wav"), sr, m["left"], m["right"])
            rms = float(np.sqrt(0.5 * (np.mean(m["left"] ** 2) + np.mean(m["right"] ** 2))))
            peak = float(max(np.max(np.abs(m["left"])), np.max(np.abs(m["right"]))))
            gain = min(target_rms / max(rms, 1e-12), 0.95 / max(peak, 1e-12)) if rms > 1e-9 else 1.0
            save_wav(os.path.join(matched_dir, f"{k}_{sk}.wav"), sr, m["left"] * gain, m["right"] * gain)

    print("\n=== Multi-Signal Sound Test Summary ===")
    print(f"{'Signal':<26s} {'System':<16s} {'RMS L':>7s} {'RMS R':>7s} {'L-R':>7s} {'Side/Mid':>9s} {'Corr r':>7s} {'4-16k':>7s} {'16-20k':>7s}")
    all_items = [(k, lbl) for k, lbl, *_ in SOUND_ITEMS] + [(k, lbl) for k, lbl, *_ in VOICE_ITEMS]
    for key, lbl in all_items:
        for sk in sys_order:
            if key not in metrics[sk]:
                continue
            m = metrics[sk][key]
            print(
                f"{lbl:<26s} {sk:<16s} "
                f"{m['rms_l_db']:+6.1f}  {m['rms_r_db']:+6.1f}  {m['lr_bal_db']:+6.2f} "
                f"{m['side_mid_db']:+8.1f}  {m['corr']:7.3f} "
                f"{m['hf_tilt_db']:+6.1f} {m['ultra_tilt_db']:+6.1f}"
            )
        print()

    # Automated sanity assertions (Axis 1: Mono vs Stereo; Axis 2: Filtered vs Unfiltered)
    for sk in sys_order:
        for key, m in metrics[sk].items():
            assert max(m["rms_l_db"], m["rms_r_db"]) > -60.0, f"{sk} {key} is silent"
    for key, _ in all_items:
        assert metrics["c2_mono"][key]["max_diff"] == 0.0, f"c2_mono {key} not bit-exact mono"
        assert metrics["c2_mono_filtered"][key]["max_diff"] == 0.0, f"c2_mono_filtered {key} not bit-exact mono"
    for sk in ("c2_unfiltered", "c2_stereo"):
        for key in BGM_KEYS:
            assert metrics[sk][key]["side_mid_db"] > -20.0, f"{sk} {key} lacks stereo width"
        assert metrics[sk]["sfx_39_r"]["lr_bal_db"] < -20.0, f"{sk} sfx_39_r did not isolate Right"
        assert metrics[sk]["sfx_40_l"]["lr_bal_db"] > +20.0, f"{sk} sfx_40_l did not isolate Left"
        for key in ("sfx_3d_s", "sfx_4c_s"):
            assert metrics[sk][key]["side_mid_db"] > -10.0, f"{sk} {key} lacks stereo separation"
        for key, *_ in VOICE_ITEMS:
            assert metrics[sk][key]["max_diff"] == 0.0, f"{sk} {key} uPD7759 not centered"
    for key in BGM_KEYS:
        assert metrics["c2_mono_filtered"][key]["hf_tilt_db"] < metrics["c2_mono"][key]["hf_tilt_db"] - 8.0, (
            f"c2_mono_filtered {key} missing 3.39 kHz FM rolloff"
        )
        assert metrics["c2_stereo"][key]["hf_tilt_db"] < metrics["c2_unfiltered"][key]["hf_tilt_db"] - 8.0, (
            f"c2_stereo {key} missing 3.39 kHz FM rolloff"
        )

    out_png = os.path.join(OUT_DIR, "c2_vs_md_audio_analysis.png")
    plot_suite(metrics, out_png)
    print(f"ALL MULTI-SIGNAL ASSERTIONS PASSED\nSaved plot:           {out_png}\nSaved raw tracks:     {tracks_dir}\nSaved matched tracks: {matched_dir}")


if __name__ == "__main__":
    main()
