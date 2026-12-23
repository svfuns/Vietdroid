import hashlib
import re
import struct
import xml.etree.ElementTree as ET
from secrets import randbelow
from typing import NamedTuple, Optional


SYSTEM_IMAGE_SIZE = 3101687808
SYSTEM_LAYOUT_DIGEST = '9d6ce11028271ede04113e205c95dd77331365f0f3ab679176ce4c099df312aa'
RADIO_BLOCK_DIGEST = '63aeeb5a4504360f45b0ab41b10d5fe1e4a1c1fb88b570158395428ce090f3fe'
RADIO_IMEI_OFFSET = 953573885
FACTORY_RADIO_IMEI = b'\x00867400022047199\x00'
CLUSTER_SIZE = 65536


def with_check_digit(digits):
    total = 0
    for position, digit in enumerate(reversed(digits)):
        value = int(digit) * (2 if position % 2 == 0 else 1)
        total += value - 9 if value > 9 else value
    return digits + str(-total % 10)


class RadioProfile(NamedTuple):
    console_port: int
    imsi: str
    iccid: str
    imei: Optional[str] = None

    @classmethod
    def create(cls, index, existing):
        used = [entry for entry in existing if entry is not None]
        occupied = {entry.console_port for entry in used}
        port = 5554 + 2 * (index - 1) if index <= 16 else 20000 + 2 * (index - 17)
        if port in occupied or port > 65534:
            raise ValueError('Không thể cấp địa chỉ mạng riêng cho máy Android này.')
        while True:
            # Keep the emulator's operator and generate separate virtual subscribers.
            imsi = f'310260{randbelow(10**9):09d}'
            iccid = with_check_digit(f'898603{randbelow(10**13):013d}')
            if all(imsi != item.imsi and iccid != item.iccid for item in used):
                return cls(port, imsi, iccid).with_imei(used)

    def with_imei(self, existing):
        if self.imei:
            return self
        used = {entry.imei for entry in existing if entry is not None}
        while True:
            imei = with_check_digit(f'00100100{randbelow(10**6):06d}')
            if imei not in used:
                return self._replace(imei=imei)

    @classmethod
    def from_settings(cls, data):
        if not isinstance(data, dict):
            raise ValueError('Thông tin modem ảo đã lưu không hợp lệ.')
        port = data.get('console_port')
        imsi, iccid = data.get('imsi'), data.get('iccid')
        if type(port) is not int or not 5554 <= port <= 65534 or port % 2:
            raise ValueError('Cổng định danh máy Android đã lưu không hợp lệ.')
        for value, length in ((imsi, 15), (iccid, 20)):
            if not isinstance(value, str) or not re.fullmatch(f'[0-9]{{{length}}}', value):
                raise ValueError('Mã modem ảo đã lưu không hợp lệ.')
        imei = data.get('imei')
        if imei is not None and (not isinstance(imei, str) or not re.fullmatch(r'[0-9]{15}', imei)
                                 or with_check_digit(imei[:-1]) != imei):
            raise ValueError('IMEI ảo đã lưu không hợp lệ.')
        return cls(port, imsi, iccid, imei)

    def write_sim(self, template, destination):
        tree = ET.parse(template)
        imsi = tree.find('.//EF[@name="EF_IMSI"]/CIMI')
        ccid = tree.find('.//EF[@name="EF_ICCID"]/CCID')
        raw_ccid = tree.find('.//EF[@name="EF_ICCID"]/SIMIO[@cmd="B0"]')
        if imsi is None or ccid is None or raw_ccid is None:
            raise ValueError('Ảnh Android thiếu cấu hình SIM ảo được hỗ trợ.')
        imsi.text = self.imsi
        ccid.text = self.iccid
        raw_ccid.text = '144,0,' + ''.join(self.iccid[i:i + 2][::-1] for i in range(0, 20, 2))
        pending = destination.with_suffix('.tmp')
        tree.write(pending, encoding='utf-8', xml_declaration=True)
        pending.replace(destination)


def system_with_imei(source, cache_dir, imei):
    # The active vendor partition is inside the Android 14 super image.
    # Change only the cluster containing the radio HAL's IMEI literal.
    source = source.resolve()
    backing_name = source.as_posix().encode('utf-8')
    if len(backing_name) > 1023:
        raise ValueError('Đường dẫn ảnh Android quá dài để tạo ổ radio ảo.')
    disk_size = source.stat().st_size
    guest_cluster, in_cluster = divmod(RADIO_IMEI_OFFSET, CLUSTER_SIZE)
    with source.open('rb') as original:
        layout_digest = hashlib.sha256(original.read(3 * 1024 * 1024)).hexdigest()
        original.seek(guest_cluster * CLUSTER_SIZE)
        radio_block = bytearray(original.read(CLUSTER_SIZE))
    if (disk_size != SYSTEM_IMAGE_SIZE or layout_digest != SYSTEM_LAYOUT_DIGEST
            or hashlib.sha256(radio_block).hexdigest() != RADIO_BLOCK_DIGEST
            or radio_block[in_cluster - 1:in_cluster + 16] != FACTORY_RADIO_IMEI):
        raise ValueError('Bản Android này chưa hỗ trợ IMEI riêng trong VietDroid.')
    radio_block[in_cluster:in_cluster + 15] = imei.encode('ascii')

    overlay = qcow2_radio_overlay(backing_name, disk_size, guest_cluster, radio_block)
    # Android Emulator recreates files ending in .qcow2 when preparing a new AVD.
    # The startup arguments explicitly select QCOW2 for this read-only image.
    destination = cache_dir / f'radio-system-{imei}.img'
    if not (destination.is_file() and destination.stat().st_size == len(overlay)
            and destination.read_bytes() == overlay):
        cache_dir.mkdir(parents=True, exist_ok=True)
        pending = destination.with_suffix('.tmp')
        pending.write_bytes(overlay)
        pending.replace(destination)
    return destination


def qcow2_radio_overlay(backing_name, disk_size, guest_cluster, radio_block):
    # QCOW2 v3 with one mapped data cluster and a raw backing image.
    l1_table, l2_table, ref_table, ref_block, data_offset = (i * CLUSTER_SIZE for i in range(1, 6))
    entries_per_l2 = CLUSTER_SIZE // 8
    l1_index, l2_index = divmod(guest_cluster, entries_per_l2)
    l1_coverage = entries_per_l2 * CLUSTER_SIZE
    l1_entries = (disk_size + l1_coverage - 1) // l1_coverage
    copied = 1 << 63
    overlay = bytearray(data_offset + CLUSTER_SIZE)

    struct.pack_into('>IIQIIQIIQQIIQ', overlay, 0, 0x514649FB, 3, 128, len(backing_name), 16, disk_size,
                     0, l1_entries, l1_table, ref_table, 1, 0, 0)
    struct.pack_into('>QQQII', overlay, 72, 0, 0, 0, 4, 104)
    struct.pack_into('>II', overlay, 104, 0xE2792ACA, 3)
    overlay[112:115] = b'raw'
    overlay[128:128 + len(backing_name)] = backing_name

    struct.pack_into('>Q', overlay, l1_table + 8 * l1_index, copied | l2_table)
    struct.pack_into('>Q', overlay, l2_table + 8 * l2_index, copied | data_offset)
    struct.pack_into('>Q', overlay, ref_table, ref_block)
    struct.pack_into('>6H', overlay, ref_block, 1, 1, 1, 1, 1, 1)
    overlay[data_offset:] = radio_block
    return overlay
