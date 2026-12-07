"""Read executable sections without invocation metadata from ELF64 LE files."""
import struct


def executable_image(path):
    data = path.read_bytes()
    if data[:6] != b'\x7fELF\x02\x01':
        raise ValueError('expected ELF64 little-endian: ' + str(path))
    offset = struct.unpack_from('<Q', data, 0x28)[0]
    stride, count, names_index = struct.unpack_from('<HHH', data, 0x3a)
    sections = [struct.unpack_from('<IIQQQQIIQQ', data, offset + i * stride)
                for i in range(count)]
    names_header = sections[names_index]
    names = data[names_header[4]:names_header[4] + names_header[5]]
    result = []
    for section in sections:
        if section[2] & 4:
            name = names[section[0]:].split(b'\0', 1)[0].decode()
            result.append((name, section[3], section[2], section[8],
                           data[section[4]:section[4] + section[5]]))
    if not result:
        raise ValueError('no executable sections: ' + str(path))
    return result
