# JieLi UFW firmware format — field notes

Everything below was verified against a retail **ATK Neptune N9 Ultra** headset
(JieLi **JL701N**) and its official `.ufw` firmware packages. Where a statement
comes from an experiment, the experiment is described.

```
.ufw
├── header            0x40           ENC cipher, key 0xFFFF
├── entry table       N × 0x50       ENC cipher, fresh stream per entry
└── payloads          at entry.offset
    ├── flash.bin     (type 0)       SFC cipher, key = chipkey
    │   ├── flash header   0x20      ENC cipher
    │   ├── JLFS top       headers   ENC cipher; data plaintext
    │   └── app area       SFC cipher (32-byte blocks, position dependent)
    │       ├── app.bin
    │       ├── tone/               ← voice prompts live here
    │       ├── cfg_tool.bin, eq_cfg_hw*.bin, p11_code*.bin
    │       └── …
    ├── ota.bin       (type 100)     loader, untouched
    ├── isd_config.ini              chip config (contains chipkey.bin)
    ├── uboot.boot                  bootloader image
    └── tail.bin                    chipkey + "JLUWF" magic
```

## 1. Container

### Header (0x40 bytes, XOR-decoded with `jl_enc_cipher(key=0xFFFF)`)

| off | type | meaning |
|----:|------|---------|
| 0x00 | u16 | header CRC (over bytes 2..0x40) |
| 0x02 | u16 | entry-table CRC (over the **encrypted** table bytes) |
| 0x04 | u32 | image size in bytes |
| 0x08 | u16 | number of entries |
| 0x0A | u16 | header alignment (512) |
| 0x0C | u32 | reserved |
| 0x10 | 48 B | chip name, ASCII, NUL padded (`JL701N`) |

### Entry (0x50 bytes each, each decrypted with a **fresh** `ENC(0xFFFF)` stream)

| off | type | meaning |
|----:|------|---------|
| 0x00 | u8 | file type (0 = flash.bin, 100 = ota.bin, 255 = tail.bin, …) |
| 0x02 | u16 | index |
| 0x04 | u16 | data CRC (crc16 over the **stored** payload bytes) |
| 0x06 | u16 | reserved |
| 0x08 | u32 | payload offset |
| 0x0C | u32 | payload size |
| 0x10 | u32 | aligned size |
| 0x14 | u32 | reserved |
| 0x18 | 44 B | short name |
| 0x44 | 16 B | long name (`flash.bin`, `ota.bin`, …) |

## 2. Ciphers

All three are byte-wise XOR stream ciphers, so a byte written in the
"encrypted" view equals the same byte in the plain view — this is what makes
in-place patching possible without re-encrypting whole regions.

```python
def jl_enc_cipher(buf, off, size, key=0xFFFF):   # 16-bit LFSR stream
    for i in range(size):
        buf[off+i] ^= key & 0xFF
        key = ((key << 1) ^ (0x1021 if key & 0x8000 else 0)) & 0xFFFF

def jl_sfc_cipher(buf, off, size, base, key, blocksize=32):
    for i in range(0, size, blocksize):
        jl_enc_cipher(buf, off+i, min(size-i, blocksize), key ^ ((off+i-base) >> 2))
```

`base` is the offset where the region starts (`app_dir_head.eoff` for the app
area), so the cipher is position dependent inside the region.

## 3. flash.bin (JLFS)

* `0x00` flash header (0x20 bytes, ENC) — contains flash geometry.
* `0x20` first JLFS entry header. Entry header (0x20 bytes, ENC key 0xFFFF):

| off | type | meaning |
|----:|------|---------|
| 0x00 | u16 | header CRC (over bytes 2..0x20) |
| 0x02 | u16 | data CRC (`0xFFFF` = not checked) |
| 0x04 | u32 | data offset (absolute in flash.bin for top entries; relative to the directory head for children) |
| 0x08 | u32 | entry size (header + data) |
| 0x0C | u8 | flags (`0x81`/`0x83` = directory head, `0x82` = file) |
| 0x0D | u8 | reserved |
| 0x0E | u16 | index, `0` = "next entry follows", non-zero = last |
| 0x10 | 16 B | name, NUL terminated, `0xFF` padded |

* Walk top entries until `index != 0`; the `app_dir_head` entry (flags `0x81`)
  points at the app area.
* The app area is iterated with a **running decryption cursor**: decrypt in
  32-byte blocks up to `align(entry + 0x20)`, read the header, then continue.
  Data of the first entry (a directory head, flags `0x83`) starts at `hdr+0x20`
  and its children headers follow immediately; later siblings store data at
  `head_hdr + eoff`.

In practice the layout is a simple sequence:

```
app_area_head  (0x83)          children: app.bin, VM, PRCT, BTIF
tone           (0x83)          children: index.idx + 18 voice files
cfg_tool.bin   (0x82)
eq_cfg_hw.bin, eq_cfg_hw1.bin, eq_cfg_hw2.bin
p11_code.bin, p11_code_ex.bin
```

## 4. tone directory

* 0x20-byte directory header, then N × 0x20-byte child headers.
* Data starts right after the last header and is **16-byte aligned relative to
  the directory start**; padding is `0xFF`; names are `name + NUL`, `0xFF`
  padded to 16 bytes.
* The directory has a fixed total size (`esize` of the `tone` entry). Because
  it is followed immediately by other app files, **individual slot sizes can be
  redistributed inside the directory without moving anything else** — as long
  as the sum fits.
* `index.idx` (magic `TIDX`) is a name table; the firmware looks voice files up
  by name glob (`mnt/sdfile/res/tone/<name>.*`).

Verified: rebuilding the directory with the original sizes reproduces it
byte-for-byte.

## 5. Voice prompt format

The prompts are **mSBC**: 58-byte blocks, 120 samples each (7.5 ms at 16 kHz,
mono, 16-bit), ≈ 62 kbit/s. `koko.msbc` is pure silence and is a useful
reference: every block is identical.

The vendor's own `msbc_encode.exe` / `msbc_decode.exe` (shipped inside JieLi SDK
config tools) read and write these files.

* `msbc_decode file.msbc out.wav` → 16 kHz mono 16-bit WAV
* `msbc_encode in.wav out.msbc` → the number of frames follows the input length
  (whole frames only), so pad or trim the PCM to `frames × 120` samples first.

Encode→decode round trip measured on our builds: correlation 0.995–0.9996.

## 6. Integrity

```
hdrcrc   = crc16(header[2:0x40])
listcrc  = crc16(encrypted entry table)
entry dcrc = crc16(stored payload bytes)          (flash.bin and other files)
JLFS hcrc  = crc16(entry header[2:0x20])
JLFS dcrc  = crc16(plaintext data)
tone dir dcrc = crc16(directory payload: headers + data + padding)
```

There is **no signature** anywhere in the package: the official upgrade utility
and the bootloader only check these CRCs (plus chip name / PID / chipkey
match). That is why a repacked image with recomputed CRCs is accepted.

CRC settings: CRC-16, poly `0x1021`, init `0x0000`, non-reflected, no final xor
(XMODEM style).

## 7. Things that did not work (so you do not repeat them)

* Replacing `.msbc` files with WAV / MP3 / AAC data — silent, even with honest
  file extensions: the player picks the decoder from the extension and only
  accepts the native mSBC stream.
* Feeding MP3/AAC data under a `.msbc` name — silent as well (no content
  sniffing).
* Treating the prompts as standard Bluetooth mSBC — they are not: there is no
  `0x9C` sync word anywhere in the files, the container is JieLi's own framing.
