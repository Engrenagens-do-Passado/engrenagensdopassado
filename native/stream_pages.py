"""Small checked pages shared between the tour launcher and the CD diagnostic."""
import struct

PAGE = 8192
SECTOR = 2048


def encode(data, width, limit):
    """Run and literal lengths both fit in the low seven bits, minus one."""
    if width not in (1, 2) or limit not in (32, 128) or not 0 < len(data) <= PAGE or len(data) % width:
        raise ValueError('Invalid page or token parameters')
    units = memoryview(data).cast('B' if width == 1 else 'H')
    start = i = 0
    out = bytearray()
    while i < len(units):
        end = i+1
        stop = min(len(units), i+limit)
        while end < stop and units[end] == units[i]:
            end += 1
        if end-i >= (3 if width == 1 else 2):
            if i > start:
                out.append(i-start-1)
                out.extend(data[start*width:i*width])
            out.append(128+end-i-1)
            out.extend(data[i*width:(i+1)*width])
            start = i = end
        else:
            i += 1
            if i-start == limit or i == len(units):
                out.append(i-start-1)
                out.extend(data[start*width:i*width])
                start = i
    return bytes(out) if len(out) < len(data) else data


def checksum(page, seed):
    for word, in struct.iter_unpack('<I', page):
        seed = (seed*33+word) & 0xffffffff
    return seed


def disc_image(sectors):
    """Mode 2 Form 1 for the in-memory emulator, without mastering EDC/ECC."""
    def bcd(n):
        return n//10*16+n%10
    if len(sectors) % SECTOR:
        raise ValueError('Sector alignment required')
    sectors.extend(bytes(8*SECTOR))
    disc = bytearray()
    for start in range(0, len(sectors), SECTOR):
        frame = start//SECTOR+150
        disc.extend(b'\0'+b'\xff'*10+b'\0')
        disc.extend((bcd(frame//4500), bcd(frame//75%60), bcd(frame%75), 2))
        disc.extend(b'\x00\x00\x08\x00'*2)
        disc.extend(sectors[start:start+SECTOR])
        disc.extend(bytes(280))
    return disc
