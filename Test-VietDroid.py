import argparse
import ctypes
import json
import msvcrt
import os
import random
import re
import shlex
import struct
import subprocess
import sys
import time
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path


root = Path(__file__).resolve().parent
data = Path(os.environ['LOCALAPPDATA']) / 'VietDroid'
sdk_file = data / 'sdk-path.txt'
sdk = Path(sdk_file.read_text(encoding='utf-8-sig').strip()) if sdk_file.is_file() else Path(
    os.environ.get('ANDROID_SDK_ROOT') or os.environ.get('ANDROID_HOME') or data.parent / 'Android/Sdk')
adb = sdk / 'platform-tools/adb.exe'
package = 'com.sitecare.app'
dump_file = '/data/local/tmp/vietdroid-sitecare-qa.xml'
report_dir = root / 'test-results'
sample_sites = ('example.com', 'example.org', 'example.net')
user = ctypes.windll.user32
user.FindWindowW.argtypes = (ctypes.c_wchar_p, ctypes.c_wchar_p)
user.FindWindowW.restype = ctypes.c_void_p

tabs = {
    'Tổng quan': ('overview', 'tong quan', 'trang chu'),
    'Website': ('websites', 'website'),
    'Cảnh báo': ('alerts', 'canh bao', 'thong bao'),
    'Tài khoản': ('account', 'tai khoan', 'ca nhan'),
}
headings = {
    'Tổng quan': ('website overview', 'tong quan website', 'tong quan', 'trang thai hien tai'),
    'Website': ('your websites', 'website cua ban', 'danh sach website', 'tim website', 'search website name or url'),
    'Cảnh báo': ('notification center', 'trung tam thong bao', 'trung tam canh bao', 'you are all caught up'),
    'Tài khoản': ('subscription', 'username', 'ten dang nhap', 'goi dang ky', 'goi dich vu', 'khoi phuc giao dich'),
}


