"""JieLi UFW firmware package: parser, tone-directory editor and rebuilder.

Verified against an ATK Neptune N9 Ultra (JL701N) firmware package.

Layers
------
UFW container
    0x00  header[0x40]        ENC(0xFFFF), fresh stream
    0x40  N x entry[0x50]     ENC(0xFFFF), fresh stream per entry
    ..    entry payloads at entry.offset

flash.bin payload (entry with type == 0)
    0x00  flash header[0x20]  ENC(0xFFFF)
    0x20  JLFS top entries    each header[0x20] ENC(0xFFFF); data is plain
    app_dir_head.eoff  -> app area, SFC cipher (base=appbase, key=chipkey)

App area
    entries are walked with a running decryption cursor (SFC, 32-byte blocks);
    entries with flags 0x83 are directory heads whose children start at hdr+32
    and whose data lives at head_hdr + child.eoff.

Integrity
    entry.dcrc  = crc16 over the *stored* (still encrypted) payload bytes
    listcrc     = crc16 over the stored entry table
    hdrcrc      = crc16 over the decrypted header bytes [2:64]
    JLFS entry  = hcrc over header[2:32], dcrc over plaintext data
"""
from __future__ import annotations

import struct

from jltech import jl_crc16, jl_enc_cipher, jl_sfc_cipher, chipkeybin_decode

UFW_HEADER_KEY = 0xFFFF
UFW_HEADER = 0x40
UFW_ENTRY = 0x50
JLFS_HDR = 0x20


def _dec(data, key=UFW_HEADER_KEY):
    out = bytearray(data)
    jl_enc_cipher(out, 0, len(out), key)
    return bytes(out)


def _enc(data, key=UFW_HEADER_KEY):
    return _dec(data, key)


def _align(x, a=16):
    return (x + a - 1) & ~(a - 1)


