# Full guide: translating a headset's voice prompts

Step by step, from a clean Windows install to a headset that speaks another
language. Verified on the **ATK Neptune N9 Ultra** (JieLi **JL701N**,
`ATK-N9-Ultra-headset-EN-voice-20251029.ufw`). Other JieLi models are similar,
but slot names and the memory budget may differ — check `docs/FORMAT.md` and the
output of `tools/extract.py`.

> ⚠️ You do this to your own device, at your own risk. A bad flash can leave the
> headset unusable until it is reflashed. Keep the original `.ufw` — that is your
> rollback path.

---

## 0. What you need

**Hardware**
- the headset and its 2.4 GHz dongle;
- a USB-C cable **with data lines** (the bundled Type-C → USB-A one);
- a Windows PC (tested on Windows 11).

**Software**
- the official `ATK-Firmware-Upgrade-Utility-*.exe` and the official firmware
  (`.ufw`) for your model — see [Where to get the files](#where-to-get-the-files);
- [Python 3.10+](https://www.python.org/downloads/) (tick “Add python.exe to PATH”);
- FFmpeg (resampling / time compression) — unpack a build from
  [ffmpeg.org](https://ffmpeg.org/download.html) and add its `bin` to `PATH`;
- JieLi's own `msbc_encode.exe` / `msbc_decode.exe` (see step 3);
- the `edge-tts` package (Microsoft neural voices).

**Skills**: basic command line.

---

## 0.1. Where to get the files

Nothing proprietary is hosted in this repository. Get the official pieces here:

| What | Where |
|---|---|
| Official `.ufw` + `ATK-Firmware-Upgrade-Utility-*.exe` | ATK download portal: **[desktop.vxe.com/download](https://desktop.vxe.com/download)** (redirects to `desktop.atkgear.com`). Also [atk.store](https://www.atk.store) support, ATK HUB, and ATK's Yuque docs — e.g. [the N9 voice-language guide](https://www.yuque.com/yunyanyingraorenjian/atk/le80tymurmf7q6d6). **The flasher is not a separate download — it comes inside the same archive as the `.ufw`.** |
| JieLi `msbc_encode.exe` / `msbc_decode.exe` | SDK mirror on gitee: [silanwireless/fw-AC63_BT_SDK → `.../AC695X_config_tool/conf/source/tone/`](https://gitee.com/silanwireless/fw-AC63_BT_SDK/tree/master/cpu/br23/tools/bluetooth/standard/AC695X_config_tool/conf/source/tone) |
| Full JieLi toolchain (JLStudio, configurators) | JieLi package manager: [pkgman.jieliapp.com/s/pkgmanoffline](http://pkgman.jieliapp.com/s/pkgmanoffline) |
| Prebuilt Russian image | [Releases](https://github.com/redzonstyle/atk-n9-ultra-ru-voice/releases/latest), or build your own (steps 4–8) |

---

## 1. Keep the original

Copy the official `.ufw` into a separate folder, e.g. `D:\fw\original\`.
That is the only guaranteed way back to the factory voice.

Also note the firmware version: ATK HUB → device card → “Current firmware”.

---

## 2. Install the Python environment

```bat
python -m pip install --upgrade pip
python -m pip install edge-tts numpy
```

Check:

```bat
python -c "import edge_tts, numpy; print('ok')"
ffmpeg -version
```

If `ffmpeg` is not found, add its `bin` to `PATH` or pass
`--ffmpeg "C:\ffmpeg\bin\ffmpeg.exe"` to every command below.

---

## 3. Get the JieLi codecs

`msbc_encode.exe` / `msbc_decode.exe` ship inside JieLi SDK config tools. A
public SDK mirror (gitee, `silanwireless/fw-AC63_BT_SDK`), path:

```
cpu/br23/tools/bluetooth/standard/AC695X_config_tool/conf/source/tone/
```

Download at least:

- `msbc_encode.exe`
- `msbc_decode.exe`

Put them in e.g. `C:\jltools\`. The same folder has `sbc_*`, `wtg_*` and
`sintonecvt.exe` — useful if your model uses another tone format.

> These tools belong to JieLi and are **not** redistributed here.

Known quirk: the JieLi tools **crash without arguments** (`0xC0000417`) and want
**absolute paths**. That is normal — call them only as shown below.

---

## 4. Unpack the firmware and look inside

```bat
python tools\extract.py "D:\fw\original\ATK-N9-Ultra-headset-EN-voice-20251029.ufw" out
```

You should see the chip and the file list:

```
chip=JL701N entries=10 chipkey=0x3496
  top  uboot.boot ...
  app  app.bin ...
  app  tone ...
  tone index.idx          248 B
  tone bt_conn.msbc      5916 B
  ...
```

Voice prompts only:

```bat
python tools\extract.py "D:\fw\original\....ufw" out --tone
```

Decrypted flash image only (for research):

```bat
python tools\extract.py "D:\fw\original\....ufw" out --flash
```

---

## 5. Listen to the original prompts

```bat
python tools\previews.py "D:\fw\original\....ufw" preview --decoder C:\jltools\msbc_decode.exe
```

`preview\` will contain `bt_conn.wav`, `mic_on.wav`, etc. — exactly what the
headset plays. Listen and write down what is where: ATK's file names are
descriptive, but verify anyway.

The full slot/event table for this model is in section 9.

---

## 6. Write the phrase map

The map is JSON: slot name → text. Example (`examples/voice_map_ru.json`):

```json
{
  "voice": "ru-RU-SvetlanaNeural",
  "phrases": {
    "bt_conn.msbc": "Подключено",
    "mic_on.msbc": "Микрофон включён",
    "mic_off.msbc": "Микрофон выключен"
  }
}
```

A voice can be set per phrase:

```json
"mic_on.msbc": { "text": "Микрофон включён", "voice": "ru-RU-DmitryNeural" }
```

Russian voices: `ru-RU-SvetlanaNeural` (female), `ru-RU-DmitryNeural` (male).
Any edge-tts voice works for other languages (`edge-tts --list-voices`).

**Rules of thumb**
- Slots have different sizes, but the `tone` directory has a **fixed total size**
  (124 112 bytes on this model). The script redistributes sizes and, if the sum
  does not fit, time-compresses the speech evenly. Do not over-compress — cut the
  text instead.
- Do not touch the sound slots: `ring` (melody), `koko` (silence),
  `vol_max` / `vol_min` (beeps).
- TTS reads abbreviations badly (“вкл” → “включить”). Spell words out.

---

## 7. Build the pack

```bat
python tools\voice_pack.py ^
  --base "D:\fw\original\ATK-N9-Ultra-headset-EN-voice-20251029.ufw" ^
  --map examples\voice_map_ru.json ^
  --encoder C:\jltools\msbc_encode.exe ^
  --ffmpeg "C:\ffmpeg\bin\ffmpeg.exe" ^
  --out ATK-N9-Ultra-RU.ufw
```

What the script does:

1. synthesises every phrase (edge-tts);
2. converts to 16 kHz mono 16-bit;
3. trims leading/trailing silence;
4. if the total does not fit the directory budget, time-compresses (`atempo`);
5. pads the PCM to whole frames (120 samples = 58 bytes);
6. encodes with the vendor `msbc_encode.exe`;
7. relayouts the `tone` directory (16-byte alignment, `0xFF` padding);
8. recomputes **every** CRC layer: files, directory, `flash.bin`, entry table,
   UFW header;
9. verifies the result and only then writes the `.ufw`.

Expected output:

```
  enc  bt_conn            94 frames   5452 B  (0.70s)
relayout: total=121352 capacity=123168
CRC verification: OK
wrote ATK-N9-Ultra-RU.ufw (1183680 bytes)
```

If you see `FAILED`, nothing is written — read the report.

---

## 8. Check before flashing

1. **Preview** — decode the built `.ufw`:

   ```bat
   python tools\previews.py ATK-N9-Ultra-RU.ufw preview_ru --decoder C:\jltools\msbc_decode.exe
   ```

   Listen to `preview_ru\*.wav` — that is what the headset will play.

2. **Size** — must match the original (1 183 680 bytes on this model).

3. **Integrity** — `voice_pack.py` already printed `CRC verification: OK`. You can
   also rebuild an untouched image and compare hashes:

   ```bat
   python tools\extract.py "D:\fw\original\....ufw" rt --tone
   python tools\build.py "D:\fw\original\....ufw" rt.ufw --tone-dir rt\tone
   ```

   For an unchanged image the result must be byte-identical to the original.

---

## 9. Flashing the headset

Slots and events on this model (useful for testing):

| Slot | Event | How to trigger |
|---|---|---|
| `bt_conn` | dongle connected | plug the dongle |
| `bt_dconn` | link lost | unplug the dongle / walk away |
| `bt` | mode switch 2.4G ↔ Bluetooth | double-press power |
| `pc` | USB mode | double-press power until PC |
| `power_off` | power off | long-press power |
| `launch` | power on | turn the headset on |
| `pairing` | Bluetooth pairing | pair with a phone |
| `mic_on` / `mic_off` | microphone | 1 press of the mic button |
| `spatial_he` | spatial audio | 2 presses of the mic button |
| `m_backon` / `m_backoff` | sidetone / monitoring | 3 presses of the mic button |
| `nor_mal` | equalizer preset | via ATK HUB |
| `low_power` | low battery | let it drain (optional) |
| `ring`, `koko`, `vol_max`, `vol_min` | melody / silence / beeps | not speech |

**Procedure**

1. Close ATK HUB completely, including the tray icon.
2. Unplug the 2.4 GHz dongle and the USB cable.
3. Headset on, 2.4 GHz mode.
4. Press power **5 times quickly** (~150–200 ms apart, whole series within
   ~1.5 s) → LED turns **purple**.
   - Red LED = charging: unplug the cable.
   - No purple = headset is off or in another mode.
5. Connect the USB-C cable to the PC and press power **once**.
6. Start `ATK-Firmware-Upgrade-Utility-*.exe`.
7. **Open** → your `.ufw`.
8. Check `Firmware PID` (`BBH881` for this model) and that `Device PID` matches
   it (the dongle has a different PID, `BBH871` — do not mix them up).
9. Leave `Erase Entire Flash` and `Reset After Success` **unchecked**.
10. **Update** → wait for 100 %. Do not touch the cable.
11. Unplug, power on, test sound and prompts.

Success sign: after flashing, `Device CRC` equals the file's `Firmware CRC`.

---

## 10. Rollback

Flash the original `.ufw` from step 1 the same way. Nothing else to prepare.

---

## 11. Dongle (optional)

The dongle is a separate device (PID `BBH871`) with its own firmware in ATK's
package. It does **not** affect the voice (prompts live in the headset); flashing
it only aligns versions.

Procedure (from ATK's instructions):

1. Close ATK HUB. Dongle in the PC. Headset on in 2.4 GHz, linked.
2. Press power **5 times** → purple.
3. Press power **once** → headset reports the adapter is disconnected.
4. In the utility **Open** → `...-dongle-....ufw`.
5. Check `Firmware PID` = `Device PID` = `BBH871`, status `ONLINE`.
6. **Update** → 100 %.

If the link does not come back: headset on in 2.4 GHz, hold the mic button and
plug the dongle in — it will pair.

---

## 12. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Flash accepted, prompt silent | bad or wrong-format data in the slot | rebuild with this pipeline, check the preview |
| `PID does not match` | firmware for another model/revision | verify the model; do not flash |
| `chip type does not match` | wrong chip | same |
| 5 presses do not give purple | headset charging / off / wrong mode | unplug, power on, 2.4 GHz mode |
| Flash aborted at N % | cable/port | do not unplug; retry with another port and a data cable |
| “PC mode” prompt never heard | the announcement is not played in USB mode | firmware behaviour, not fixable via tones |
| Headset not detected over USB | charge-only cable / hub | data cable, rear port directly |
| Speech sounds rushed | not enough `tone` budget | shorten the phrases |

---

## 13. How it works inside

`.ufw` is a JieLi container. Its header and entry table are obfuscated with a
16-bit LFSR cipher (`ENC`, key `0xFFFF`); `flash.bin` uses a position-dependent
`SFC` cipher keyed by the chip key (stored inside the image, in
`isd_config.ini`). Inside `flash.bin` there is a JLFS filesystem with `app.bin`,
resources and a `tone/` directory where prompts are mSBC frames (58 bytes =
120 samples = 7.5 ms at 16 kHz, mono). There is no signature — only CRC16 layers,
which is why a repacked image is accepted.

Details and experiments: `docs/FORMAT.md`.

---

## 14. Legal notes

- Code and documentation in this repository: MIT.
- ATK firmware, the ATK upgrade utility and JieLi tools are **not** distributed
  here: use your own official files.
- Modifying your own device is your responsibility; the manufacturer's warranty
  probably does not cover it.
