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
    if frame == 200 then
        for _, name in pairs(memory.getmemorydomainlist()) do
            if name:find(" : rom : 0x0-", 1, true) then
                local f = assert(io.open([[$ROM_DUMP]], "wb"))
                for _, addr in ipairs({0x1f8, 0x47018, 0x470a4}) do
                    for i = 0, 3 do f:write(string.char(memory.read_u8(addr + i, name))) end
                end
                f:close()
                break
            end
        end
    end
    joypad.set(t)
    emu.frameadvance()
end
"""


def write_mame_config(path, audio_mode):
    """Write a minimal BizHawk 2.11.1 config.ini selecting MAME Audio Output mode (0=Mono Unfilt, 1=Stereo Filt, 2=Stereo Unfilt, 3=Mono Filt)."""
    cfg = {
        "Unthrottled": True,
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


def capture_wav(rom_path, lua_code, wav_path, length, mame_audio_mode=None, timeout=600):
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(wav_path)), prefix="puyo2c2_cap_") as tmp:
        lua_path = os.path.join(tmp, "drive.lua")
        with open(lua_path, "w", encoding="utf-8") as f:
            f.write(lua_code)
        cfg_path = os.path.join(tmp, "config.ini")
        write_mame_config(cfg_path, mame_audio_mode)
        dump = os.path.join(tmp, "dump.wav")
        cmd = [
            EMUHAWK,
            rom_path,
            f"--config={cfg_path}",
            f"--lua={lua_path}",
            "--dump-type=wave",
            f"--dump-name={dump}",
            f"--dump-length={length}",
            "--dump-close",
            "--chromeless",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if res.returncode != 0 or not os.path.exists(dump):
            raise RuntimeError(f"BizHawk capture failed for {rom_path} (rc={res.returncode})\n{res.stderr}")
        with wave.open(dump, "rb") as w:
            if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (2, 2, 44100):
                raise ValueError(f"unexpected capture format: {w.getparams()}")
            if abs(w.getnframes() * 59.9227 / 44100 - length) > 1:
                raise ValueError(f"incomplete capture for {rom_path}: {w.getnframes()} samples")
            w.setpos(w.getnframes() - 1)
            if len(w.readframes(1)) != 4:
                raise ValueError(f"truncated capture for {rom_path}")
        os.replace(dump, wav_path)


def analyze_wav(path):
    with wave.open(path, "rb") as w:
        nch, sw, sr, nf = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(nf)
    assert nch == 2 and sw == 2, f"expected 16-bit stereo WAV, got ch={nch} sw={sw}"
    assert nf > 1, "empty or truncated WAV"
    samples = struct.unpack(f"<{nf * 2}h", raw)
    left, right = samples[0::2], samples[1::2]
    rms_l = math.sqrt(sum(x * x for x in left) / len(left))
    rms_r = math.sqrt(sum(x * x for x in right) / len(right))
    rms_diff = math.sqrt(sum((a - b) * (a - b) for a, b in zip(left, right)) / len(left))
    max_diff = max(abs(a - b) for a, b in zip(left, right))
    # First-difference RMS tracks high-frequency energy (filtered modes attenuate sharply)
    hf_rms = math.sqrt(sum((left[i] - left[i - 1]) ** 2 for i in range(1, len(left))) / (len(left) - 1))
    return sr, nf, rms_l, rms_r, rms_diff, max_diff, hf_rms


def run_case(label, mode, tmp):
    wav = os.path.join(tmp, f"{label}.wav")
    dump = os.path.join(tmp, f"{label}.bin")
    lua = LUA_SCRIPT.replace("$ROM_DUMP", dump.replace("\\", "/"))
    capture_wav(ROM, lua, wav, 700, mode, timeout=90)
    stereo = mode in (1, 2)
    expected = "baa8c921 4e714e71 4e714e71" if stereo else "240ceb1f 06040020 000000c0"
    with open(dump, "rb") as f:
        actual = f.read()
    assert actual == bytes.fromhex(expected), f"{label}: unexpected checksums or driver bytes {actual.hex()}"

    sr, nf, left, right, diff, peak, hf = analyze_wav(wav)
    print(f"{label} ({sr}Hz, {nf}f): RMS_L={left:.1f} RMS_R={right:.1f} RMS(L-R)={diff:.1f} MAX|L-R|={peak} HF={hf:.1f}")
    assert min(left, right) > 100, f"{label}: silent channel"
    if stereo:
        assert diff > 200 and peak > 500, f"{label}: lacks L/R separation"
    else:
        assert peak == 0, f"{label}: channels differ"
    return hf


def main():
    assert os.path.exists(EMUHAWK), f"missing {EMUHAWK} (run .\\emu\\setup_workspace.ps1 first)"
    assert os.path.exists(ROM), f"missing {ROM}"
    with tempfile.TemporaryDirectory(prefix="puyo2c2_bh_verify_") as tmp:
        for label, raw, filtered in [("mono", 0, 3), ("stereo", 2, 1)]:
            hf = run_case(f"{label}_unfiltered", raw, tmp)
            hf_filtered = run_case(f"{label}_filtered", filtered, tmp)
            assert hf_filtered < hf * 0.7, f"{label}: insufficient HF attenuation ({hf_filtered:.1f} vs {hf:.1f})"

    print("BIZHAWK STEREO VERIFICATION: PASS")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Checks require assertions. Run Python without -O or PYTHONOPTIMIZE.")
    main()
