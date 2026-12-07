"""JieLi (JL) container crypto primitives.

Ciphers and CRC routines used by JieLi UFW firmware packages and by the
JLFS filesystem inside `flash.bin`.

Derived from the public `jl-misctools` definitions (MIT) that are also used by
the jieli-ble-badge-research and fm1-arphony projects.
"""

__all__ = [
    "jl_crc16", "jl_enc_cipher", "jl_crc_cipher", "jl_rxgp_cipher",
    "jl_sfc_cipher", "chipkeybin_decode", "chipkeybin_encode",
    "enc_block", "sfc_crypt",
]


def jl_crc16(data, crc=0x0000):
    """CRC-16, poly 0x1021, non-reflected, no final xor (XMODEM style)."""
    for b in data:
        crc ^= (b << 8)
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if (crc & 0x8000) else (crc << 1) & 0xFFFF
    return crc


def jl_enc_cipher(buff, off, size, key=0xFFFF):
    """JieLi "ENC" cipher (16-bit LFSR xor stream)."""
    for i in range(size):
        buff[off + i] ^= key & 0xFF
        key = ((key << 1) ^ (0x1021 if key & 0x8000 else 0)) & 0xFFFF
    return key


def jl_crc_cipher(buff, off, size, key=0xFFFFFFFF):
    """JieLi "CrcDecode" cipher."""
    magic = "孟黎我爱你，玉林".encode("gb2312")
    crc = jl_crc16(int.to_bytes(key >> 16, 2, "little"), key & 0xffff)
    for i in range(size):
        mi = i % len(magic)
        crc = jl_crc16(magic[mi:mi + 1], crc)
        buff[off + i] ^= crc & 0xff


def jl_rxgp_cipher(buff, off, size):
    """JieLi "RxGp" cipher (LCG xor stream)."""
    rng = 0x70477852  # "RxGp"
    for i in range(size):
        rng = (rng * 16807) + (rng // 127773) * -0x7fffffff
        buff[off + i] ^= rng & 0xff


def jl_sfc_cipher(buff, off, size, base, key, blocksize=32):
    """JieLi "SFC" cipher: per-32-byte-block ENC with a position dependent key."""
    for i in range(0, size, blocksize):
        jl_enc_cipher(buff, off + i, min(size - i, blocksize), key ^ ((off + i - base) >> 2))


def chipkeybin_decode(data):
    """Decode the 32-byte chipkey.bin blob into the 16-bit chip key."""
    if len(data) < 32:
        raise RuntimeError("chipkey.bin must be at least 32 bytes")
    thesum = sum(data[:16]) & 0xFF
    if thesum >= 0xE0:
        thesum = 0xAA
    elif thesum <= 0x10:
        thesum = 0x55
    key = 0
    for i in range(16):
        if (data[16 + i] ^ data[15 - i]) < thesum:
            key |= (1 << i)
    return key


def chipkeybin_encode(key, rnd=None):
    """Encode a 16-bit chip key into a 32-byte chipkey.bin blob."""
    from random import randint
    rnd = rnd or randint
    data = [rnd(0, 255) for _ in range(16)]
    thesum = sum(data) & 0xFF
    if thesum >= 0xE0:
        thesum = 0xAA
    elif thesum <= 0x10:
        thesum = 0x55
    for i in range(16):
        if key & (1 << i):
            data.append(rnd(0, thesum - 1) ^ data[15 - i])
        else:
            data.append(rnd(thesum, 255) ^ data[15 - i])
    return bytes(data)


def enc_block(data, key=0xFFFF):
    """Decrypt/encrypt a standalone block (header, entry header, ...)."""
    out = bytearray(data)
    jl_enc_cipher(out, 0, len(out), key)
    return bytes(out)


def sfc_crypt(data, base, key, blocksize=32):
    """Decrypt/encrypt a standalone buffer with the SFC cipher."""
    out = bytearray(data)
    jl_sfc_cipher(out, 0, len(out), base, key, blocksize)
    return bytes(out)
