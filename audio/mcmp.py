"""Decodificatore MCMP/VIMA (voci di Grim Fandango), portato da ScummVM (GPL-3.0)
engines/grim/movie/codecs/vima.cpp e engines/grim/imuse/imuse_mcmp_mgr.cpp."""
import struct

IMC1 = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45,
        50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307,
        337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066,
        2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899,
        15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767]
IMC2 = [4] * 45 + [5] * 14 + [6] * 15 + [7] * 15
assert len(IMC1) == 89 and len(IMC2) == 89
T1 = [-1, 4, -1, 4]
T2 = [-1, -1, 2, 6, -1, -1, 2, 6]
T3 = [-1, -1, -1, -1, 1, 2, 4, 6] * 2
T4 = ([-1] * 8 + [1, 1, 1, 2, 2, 4, 5, 6]) * 2
T5 = ([-1] * 16 + [1, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 5, 5, 6, 6]) * 2
T6 = ([-1] * 32 + [1] * 10 + [2] * 8 + [4] * 6 + [5] * 4 + [6] * 4) * 2
OFFSETS = [T1, T2, T3, T4, T5, T6]
assert [len(t) for t in OFFSETS] == [4, 8, 16, 32, 64, 128]

DEST = [0] * (64 * 89)
for incer in range(64):
    for pos in range(89):
        put, count, tv = 0, 32, IMC1[pos]
        while count:
            if incer & count:
                put += tv
            count >>= 1
            tv >>= 1
        DEST[incer + pos * 64] = put


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def decompress_vima(src, dest_len):
    src = bytes(src) + b"\0\0"
    p = 0
    nch = 1
    sb = [src[p], 0]; p += 1
    if sb[0] & 0x80:
        sb[0] = (~sb[0]) & 0xFF
        nch = 2
    sw = [s16(struct.unpack_from(">H", src, p)[0]), 0]; p += 2
    if nch > 1:
        sb[1] = src[p]; p += 1
        sw[1] = s16(struct.unpack_from(">H", src, p)[0]); p += 2
    nsamp = dest_len // (nch * 2)
    out = [0] * (nsamp * nch)
    bits = struct.unpack_from(">H", src, p)[0]; p += 2
    bitptr = 0
    for ch in range(nch):
        tp = sb[ch]
        ow = sw[ch]
        di = ch
        for _ in range(nsamp):
            nb = IMC2[tp]
            bitptr += nb
            hb = 1 << (nb - 1)
            lb = hb - 1
            val = (bits >> (16 - bitptr)) & (hb | lb)
            if bitptr > 7:
                bits = ((bits & 0xFF) << 8) | src[p]; p += 1
                bitptr -= 8
            if val & hb:
                val ^= hb
            else:
                hb = 0
            if val == lb:
                ow = s16(bits << bitptr) & ~0xFF
                bits = ((bits & 0xFF) << 8) | src[p]; p += 1
                ow |= (bits >> (8 - bitptr)) & 0xFF
                ow = s16(ow)
                bits = ((bits & 0xFF) << 8) | src[p]; p += 1
            else:
                idx = (val << (7 - nb)) | (tp << 6)
                delta = DEST[idx]
                if val:
                    delta += IMC1[tp] >> (nb - 1)
                if hb:
                    delta = -delta
                ow += delta
                ow = -0x8000 if ow < -0x8000 else (0x7FFF if ow > 0x7FFF else ow)
            out[di] = ow
            di += nch
            tp += OFFSETS[nb - 2][val]
            tp = 0 if tp < 0 else (88 if tp > 88 else tp)
    return out, nch


def decode_mcmp(d):
    """Ritorna (header_riff_bytes, campioni int16 interleaved, canali)."""
    assert d[:4] == b"MCMP", d[:4]
    n = struct.unpack_from(">h", d, 4)[0]
    ents = [struct.unpack_from(">BII", d, 6 + 9 * i) for i in range(n)]
    p = 6 + 9 * n
    csz = struct.unpack_from(">h", d, p)[0]
    p += 2 + csz
    hdr_size = ents[0][1]
    header = d[p:p + hdr_size]; p += hdr_size
    samples = []
    nch = 1
    for codec, dsz, comp in ents[1:]:
        blk = d[p:p + comp]; p += comp
        if codec == 0 and dsz == comp:
            samples += list(struct.unpack("<%dh" % (dsz // 2), blk))
        else:
            s, nch = decompress_vima(blk, dsz)
            samples += s
    return header, samples, nch


def riff_info(header):
    i = header.find(b"fmt ")
    fmt, ch, rate, _, _, bits = struct.unpack_from("<HHIIHH", header, i + 8)
    return ch, rate, bits