def adb_raw(*args, timeout=12, diagnostics=False):
    try:
        p = subprocess.run([adb, *args], stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired as error:
        detail = f'ADB quá thời gian chờ {timeout} giây.'.encode('utf-8')
        if error.stderr:
            detail += b'\n' + error.stderr
        return -1, detail if diagnostics else b''
    return p.returncode, p.stdout + (b'\n' + p.stderr if diagnostics else b'')


def adb_text(*args, timeout=12):
    code, raw = adb_raw(*args, timeout=timeout)
    return code, raw.decode('utf-8', errors='replace').strip()


def connected():
    # Starting the ADB daemon after a Windows boot can exceed the usual
    # per-command timeout. Retry discovery without restarting an active server.
    for attempt in range(2):
        code, raw = adb_raw('devices', timeout=30, diagnostics=True)
        listing = raw.decode('utf-8', errors='replace').strip()
        if code == 0 and 'List of devices attached' in listing:
            return re.findall(r'(?m)^(emulator-\d+)[ \t]+\S+', listing)
        if attempt == 0:
            time.sleep(1)
    detail = listing[-600:] or f'ADB kết thúc với mã lỗi {code}.'
    raise RuntimeError('ADB chưa phản hồi sau 2 lần thử. '
                       'Chưa thể kiểm tra máy ảo đang mở.\n' + detail)


def device_id(serial):
    match = re.search(r'(?m)^VietDroid_Android14_(\d+)\s*$', adb_text('-s', serial, 'emu', 'avd', 'name', timeout=5)[1])
    return int(match.group(1)) if match else None


def shell(serial, *args, timeout=12):
    return adb_text('-s', serial, 'shell', *args, timeout=timeout)[1]


def short_wait(low=2.0, high=5.5):
    time.sleep(random.uniform(low, high))


def boot(index):
    devices = connected()
    if len(devices) > 1 or (devices and device_id(devices[0]) != index):
        raise RuntimeError('Phát hiện máy ảo ngoài lượt kiểm tra.')
    if not devices:
        subprocess.Popen([root / 'VietDroid.exe', '--machine', str(index)], cwd=root,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=subprocess.CREATE_NO_WINDOW)
    deadline = time.monotonic() + 165
    while time.monotonic() < deadline:
        for serial in connected():
            if device_id(serial) != index:
                continue
            if (shell(serial, 'getprop', 'sys.boot_completed', timeout=6) == '1'
                    and shell(serial, 'am', 'get-started-user-state', '0', timeout=6) == 'RUNNING_UNLOCKED'):
                return serial
        short_wait(4, 6)
    return None


def normalize(value):
    value = unicodedata.normalize('NFD', value.casefold()).replace('đ', 'd')
    return ''.join(character for character in value if not unicodedata.combining(character)).strip()


def labels(node):
    return tuple(normalize(node.get(key, '')) for key in ('text', 'content-desc'))


def check_focus(serial):
    focus = shell(serial, 'dumpsys window | grep mCurrentFocus', timeout=8)
    if 'Application Not Responding' in focus:
        raise RuntimeError('Android báo ứng dụng không phản hồi.')
    if package + '/' not in focus:
        raise RuntimeError('Ứng dụng rời khỏi màn hình hoặc mở cửa sổ khác.')


def screen(serial):
    check_focus(serial)
    for _ in range(2):
        code, status = adb_text('-s', serial, 'shell', 'uiautomator', 'dump', dump_file, timeout=16)
        if code == 0 and 'dumped to' in status:
            xml = adb_text('-s', serial, 'exec-out', 'cat', dump_file, timeout=8)[1]
            if xml.startswith('<?xml'):
                return list(ET.fromstring(xml).iter('node'))
        short_wait(1, 2)
    raise RuntimeError('Không đọc được giao diện để xác minh thao tác.')


def watch_app(serial, started, deadline, stamp, result):
    while time.monotonic() < deadline:
        time.sleep(min(random.uniform(7, 15), max(0, deadline - time.monotonic())))
        check_focus(serial)
    screen(serial)
    result['observed_seconds'] = round(time.monotonic() - started)
    if stamp:
        events = shell(serial, f'logcat -b events -d -T {shlex.quote(stamp)}', timeout=10)
        if any(package in line and ('am_anr' in line or 'am_crash' in line) for line in events.splitlines()):
            result['errors'].append('Log Android ghi nhận ứng dụng treo hoặc thoát do lỗi trong lượt test.')


def contains(nodes, options):
    return any(option in label for node in nodes for label in labels(node) for option in options)


def find(nodes, options, *, suffix=False, widget=None):
    for node in nodes:
        if node.get('package') != package or node.get('clickable') == 'false':
            continue
        if widget and not node.get('class', '').endswith(widget):
            continue
        for label in labels(node):
            if any(label == opt or (suffix and label.endswith(', ' + opt)) for opt in options):
                return node
    return None


def tap(serial, node, delay=(2.0, 5.5)):
    bounds = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', node.get('bounds', ''))
    if bounds is None:
        raise RuntimeError('Android không cung cấp vị trí hợp lệ của nút.')
    x1, y1, x2, y2 = map(int, bounds.groups())
    if x1 >= x2 or y1 >= y2:
        raise RuntimeError('Nút hiện không nằm trong vùng có thể chạm.')
    code, _ = adb_text('-s', serial, 'shell', 'input', 'tap', str((x1 + x2) // 2), str((y1 + y2) // 2), timeout=8)
    if code:
        raise RuntimeError('Android chưa nhận được thao tác chạm.')
    short_wait(*delay)


def open_tab(serial, current, tab):
    button = find(current, tabs[tab], suffix=True)
    if button is None:
        raise RuntimeError(f'Thiếu menu {tab}.')
    tap(serial, button)
    target = screen(serial)
    if not contains(target, headings[tab]):
        selected = find(target, tabs[tab], suffix=True)
        if selected is None or selected.get('selected') != 'true':
            raise RuntimeError(f'Chưa xác minh được màn hình {tab}.')
    return target


def site_list_contains(nodes, site):
    return any(site in label for node in nodes for label in labels(node)
               if node.get('class', '').endswith(('TextView', 'Button')))


def web_limit(nodes):
    return contains(nodes, ('limit reached', 'gioi han website', 'da dat gioi han', 'toi da 1 website',
                            'chi duoc theo doi 1 website', 'free plan limit', 'upgrade to pro',
                            'free plan includes one website', 'upgrade to sitecare pro to add more',
                            'goi mien phi bao gom mot website', 'goi mien phi chi ho tro',
                            'nang cap pro', 'da het cho', 'vuot qua gioi han', 'reached your limit',
                            'can only monitor', 'you can only add', '1 website limit'))


def light_web(serial, nodes, result, submit_website):
    if submit_website and any(site_list_contains(nodes, sample) for sample in sample_sites):
        return 'Đã có website mẫu trong danh sách'
    button = find(nodes, ('them website', 'add website', 'add new website', 'them website moi',
                          'add your first website', 'them website dau tien'), widget='Button')
    if button is None:
        return 'Không thấy nút thêm website'
    tap(serial, button)
    form = screen(serial)
    field = next((node for node in form if node.get('package') == package
                  and node.get('class', '').endswith('EditText') and contains([node],
                  ('website address', 'dia chi website', 'dia chi web', 'https://'))), None)
    if field is None:
        note = 'Gặp giới hạn gói' if web_limit(form) else 'Không thấy trường địa chỉ'
        back = find(form, ('quay lai', 'back', 'dong', 'close', 'huy', 'cancel'))
        if back is not None:
            tap(serial, back)
        return note
    tap(serial, field)
    keyboard = 'mInputShown=true' in shell(serial, 'dumpsys input_method | grep -m1 mInputShown', timeout=7)
    raw = adb_raw('-s', serial, 'exec-out', 'screencap', timeout=8)[1]
    if len(raw) >= 16:
        width, height, fmt = struct.unpack_from('<III', raw)
        offset = len(raw) - 4 * width * height
        if 100 <= width <= 5000 and 100 <= height <= 5000 and fmt in (1, 2) and offset in (12, 16):
            bright = [max(raw[pos:pos + 3]) for row in range(height // 12, height * 11 // 12, max(height // 80, 1))
                      for col in range(width // 16, width * 15 // 16, max(width // 50, 1))
                      for pos in (offset + 4 * (row * width + col),)]
            if sum(value >= 26 for value in bright) < len(bright) * 0.008:
                raise RuntimeError('Khung hình gần như đen khi mở ô địa chỉ website.')
    site = sample_sites[result['index'] % len(sample_sites)]
    adb_text('-s', serial, 'shell', 'input', 'text', 'https://' + site, timeout=8)
    short_wait(1, 2)
    if keyboard:
        shell(serial, 'input', 'keyevent', 'KEYCODE_BACK')
        short_wait(1, 2)
    form = screen(serial)
    if not any(site in label for node in form if node.get('class', '').endswith('EditText') for label in labels(node)):
        raise RuntimeError('Ô địa chỉ chưa nhận đúng URL mẫu.')
    interval = find(form, ('60 min', '60 phut', '1 gio', '1 hour'), widget='Button')
    if interval is None or interval.get('enabled') != 'true':
        raise RuntimeError('Chưa chọn được khoảng theo dõi 60 phút.')
    tap(serial, interval)
    form = screen(serial)
    create = find(form, ('start monitoring', 'bat dau theo doi', 'bat dau giam sat', 'them website', 'add website'), widget='Button')
    if create is None or create.get('enabled') != 'true':
        raise RuntimeError('Nút bắt đầu theo dõi chưa khả dụng.')
    if not submit_website:
        back = find(form, ('quay lai', 'back', 'huy', 'cancel', 'dong', 'close'))
        if back is not None:
            tap(serial, back)
        else:
            shell(serial, 'input', 'keyevent', 'KEYCODE_BACK')
            short_wait(1, 2)
        if any(node.get('class', '').endswith('EditText') and contains([node], (site, 'website address', 'dia chi website'))
               for node in screen(serial)):
            raise RuntimeError('Không đóng được form website sau khi thử.')
        return 'Đã thử nhập URL và chọn 60 phút, chưa lưu'
    result['attempted_site'] = site
    tap(serial, create, (0.35, 1))
    for _ in range(5):
        outcome = screen(serial)
        if web_limit(outcome):
            close = find(outcome, ('quay lai', 'back', 'huy', 'cancel', 'dong', 'close', 'de sau', 'later'))
            if close is not None:
                tap(serial, close)
            return 'Đã bấm thêm, SiteCare báo giới hạn gói'
        if site_list_contains(outcome, site) and not any(node.get('class', '').endswith('EditText')
                                                         and contains([node], (site,)) for node in outcome):
            return 'Đã lưu website mẫu ' + site
        tab = find(outcome, tabs['Website'], suffix=True)
        if tab is not None and not contains(outcome, ('your websites', 'website cua ban', 'tim website')):
            outcome = open_tab(serial, outcome, 'Website')
            if site_list_contains(outcome, site):
                return 'Đã lưu website mẫu ' + site
        short_wait(2, 4)
    if contains(outcome, ('already exists', 'da ton tai', 'already monitoring', 'da duoc theo doi')):
        return 'Website mẫu đã tồn tại'
    back = find(outcome, ('quay lai', 'back', 'huy', 'cancel', 'dong', 'close'))
    if back is not None:
        tap(serial, back)
    raise RuntimeError('Đã bấm thêm nhưng chưa xác nhận SiteCare lưu website.')


def verify_app(serial, result, submit_website, seconds):
    if 'package:' not in shell(serial, 'pm', 'path', package):
        result['status'] = 'Chưa cài SiteCare'
        return
    stamp = shell(serial, 'date', '+%m-%d_%H:%M:%S.000').replace('_', ' ')
    launch = shell(serial, 'am', 'start', '-W', '-n', f'{package}/.MainActivity', timeout=22)
    if 'Status: ok' not in launch:
        raise RuntimeError('SiteCare không mở được.')
    started = time.monotonic()
    observe_until = started + (seconds or random.uniform(70, 135))
    short_wait(3, 6)
    nodes = screen(serial)
    for attempt in range(3):
        if any(find(nodes, names, suffix=True) is not None for names in tabs.values()):
            break
        if contains(nodes, ('dang nhap', 'sign in', 'log in', 'login', 'mat khau', 'password')):
            result['status'] = 'Cần đăng nhập'
            return
        if attempt < 2:
            back = find(nodes, ('quay lai', 'back', 'dong', 'close', 'huy', 'cancel'), widget='Button')
            if back is not None:
                tap(serial, back)
            else:
                short_wait(5, 8)
            nodes = screen(serial)
    else:
        result['status'] = 'Chưa vào màn hình chính'
        return

    for tab in ('Tổng quan', 'Website', 'Cảnh báo', 'Tài khoản', 'Tổng quan'):
        try:
            nodes = open_tab(serial, nodes, tab)
            if tab not in result['menus']:
                result['menus'].append(tab)
            if tab == 'Website':
                result['web'] = light_web(serial, nodes, result, submit_website)
                nodes = screen(serial)
        except RuntimeError as error:
            result['errors'].append(str(error))
            nodes = screen(serial)
    watch_app(serial, started, observe_until, stamp, result)
    if result['web'] in ('Không thấy nút thêm website', 'Không thấy trường địa chỉ'):
        result['errors'].append(result['web'])
    result['status'] = 'Đạt' if not result['errors'] and len(result['menus']) == 4 else 'Kiểm tra một phần'


def stop(serial, index, name):
    if serial and device_id(serial) == index:
        shell(serial, 'sync', timeout=15)
        adb_text('-s', serial, 'emu', 'kill', timeout=8)
    deadline = time.monotonic() + 27
    while time.monotonic() < deadline:
        if not connected() and not user.FindWindowW(None, 'VietDroid_' + name):
            short_wait(3, 7)
            return True
        short_wait(1, 3)
    return False


test_apps = {package: ('SiteCare', verify_app)}


def command_options():
    parser = argparse.ArgumentParser(description='Kiểm thử ứng dụng trên từng máy VietDroid.')
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--machines', nargs='+', type=int, metavar='ID', help='Chỉ thử các mã máy được chọn')
    selection.add_argument('--random-count', type=int, metavar='N', help='Chọn N máy ngẫu nhiên, mặc định chọn tất cả')
    parser.add_argument('--app', choices=test_apps, help='Ứng dụng có bài test. Mặc định là SiteCare')
    parser.add_argument('--add-website', action='store_true', help='Cho phép bấm lưu một website mẫu trong SiteCare')
    parser.add_argument('--seconds', type=int, metavar='N', help='Thời lượng quan sát mục tiêu, từ 61 tới 180 giây')
    parser.add_argument('--keep-last', action='store_true', help='Giữ máy cuối mở để xem kết quả')
    parser.add_argument('--interactive', action='store_true', help='Chọn số máy và ứng dụng trong menu')
    parser.add_argument('--list-machines', action='store_true', help='Hiển thị mã và tên các máy trong VietDroid')
    options = parser.parse_args()
    if options.app not in (None, package) and options.add_website:
        parser.error('--add-website chỉ áp dụng cho SiteCare')
    if options.seconds is not None and not 61 <= options.seconds <= 180:
        parser.error('--seconds cần từ 61 tới 180')
    return options


def choose_machines(options, machines):
    indices = list(dict.fromkeys(options.machines or []))
    count = options.random_count
    if options.interactive and not indices and count is None:
        print(f'1. Toàn bộ {len(machines)} máy, thứ tự ngẫu nhiên\n2. Một máy ngẫu nhiên\n3. Chọn mã máy')
        choice = input('Chọn cách mở máy [1]: ').strip() or '1'
        if choice == '2':
            count = 1
        elif choice == '3':
            for vm in machines.values():
                print(f"{vm['index']:>3}  {vm.get('name', '')}")
            entered = input('Nhập mã máy, cách nhau bằng dấu cách: ').split()
            if not entered or not all(part.isascii() and part.isdecimal() for part in entered):
                raise ValueError('Cần nhập ít nhất một mã máy hợp lệ.')
            indices = list(dict.fromkeys(map(int, entered)))
        elif choice != '1':
            raise ValueError('Hãy chọn 1, 2 hoặc 3.')
    if count is None:
        count = len(machines)
    if not 1 <= count <= len(machines):
        raise ValueError(f'Số máy phải nằm trong khoảng 1–{len(machines)}.')
    if any(index not in machines for index in indices):
        raise ValueError('Có mã máy không tồn tại trong VietDroid. Dùng --list-machines để xem danh sách.')
    devices = connected()
    first = device_id(devices[0]) if len(devices) == 1 else None
    if devices and first not in machines:
        raise RuntimeError('Phát hiện một máy ảo khác đang chạy. Hãy đóng máy đó trước khi test.')
    if indices:
        if first is not None and first not in indices:
            raise RuntimeError('Máy đang mở nằm ngoài nhóm được chọn. Hãy dừng máy đó trước khi test.')
    elif first is None:
        indices = random.sample(list(machines), count)
    else:
        indices = [first, *random.sample([index for index in machines if index != first], count - 1)]
    if first is not None:
        indices.remove(first)
        indices.insert(0, first)
    return indices


def choose_app():
    choices = list(test_apps)
    print('\nChọn ứng dụng:')
    for position, app in enumerate(choices, 1):
        print(f'{position:>3}. {test_apps[app][0]}')
    entered = input('Nhập số trong danh sách [1]: ').strip() or '1'
    if entered.isascii() and entered.isdecimal() and 1 <= int(entered) <= len(choices):
        return choices[int(entered) - 1]
    raise ValueError('Ứng dụng đã chọn chưa có bài test.')


def active_serial(index):
    devices = connected()
    return next((serial for serial in devices if device_id(serial) == index), None)


def run_machines(options, machines, indices, report_path):
    app = options.app or (choose_app() if options.interactive else package)
    app_name, verify = test_apps[app]
    submit_website = options.add_website
    if options.interactive and app == package and not submit_website:
        reply = input('SiteCare có lưu website mẫu để theo dõi mỗi 60 phút không? [y/N]: ')
        submit_website = reply.strip().casefold() in ('y', 'yes', 'có', 'co')
    completed = {}
    print(f'Ứng dụng: {app_name}', flush=True)
    print('Thứ tự máy: ' + ', '.join(map(str, indices)), flush=True)
    print(f'Nhật ký: {report_path.name}', flush=True)
    for position, index in enumerate(indices, 1):
        name = machines[index].get('name', f'Máy {index}')
        serial = None
        try:
            for attempt in (1, 2):
                result = {'index': index, 'attempt': attempt, 'app': app, 'status': 'Đang kiểm tra',
                          'menus': [], 'web': 'Chưa test', 'errors': []}
                print(f'[{position}/{len(indices)}] Máy {index}, lượt {attempt}', flush=True)
                try:
                    serial = boot(index)
                    if not serial:
                        raise RuntimeError('Android chưa sẵn sàng trong thời gian chờ.')
                    result['submit_website'] = submit_website
                    verify(serial, result, submit_website, options.seconds)
                except (OSError, RuntimeError, ET.ParseError) as error:
                    result['status'] = 'Có lỗi'
                    result['errors'].append(str(error))
                finally:
                    if serial and device_id(serial) == index:
                        shell(serial, 'rm', '-f', dump_file)
                report_path.write(json.dumps(result, ensure_ascii=False) + '\n')
                report_path.flush()
                completed[index] = result['status']
                detail = ' | '.join(result['errors'] or [result['web']])
                print(f"  {result['status']}" + (f' — {detail}' if detail else ''), flush=True)
                retry = bool(result['errors']) or result['status'] == 'Chưa vào màn hình chính'
                if not retry or attempt == 2:
                    break
                serial = serial or active_serial(index)
                if not stop(serial, index, name):
                    raise RuntimeError(f'Máy {index} chưa thoát để khởi động lại.')
                serial = None
        except (KeyboardInterrupt, EOFError, ValueError):
            if not stop(serial or active_serial(index), index, name):
                print(f'Máy {index} chưa tắt. Hãy kiểm tra VietDroid.', file=sys.stderr)
            raise
        if position < len(indices) or not options.keep_last or result['status'] != 'Đạt':
            if not stop(serial or active_serial(index), index, name):
                raise RuntimeError(f'Máy {index} chưa thoát. Chưa mở máy tiếp theo.')
    passed = sum(status == 'Đạt' for status in completed.values())
    print(f'\nKết quả: {passed}/{len(indices)} máy đạt. Nhật ký: {report_path.name}', flush=True)
    return 0 if passed == len(indices) else 1


def run():
    options = command_options()
    machines = {vm['index']: vm for vm in json.loads((data / 'machines.json').read_text(encoding='utf-8'))['machines']}
    if not machines:
        raise RuntimeError('VietDroid chưa có máy ảo.')
    if options.list_machines:
        for vm in machines.values():
            print(f"{vm['index']:>3}  {vm.get('name', '')}")
        return 0
    if not adb.is_file() or not (root / 'VietDroid.exe').is_file():
        raise RuntimeError('Chưa tìm thấy VietDroid.exe hoặc Android SDK Platform-Tools.')
    report_dir.mkdir(exist_ok=True)
    with (report_dir / 'vitest.lock').open('a+b') as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RuntimeError('Một lượt kiểm thử đang chạy.') from None
        indices = choose_machines(options, machines)
        stamp = datetime.now().strftime('%Y-%m-%d_%H%M%S_%f')
        with (report_dir / f'VietDroid-{stamp}.jsonl').open('x', encoding='utf-8') as report_file:
            return run_machines(options, machines, indices, report_file)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    try:
        sys.exit(run())
    except (OSError, RuntimeError, ValueError) as error:
        print(f'Lượt test đã dừng. {error}', file=sys.stderr)
        sys.exit(1)
    except (KeyboardInterrupt, EOFError):
        print('\nĐã dừng lượt test.', file=sys.stderr)
        sys.exit(130)