class Ufw:
    def __init__(self, raw: bytes):
        self.raw = bytearray(raw)
        hdr = _dec(raw[:UFW_HEADER])
        (self.hdrcrc, self.listcrc, self.imgsize, self.numents,
         self.wa3, self.wa4) = struct.unpack_from("<HHIHHI", hdr, 0)
        self.chip = hdr[0x10:0x40].split(b"\0")[0].decode("ascii", "replace")
        self.header_plain = hdr
        self.entries = []
        for i in range(self.numents):
            off = UFW_HEADER + i * UFW_ENTRY
            pe = _dec(raw[off:off + UFW_ENTRY])
            etype, index, dcrc, _, eoff, esize, al, n1, n2 = struct.unpack_from(
                "<HHHHIII44s16s", pe, 0)
            name = (n1.split(b"\0")[0] or n2.split(b"\0")[0]).decode("ascii", "replace")
            self.entries.append(dict(i=i, type=etype, index=index, dcrc=dcrc,
                                     off=eoff, size=esize, align=al,
                                     name=name, hdr_off=off))
        self.flash_entry = next(e for e in self.entries if e["type"] == 0)
        self.flash_scram = bytes(
            raw[self.flash_entry["off"]:self.flash_entry["off"] + self.flash_entry["size"]])
        self.flash = bytearray(self.flash_scram)

    # ---------------------------------------------------------------- flash --
    def parse(self):
        f = self.flash
        jl_enc_cipher(f, 0, JLFS_HDR, UFW_HEADER_KEY)      # flash header
        self.top = []
        cur = JLFS_HDR
        self.chipkey = None
        self.appbase = None
        while True:
            jl_enc_cipher(f, cur, JLFS_HDR, UFW_HEADER_KEY)
            hcrc, dcrc, eoff, esize, flags, res, index, name = struct.unpack(
                "<HHIIBBH16s", bytes(f[cur:cur + JLFS_HDR]))
            name = name.split(b"\0")[0].decode("ascii", "replace")
            self.top.append(dict(hdr=cur, name=name, dcrc=dcrc, eoff=eoff,
                                 size=esize, flags=flags, index=index))
            if name == "isd_config.ini":
                self.chipkey = chipkeybin_decode(bytes(f[eoff:eoff + 32]))
            if name == "app_dir_head":
                self.appbase = eoff
            if index != 0:
                break
            cur += JLFS_HDR
        if self.chipkey is None or self.appbase is None:
            raise RuntimeError("chipkey or app_dir_head not found")

        appbase, chipkey = self.appbase, self.chipkey
        self.app = []
        cur_off = dec_off = appbase
        first = True
        while True:
            target = _align(cur_off + JLFS_HDR, 32)
            if dec_off < target:
                jl_sfc_cipher(f, dec_off, target - dec_off, appbase, chipkey)
                dec_off = target
            hcrc, dcrc, eoff, esize, flags, res, index, name = struct.unpack(
                "<HHIIBBH16s", bytes(f[cur_off:cur_off + JLFS_HDR]))
            name = name.split(b"\0")[0].decode("ascii", "replace")
            ent = dict(hdr=cur_off, name=name, dcrc=dcrc, eoff=eoff, size=esize,
                       flags=flags, index=index, data_off=cur_off + JLFS_HDR,
                       data_size=esize - JLFS_HDR, children=[])
            self.app.append(ent)
            if first:
                inner = cur_off + JLFS_HDR
                while True:
                    c = struct.unpack("<HHIIBBH16s", bytes(f[inner:inner + JLFS_HDR]))
                    ent["children"].append(dict(
                        hdr=inner, name=c[7].split(b"\0")[0].decode("ascii", "replace"),
                        dcrc=c[1], eoff=c[2], size=c[3], flags=c[4], index=c[6],
                        data_off=c[2] + cur_off, data_size=c[3]))
                    if c[6] != 0:
                        break
                    inner += JLFS_HDR
                first = False
            done = index != 0
            cur_off += esize
            nxt = cur_off if done else _align(cur_off + JLFS_HDR, 32)
            if dec_off < nxt:
                jl_sfc_cipher(f, dec_off, nxt - dec_off, appbase, chipkey)
                dec_off = nxt
            if done:
                break
        self.dec_end = dec_off
        self.tone = next((e for e in self.app if e["name"] == "tone"), None)
        if self.tone:
            self.read_tone_dir()
        return self

    # ------------------------------------------------------------ tone dir --
    def read_tone_dir(self):
        """Parse the `tone` directory (32-byte headers + data, 16-byte aligned)."""
        base = self.tone["hdr"]
        esize = struct.unpack_from("<I", self.flash, base + 8)[0]
        entries = []
        off = base + JLFS_HDR
        while True:
            hcrc, dcrc, eoff, size, flags, res, index, name = struct.unpack(
                "<HHIIBBH16s", bytes(self.flash[off:off + JLFS_HDR]))
            entries.append(dict(hdr=off, hcrc=hcrc, dcrc=dcrc, eoff=eoff, size=size,
                                flags=flags, res=res, index=index,
                                name=name.split(b"\0")[0].decode("ascii", "replace"),
                                data_off=base + eoff))
            if index != 0:
                break
            off += JLFS_HDR
        self.tone_size = esize
        self.tone_entries = entries
        return entries

    def tone_data(self, name):
        for e in self.tone_entries:
            if e["name"] == name:
                return bytes(self.flash[e["data_off"]:e["data_off"] + e["size"]])
        raise KeyError(name)

    def set_tone_data(self, name, data):
        for e in self.tone_entries:
            if e["name"] == name:
                if len(data) != e["size"]:
                    raise ValueError(f"{name}: got {len(data)} bytes, slot is {e['size']}")
                self.flash[e["data_off"]:e["data_off"] + e["size"]] = data
                return self._fix_tone_entry(e)
        raise KeyError(name)

    def _fix_tone_entry(self, e):
        base = self.tone["hdr"]
        data = bytes(self.flash[e["data_off"]:e["data_off"] + e["size"]])
        hdr = bytearray(self.flash[e["hdr"]:e["hdr"] + JLFS_HDR])
        struct.pack_into("<H", hdr, 2, jl_crc16(data))
        struct.pack_into("<H", hdr, 0, jl_crc16(bytes(hdr[2:JLFS_HDR])))
        self.flash[e["hdr"]:e["hdr"] + JLFS_HDR] = hdr
        e["dcrc"] = jl_crc16(data)

    def fix_tone_dir(self):
        base = self.tone["hdr"]
        payload = bytes(self.flash[base + JLFS_HDR:base + self.tone_size])
        hdr = bytearray(self.flash[base:base + JLFS_HDR])
        struct.pack_into("<H", hdr, 2, jl_crc16(payload))
        struct.pack_into("<H", hdr, 0, jl_crc16(bytes(hdr[2:JLFS_HDR])))
        self.flash[base:base + JLFS_HDR] = hdr

    def relayout_tone(self, new_sizes):
        """Rewrite the tone directory with new file sizes (total size unchanged)."""
        base = self.tone["hdr"]
        entries = self.tone_entries
        if len(new_sizes) != len(entries):
            raise ValueError("size list does not match entry count")
        cursor = JLFS_HDR + len(entries) * JLFS_HDR
        blobs = []
        for e, size in zip(entries, new_sizes):
            data_rel = _align(cursor)
            if data_rel + size > self.tone_size:
                raise ValueError(f"{e['name']}: does not fit ({size} bytes)")
            old = bytes(self.flash[base + e["eoff"]:base + e["eoff"] + e["size"]])
            blob = old[:size] if size <= e["size"] else old + b"\0" * (size - e["size"])
            blobs.append((data_rel, blob))
            cursor = data_rel + size
        payload = bytearray(b"\xff" * (self.tone_size - JLFS_HDR))
        hdrs = bytearray()
        for e, size, (data_rel, blob) in zip(entries, new_sizes, blobs):
            hdr = bytearray(JLFS_HDR)
            nm = (e["name"].encode() + b"\0")[:16].ljust(16, b"\xff")
            struct.pack_into("<HHIIBBH16s", hdr, 0, 0, jl_crc16(blob), data_rel,
                             size, e["flags"], e["res"], e["index"], nm)
            struct.pack_into("<H", hdr, 0, jl_crc16(bytes(hdr[2:JLFS_HDR])))
            hdrs += hdr
        payload[0:len(hdrs)] = hdrs
        for data_rel, blob in blobs:
            payload[data_rel - JLFS_HDR:data_rel - JLFS_HDR + len(blob)] = blob
        self.flash[base + JLFS_HDR:base + self.tone_size] = payload
        self.fix_tone_dir()
        self.read_tone_dir()
        return self.tone_entries

    def tone_capacity(self):
        """Usable data bytes inside the tone directory (worst-case padding)."""
        n = len(self.tone_entries)
        return self.tone_size - JLFS_HDR - n * JLFS_HDR - n * 16

    # ---------------------------------------------------------------- build --
    def build(self) -> bytes:
        f = bytearray(self.flash)
        jl_enc_cipher(f, 0, JLFS_HDR, UFW_HEADER_KEY)
        for t in self.top:
            jl_enc_cipher(f, t["hdr"], JLFS_HDR, UFW_HEADER_KEY)
        jl_sfc_cipher(f, self.appbase, self.dec_end - self.appbase, self.appbase, self.chipkey)
        flash_scram = bytes(f)
        if len(flash_scram) != self.flash_entry["size"]:
            raise RuntimeError("flash.bin size changed")

        ent_plain = [bytearray(_dec(self.raw[e["hdr_off"]:e["hdr_off"] + UFW_ENTRY]))
                     for e in self.entries]
        struct.pack_into("<H", ent_plain[self.flash_entry["i"]], 4, jl_crc16(flash_scram))
        ent_scram = b"".join(_enc(bytes(e)) for e in ent_plain)
        listcrc = jl_crc16(ent_scram)
        hdr = bytearray(self.header_plain)
        struct.pack_into("<H", hdr, 2, listcrc)
        struct.pack_into("<H", hdr, 0, jl_crc16(bytes(hdr[2:64])))

        out = bytearray(self.raw)
        out[0:UFW_HEADER] = _enc(bytes(hdr))
        out[UFW_HEADER:UFW_HEADER + self.numents * UFW_ENTRY] = ent_scram
        out[self.flash_entry["off"]:self.flash_entry["off"] + self.flash_entry["size"]] = flash_scram
        return bytes(out)

    # --------------------------------------------------------------- verify --
    def verify(self, raw=None):
        """Recompute every CRC layer; returns (ok, details)."""
        raw = raw if raw is not None else bytes(self.raw)
        problems = []
        if jl_crc16(raw[UFW_HEADER:UFW_HEADER + self.numents * UFW_ENTRY]) != self.listcrc:
            problems.append("listcrc")
        if jl_crc16(bytes(self.header_plain[2:64])) != self.hdrcrc:
            problems.append("hdrcrc")
        if jl_crc16(bytes(self.flash_scram)) != self.flash_entry["dcrc"]:
            problems.append("flash.bin dcrc")
        for t in self.top:
            h = bytes(self.flash[t["hdr"]:t["hdr"] + JLFS_HDR])
            if jl_crc16(h[2:JLFS_HDR]) != t["dcrc"] and struct.unpack_from("<H", h, 0)[0] != jl_crc16(h[2:]):
                problems.append(f"top {t['name']} hcrc")
        for e in self.tone_entries:
            h = bytes(self.flash[e["hdr"]:e["hdr"] + JLFS_HDR])
            if struct.unpack_from("<H", h, 0)[0] != jl_crc16(bytes(h[2:JLFS_HDR])):
                problems.append(f"tone {e['name']} hcrc")
            d = bytes(self.flash[e["data_off"]:e["data_off"] + e["size"]])
            if struct.unpack_from("<H", h, 2)[0] != jl_crc16(d):
                problems.append(f"tone {e['name']} dcrc")
        base = self.tone["hdr"]
        payload = bytes(self.flash[base + JLFS_HDR:base + self.tone_size])
        if struct.unpack_from("<H", self.flash, base + 2)[0] != jl_crc16(payload):
            problems.append("tone dir dcrc")
        return (not problems), problems
