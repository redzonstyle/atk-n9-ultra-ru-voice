#!/usr/bin/env python3
"""Build a translated voice pack for a JieLi-based headset from a text map.

Pipeline
--------
    text --edge-tts--> mp3 --ffmpeg--> 16 kHz mono WAV
         --trim/fit--> --msbc_encode--> .msbc  --repack--> .ufw

Requirements
------------
* `pip install edge-tts`
* FFmpeg on PATH (or --ffmpeg)
* JieLi `msbc_encode.exe` / `msbc_decode.exe` (shipped with JieLi SDK config
  tools, e.g. `cpu/brxx/tools/bluetooth/standard/ACxxxN_config_tool/conf/source/tone/`).
  They are NOT redistributed here.

Voice map format (JSON)
-----------------------
    {
      "voice": "ru-RU-SvetlanaNeural",
      "phrases": {
        "bt_conn.msbc":  "Подключено",
        "mic_on.msbc":   {"text": "Микрофон включён", "voice": "ru-RU-DmitryNeural"}
      }
    }

Usage
-----
    python tools/voice_pack.py --base EN.ufw --map ru.json --out RU.ufw \
        --encoder /path/msbc_encode.exe
"""
import argparse
import json
import os
import struct
import subprocess
import sys
import tempfile
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ufw import Ufw  # noqa: E402

SR = 16000


# ----------------------------------------------------------------- audio ----
def tts(text, mp3_path, voice, rate, retries=5):
    import asyncio
    import time
    import edge_tts

    async def go():
        await edge_tts.Communicate(text, voice, rate=rate).save(mp3_path)

    last = None
    for i in range(retries):
        try:
            asyncio.run(go())
            if os.path.getsize(mp3_path) > 1000:
                return
        except Exception as exc:  # noqa: BLE001
            last = exc
        time.sleep(2 + 2 * i)
    raise RuntimeError(f"TTS failed for {text!r}: {last}")


def to_wav(ffmpeg, mp3_path, wav_path):
    subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", mp3_path,
                    "-ar", str(SR), "-ac", "1", "-sample_fmt", "s16", wav_path], check=True)


def load_wav(path):
    w = wave.open(path, "rb")
    data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32)
    w.close()
    return data


def save_wav(path, data):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(np.clip(data, -32768, 32767).astype("<i2").tobytes())


def trim(data, threshold_ratio=0.02, margin_ms=8):
    if data.size == 0:
        return data
    thr = max(float(np.abs(data).max()) * threshold_ratio, 150)
    idx = np.nonzero(np.abs(data) > thr)[0]
    if idx.size == 0:
        return data[:0]
    m = int(margin_ms * SR / 1000)
    return data[max(0, idx[0] - m):min(data.size, idx[-1] + m)]


def speed(data, ratio, ffmpeg, tmpdir):
    if ratio <= 1.02:
        return data
    src = os.path.join(tmpdir, "sp_in.wav")
    dst = os.path.join(tmpdir, "sp_out.wav")
    save_wav(src, data)
    subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", src,
                    "-filter:a", f"atempo={ratio:.4f}", dst], check=True)
    return trim(load_wav(dst))


def fit(data, target):
    if data.size > target:
        data = data[:target]
    if data.size < target:
        lead = min(int(0.03 * SR), target - data.size)
        data = np.concatenate([np.zeros(lead, np.float32), data,
                               np.zeros(target - data.size - lead, np.float32)])
    return data


def encode(encoder, wav_path, out_path):
    if os.path.exists(out_path):
        os.remove(out_path)
    subprocess.run([encoder, wav_path, out_path], check=True)
    return open(out_path, "rb").read()


# ------------------------------------------------------------------ main ----
def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True, help="original .ufw to modify")
    ap.add_argument("--map", required=True, help="JSON voice map")
    ap.add_argument("--out", required=True)
    ap.add_argument("--encoder", required=True, help="JieLi msbc_encode.exe")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--rate", default="+0%", help="edge-tts rate, e.g. +10%%")
    ap.add_argument("--no-speedup", action="store_true",
                    help="fail instead of time-compressing when over budget")
    args = ap.parse_args()

    cfg = json.load(open(args.map, encoding="utf-8"))
    default_voice = cfg.get("voice", "ru-RU-SvetlanaNeural")
    phrases = cfg["phrases"]

    u = Ufw(open(args.base, "rb").read())
    u.parse()
    if not u.tone:
        sys.exit("no tone directory")

    tmpdir = tempfile.mkdtemp(prefix="voice_pack_")
    natural = {}
    for name, spec in phrases.items():
        text = spec["text"] if isinstance(spec, dict) else spec
        voice = spec.get("voice", default_voice) if isinstance(spec, dict) else default_voice
        mp3 = os.path.join(tmpdir, name + ".mp3")
        wav = os.path.join(tmpdir, name + ".wav")
        print(f"  TTS  {name:16} {text}")
        tts(text, mp3, voice, args.rate)
        to_wav(args.ffmpeg, mp3, wav)
        natural[name] = trim(load_wav(wav))

    # budget: entries we keep + natural sizes of translated ones
    keep = sum(e["size"] for e in u.tone_entries if e["name"] not in natural)
    natural_total = sum(((len(a) + 119) // 120) * 58 for a in natural.values())
    cap = u.tone_capacity()
    ratio = 1.0
    if keep + natural_total > cap:
        ratio = (keep + natural_total) / cap
        print(f"over budget: {keep + natural_total} > {cap} -> time-compress x{ratio:.3f}")
        if args.no_speedup:
            sys.exit("refusing to time-compress (--no-speedup)")

    encoded = {}
    for name, data in natural.items():
        data = speed(data, ratio, args.ffmpeg, tmpdir)
        frames = (len(data) + 119) // 120
        data = fit(data, frames * 120)
        wav = os.path.join(tmpdir, name + "_fit.wav")
        save_wav(wav, data)
        blob = encode(args.encoder, wav, os.path.join(tmpdir, name))
        if len(blob) != frames * 58:
            sys.exit(f"{name}: encoder produced {len(blob)} bytes, expected {frames * 58}")
        encoded[name] = blob
        print(f"  enc  {name:16} {frames:4} frames {len(blob):6} B  ({frames * 120 / SR:.2f}s)")

    sizes = [len(encoded[e["name"]]) if e["name"] in encoded else e["size"]
             for e in u.tone_entries]
    print(f"relayout: total={sum(sizes)} capacity={cap}")
    u.relayout_tone(sizes)
    for name, blob in encoded.items():
        u.set_tone_data(name, blob)
    u.fix_tone_dir()

    out = u.build()
    v = Ufw(out)
    v.parse()
    ok, problems = v.verify(out)
    print("CRC verification:", "OK" if ok else "FAILED: " + ", ".join(problems))
    if not ok:
        sys.exit(1)
    open(args.out, "wb").write(out)
    print(f"wrote {args.out} ({len(out)} bytes)")


if __name__ == "__main__":
    main()
