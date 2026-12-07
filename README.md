# ATK Neptune N9 Ultra — Russian voice pack

Tooling and field notes for unpacking, translating and repacking the voice
prompts of a **JieLi JL701N** gaming headset (verified on the ATK Neptune N9
Ultra, firmware package `ATK-N9-Ultra-headset-EN-voice-20251029.ufw`).

The headset ships 18 spoken prompts. This project replaces them with any
language you like — the result is a valid, checksum-correct `.ufw` that the
official ATK upgrade utility accepts.

> **Status:** working on real hardware. 14 prompts translated to Russian with a
> neural TTS voice, flashed, verified (power, connection, mode switching, mic,
> USB audio). English prompts no longer audible.

## What's in the box

| Path | Purpose |
|---|---|
| `tools/jltech.py` | JieLi ciphers (ENC / SFC / CRC16 / chipkey) |
| `tools/ufw.py` | UFW + JLFS parser, tone-directory editor, rebuilder |
| `tools/extract.py` | pull files (or just the voice prompts) out of a `.ufw` |
| `tools/build.py` | repack a `.ufw` with replaced / resized voice files |
| `tools/voice_pack.py` | text map → TTS → mSBC → repacked `.ufw` |
| `tools/previews.py` | decode voice prompts to WAV for listening |
| `docs/FORMAT.md` | the format, layer by layer, with the evidence |
| `docs/GUIDE.ru.md` | **полный гайд по-русски**: от установки Python до прошивки и отката |
| `examples/voice_map_ru.json` | the Russian phrase set used here |

## Quick start

```bash
# 1. look inside your own firmware package
python tools/extract.py ATK-N9-Ultra-headset-EN-voice-20251029.ufw out/

# 2. listen to the original prompts (needs msbc_decode.exe, see below)
python tools/previews.py ATK-N9-Ultra-headset-EN-voice-20251029.ufw preview/ \
    --decoder /path/to/msbc_decode.exe

# 3. build a translated pack
pip install edge-tts
python tools/voice_pack.py \
    --base ATK-N9-Ultra-headset-EN-voice-20251029.ufw \
    --map examples/voice_map_ru.json \
    --encoder /path/to/msbc_encode.exe \
    --out ATK-N9-Ultra-RU.ufw
```

## Where to get the JieLi codec tools

`msbc_encode.exe` / `msbc_decode.exe` ship inside JieLi SDK config tools, e.g.
in the public SDK mirror:

```
cpu/br23/tools/bluetooth/standard/AC695X_config_tool/conf/source/tone/
```

(gitee mirror: `silanwireless/fw-AC63_BT_SDK`). They are **not** included here —
they belong to JieLi. The same folder also contains `sbc_*`, `wtg_*` and
`sintonecvt.exe`, which are useful if your device uses another tone format.

## Flashing

1. Close ATK HUB completely (including the tray icon).
2. Unplug the 2.4 GHz dongle and the USB cable; keep the headset on in 2.4 GHz mode.
3. Press the power button **5 times quickly** → LED turns purple (update mode).
4. Connect the headset with a USB-C data cable, press power **once**.
5. Run `ATK-Firmware-Upgrade-Utility-1.4.43.exe`, **Open** your `.ufw`.
   Check `Firmware PID` (e.g. `BBH881`) and that `Device PID` matches, then **Update**.

Keep the original `.ufw` for rollback — reflash it the same way.

## How it works in one paragraph

The `.ufw` is a JieLi package: a header and entry table obfuscated with a 16-bit
LFSR XOR cipher, and a `flash.bin` payload encrypted with a position-dependent
stream cipher keyed by the chip key (which is stored inside the image, in
`isd_config.ini`). Inside `flash.bin` there is a small filesystem with an
`app.bin`, resources and a `tone/` directory holding the spoken prompts as
JieLi-framed mSBC (58-byte blocks, 120 samples, 16 kHz). There is no signature —
only CRC16 layers — so a repacked image with recomputed CRCs is accepted by the
device. `docs/FORMAT.md` has the byte-level details.

## Caveats

* The `tone` directory has a **fixed total size** (124,112 bytes on this model).
  Larger phrases must be compensated by shorter ones; `voice_pack.py` does that
  automatically and time-compresses only if the total does not fit.
* Some prompts are sounds, not speech (`ring` = melody, `koko` = silence,
  `vol_max`/`vol_min` = beeps) — leave them alone.
* The "PC mode" prompt may never be heard over USB audio: the announcement is
  either not played or routed into the USB stream. Not fixable from the tone
  files.

## License and legal notes

Code and documentation: MIT (see `LICENSE`).

No vendor firmware, no ATK utility and no JieLi binaries are distributed here.
You need your own copy of the official firmware for your own device. Modifying
your own hardware is your responsibility; a failed flash can leave the device
unusable until it is reflashed.

## Credits

* JieLi UFW ciphers and CRC definitions: `jl-misctools` (MIT), as used by
  [jieli-ble-badge-research](https://github.com/ElectronicCats/jieli-ble-badge-research)
  and the FM-1 reverse-engineering scene.
* Format research and tooling in this repo: built while translating an ATK
  Neptune N9 Ultra.
