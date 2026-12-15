#!/usr/bin/env python3
"""End-to-end BizHawk WAV stereo verification on stock puyopuy2.zip (Mono vs Stereo Sync Setting)."""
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
    """Write a minimal BizHawk 2.11.1 config.ini selecting MAME Audio Output mode (None/0=Mono, 1=Stereo C2)."""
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
    return sr, nf, rms_l, rms_r, rms_diff, max_diff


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

        sr_m, nf_m, rl_m, rr_m, rd_m, md_m = run_case("mono", None, lua_path, tmp)
        print(f"puyopuy2 Mono   ({sr_m}Hz, {nf_m}f): RMS_L={rl_m:.1f} RMS_R={rr_m:.1f} RMS(L-R)={rd_m:.1f} MAX|L-R|={md_m}")
        assert rl_m > 100 and rr_m > 100, "stock puyopuy2 mono produced silence"
        assert md_m == 0, f"stock puyopuy2 mono should be bit-exact mono, got MAX|L-R|={md_m}"

        sr_s, nf_s, rl_s, rr_s, rd_s, md_s = run_case("stereo", 1, lua_path, tmp)
        print(f"puyopuy2 Stereo ({sr_s}Hz, {nf_s}f): RMS_L={rl_s:.1f} RMS_R={rr_s:.1f} RMS(L-R)={rd_s:.1f} MAX|L-R|={md_s}")
        assert rl_s > 100 and rr_s > 100, "stock puyopuy2 stereo produced silence"
        assert rd_s > 200 and md_s > 500, f"stock puyopuy2 stereo lacks L/R separation: RMS(L-R)={rd_s:.1f}"

    print("BIZHAWK STEREO VERIFICATION: PASS")


if __name__ == "__main__":
    main()
