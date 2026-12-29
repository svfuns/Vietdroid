import hashlib
import shutil
import struct


LZ4_LEGACY = b'\x02\x21\x4c\x18'
BLOCK_LIMIT = 8 * 1024 * 1024
RAMDISK_PROPERTIES = b'system/etc/ramdisk/build.prop'


def profile_ramdisk(source, cache, properties):
    ramdisk = source.read_bytes()
    source_key = hashlib.sha256(ramdisk).hexdigest()[:16]
    settings = {key.encode('ascii'): value.encode('ascii') for key, value in sorted(properties.items())}
    settings_key = hashlib.sha256(b'\n'.join(key + b'=' + value for key, value in settings.items())).hexdigest()[:24]
    boot_files = cache / source_key
    destination = boot_files / f'{settings_key}.img'

    # The emulator locates modem configuration relative to the selected ramdisk.
    modem_dir = 'data/misc/modem_simulator'
    modem_source = source.parent / modem_dir
    if modem_source.is_dir():
        shutil.copytree(modem_source, boot_files / modem_dir, dirs_exist_ok=True)
    if destination.is_file():
        return destination

    if ramdisk[:4] != LZ4_LEGACY or len(ramdisk) < 8:
        raise ValueError('Định dạng tệp khởi động Android không được hỗ trợ.')
    first_end = 8 + struct.unpack_from('<I', ramdisk, 4)[0]
    if first_end > len(ramdisk):
        raise ValueError('Tệp khởi động Android bị thiếu dữ liệu.')

    archive = decode_lz4_block(ramdisk[8:first_end])
    updated = set_boot_properties(archive, settings)
    block = encode_literal_block(updated)

    # Keep the other ramdisk archives and the SDK's original files intact.
    boot_files.mkdir(parents=True, exist_ok=True)
    pending = destination.with_suffix('.tmp')
    pending.write_bytes(LZ4_LEGACY + struct.pack('<I', len(block)) + block + ramdisk[first_end:])
    pending.replace(destination)
    return destination


def decode_lz4_block(block):
    output = bytearray()
    position = 0

    def read_length(initial):
        nonlocal position
        if initial < 15:
            return initial
        length = initial
        while position < len(block):
            extra = block[position]
            position += 1
            length += extra
            if extra != 255:
                return length
        raise ValueError('Độ dài khối LZ4 không hợp lệ.')

    while position < len(block):
        token = block[position]
        position += 1
        literal_length = read_length(token >> 4)
        end = position + literal_length
        if end > len(block) or len(output) + literal_length > BLOCK_LIMIT:
            raise ValueError('Dữ liệu khối LZ4 không hợp lệ.')
        output.extend(block[position:end])
        position = end
        if position == len(block):
            return bytes(output)

        distance = int.from_bytes(block[position:position + 2], 'little')
        position += 2
        length = 4 + read_length(token & 15)
        if position > len(block) or not 0 < distance <= len(output) or len(output) + length > BLOCK_LIMIT:
            raise ValueError('Dữ liệu tham chiếu LZ4 không hợp lệ.')
        if length <= distance:
            start = len(output) - distance
            output.extend(output[start:start + length])
        else:
            output.extend((output[-distance:] * ((length + distance - 1) // distance))[:length])

    raise ValueError('Khối LZ4 không có đoạn kết thúc.')


def encode_literal_block(archive):
    # A single literal sequence is a valid LZ4 block and needs no compressor.
    size = len(archive)
    if not 15 <= size <= BLOCK_LIMIT:
        raise ValueError('Kích thước tệp khởi động Android không được hỗ trợ.')
    full_bytes, remainder = divmod(size - 15, 255)
    return b'\xf0' + b'\xff' * full_bytes + bytes([remainder]) + archive


def _cpio_entry(ino, mode, nlink, name_bytes, data=b''):
    name_nul = name_bytes + b'\0'
    header = (
        f'070701{ino:08x}{mode:08x}0000000000000000{nlink:08x}00000000'
        f'{len(data):08x}00000000000000000000000000000000{len(name_nul):08x}00000000'
    ).encode('ascii')
    head = header + name_nul
    head += b'\0' * (-len(head) % 4)
    body = data + b'\0' * (-len(data) % 4)
    return head + body


def set_boot_properties(archive, settings):
    offset = 0
    existing = set()
    trailer_offset = None
    max_ino = 0x10000
    while archive[offset:offset + 6] == b'070701':
        ino = int(archive[offset + 6:offset + 14], 16)
        if ino > max_ino:
            max_ino = ino
        size_offset = offset + 54
        name_offset = offset + 110
        size = int(archive[size_offset:size_offset + 8], 16)
        name_size = int(archive[offset + 94:offset + 102], 16)
        name_end = name_offset + name_size
        data_offset = (name_end + 3) & ~3
        data_end = data_offset + size
        next_entry = (data_end + 3) & ~3
        if not name_size or data_end > len(archive):
            break
        entry_name = archive[name_offset:name_end - 1]
        existing.add(entry_name)
        if entry_name == RAMDISK_PROPERTIES:
            properties = archive[data_offset:data_end].splitlines(keepends=True)
            kept = b''.join(line for line in properties if line.partition(b'=')[0] not in settings)
            values = b''.join(key + b'=' + value + b'\n' for key, value in settings.items())
            updated = kept.rstrip(b'\r\n') + b'\n' + values
            padded = updated + b'\0' * (-len(updated) % 4)
            return (archive[:size_offset] + f'{len(updated):08x}'.encode('ascii')
                    + archive[size_offset + 8:data_offset] + padded + archive[next_entry:])
        if entry_name == b'TRAILER!!!':
            trailer_offset = offset
            break
        offset = next_entry

    # Android 16 (API 36) ramdisk omits system/etc/ramdisk/build.prop by default,
    # even though Android 16 init still loads /system/etc/ramdisk/build.prop if present.
    if trailer_offset is not None:
        injected = bytearray()
        next_ino = max_ino + 1
        for parent_dir in (b'system', b'system/etc', b'system/etc/ramdisk'):
            if parent_dir not in existing:
                injected.extend(_cpio_entry(next_ino, 0o040755, 2, parent_dir))
                next_ino += 1
        content = b''.join(key + b'=' + value + b'\n' for key, value in settings.items())
        injected.extend(_cpio_entry(next_ino, 0o100644, 1, RAMDISK_PROPERTIES, content))
        return archive[:trailer_offset] + bytes(injected) + archive[trailer_offset:]
    raise ValueError('Không tìm thấy cấu hình máy trong tệp khởi động Android.')
