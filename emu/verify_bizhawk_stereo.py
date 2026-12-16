#!/usr/bin/env python3
"""End-to-end BizHawk WAV verification on stock puyopuy2.zip across all 4 Audio Output modes."""
import json
import math
import os
import struct
import subprocess
import tempfile
import wave

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EMUHAWK = os.path.join(REPO, "workspace", "BizHawk", "EmuHawk.exe")
ROM = os.path.join(REPO, "workspace", "roms", "puyopuy2.zip")
AUDIO_KEY = '[puyopuy2] manager.machine.ioport.ports[":AUDIO_MOD"].fields["Audio Output"]'

LUA_SCRIPT = """
local frame = 0
while true do
    frame = frame + 1
    local t = {}
    if frame >= 240 and frame <= 250 then t["Coin 1"] = true end
    if frame >= 280 and frame <= 290 then t["1 Player Start"] = true end
    if (frame >= 360 and frame <= 370) or (frame >= 420 and frame <= 430) then t["P1 Button 1"] = true end
    joypad.set(t)
    emu.frameadvance()
end
"""


def write_mame_config(path, audio_mode):
    """Write a minimal BizHawk 2.11.1 config.ini selecting MAME Audio Output mode (0=Mono Unfilt, 1=Stereo Filt, 2=Stereo Unfilt, 3=Mono Filt)."""
    cfg = {
        "LastWrittenFrom": "2.11.1",
        "LastWrittenFromDetailed": "Version 2.11.1",
        "CoreSyncSettings": {
            "BizHawk.Emulation.Cores.Arcades.MAME.MAME": {
                "$type": "BizHawk.Emulation.Cores.Arcades.MAME.MAME+MAMESyncSettings, BizHawk.Emulation.Cores",
                "DriverSettings": {} if audio_mode is None else {AUDIO_KEY: str(audio_mode)},
            }
        },
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f)


def analyze_wav(path):
    with wave.open(path, "rb") as w:
        nch, sw, sr, nf = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(nf)
    assert nch == 2 and sw == 2, f"expected 16-bit stereo WAV, got ch={nch} sw={sw}"
    samples = struct.unpack(f"<{nf * 2}h", raw)
    left, right = samples[0::2], samples[1::2]
    rms_l = math.sqrt(sum(x * x for x in left) / len(left))
    rms_r = math.sqrt(sum(x * x for x in right) / len(right))
    rms_diff = math.sqrt(sum((a - b) * (a - b) for a, b in zip(left, right)) / len(left))
    max_diff = max(abs(a - b) for a, b in zip(left, right))
    # First-difference RMS tracks high-frequency energy (filtered modes attenuate sharply)
    hf_rms = math.sqrt(sum((left[i] - left[i - 1]) ** 2 for i in range(1, len(left))) / (len(left) - 1))
    return sr, nf, rms_l, rms_r, rms_diff, max_diff, hf_rms


def run_case(label, audio_mode, lua_path, tmp):
    cfg_path = os.path.join(tmp, f"config_{label}.ini")
    wav = os.path.join(tmp, f"{label}.wav")
    write_mame_config(cfg_path, audio_mode)
    cmd = [
        EMUHAWK,
        ROM,
        f"--config={cfg_path}",
        f"--lua={lua_path}",
        "--dump-type=wave",
        f"--dump-name={wav}",
        "--dump-length=700",
        "--dump-close",
        "--chromeless",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    assert res.returncode == 0, f"{label}: EmuHawk exited {res.returncode}\n{res.stderr}"
    assert os.path.exists(wav), f"{label}: WAV not created"
    return analyze_wav(wav)


def main():
    assert os.path.exists(EMUHAWK), f"missing {EMUHAWK} (run .\\emu\\setup_workspace.ps1 first)"
    assert os.path.exists(ROM), f"missing {ROM} (run .\\emu\\setup_workspace.ps1 first)"
    with tempfile.TemporaryDirectory(prefix="puyo2c2_bh_verify_") as tmp:
        lua_path = os.path.join(tmp, "coin_start.lua")
        with open(lua_path, "w", encoding="utf-8") as f:
            f.write(LUA_SCRIPT)

        sr_m, nf_m, rl_m, rr_m, rd_m, md_m, hf_m = run_case("mono_unfiltered", 0, lua_path, tmp)
        print(f"puyopuy2 Mono Unfiltered   ({sr_m}Hz, {nf_m}f): RMS_L={rl_m:.1f} RMS_R={rr_m:.1f} RMS(L-R)={rd_m:.1f} MAX|L-R|={md_m} HF={hf_m:.1f}")
        assert rl_m > 100 and rr_m > 100, "mono_unfiltered produced silence"
        assert md_m == 0, f"mono_unfiltered not bit-exact mono, got MAX|L-R|={md_m}"

        sr_mf, nf_mf, rl_mf, rr_mf, rd_mf, md_mf, hf_mf = run_case("mono_filtered", 3, lua_path, tmp)
        print(f"puyopuy2 Mono Filtered     ({sr_mf}Hz, {nf_mf}f): RMS_L={rl_mf:.1f} RMS_R={rr_mf:.1f} RMS(L-R)={rd_mf:.1f} MAX|L-R|={md_mf} HF={hf_mf:.1f}")
        assert rl_mf > 100 and rr_mf > 100, "mono_filtered produced silence"
        assert md_mf == 0, f"mono_filtered not bit-exact mono, got MAX|L-R|={md_mf}"
        assert hf_mf < hf_m * 0.7, f"mono_filtered did not attenuate HF ({hf_mf:.1f} vs {hf_m:.1f})"

        sr_su, nf_su, rl_su, rr_su, rd_su, md_su, hf_su = run_case("stereo_unfiltered", 2, lua_path, tmp)
        print(f"puyopuy2 Stereo Unfiltered ({sr_su}Hz, {nf_su}f): RMS_L={rl_su:.1f} RMS_R={rr_su:.1f} RMS(L-R)={rd_su:.1f} MAX|L-R|={md_su} HF={hf_su:.1f}")
        assert rl_su > 100 and rr_su > 100, "stereo_unfiltered produced silence"
        assert rd_su > 200 and md_su > 500, f"stereo_unfiltered lacks L/R separation: RMS(L-R)={rd_su:.1f}"

        sr_s, nf_s, rl_s, rr_s, rd_s, md_s, hf_s = run_case("stereo_filtered", 1, lua_path, tmp)
        print(f"puyopuy2 Stereo Filtered   ({sr_s}Hz, {nf_s}f): RMS_L={rl_s:.1f} RMS_R={rr_s:.1f} RMS(L-R)={rd_s:.1f} MAX|L-R|={md_s} HF={hf_s:.1f}")
        assert rl_s > 100 and rr_s > 100, "stereo_filtered produced silence"
        assert rd_s > 200 and md_s > 500, f"stereo_filtered lacks L/R separation: RMS(L-R)={rd_s:.1f}"
        assert hf_s < hf_su * 0.7, f"stereo_filtered did not attenuate HF ({hf_s:.1f} vs {hf_su:.1f})"

    print("BIZHAWK STEREO VERIFICATION: PASS")


if __name__ == "__main__":
    main()
