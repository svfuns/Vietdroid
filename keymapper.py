import contextlib
import ctypes
import gc
import json
import math
import os
import queue
import re
import socket
import sys
import threading
import time
from pathlib import Path

try:
    import i18n
except Exception:
    i18n = None

try:
    import tkinter as tk
except Exception:
    tk = None

try:
    from PIL import Image, ImageDraw, ImageTk
    _PIL_RESAMPLE = getattr(getattr(Image, 'Resampling', Image), 'LANCZOS', Image.BICUBIC)
    PIL_AVAILABLE = True
except Exception:
    Image = ImageDraw = ImageTk = None
    _PIL_RESAMPLE = None
    PIL_AVAILABLE = False

IS_WINDOWS = sys.platform == 'win32'

if IS_WINDOWS:
    from ctypes import wintypes

    USER32 = ctypes.WinDLL('user32')
    USER32.SetWindowPos.argtypes = (
        wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT
    )
    USER32.SetWindowPos.restype = wintypes.BOOL
    USER32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
    USER32.GetWindowLongW.restype = ctypes.c_long
    USER32.SetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_long)
    USER32.SetWindowLongW.restype = ctypes.c_long
    USER32.GetForegroundWindow.restype = wintypes.HWND
    GWL_EXSTYLE = -20
    GW_HWNDPREV = 3
    SWP_NOSIZE = 0x0001
    SWP_NOMOVE = 0x0002
    SWP_NOACTIVATE = 0x0010
    WS_EX_LAYERED = 0x00080000
    WS_EX_TRANSPARENT = 0x00000020
    WS_EX_NOACTIVATE = 0x08000000
    WS_EX_TOOLWINDOW = 0x00000080

    class _MONITORINFO(ctypes.Structure):
        _fields_ = [
            ('cbSize', wintypes.DWORD),
            ('rcMonitor', wintypes.RECT),
            ('rcWork', wintypes.RECT),
            ('dwFlags', wintypes.DWORD),
        ]

    _ENUM_WINDOWS_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
else:
    USER32 = None
    _ENUM_WINDOWS_PROC = None


# Virtual-key codes on Windows for fast non-hook polling (AV-safe)
VK_MAP = {
    'SPACE': 0x20,
    'TAB': 0x09,
    'SHIFT': 0x10,
    'CTRL': 0x11,
    'ALT': 0x12,
    'ENTER': 0x0D,
    'ESC': 0x1B,
    'UP': 0x26,
    'DOWN': 0x28,
    'LEFT': 0x25,
    'RIGHT': 0x27,
    'F1': 0x70,
    'F2': 0x71,
    'F3': 0x72,
    'F4': 0x73,
    'F11': 0x7A,
    'F12': 0x7B,
    'RBUTTON': 0x02,
}
for _c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
    VK_MAP[_c] = ord(_c)
for _d in '0123456789':
    VK_MAP[_d] = ord(_d)

IGNORED_SYSTEM_PACKAGES = {
    '',
    'com.google.android.apps.nexuslauncher',
    'com.android.launcher3',
    'com.android.systemui',
    'com.android.settings',
    'com.android.vending',
    'com.google.android.gms',
    'com.android.chrome',
    'com.android.documentsui',
}

KEY_LABELS = {
    'UP': '↑',
    'DOWN': '↓',
    'LEFT': '←',
    'RIGHT': '→',
    'SPACE': 'SPC',
    'ENTER': 'ENT',
    'SHIFT': 'SHF',
    'CTRL': 'CTL',
}


def _display_key(name):
    k = str(name or '?').upper()
    return KEY_LABELS.get(k, k)


def _keysym_to_vk_name(keysym):
    sym = str(keysym or '').upper()
    mapping = {
        'SPACE': 'SPACE',
        'TAB': 'TAB',
        'SHIFT_L': 'SHIFT',
        'SHIFT_R': 'SHIFT',
        'CONTROL_L': 'CTRL',
        'CONTROL_R': 'CTRL',
        'ALT_L': 'ALT',
        'ALT_R': 'ALT',
        'RETURN': 'ENTER',
        'UP': 'UP',
        'DOWN': 'DOWN',
        'LEFT': 'LEFT',
        'RIGHT': 'RIGHT',
    }
    if sym in mapping:
        return mapping[sym]
    if len(sym) == 1 and sym in VK_MAP:
        return sym
    return ''


def _swipe_target(item):
    tx = item.get('tx')
    ty = item.get('ty')
    if isinstance(tx, (int, float)) and isinstance(ty, (int, float)):
        return max(0.03, min(0.97, float(tx))), max(0.04, min(0.96, float(ty)))
    return min(0.96, float(item.get('x', 0.5)) + 0.08), max(0.04, float(item.get('y', 0.5)) - 0.08)


PRESETS = {
    'moba': {
        'wasd': {'x': 0.16, 'y': 0.75, 'radius': 0.10, 'up': 'W', 'down': 'S', 'left': 'A', 'right': 'D'},
        'keys': [
            {'id': 1, 'key': 'SPACE', 'label': 'Đánh', 'type': 'tap', 'x': 0.88, 'y': 0.80},
            {'id': 2, 'key': 'Q', 'label': 'Chiêu 1', 'type': 'tap', 'x': 0.76, 'y': 0.83},
            {'id': 3, 'key': 'E', 'label': 'Chiêu 2', 'type': 'tap', 'x': 0.80, 'y': 0.65},
            {'id': 4, 'key': 'R', 'label': 'Chiêu cuối', 'type': 'tap', 'x': 0.90, 'y': 0.56},
            {'id': 5, 'key': 'F', 'label': 'Bổ trợ', 'type': 'tap', 'x': 0.66, 'y': 0.84},
            {'id': 6, 'key': '1', 'label': 'Hồi máu', 'type': 'tap', 'x': 0.58, 'y': 0.84},
        ],
    },
    'fps': {
        'wasd': {'x': 0.16, 'y': 0.74, 'radius': 0.10, 'up': 'W', 'down': 'S', 'left': 'A', 'right': 'D'},
        'keys': [
            {'id': 1, 'key': 'SPACE', 'label': 'Nhảy', 'type': 'tap', 'x': 0.89, 'y': 0.78},
            {'id': 2, 'key': 'C', 'label': 'Ngồi', 'type': 'tap', 'x': 0.80, 'y': 0.84},
            {'id': 3, 'key': 'R', 'label': 'Nạp đạn', 'type': 'tap', 'x': 0.88, 'y': 0.58},
            {'id': 4, 'key': 'F', 'label': 'Nhặt đồ', 'type': 'tap', 'x': 0.68, 'y': 0.62},
            {'id': 5, 'key': 'TAB', 'label': 'Balo', 'type': 'tap', 'x': 0.14, 'y': 0.48},
        ],
    },
    'rpg': {
        'wasd': {'x': 0.16, 'y': 0.75, 'radius': 0.10, 'up': 'W', 'down': 'S', 'left': 'A', 'right': 'D'},
        'keys': [
            {'id': 1, 'key': 'SPACE', 'label': 'Đánh', 'type': 'tap', 'x': 0.88, 'y': 0.80},
            {'id': 2, 'key': '1', 'label': 'Skill 1', 'type': 'tap', 'x': 0.76, 'y': 0.82},
            {'id': 3, 'key': '2', 'label': 'Skill 2', 'type': 'tap', 'x': 0.80, 'y': 0.66},
            {'id': 4, 'key': '3', 'label': 'Skill 3', 'type': 'tap', 'x': 0.89, 'y': 0.57},
            {'id': 5, 'key': '4', 'label': 'Bơm máu', 'type': 'tap', 'x': 0.66, 'y': 0.84},
        ],
    },
}


def _safe_pkg_filename(pkg):
    cleaned = re.sub(r'[^A-Za-z0-9._-]+', '_', str(pkg or '').strip())
    return cleaned or '_default'


def _clone_preset(name):
    src = PRESETS.get(name, PRESETS['moba'])
    return {
        'wasd': dict(src['wasd']) if src.get('wasd') else None,
        'keys': [dict(k) for k in src.get('keys', [])],
        'opacity': 0.75,
    }


class KeymapStore:
    def __init__(self, data_dir):
        self.dir = Path(data_dir) / 'keymaps'
        self.dir.mkdir(parents=True, exist_ok=True)
        self._saved_cache = self._scan_saved()

    def _scan_saved(self):
        if not self.dir.is_dir():
            return set()
        return {p.stem for p in self.dir.glob('*.json') if p.stem != '_default'}

    def path_for(self, package_name):
        return self.dir / f'{_safe_pkg_filename(package_name)}.json'

    def has_profile(self, package_name):
        if not package_name or package_name in IGNORED_SYSTEM_PACKAGES:
            return False
        safe = _safe_pkg_filename(package_name)
        return safe in self._saved_cache or self.path_for(package_name).is_file()

    def load(self, package_name):
        p = self.path_for(package_name)
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding='utf-8'))
                if isinstance(data, dict):
                    data.setdefault('opacity', 0.75)
                    data.setdefault('keys', [])
                    return data
            except (OSError, ValueError):
                pass
        return None

    def save(self, package_name, profile):
        self.dir.mkdir(parents=True, exist_ok=True)
        p = self.path_for(package_name)
        p.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding='utf-8')
        safe = _safe_pkg_filename(package_name)
        if safe != '_default':
            self._saved_cache.add(safe)

    def list_saved_packages(self):
        return sorted(self._saved_cache)

    def has_any_profiles(self):
        return bool(self._saved_cache)


class ConsoleTouchEngine:
    """Ultra-low-latency multi-touch injector via Android Emulator Console TCP (zero root)."""

    MAX_COORD = 32767

    def __init__(self, machine):
        self.machine = machine
        self.lock = threading.Lock()
        self.sock = None
        self.connected_port = None
        self.rotation = 0
        self.screen_w = 1080
        self.screen_h = 2400
        self.tracking_counter = 10
        self.active_slots = {}  # slot_id -> tracking_id

    def update_display_info(self, rotation, width, height):
        self.rotation = int(rotation) % 4
        if width > 0 and height > 0:
            self.screen_w = width
            self.screen_h = height

    def _read_auth_token(self):
        candidates = (
            Path.home() / '.emulator_console_auth_token',
            self.machine.avd_home.parent / '.emulator_console_auth_token',
        )
        for p in candidates:
            if p.is_file():
                with contextlib.suppress(OSError):
                    tok = p.read_text(encoding='utf-8').strip()
                    if tok:
                        return tok
        return ''

    def _ensure_connected(self):
        port = self.machine.port
        if not port or not self.machine.running:
            return False
        if self.sock is not None and self.connected_port == port:
            return True
        self.close()
        try:
            s = socket.create_connection(('127.0.0.1', int(port)), timeout=1.5)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.settimeout(0.8)
            with contextlib.suppress(socket.timeout):
                s.recv(4096)
            token = self._read_auth_token()
            if token:
                s.sendall(f'auth {token}\n'.encode('ascii'))
                with contextlib.suppress(socket.timeout):
                    resp = s.recv(4096).decode('utf-8', errors='replace')
                    if 'KO' in resp:
                        s.close()
                        return False
            s.settimeout(0.25)
            self.sock = s
            self.connected_port = port
            return True
        except OSError:
            return False

    def _send_cmd(self, line):
        if not self._ensure_connected():
            return False
        try:
            self.sock.sendall((line + '\n').encode('ascii'))
            # Drain quick OK response without blocking
            self.sock.setblocking(False)
            with contextlib.suppress(BlockingIOError, OSError):
                self.sock.recv(4096)
            self.sock.setblocking(True)
            self.sock.settimeout(0.25)
            return True
        except OSError:
            self.close()
            return False

    def _to_raw(self, nx, ny):
        nx = max(0.0, min(1.0, float(nx)))
        ny = max(0.0, min(1.0, float(ny)))
        r = self.rotation
        if r == 1:  # ROTATION_90 (landscape CCW)
            px, py = 1.0 - ny, nx
        elif r == 2:  # ROTATION_180
            px, py = 1.0 - nx, 1.0 - ny
        elif r == 3:  # ROTATION_270 (landscape CW)
            px, py = ny, 1.0 - nx
        else:
            px, py = nx, ny
        return int(round(px * self.MAX_COORD)), int(round(py * self.MAX_COORD))

    def touch_down(self, slot, nx, ny):
        with self.lock:
            rx, ry = self._to_raw(nx, ny)
            self.tracking_counter = (self.tracking_counter + 1) % 30000 + 1
            tid = self.tracking_counter
            first_finger = len(self.active_slots) == 0
            self.active_slots[slot] = tid
            parts = [
                f'EV_ABS:ABS_MT_SLOT:{slot}',
                f'EV_ABS:ABS_MT_TRACKING_ID:{tid}',
                f'EV_ABS:ABS_MT_POSITION_X:{rx}',
                f'EV_ABS:ABS_MT_POSITION_Y:{ry}',
                'EV_ABS:ABS_MT_PRESSURE:50',
            ]
            if first_finger:
                parts.append('EV_KEY:BTN_TOUCH:1')
            parts.append('EV_SYN:SYN_REPORT:0')
            cmd = 'event send ' + ' '.join(parts)
            if not self._send_cmd(cmd):
                self._adb_fallback('DOWN', nx, ny)

    def touch_move(self, slot, nx, ny):
        with self.lock:
            if slot not in self.active_slots:
                return
            rx, ry = self._to_raw(nx, ny)
            cmd = (
                f'event send EV_ABS:ABS_MT_SLOT:{slot} '
                f'EV_ABS:ABS_MT_POSITION_X:{rx} '
                f'EV_ABS:ABS_MT_POSITION_Y:{ry} '
                f'EV_SYN:SYN_REPORT:0'
            )
            self._send_cmd(cmd)

    def touch_up(self, slot):
        with self.lock:
            if slot not in self.active_slots:
                return
            self.active_slots.pop(slot, None)
            parts = [
                f'EV_ABS:ABS_MT_SLOT:{slot}',
                'EV_ABS:ABS_MT_TRACKING_ID:-1',
            ]
            if not self.active_slots:
                parts.append('EV_KEY:BTN_TOUCH:0')
            parts.append('EV_SYN:SYN_REPORT:0')
            cmd = 'event send ' + ' '.join(parts)
            self._send_cmd(cmd)

    def swipe(self, slot, x1, y1, x2, y2, steps=6, duration=0.09):
        def _run():
            self.touch_down(slot, x1, y1)
            dt = duration / max(1, steps)
            for i in range(1, steps + 1):
                time.sleep(dt)
                t = i / steps
                self.touch_move(slot, x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)
            time.sleep(0.015)
            self.touch_up(slot)

        threading.Thread(target=_run, daemon=True).start()

    def release_all(self):
        with self.lock:
            slots = list(self.active_slots.keys())
        for s in slots:
            self.touch_up(s)

    def _adb_fallback(self, action, nx, ny):
        if not self.machine.serial:
            return
        px = int(round(nx * self.screen_w))
        py = int(round(ny * self.screen_h))
        threading.Thread(
            target=lambda: self.machine.run(
                [self.machine.adb, '-s', self.machine.serial, 'shell', 'input', 'motionevent', action, str(px), str(py)],
                2,
            ),
            daemon=True,
        ).start()

    def close(self):
        if self.sock is not None:
            with contextlib.suppress(OSError):
                self.sock.close()
            self.sock = None
            self.connected_port = None


def _hwnd_int(hwnd):
    if not hwnd:
        return 0
    val = getattr(hwnd, 'value', hwnd)
    try:
        return int(val or 0)
    except (TypeError, ValueError):
        return 0


def _emulator_window_rect(hwnd):
    """Return outer window rect (left, top, right, bottom) of a visible non-minimized window."""
    h_int = _hwnd_int(hwnd)
    if not IS_WINDOWS or not h_int:
        return None
    h = wintypes.HWND(h_int)
    if not USER32.IsWindow(h) or not USER32.IsWindowVisible(h):
        return None
    if USER32.IsIconic(h):
        return None
    rc = wintypes.RECT()
    if not USER32.GetWindowRect(h, ctypes.byref(rc)):
        return None
    if (rc.right - rc.left) < 120 or (rc.bottom - rc.top) < 120:
        return None
    return int(rc.left), int(rc.top), int(rc.right), int(rc.bottom)


def _find_emulator_toolbar_rect(main_hwnd, main_rect):
    """Locate Google Android Emulator's right-side Qt toolbar window for the same PID.
    Returns (left, top, right, bottom, toolbar_hwnd_int) or None.
    """
    main_int = _hwnd_int(main_hwnd)
    if not IS_WINDOWS or not main_int or not main_rect:
        return None
    main_pid = wintypes.DWORD(0)
    USER32.GetWindowThreadProcessId(wintypes.HWND(main_int), ctypes.byref(main_pid))
    if not main_pid.value:
        return None
    ml, mt, mr, mb = main_rect
    found = []

    def _cb(hwnd, _lp):
        cur_int = _hwnd_int(hwnd)
        if cur_int == main_int or not USER32.IsWindowVisible(hwnd) or USER32.IsIconic(hwnd):
            return True
        pid = wintypes.DWORD(0)
        USER32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value != main_pid.value:
            return True
        rc = wintypes.RECT()
        if not USER32.GetWindowRect(hwnd, ctypes.byref(rc)):
            return True
        w = int(rc.right - rc.left)
        h = int(rc.bottom - rc.top)
        if 26 <= w <= 110 and h >= 200 and h > w * 2.5:
            if (mr - 24) <= rc.left <= (mr + 48) and (mt - 60) <= rc.top <= mb:
                found.append((int(rc.left), int(rc.top), int(rc.right), int(rc.bottom), cur_int))
                return False
        return True

    with contextlib.suppress(Exception):
        USER32.EnumWindows(_ENUM_WINDOWS_PROC(_cb), 0)
    return found[0] if found else None


def _monitor_work_rect(x, y):
    if not IS_WINDOWS:
        return 0, 0, 1920, 1040
    with contextlib.suppress(Exception):
        hmon = USER32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)  # MONITOR_DEFAULTTONEAREST
        if hmon:
            mi = _MONITORINFO()
            mi.cbSize = ctypes.sizeof(_MONITORINFO)
            if USER32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                r = mi.rcWork
                return int(r.left), int(r.top), int(r.right), int(r.bottom)
    return 0, 0, 1920, 1040


def _apply_dwm_glass_frame(hwnd_int, border_bgr=0x0078551E):
    """Apply native Windows 11 rounded corners + crisp dark glass border color via DWM."""
    if not IS_WINDOWS or not hwnd_int:
        return
    with contextlib.suppress(Exception):
        dwmapi = ctypes.WinDLL('dwmapi')
        pref = ctypes.c_int(2)  # DWMWCP_ROUND
        dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd_int), 33, ctypes.byref(pref), ctypes.sizeof(pref))
        bcol = ctypes.c_uint(int(border_bgr))  # COLORREF 0x00BBGGRR
        dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd_int), 34, ctypes.byref(bcol), ctypes.sizeof(bcol))


def _place_above_in_zorder(dock_hwnd_int, target_hwnd_int):
    """Keep dock_hwnd directly above target_hwnd in normal Z-order without stealing focus."""
    if not IS_WINDOWS or not dock_hwnd_int or not target_hwnd_int:
        return
    with contextlib.suppress(Exception):
        prev = _hwnd_int(USER32.GetWindow(wintypes.HWND(target_hwnd_int), GW_HWNDPREV))
        if prev == dock_hwnd_int:
            return
        insert_after = wintypes.HWND(prev) if prev else wintypes.HWND(0)
        USER32.SetWindowPos(
            wintypes.HWND(dock_hwnd_int),
            insert_after,
            0, 0, 0, 0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
        )


def _emulator_screen_rect(hwnd):
    """Return visible Android display rectangle (x, y, w, h) inside the Emulator window."""
    if not IS_WINDOWS or not hwnd or not USER32.IsWindow(hwnd) or not USER32.IsWindowVisible(hwnd):
        return None
    if USER32.IsIconic(hwnd):
        return None
    crect = wintypes.RECT()
    if not USER32.GetClientRect(hwnd, ctypes.byref(crect)):
        return None
    pt = wintypes.POINT(0, 0)
    if not USER32.ClientToScreen(hwnd, ctypes.byref(pt)):
        return None
    w = int(crect.right - crect.left)
    h = int(crect.bottom - crect.top)
    if w < 120 or h < 120:
        return None
    return pt.x, pt.y, w, h


def _key_down_win(vk):
    if not IS_WINDOWS or not vk:
        return False
    return bool(USER32.GetAsyncKeyState(vk) & 0x8000)


class MachineKeymapSession:
    """Manages per-game auto-detection, live keyboard-to-touch runtime, and visual overlay editor."""

    CHROMA_KEY = '#010203'

    def __init__(self, machine, store, on_action_msg=None):
        self.machine = machine
        self.store = store
        self.on_action_msg = on_action_msg
        self.touch = ConsoleTouchEngine(machine)
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.active_package = ''
        self.profile = None  # dict or None when no keymap active
        self.manual_enabled = True
        self.show_badges = True
        self.editing = False
        self.edit_grace_until = 0.0
        self.open_editor_requested = False
        self.close_overlay_requested = False
        self.status_message = ''

        # Runtime key states
        self._wasd_active = False
        self._wasd_vec = (0.0, 0.0)
        self._key_slots = {}  # key_id -> slot
        self._next_slot = 1
        self._edge_prev = {}  # special hotkeys edge detect

        # Overlay thread
        self._overlay_thread = None
        self._overlay_running = False

        # Start lightweight runtime + foreground watcher threads
        threading.Thread(target=self._watcher_loop, daemon=True).start()
        threading.Thread(target=self._input_loop, daemon=True).start()

    def open_editor(self):
        with self.lock:
            if not IS_WINDOWS or tk is None:
                return False, 'Tính năng Cài phím ảo hiện mới hỗ trợ trên Windows (đang phát triển cho macOS/Linux).'
            if self.machine.is_tv:
                return False, 'Android TV / Google TV dùng phím mũi tên D-Pad, không cần cài phím cảm ứng.'
            if not self.machine.running:
                return False, 'Hãy khởi động máy ảo trước khi mở giao diện cài phím.'
            if self.profile is None:
                pkg = self.active_package
                loaded = self.store.load(pkg) if pkg else None
                self.profile = loaded or _clone_preset('moba')
            self.editing = True
            self.edit_grace_until = time.monotonic() + 2.5
            self.manual_enabled = True
            self.show_badges = True
            self.open_editor_requested = True
            if IS_WINDOWS:
                hwnd = self.machine.window_handle()
                if hwnd:
                    with contextlib.suppress(Exception):
                        if USER32.IsIconic(hwnd):
                            USER32.ShowWindow(hwnd, 9)  # SW_RESTORE
                        USER32.SetForegroundWindow(hwnd)
            self._ensure_overlay_thread()
        return True, 'Đã mở lớp phủ cài phím trực tiếp trên cửa sổ máy ảo!'

    def close_and_disable(self):
        with self.lock:
            self.editing = False
            self.manual_enabled = False
            self.edit_grace_until = 0.0
            self.touch.release_all()
            self._wasd_active = False
            self._wasd_vec = (0.0, 0.0)
            self._key_slots.clear()
        return True, 'Đã đóng và tắt bàn phím chơi game.'

    def toggle_editor(self):
        with self.lock:
            is_open_or_on = self.editing or (self.manual_enabled and self.profile is not None)
        if is_open_or_on:
            return self.close_and_disable()
        return self.open_editor()

    def toggle_enabled(self):
        with self.lock:
            self.manual_enabled = not self.manual_enabled
            if not self.manual_enabled:
                self.touch.release_all()
                self._wasd_active = False
                self._key_slots.clear()
        return self.manual_enabled

    def get_summary(self):
        with self.lock:
            has_prof = self.profile is not None
            return {
                'active': bool(has_prof and self.manual_enabled and not self.editing),
                'editing': self.editing,
                'package': self.active_package,
                'has_profile': has_prof,
                'saved_count': len(self.store.list_saved_packages()),
                'show_badges': self.show_badges,
            }

    def _ensure_overlay_thread(self):
        if not IS_WINDOWS or tk is None:
            return
        if self._overlay_running:
            return
        self._overlay_running = True
        _OVERLAY_HOST.attach(self)

    def _watcher_loop(self):
        while not self.stop_event.wait(3.0):
            if not self.machine.running or not self.machine.booted:
                self.touch.release_all()
                continue
            # Zero ADB/dumpsys overhead when no game keymap profiles exist and editor is closed
            if not self.editing and not self.store.has_any_profiles():
                continue
            # Only query foreground app when this emulator window is focused or editor is open
            if not self.editing and IS_WINDOWS:
                hwnd = self.machine.window_handle()
                hwnd_int = _hwnd_int(hwnd)
                fg = _hwnd_int(USER32.GetForegroundWindow()) if hwnd_int else 0
                if not hwnd_int or fg != hwnd_int:
                    continue
            pkg, rot, w, h = self.machine.get_foreground_info()
            self.touch.update_display_info(rot, w, h)
            with self.lock:
                if pkg != self.active_package:
                    self.active_package = pkg
                    if not self.editing:
                        if self.store.has_profile(pkg):
                            self.profile = self.store.load(pkg)
                            self.touch.release_all()
                            self._wasd_active = False
                            self._key_slots.clear()
                            self._ensure_overlay_thread()
                        elif pkg in IGNORED_SYSTEM_PACKAGES:
                            # Auto-disable when returning to Home / Launcher / Chrome / Play Store
                            self.profile = None
                            self.touch.release_all()
                            self._wasd_active = False
                            self._key_slots.clear()

    def _edge_pressed(self, name):
        vk = VK_MAP.get(name, 0)
        now = _key_down_win(vk)
        prev = self._edge_prev.get(name, False)
        self._edge_prev[name] = now
        return now and not prev

    def _input_loop(self):
        while not self.stop_event.is_set():
            if not IS_WINDOWS or not self.machine.running:
                time.sleep(0.15)
                continue
            hwnd = self.machine.window_handle()
            hwnd_int = _hwnd_int(hwnd)
            fg = _hwnd_int(USER32.GetForegroundWindow()) if hwnd_int else 0
            focused = bool(hwnd_int and fg == hwnd_int)
            is_fs = bool(getattr(self.machine, 'fullscreen', False))

            # Always advance F12 & ENTER edge states so fast taps / Alt+Enter never stick
            f12_edge = self._edge_pressed('F12')
            enter_edge = self._edge_pressed('ENTER')
            alt_down = _key_down_win(0x12)  # VK_MENU (Alt)

            if focused:
                if self._edge_pressed('F1'):
                    self.toggle_enabled()
                if self._edge_pressed('F2'):
                    with self.lock:
                        self.show_badges = not self.show_badges
                if self._edge_pressed('F11'):
                    if self.editing:
                        self.close_and_disable()
                    else:
                        self.open_editor()

            # Allow F12 / Alt+Enter to enter fullscreen when focused, and ALWAYS exit when already in fullscreen
            fs_trigger = (f12_edge or (alt_down and enter_edge)) and (focused or is_fs)
            if fs_trigger and hasattr(self.machine, 'toggle_fullscreen'):
                try:
                    _fs, msg = self.machine.toggle_fullscreen()
                    if self.on_action_msg and msg:
                        with contextlib.suppress(Exception):
                            self.on_action_msg(self.machine.index, msg)
                except Exception:
                    pass

            with self.lock:
                prof = self.profile
                enabled = self.manual_enabled and not self.editing and prof is not None

            if not focused or not enabled:
                if self._wasd_active or self._key_slots:
                    self.touch.release_all()
                    self._wasd_active = False
                    self._wasd_vec = (0.0, 0.0)
                    self._key_slots.clear()
                time.sleep(0.03 if is_fs else 0.08)
                continue

            # Process 4-way movement joystick (slot 0, supports custom keys e.g. WASD or Arrows)
            wasd = prof.get('wasd')
            if wasd:
                k_left = VK_MAP.get(str(wasd.get('left', 'A')).upper(), 0)
                k_right = VK_MAP.get(str(wasd.get('right', 'D')).upper(), 0)
                k_up = VK_MAP.get(str(wasd.get('up', 'W')).upper(), 0)
                k_down = VK_MAP.get(str(wasd.get('down', 'S')).upper(), 0)
                dx = (-1.0 if _key_down_win(k_left) else 0.0) + (1.0 if _key_down_win(k_right) else 0.0)
                dy = (-1.0 if _key_down_win(k_up) else 0.0) + (1.0 if _key_down_win(k_down) else 0.0)
                if dx != 0.0 or dy != 0.0:
                    length = math.hypot(dx, dy)
                    nx = wasd['x'] + (dx / length) * wasd.get('radius', 0.10)
                    ny = wasd['y'] + (dy / length) * wasd.get('radius', 0.10)
                    if not self._wasd_active:
                        self.touch.touch_down(0, wasd['x'], wasd['y'])
                        time.sleep(0.012)
                        self.touch.touch_move(0, nx, ny)
                        self._wasd_active = True
                        self._wasd_vec = (dx, dy)
                    elif (dx, dy) != self._wasd_vec:
                        self.touch.touch_move(0, nx, ny)
                        self._wasd_vec = (dx, dy)
                elif self._wasd_active:
                    self.touch.touch_up(0)
                    self._wasd_active = False
                    self._wasd_vec = (0.0, 0.0)

            # Process Tap & Directional Swipe keys (slots 1..9)
            for item in prof.get('keys', []):
                kname = str(item.get('key', '')).upper()
                vk = VK_MAP.get(kname, 0)
                if not vk:
                    continue
                kid = item['id']
                is_down = _key_down_win(vk)
                was_down = kid in self._key_slots
                if is_down and not was_down:
                    slot = self._alloc_slot()
                    self._key_slots[kid] = slot
                    if item.get('type') == 'swipe':
                        tx, ty = _swipe_target(item)
                        self.touch.swipe(slot, item['x'], item['y'], tx, ty)
                    else:
                        self.touch.touch_down(slot, item['x'], item['y'])
                elif not is_down and was_down:
                    slot = self._key_slots.pop(kid)
                    if item.get('type') != 'swipe':
                        self.touch.touch_up(slot)

            time.sleep(0.008)  # ~120 Hz polling (< 5 ms latency)

    def _alloc_slot(self):
        used = set(self._key_slots.values())
        for s in range(1, 10):
            if s not in used:
                return s
        self._next_slot = (self._next_slot % 9) + 1
        return self._next_slot

    def _apply_click_through(self, root, click_through):
        if not IS_WINDOWS:
            return
        with contextlib.suppress(Exception):
            wid = _hwnd_int(root.winfo_id())
            hwnd = _hwnd_int(USER32.GetParent(wintypes.HWND(wid))) if wid else 0
            hwnd = hwnd or wid
            if not hwnd:
                return
            style = USER32.GetWindowLongW(wintypes.HWND(hwnd), GWL_EXSTYLE)
            if click_through:
                style = style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
            else:
                style = (style | WS_EX_LAYERED | WS_EX_TOOLWINDOW) & ~(WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
            USER32.SetWindowLongW(wintypes.HWND(hwnd), GWL_EXSTYLE, style)

    def _build_overlay_window(self, master):
        """Build a Toplevel overlay window inside the single shared Tk thread (prevents tcl86t.dll crashes)."""
        win = tk.Toplevel(master)
        win.overrideredirect(True)
        win.attributes('-topmost', True)
        win.configure(bg=self.CHROMA_KEY)
        win.attributes('-transparentcolor', self.CHROMA_KEY)

        canvas = tk.Canvas(win, bg=self.CHROMA_KEY, highlightthickness=0, bd=0)
        canvas.pack(fill='both', expand=True)

        # Top Liquid Glass Editor Toolbar (compact 2-row layout so buttons NEVER clip on narrow portrait phones)
        toolbar = tk.Frame(win, bg='#0f1c33', highlightbackground='#38bdf8', highlightthickness=1)
        tb_row1 = tk.Frame(toolbar, bg='#0f1c33')
        tb_row1.pack(side='top', fill='x', padx=4, pady=(4, 2))
        tb_row2 = tk.Frame(toolbar, bg='#0f1c33')
        tb_row2.pack(side='top', fill='x', padx=4, pady=(0, 4))
        pkg_lbl = tk.Label(tb_row2, text='Phím', bg='#0f1c33', fg='#7dd3fc', font=('Segoe UI', 8, 'bold'))
        pkg_lbl.pack(side='left', padx=(2, 4))

        # Contextual Setup Bar (appears right below toolbar when a key or joystick is selected)
        setup_bar = tk.Frame(win, bg='#0c182c', highlightbackground='#34d399', highlightthickness=1)

        state = {
            'selected': None,      # None | 'wasd' | key_id (int)
            'bind_dir': None,      # None | 'up' | 'down' | 'left' | 'right'
            'drag': None,          # None | ('wasd', None) | ('key', id) | ('swipe_end', id)
            'last_rect': None,
            'last_edit': None,
            'last_sig': None,
            'last_setup_sig': None,
            'closed': False,
        }

        btn_style = {
            'bg': '#1b3152', 'fg': '#f1f5f9', 'activebackground': '#0284c7', 'activeforeground': '#ffffff',
            'relief': 'flat', 'bd': 0, 'padx': 7, 'pady': 3, 'font': ('Segoe UI', 8, 'bold'), 'cursor': 'hand2',
        }
        sub_btn = {
            'bg': '#172b47', 'fg': '#e2e8f0', 'activebackground': '#0284c7', 'activeforeground': '#ffffff',
            'relief': 'flat', 'bd': 0, 'padx': 6, 'pady': 2, 'font': ('Segoe UI', 8, 'bold'), 'cursor': 'hand2',
        }

        def find_selected_key():
            if not self.profile or not isinstance(state['selected'], int):
                return None
            for item in self.profile.get('keys', []):
                if item['id'] == state['selected']:
                    return item
            return None

        def add_tap():
            with self.lock:
                if not self.profile:
                    self.profile = _clone_preset('moba')
                keys = self.profile.setdefault('keys', [])
                nid = max((k['id'] for k in keys), default=0) + 1
                keys.append({'id': nid, 'key': 'G', 'label': 'Chạm', 'type': 'tap', 'x': 0.50, 'y': 0.50})
                state['selected'] = nid
                state['bind_dir'] = None
            redraw(force=True)

        def add_swipe():
            with self.lock:
                if not self.profile:
                    self.profile = _clone_preset('moba')
                keys = self.profile.setdefault('keys', [])
                nid = max((k['id'] for k in keys), default=0) + 1
                keys.append({'id': nid, 'key': 'A', 'label': 'Vuốt ←', 'type': 'swipe', 'x': 0.54, 'y': 0.50, 'tx': 0.34, 'ty': 0.50})
                state['selected'] = nid
                state['bind_dir'] = None
            redraw(force=True)

        def toggle_wasd():
            with self.lock:
                if not self.profile:
                    self.profile = _clone_preset('moba')
                if self.profile.get('wasd'):
                    self.profile['wasd'] = None
                    if state['selected'] == 'wasd':
                        state['selected'] = None
                        state['bind_dir'] = None
                else:
                    self.profile['wasd'] = {'x': 0.16, 'y': 0.75, 'radius': 0.10, 'up': 'W', 'down': 'S', 'left': 'A', 'right': 'D'}
                    state['selected'] = 'wasd'
                    state['bind_dir'] = None
            redraw(force=True)

        def apply_preset(name):
            with self.lock:
                self.profile = _clone_preset(name)
                state['selected'] = 'wasd' if self.profile.get('wasd') else None
                state['bind_dir'] = None
            redraw(force=True)

        def save_and_play():
            with self.lock:
                pkg = self.active_package or '_default'
                if self.profile:
                    self.store.save(pkg, self.profile)
                self.editing = False
                self.manual_enabled = True
                state['selected'] = None
                state['bind_dir'] = None
            redraw(force=True)

        def close_editor():
            self.close_and_disable()
            state['selected'] = None
            state['bind_dir'] = None
            toolbar.place_forget()
            setup_bar.place_forget()
            if win.state() != 'withdrawn':
                win.withdraw()
            redraw(force=True)

        def delete_selected():
            with self.lock:
                if not self.profile:
                    return
                if state['selected'] == 'wasd':
                    self.profile['wasd'] = None
                elif isinstance(state['selected'], int):
                    self.profile['keys'] = [k for k in self.profile.get('keys', []) if k['id'] != state['selected']]
                state['selected'] = None
                state['bind_dir'] = None
            redraw(force=True)

        def set_wasd_preset(up, left, down, right):
            with self.lock:
                if self.profile and self.profile.get('wasd'):
                    self.profile['wasd'].update({'up': up, 'left': left, 'down': down, 'right': right})
                    state['bind_dir'] = None
            redraw(force=True)

        def adjust_wasd_radius(delta):
            with self.lock:
                if self.profile and self.profile.get('wasd'):
                    cur = float(self.profile['wasd'].get('radius', 0.10))
                    self.profile['wasd']['radius'] = round(max(0.06, min(0.18, cur + delta)), 3)
            redraw(force=True)

        def set_key_action(action):
            with self.lock:
                item = find_selected_key()
                if not item:
                    return
                x, y = float(item['x']), float(item['y'])
                if action == 'tap':
                    item['type'] = 'tap'
                    item.pop('tx', None)
                    item.pop('ty', None)
                    if str(item.get('label', '')).startswith('Vuốt'):
                        item['label'] = 'Chạm'
                else:
                    item['type'] = 'swipe'
                    offsets = {
                        'left': (-0.18, 0.0, 'Vuốt ←'),
                        'right': (0.18, 0.0, 'Vuốt →'),
                        'up': (0.0, -0.16, 'Vuốt ↑'),
                        'down': (0.0, 0.16, 'Vuốt ↓'),
                    }
                    dx, dy, lbl = offsets[action]
                    item['tx'] = round(max(0.04, min(0.96, x + dx)), 4)
                    item['ty'] = round(max(0.06, min(0.94, y + dy)), 4)
                    item['label'] = lbl
            redraw(force=True)

        def refresh_setup_bar():
            with self.lock:
                editing = self.editing
                sel = state['selected']
                bdir = state['bind_dir']
                wasd = (self.profile or {}).get('wasd') if sel == 'wasd' else None
                item = find_selected_key()
            sig = (editing, sel, bdir, json.dumps(wasd, sort_keys=True) if wasd else '', json.dumps(item, sort_keys=True) if item else '')
            if sig == state['last_setup_sig']:
                return
            state['last_setup_sig'] = sig
            for child in setup_bar.winfo_children():
                child.destroy()
            if not editing or (wasd is None and item is None):
                setup_bar.place_forget()
                return

            if wasd is not None:
                sr1 = tk.Frame(setup_bar, bg='#0c182c')
                sr1.pack(side='top', fill='x', padx=4, pady=(4, 2))
                sr2 = tk.Frame(setup_bar, bg='#0c182c')
                sr2.pack(side='top', fill='x', padx=4, pady=(0, 4))
                for dkey, dlabel in (('up', 'Lên'), ('left', 'Trái'), ('down', 'Xuống'), ('right', 'Phải')):
                    val = _display_key(wasd.get(dkey, {'up': 'W', 'left': 'A', 'down': 'S', 'right': 'D'}[dkey]))
                    is_wait = bdir == dkey
                    txt = f'{dlabel}:[?]' if is_wait else f'{dlabel}:{val}'
                    bg = '#0284c7' if is_wait else '#172b47'
                    tk.Button(
                        sr1, text=txt, bg=bg, fg='#ffffff', activebackground='#0ea5e9', activeforeground='#ffffff',
                        relief='flat', bd=0, padx=5, pady=2, font=('Segoe UI', 8, 'bold'), cursor='hand2',
                        command=lambda dk=dkey: _select_wasd_dir(dk),
                    ).pack(side='left', padx=2)
                tk.Button(sr2, text='WASD', command=lambda: set_wasd_preset('W', 'A', 'S', 'D'), **sub_btn).pack(side='left', padx=2)
                tk.Button(sr2, text='↑←↓→', command=lambda: set_wasd_preset('UP', 'LEFT', 'DOWN', 'RIGHT'), **sub_btn).pack(side='left', padx=2)
                tk.Button(sr2, text='Cỡ -', command=lambda: adjust_wasd_radius(-0.02), **sub_btn).pack(side='left', padx=(4, 1))
                tk.Button(sr2, text='+', command=lambda: adjust_wasd_radius(0.02), **sub_btn).pack(side='left', padx=(1, 4))
                tk.Button(sr2, text='✕ Xóa', command=delete_selected, bg='#7f1d1d', fg='#fecaca', activebackground='#b91c1c', activeforeground='#ffffff', relief='flat', bd=0, padx=6, pady=2, font=('Segoe UI', 8, 'bold'), cursor='hand2').pack(side='right', padx=2)
            elif item is not None:
                sr1 = tk.Frame(setup_bar, bg='#0c182c')
                sr1.pack(side='top', fill='x', padx=4, pady=(4, 2))
                sr2 = tk.Frame(setup_bar, bg='#0c182c')
                sr2.pack(side='top', fill='x', padx=4, pady=(0, 4))
                kdisp = _display_key(item.get('key', '?'))
                tk.Label(sr1, text=f'Phím: [{kdisp}] (gõ phím để đổi)', bg='#0c182c', fg='#7dd3fc', font=('Segoe UI', 8, 'bold')).pack(side='left', padx=(4, 6))
                is_tap = item.get('type') != 'swipe'
                tk.Button(sr1, text='Chạm', bg='#0284c7' if is_tap else '#172b47', fg='#ffffff', relief='flat', bd=0, padx=6, pady=2, font=('Segoe UI', 8, 'bold'), cursor='hand2', command=lambda: set_key_action('tap')).pack(side='left', padx=2)
                tk.Button(sr1, text='✕ Xóa', command=delete_selected, bg='#7f1d1d', fg='#fecaca', activebackground='#b91c1c', activeforeground='#ffffff', relief='flat', bd=0, padx=6, pady=2, font=('Segoe UI', 8, 'bold'), cursor='hand2').pack(side='right', padx=2)
                for act, lbl in (('left', '← Trái'), ('right', '→ Phải'), ('up', '↑ Lên'), ('down', '↓ Xuống')):
                    tk.Button(sr2, text=lbl, command=lambda a=act: set_key_action(a), **sub_btn).pack(side='left', padx=2)

            setup_bar.place(relx=0.5, y=68, anchor='n')

        def _select_wasd_dir(dkey):
            state['bind_dir'] = dkey
            refresh_setup_bar()
            win.focus_force()

        tk.Button(
            tb_row1, text='✓ Lưu & Chơi', command=save_and_play,
            bg='#0284c7', fg='#ffffff', activebackground='#0ea5e9', activeforeground='#ffffff',
            relief='flat', bd=0, padx=8, pady=3, font=('Segoe UI', 8, 'bold'), cursor='hand2',
        ).pack(side='left', padx=2)
        tk.Button(
            tb_row1, text='✕ Tắt phím', command=close_editor,
            bg='#991b1b', fg='#fee2e2', activebackground='#dc2626', activeforeground='#ffffff',
            relief='flat', bd=0, padx=8, pady=3, font=('Segoe UI', 8, 'bold'), cursor='hand2',
        ).pack(side='left', padx=2)
        tk.Button(tb_row1, text='+ Chạm', command=add_tap, **btn_style).pack(side='left', padx=2)
        tk.Button(tb_row1, text='+ Vuốt', command=add_swipe, **btn_style).pack(side='left', padx=2)
        tk.Button(tb_row2, text='Di chuyển', command=toggle_wasd, **btn_style).pack(side='left', padx=2)
        tk.Button(tb_row2, text='MOBA', command=lambda: apply_preset('moba'), **btn_style).pack(side='left', padx=2)
        tk.Button(tb_row2, text='FPS', command=lambda: apply_preset('fps'), **btn_style).pack(side='left', padx=2)
        tk.Button(tb_row2, text='RPG', command=lambda: apply_preset('rpg'), **btn_style).pack(side='left', padx=2)

        def on_canvas_down(event):
            if not self.editing or not self.profile:
                return
            w = max(1, canvas.winfo_width())
            h = max(1, canvas.winfo_height())
            # Check swipe arrow endpoints first so user can drag swipe target cleanly
            for item in reversed(self.profile.get('keys', [])):
                if item.get('type') == 'swipe':
                    tx, ty = _swipe_target(item)
                    if math.hypot(event.x - tx * w, event.y - ty * h) <= 18:
                        state['selected'] = item['id']
                        state['bind_dir'] = None
                        state['drag'] = ('swipe_end', item['id'])
                        redraw(force=True)
                        return
            # Check key circles
            for item in reversed(self.profile.get('keys', [])):
                cx, cy = item['x'] * w, item['y'] * h
                if math.hypot(event.x - cx, event.y - cy) <= 26:
                    state['selected'] = item['id']
                    state['bind_dir'] = None
                    state['drag'] = ('key', item['id'])
                    redraw(force=True)
                    return
            # Check 4-way movement joystick
            wasd = self.profile.get('wasd')
            if wasd:
                cx, cy = wasd['x'] * w, wasd['y'] * h
                if math.hypot(event.x - cx, event.y - cy) <= 58:
                    state['selected'] = 'wasd'
                    state['bind_dir'] = None
                    state['drag'] = ('wasd', None)
                    redraw(force=True)
                    return
            state['selected'] = None
            state['bind_dir'] = None
            state['drag'] = None
            redraw(force=True)

        def on_canvas_drag(event):
            if not self.editing or not state['drag'] or not self.profile:
                return
            w = max(1, canvas.winfo_width())
            h = max(1, canvas.winfo_height())
            nx = max(0.04, min(0.96, event.x / w))
            ny = max(0.08, min(0.94, event.y / h))
            kind, target = state['drag']
            if kind == 'wasd' and self.profile.get('wasd'):
                self.profile['wasd']['x'] = round(nx, 4)
                self.profile['wasd']['y'] = round(ny, 4)
            elif kind == 'key':
                for item in self.profile.get('keys', []):
                    if item['id'] == target:
                        if item.get('type') == 'swipe':
                            tx, ty = _swipe_target(item)
                            dx, dy = tx - float(item['x']), ty - float(item['y'])
                            item['tx'] = round(max(0.04, min(0.96, nx + dx)), 4)
                            item['ty'] = round(max(0.06, min(0.94, ny + dy)), 4)
                        item['x'] = round(nx, 4)
                        item['y'] = round(ny, 4)
                        break
            elif kind == 'swipe_end':
                for item in self.profile.get('keys', []):
                    if item['id'] == target:
                        item['tx'] = round(nx, 4)
                        item['ty'] = round(ny, 4)
                        break
            redraw(force=True)

        def on_canvas_up(_event):
            state['drag'] = None

        def on_canvas_right_click(event):
            if not self.editing or not self.profile:
                return
            w = max(1, canvas.winfo_width())
            h = max(1, canvas.winfo_height())
            for item in reversed(self.profile.get('keys', [])):
                if math.hypot(event.x - item['x'] * w, event.y - item['y'] * h) <= 26:
                    self.profile['keys'] = [k for k in self.profile['keys'] if k['id'] != item['id']]
                    if state['selected'] == item['id']:
                        state['selected'] = None
                    redraw(force=True)
                    return

        def on_key_press(event):
            if not self.editing or not self.profile:
                return
            sym = (event.keysym or '').upper()
            if sym == 'ESCAPE':
                if state['bind_dir']:
                    state['bind_dir'] = None
                    refresh_setup_bar()
                else:
                    close_editor()
                return
            if not state['selected']:
                return
            if sym in ('DELETE', 'BACKSPACE') and not state['bind_dir']:
                delete_selected()
                return
            kname = _keysym_to_vk_name(event.keysym)
            if not kname:
                return
            if state['selected'] == 'wasd' and state['bind_dir'] and self.profile.get('wasd'):
                self.profile['wasd'][state['bind_dir']] = kname
                state['bind_dir'] = None
                redraw(force=True)
                return
            if isinstance(state['selected'], int):
                for item in self.profile.get('keys', []):
                    if item['id'] == state['selected']:
                        item['key'] = kname
                        break
                redraw(force=True)

        canvas.bind('<Button-1>', on_canvas_down)
        canvas.bind('<B1-Motion>', on_canvas_drag)
        canvas.bind('<ButtonRelease-1>', on_canvas_up)
        canvas.bind('<Button-3>', on_canvas_right_click)
        win.bind('<Key>', on_key_press)

        def redraw(force=False):
            with self.lock:
                prof = self.profile
                editing = self.editing
                show = self.show_badges and (editing or (prof is not None and self.manual_enabled))
                sel = state['selected']
                bdir = state['bind_dir']
                w = canvas.winfo_width()
                h = canvas.winfo_height()
                sig = (show, editing, sel, bdir, w, h, json.dumps(prof, sort_keys=True) if prof else '')
            refresh_setup_bar()
            if not force and sig == state['last_sig']:
                return
            state['last_sig'] = sig
            canvas.delete('all')
            if not show or not prof or w < 80 or h < 80:
                return
            if editing:
                canvas.create_rectangle(2, 2, w - 2, h - 2, outline='#22d3ee', width=2)
                canvas.create_text(
                    w / 2, h - 18,
                    text='Bấm vào nút để setup phím & hướng vuốt · Kéo thả vị trí · F1 tạm dừng khi chat · F2 ẩn/hiện',
                    fill='#bae6fd', font=('Segoe UI', 9, 'bold'),
                )
            wasd = prof.get('wasd')
            if wasd:
                cx, cy = wasd['x'] * w, wasd['y'] * h
                rad = max(36, min(88, int(round(float(wasd.get('radius', 0.10)) * 520))))
                outline = '#34d399' if sel == 'wasd' else '#7dd3fc'
                canvas.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, fill='#0c1b33', outline=outline, width=2.4 if sel == 'wasd' else 1.8)
                canvas.create_oval(cx - 13, cy - 13, cx + 13, cy + 13, fill='#0284c7', outline='#e0f2fe', width=1.5)
                off = max(24, rad - 16)
                dirs = (
                    (_display_key(wasd.get('up', 'W')), 0, -off),
                    (_display_key(wasd.get('down', 'S')), 0, off),
                    (_display_key(wasd.get('left', 'A')), -off, 0),
                    (_display_key(wasd.get('right', 'D')), off, 0),
                )
                for lbl, ox, oy in dirs:
                    canvas.create_text(cx + ox, cy + oy, text=lbl, fill='#ffffff', font=('Segoe UI', 9, 'bold'))
            for item in prof.get('keys', []):
                cx, cy = item['x'] * w, item['y'] * h
                r = 22
                is_sel = sel == item['id']
                is_swipe = item.get('type') == 'swipe'
                if is_swipe:
                    tx, ty = _swipe_target(item)
                    ex, ey = tx * w, ty * h
                    canvas.create_line(
                        cx, cy, ex, ey,
                        fill='#34d399' if is_sel else '#c084fc',
                        width=3 if is_sel else 2.2,
                        arrow=tk.LAST,
                        arrowshape=(11, 13, 5),
                    )
                    if editing:
                        canvas.create_oval(ex - 7, ey - 7, ex + 7, ey + 7, fill='#a855f7', outline='#f5d0fe', width=1.5)
                outline = '#34d399' if is_sel else ('#c084fc' if is_swipe else '#7dd3fc')
                dash = (4, 3) if is_swipe else None
                canvas.create_oval(
                    cx - r, cy - r, cx + r, cy + r,
                    fill='#102342', outline=outline, width=2.6 if is_sel else 1.8, dash=dash,
                )
                canvas.create_text(cx, cy - 3, text=_display_key(item.get('key', '?')), fill='#ffffff', font=('Segoe UI', 9, 'bold'))
                if item.get('label'):
                    canvas.create_text(cx, cy + 10, text=str(item['label'])[:8], fill='#7dd3fc', font=('Segoe UI', 7))

        def cleanup():
            if not state['closed']:
                state['closed'] = True
                self._overlay_running = False
                with contextlib.suppress(Exception):
                    win.destroy()

        def tick_overlay():
            if state['closed'] or self.stop_event.is_set() or not self.machine.running:
                cleanup()
                return
            hwnd = self.machine.window_handle()
            hwnd_int = _hwnd_int(hwnd)
            rect = _emulator_screen_rect(hwnd) if hwnd_int else None
            ov_hwnd = 0
            if IS_WINDOWS:
                with contextlib.suppress(Exception):
                    ov_hwnd = _hwnd_int(USER32.GetParent(win.winfo_id()) or win.winfo_id())
            fg = _hwnd_int(USER32.GetForegroundWindow()) if IS_WINDOWS else 0
            with self.lock:
                editing = self.editing
                prof = self.profile
                in_grace = time.monotonic() < self.edit_grace_until
                is_focused = (not IS_WINDOWS) or (fg in (hwnd_int, ov_hwnd)) or (editing and in_grace)
                visible = (
                    rect is not None
                    and is_focused
                    and (editing or (prof is not None and self.manual_enabled and self.show_badges))
                )
                pkg = self.active_package or 'Mặc định'
            if not visible:
                if win.state() != 'withdrawn':
                    win.withdraw()
                win.after(120, tick_overlay)
                return

            x, y, w, h = rect
            if win.state() == 'withdrawn':
                win.deiconify()
            if state['last_rect'] != rect:
                win.geometry(f'{w}x{h}+{x}+{y}')
                state['last_rect'] = rect
            if state['last_edit'] != editing:
                self._apply_click_through(win, click_through=not editing)
                win.attributes('-alpha', 0.92 if editing else float((prof or {}).get('opacity', 0.75)))
                if editing:
                    short_pkg = pkg.split('.')[-1][:10] if pkg else 'Phím'
                    pkg_lbl.configure(text=f'⌨ {short_pkg}')
                    toolbar.place(relx=0.5, y=6, anchor='n')
                    win.focus_force()
                else:
                    toolbar.place_forget()
                    setup_bar.place_forget()
                state['last_edit'] = editing
            redraw(force=False)
            win.after(60, tick_overlay)

        win.after(50, tick_overlay)
        return cleanup

    def stop(self):
        self.stop_event.set()
        self.touch.release_all()
        self.touch.close()
        _OVERLAY_HOST.detach(self)


class _TkOverlayHost:
    """Single dedicated Tk thread owning one hidden root and Toplevel overlays for all machines.
    Eliminates tcl86t.dll multi-thread crashes (0x80000003) when using Keymapper across multiple VMs.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._queue = queue.Queue()
        self._started = False
        self._thread = None
        self._cleanups = {}

    def _ensure_started(self):
        if not IS_WINDOWS or tk is None:
            return False
        with self._lock:
            if not self._started:
                self._started = True
                self._thread = threading.Thread(target=self._run_loop, daemon=True)
                self._thread.start()
            return True

    def attach(self, session):
        if self._ensure_started():
            self._queue.put(('attach', session))

    def detach(self, session):
        if self._started:
            self._queue.put(('detach', session))

    def shutdown(self):
        with self._lock:
            t = self._thread
            started = self._started
        if started:
            self._queue.put(('quit', None))
            if t is not None and t is not threading.current_thread():
                t.join(timeout=1.5)

    def _run_loop(self):
        root = None
        try:
            root = tk.Tk()
            root.withdraw()

            def pump():
                while True:
                    try:
                        cmd, sess = self._queue.get_nowait()
                    except queue.Empty:
                        break
                    if cmd == 'quit':
                        for cb in list(self._cleanups.values()):
                            with contextlib.suppress(Exception):
                                cb()
                        self._cleanups.clear()
                        gc.collect()
                        with contextlib.suppress(Exception):
                            root.quit()
                        return
                    sid = id(sess)
                    if cmd == 'attach':
                        old = self._cleanups.pop(sid, None)
                        if old:
                            with contextlib.suppress(Exception):
                                old()
                        if not sess.stop_event.is_set() and sess.machine.running:
                            with contextlib.suppress(Exception):
                                self._cleanups[sid] = sess._build_overlay_window(root)
                    elif cmd == 'detach':
                        cb = self._cleanups.pop(sid, None)
                        if cb:
                            with contextlib.suppress(Exception):
                                cb()
                root.after(40, pump)

            root.after(20, pump)
            root.mainloop()
        finally:
            self._cleanups.clear()
            if root is not None:
                with contextlib.suppress(Exception):
                    root.destroy()
                if getattr(tk, '_default_root', None) is root:
                    tk._default_root = None
                root = None
            gc.collect()
            with self._lock:
                self._started = False
                self._thread = None


_OVERLAY_HOST = _TkOverlayHost()


def _draw_aa_dock_image(w, h, header_h, btn_h, items, hover, shake_dx, shake_on, ontop_on, eco_on, km_active, ready, busy_set, flash_map):
    """Render an ultra-crisp 4x-supersampled Dark Liquid Glass side dock image via Pillow (LANCZOS)."""
    S = 4
    W, H = w * S, h * S
    # Use RGB base + RGBA draw mode so Pillow properly alpha-blends every translucent glass layer
    img = Image.new('RGB', (W, H), (10, 21, 38))
    d = ImageDraw.Draw(img, 'RGBA')

    # Smooth vertical deep Liquid Glass ocean-slate gradient
    top_rgb = (15, 31, 56)
    bot_rgb = (8, 17, 32)
    steps = max(1, h)
    for y in range(steps):
        t = y / max(1, steps - 1)
        r = int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * t)
        g = int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * t)
        b = int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * t)
        d.rectangle((0, y * S, W, (y + 1) * S), fill=(r, g, b, 255))

    # Subtle cyan ambient glow near top
    d.ellipse((-W * 0.4, -W * 0.6, W * 1.4, W * 1.2), fill=(56, 189, 248, 20))
    # Crisp luminous top specular line & inner glass rim
    d.rectangle((S, 0, W - S, S), fill=(186, 230, 253, 75))
    d.rectangle((0, 0, W - 1, H - 1), outline=(56, 189, 248, 90), width=S)

    # Modern top brand header (glowing cyan dot + crisp geometric V)
    hh = header_h * S
    cx_h = W // 2
    cy_h = hh // 2
    # Glowing status dot + sleek V mark
    dot_r = int(2.6 * S)
    d.ellipse((cx_h - int(9 * S) - dot_r, cy_h - dot_r, cx_h - int(9 * S) + dot_r, cy_h + dot_r), fill=(56, 189, 248, 240))
    d.ellipse((cx_h - int(9 * S) - int(4.5 * S), cy_h - int(4.5 * S), cx_h - int(9 * S) + int(4.5 * S), cy_h + int(4.5 * S)), fill=(56, 189, 248, 60))
    # Crisp geometric 'V' + 'D' strokes
    vx = cx_h - int(1 * S)
    vy0, vy1 = cy_h - int(4.2 * S), cy_h + int(4.2 * S)
    lw_v = max(2, int(1.8 * S))
    d.line([(vx - int(3.2 * S), vy0), (vx, vy1), (vx + int(3.2 * S), vy0)], fill=(224, 242, 254, 245), width=lw_v, joint='curve')
    dx_d = cx_h + int(6.2 * S)
    d.line([(dx_d, vy0), (dx_d, vy1)], fill=(125, 211, 252, 235), width=lw_v)
    d.arc((dx_d - int(4.2 * S), vy0, dx_d + int(4.6 * S), vy1), start=270, end=90, fill=(125, 211, 252, 235), width=lw_v)
    # Subtle glass separator under header
    d.line([(int(7 * S), hh - S), (W - int(7 * S), hh - S)], fill=(148, 163, 184, 52), width=S)

    pad_x = int(5 * S)
    pad_y = int(3 * S)
    rad = int(9 * S)
    # Scale icon cleanly to dock width (Retina crisp on 100%, 125%, 150%, 200% DPI)
    u = max(1.0, (w / 46.0)) * S
    sw = max(2, int(round(1.9 * u)))

    def _draw_icon(act, cx, cy, col, off_x=0):
        x = cx + int(round(off_x * S))
        y = cy
        if act == 'shake':
            # Modern sleek smartphone + curved dual vibration waves
            pw, ph = int(5.4 * u), int(9.2 * u)
            d.rounded_rectangle((x - pw, y - ph, x + pw, y + ph), radius=int(2.4 * u), outline=col, width=sw)
            # Home bar at bottom of phone
            d.line([(x - int(2.0 * u), y + int(6.2 * u)), (x + int(2.0 * u), y + int(6.2 * u))], fill=col, width=max(2, int(1.5 * u)))
            # Left & right vibration arcs
            d.arc((x - int(11.8 * u), y - int(5.8 * u), x - int(5.2 * u), y + int(5.8 * u)), start=125, end=235, fill=col, width=max(2, int(1.6 * u)))
            d.arc((x - int(15.2 * u), y - int(8.2 * u), x - int(7.4 * u), y + int(8.2 * u)), start=132, end=228, fill=col, width=max(2, int(1.4 * u)))
            d.arc((x + int(5.2 * u), y - int(5.8 * u), x + int(11.8 * u), y + int(5.8 * u)), start=-55, end=55, fill=col, width=max(2, int(1.6 * u)))
            d.arc((x + int(7.4 * u), y - int(8.2 * u), x + int(15.2 * u), y + int(8.2 * u)), start=-48, end=48, fill=col, width=max(2, int(1.4 * u)))
        elif act == 'ontop':
            # Modern Lucide-style pushpin (Always on Top)
            # Top cap + flared neck + horizontal base bar + needle
            d.line([(x - int(4.6 * u), y - int(8.4 * u)), (x + int(4.6 * u), y - int(8.4 * u))], fill=col, width=sw)
            d.polygon([
                (x - int(3.2 * u), y - int(8.2 * u)),
                (x + int(3.2 * u), y - int(8.2 * u)),
                (x + int(4.6 * u), y - int(1.2 * u)),
                (x + int(7.2 * u), y + int(1.4 * u)),
                (x - int(7.2 * u), y + int(1.4 * u)),
                (x - int(4.6 * u), y - int(1.2 * u)),
            ], outline=col, width=max(2, int(1.7 * u)))
            d.line([(x, y + int(1.4 * u)), (x, y + int(9.0 * u))], fill=col, width=sw)
        elif act == 'keymap':
            # Modern rounded keyboard
            kw, kh = int(10.5 * u), int(6.6 * u)
            d.rounded_rectangle((x - kw, y - kh, x + kw, y + kh), radius=int(2.4 * u), outline=col, width=sw)
            kr = max(2, int(1.15 * u))
            for kx in (-6.0, -2.0, 2.0, 6.0):
                px = x + int(kx * u)
                py = y - int(2.1 * u)
                d.ellipse((px - kr, py - kr, px + kr, py + kr), fill=col)
            d.line([(x - int(5.2 * u), y + int(2.6 * u)), (x + int(5.2 * u), y + int(2.6 * u))], fill=col, width=max(2, int(1.7 * u)))
        elif act == 'clean_ram':
            # Sleek 4-point sparkle + mini star
            r_out = int(8.8 * u)
            r_in = int(2.4 * u)
            pts = [
                (x, y - r_out), (x + r_in, y - r_in),
                (x + r_out, y), (x + r_in, y + r_in),
                (x, y + r_out), (x - r_in, y + r_in),
                (x - r_out, y), (x - r_in, y - r_in),
            ]
            d.polygon(pts, outline=col, width=max(2, int(1.65 * u)))
            sx, sy, sr = x + int(6.8 * u), y - int(6.8 * u), int(2.4 * u)
            d.line([(sx, sy - sr), (sx, sy + sr)], fill=col, width=max(2, int(1.5 * u)))
            d.line([(sx - sr, sy), (sx + sr, sy)], fill=col, width=max(2, int(1.5 * u)))
        elif act == 'eco':
            # Smooth anti-aliased crescent moon using alpha mask trick on local RGBA
            ms = int(24 * u)
            mimg = Image.new('RGBA', (ms, ms), (0, 0, 0, 0))
            md = ImageDraw.Draw(mimg, 'RGBA')
            mc = ms // 2
            mr = int(8.2 * u)
            md.ellipse((mc - mr, mc - mr, mc + mr, mc + mr), fill=col)
            cr = int(7.4 * u)
            md.ellipse((mc - cr + int(4.4 * u), mc - cr - int(2.6 * u), mc + cr + int(4.4 * u), mc + cr - int(2.6 * u)), fill=(0, 0, 0, 0))
            img.paste(mimg, (x - mc, y - mc), mimg)
        elif act == 'screenshot':
            # Modern rounded camera with lens ring
            cw, ch = int(9.8 * u), int(6.8 * u)
            d.rounded_rectangle((x - cw, y - int(4.6 * u), x + cw, y + ch), radius=int(2.4 * u), outline=col, width=sw)
            d.line([
                (x - int(4.2 * u), y - int(4.6 * u)),
                (x - int(2.4 * u), y - int(7.8 * u)),
                (x + int(2.4 * u), y - int(7.8 * u)),
                (x + int(4.2 * u), y - int(4.6 * u)),
            ], fill=col, width=sw, joint='curve')
            lr = int(3.5 * u)
            d.ellipse((x - lr, y + int(1.1 * u) - lr, x + lr, y + int(1.1 * u) + lr), outline=col, width=max(2, int(1.7 * u)))
        elif act == 'open_shots':
            # Sleek rounded folder
            fw, fh = int(9.5 * u), int(6.6 * u)
            d.rounded_rectangle((x - fw, y - int(4.2 * u), x + fw, y + fh), radius=int(2.2 * u), outline=col, width=sw)
            d.line([
                (x - fw + int(1.2 * u), y - int(4.2 * u)),
                (x - fw + int(2.4 * u), y - int(7.2 * u)),
                (x - int(1.4 * u), y - int(7.2 * u)),
                (x + int(0.8 * u), y - int(4.2 * u)),
            ], fill=col, width=sw, joint='curve')
        elif act == 'fullscreen':
            # Crisp 4-corner expand/compress fullscreen icon
            d_out = int(7.2 * u)
            arm = int(4.4 * u)
            for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                cx0, cy0 = x + sx * d_out, y + sy * d_out
                d.line([(cx0 - sx * arm, cy0), (cx0, cy0), (cx0, cy0 - sy * arm)], fill=col, width=sw, joint='curve')
        elif act == 'rotate':
            # Crisp circular rotate arrow
            rr = int(7.8 * u)
            d.arc((x - rr, y - rr, x + rr, y + rr), start=35, end=315, fill=col, width=sw)
            ax, ay = x + int(5.8 * u), y - int(5.4 * u)
            d.polygon([
                (ax + int(2.6 * u), ay - int(1.2 * u)),
                (ax + int(1.4 * u), ay + int(4.4 * u)),
                (ax - int(3.6 * u), ay + int(1.4 * u)),
            ], fill=col)
        elif act == 'back':
            # Crisp modern Lucide chevron '<'
            d.line([
                (x + int(3.6 * u), y - int(6.8 * u)),
                (x - int(3.8 * u), y),
                (x + int(3.6 * u), y + int(6.8 * u)),
            ], fill=col, width=max(2, int(2.2 * u)), joint='curve')
        elif act == 'home':
            # Crisp minimalist ring
            hr = int(6.8 * u)
            d.ellipse((x - hr, y - hr, x + hr, y + hr), outline=col, width=max(2, int(2.0 * u)))
        elif act == 'recents':
            # Crisp rounded square
            sr = int(6.2 * u)
            d.rounded_rectangle((x - sr, y - sr, x + sr, y + sr), radius=int(2.4 * u), outline=col, width=max(2, int(2.0 * u)))

    for idx, (act, _label) in enumerate(items):
        y0 = hh + idx * btn_h * S
        y1 = y0 + btn_h * S
        cx = W // 2
        cy = (y0 + y1) // 2

        can_click = ready or act in ('open_shots', 'keymap', 'ontop', 'fullscreen')
        pill_fill = (255, 255, 255, 10)
        pill_border = None
        icon_col = (203, 213, 225, 240) if can_click else (100, 116, 139, 145)

        if act == 'shake' and can_click:
            if shake_on:
                pill_fill = (14, 165, 233, 130)
                pill_border = (125, 211, 252, 245)
                icon_col = (255, 255, 255, 255)
            else:
                pill_fill = (14, 165, 233, 42)
                pill_border = (56, 189, 248, 125)
                icon_col = (125, 211, 252, 255)
        elif act == 'ontop' and ontop_on:
            pill_fill = (245, 158, 11, 88)
            pill_border = (251, 191, 36, 225)
            icon_col = (254, 243, 199, 255)

        if act == 'eco' and eco_on:
            pill_fill = (16, 185, 129, 72)
            pill_border = (52, 211, 153, 185)
            icon_col = (110, 231, 183, 255)
        elif act == 'keymap' and km_active:
            pill_fill = (168, 85, 247, 72)
            pill_border = (192, 132, 252, 185)
            icon_col = (233, 213, 255, 255)
        elif act in busy_set:
            pill_fill = (14, 165, 233, 110)
            pill_border = (125, 211, 252, 220)
            icon_col = (255, 255, 255, 255)

        if act in flash_map:
            f_col, f_bg, f_rim = flash_map[act][0], flash_map[act][1], flash_map[act][2]
            pill_fill = f_bg
            pill_border = f_rim
            icon_col = f_col
        elif hover == act and can_click:
            if act == 'shake':
                pill_fill = (14, 165, 233, 95)
                pill_border = (125, 211, 252, 215)
            elif pill_border is None:
                pill_fill = (56, 189, 248, 56)
                pill_border = (125, 211, 252, 145)
            icon_col = (255, 255, 255, 255)

        bx0, by0, bx1, by1 = pad_x, y0 + pad_y, W - pad_x, y1 - pad_y
        if pill_border:
            d.rounded_rectangle((bx0, by0, bx1, by1), radius=rad, fill=pill_fill, outline=pill_border, width=S)
        elif hover == act or act == 'shake':
            d.rounded_rectangle((bx0, by0, bx1, by1), radius=rad, fill=pill_fill)

        _draw_icon(act, cx, cy, icon_col, off_x=(shake_dx if act == 'shake' else 0))

        # Subtle luminous glass dividers
        if idx in (2, 8):
            div_y = y1 - S // 2
            d.line([(int(9 * S), div_y), (W - int(9 * S), div_y)], fill=(148, 163, 184, 48), width=S)

    return img.resize((w, h), _PIL_RESAMPLE)


class MachineSideDock:
    """Ultra-sharp 4x-supersampled Dark Liquid Glass Quick Controls + Shake dock aligned symmetrically on the left."""

    DOCK_I18N_KEYS = {
        'shake': 'dock_shake',
        'ontop': 'dock_ontop',
        'fullscreen': 'dock_fullscreen',
        'keymap': 'dock_keymap',
        'clean_ram': 'dock_ram',
        'eco': 'dock_eco',
        'screenshot': 'dock_shot',
        'open_shots': 'dock_folder',
        'rotate': 'dock_rotate',
        'back': 'dock_back',
        'home': 'dock_home',
        'recents': 'dock_recents',
    }

    ITEMS = (
        ('shake', 'Bật lắc điện thoại liên tục (Shopee / MoMo)'),
        ('ontop', 'Ghim máy ảo luôn trên cùng (On-Top)'),
        ('fullscreen', 'Toàn màn hình (Alt+Enter / F12)'),
        ('keymap', 'Cài phím chơi game (F11)'),
        ('clean_ram', 'Dọn RAM nhanh'),
        ('eco', 'Treo game (Eco)'),
        ('screenshot', 'Chụp màn hình (Pictures/VietDroid)'),
        ('open_shots', 'Mở thư mục ảnh chụp'),
        ('rotate', 'Xoay màn hình 90°'),
        ('back', 'Quay lại (Back)'),
        ('home', 'Màn hình chính (Home)'),
        ('recents', 'Đa nhiệm (Recents)'),
    )

    def __init__(self, machine, keymap_session, on_action_msg=None, screenshots_dir=None):
        self.machine = machine
        self.keymap_session = keymap_session
        self.on_action_msg = on_action_msg
        self.screenshots_dir = screenshots_dir
        self.stop_event = threading.Event()
        self._attached = False

    def start(self):
        if not IS_WINDOWS or tk is None:
            return
        if self._attached or self.stop_event.is_set():
            return
        self._attached = True
        _OVERLAY_HOST.attach(self)

    def stop(self):
        self.stop_event.set()
        if self._attached:
            self._attached = False
            _OVERLAY_HOST.detach(self)

    def _report(self, text):
        if self.on_action_msg and text:
            with contextlib.suppress(Exception):
                self.on_action_msg(self.machine.index, text)

    def _build_overlay_window(self, root):
        win = tk.Toplevel(root)
        win.withdraw()
        win.overrideredirect(True)
        win.configure(bg='#0A1526')
        with contextlib.suppress(Exception):
            win.attributes('-alpha', 0.95)

        canvas = tk.Canvas(win, bg='#0A1526', highlightthickness=0, bd=0, cursor='hand2')
        canvas.pack(fill='both', expand=True)

        tip = tk.Toplevel(root)
        tip.withdraw()
        tip.overrideredirect(True)
        tip.configure(bg='#38BDF8')
        with contextlib.suppress(Exception):
            tip.attributes('-alpha', 0.96)
        tip_lbl = tk.Label(
            tip,
            text='',
            bg='#0B1628',
            fg='#F8FAFC',
            font=('Segoe UI Semibold', 9),
            padx=10,
            pady=5,
        )
        tip_lbl.pack(padx=1, pady=1)

        # Pure-black Cinema Fullscreen backdrop (placed directly behind Emulator window)
        fs_bg = tk.Toplevel(root)
        fs_bg.withdraw()
        fs_bg.overrideredirect(True)
        fs_bg.configure(bg='#04070D')

        # Unobtrusive top-right floating exit pill while in Fullscreen
        fs_pill = tk.Toplevel(root)
        fs_pill.withdraw()
        fs_pill.overrideredirect(True)
        fs_pill.configure(bg='#2E5A88')
        with contextlib.suppress(Exception):
            fs_pill.attributes('-alpha', 0.90)
        fs_pill_inner = tk.Frame(fs_pill, bg='#0B1628', padx=6, pady=4)
        fs_pill_inner.pack(padx=1, pady=1)
        fs_rot_btn = None
        if not self.machine.is_tv:
            fs_rot_btn = tk.Label(
                fs_pill_inner,
                text='↺',
                bg='#13233C',
                fg='#BAE6FD',
                font=('Segoe UI Semibold', 10),
                padx=8,
                pady=2,
                cursor='hand2',
            )
            fs_rot_btn.pack(side='left', padx=(0, 6))
        fs_exit_btn = tk.Label(
            fs_pill_inner,
            text='✕ Thoát Full (F12)',
            bg='#1D3557',
            fg='#F8FAFC',
            font=('Segoe UI Semibold', 9),
            padx=10,
            pady=3,
            cursor='hand2',
        )
        fs_exit_btn.pack(side='left')

        state = {
            'closed': False,
            'dock_hwnd': 0,
            'tip_hwnd': 0,
            'fs_bg_hwnd': 0,
            'fs_pill_hwnd': 0,
            'fs_bg_geom': None,
            'fs_pill_geom': None,
            'fs_pill_top': None,
            'fs_pill_text': '',
            'is_topmost': None,
            'last_geom': None,
            'dock_w': 48,
            'dock_h': 424,
            'btn_h': 40,
            'header_h': 24,
            'hover': None,
            'shake_step': 0,
            'shake_dx': 0,
            'flash': {},      # act -> (icon_rgba, fill_rgba, rim_rgba, until_monotonic)
            'busy': set(),
            'last_sig': None,
            'last_tb_poll': 0.0,
            'cached_tb': None,
            'photo_ref': None,
            'img_item': None,
        }

        def apply_noactivate_style(top_win, transparent=False, rounded=True):
            if not IS_WINDOWS:
                return 0
            try:
                top_win.update_idletasks()
                wid = _hwnd_int(top_win.winfo_id())
                parent = _hwnd_int(USER32.GetParent(wintypes.HWND(wid))) if wid else 0
                hwnd = parent or wid
                if not hwnd:
                    return 0
                style = USER32.GetWindowLongW(wintypes.HWND(hwnd), GWL_EXSTYLE)
                style = style | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
                if transparent:
                    style = style | WS_EX_LAYERED | WS_EX_TRANSPARENT
                USER32.SetWindowLongW(wintypes.HWND(hwnd), GWL_EXSTYLE, style)
                if rounded:
                    _apply_dwm_glass_frame(hwnd, border_bgr=0x008A5E18)
                return hwnd
            except Exception:
                return 0

        def hide_tip():
            if tip.state() != 'withdrawn':
                tip.withdraw()

        def _t_tip(key, fallback):
            if i18n is not None:
                try:
                    val = i18n.t(key)
                    if val and val != key:
                        return val
                except Exception:
                    pass
            return fallback

        def show_tip(act, label):
            if state['closed'] or win.state() == 'withdrawn':
                hide_tip()
                return
            idx = next((i for i, (a, _) in enumerate(self.ITEMS) if a == act), -1)
            if idx < 0:
                hide_tip()
                return
            if act == 'shake' and getattr(self.machine, 'shaking', False):
                label = _t_tip('tip_q_shaking_on', 'Đang lắc liên tục — Bấm lần nữa để tắt')
            elif act == 'ontop' and getattr(self.machine, 'always_on_top', False):
                label = _t_tip('tip_q_pinned_on', 'Đang ghim trên cùng — Bấm lần nữa để bỏ ghim')
            elif act == 'fullscreen' and getattr(self.machine, 'fullscreen', False):
                label = _t_tip('tip_q_full_on', 'Đang Toàn màn hình — Bấm hoặc nhấn Alt+Enter / F12 để thoát')
            elif act == 'eco' and getattr(self.machine, 'eco_mode', False):
                label = _t_tip('tip_dock_eco_on', 'Đang bật chế độ Treo game Eco — Bấm lần nữa để tắt')
            elif act == 'keymap' and self.keymap_session and (self.keymap_session.editing or (self.keymap_session.manual_enabled and self.keymap_session.profile is not None)):
                label = _t_tip('tip_dock_keymap_on', 'Đang bật phím chơi game — Bấm lần nữa để tắt')
            else:
                k = self.DOCK_I18N_KEYS.get(act)
                if k:
                    label = _t_tip(k, label)
            tip_lbl.configure(text=label)
            tip.update_idletasks()
            tw = tip.winfo_reqwidth()
            th = tip.winfo_reqheight()
            gx, gy, gw, _gh = state['last_geom'] or (0, 0, 48, 424)
            cy = gy + state['header_h'] + idx * state['btn_h'] + (state['btn_h'] - th) // 2
            wl, wt, _wr, wb = _monitor_work_rect(gx, cy)
            tx = gx - tw - 8
            if tx < wl + 4:
                tx = gx + gw + 8
            cy = max(wt + 4, min(wb - th - 4, cy))
            tip.geometry(f'{tw}x{th}+{tx}+{cy}')
            tip.attributes('-topmost', True)
            if tip.state() == 'withdrawn':
                tip.deiconify()
            if not state['tip_hwnd']:
                state['tip_hwnd'] = apply_noactivate_style(tip, transparent=True, rounded=True)

        def flash_item(act, icon_rgba, fill_rgba, rim_rgba, duration=0.95):
            state['flash'][act] = (icon_rgba, fill_rgba, rim_rgba, time.monotonic() + duration)
            redraw(force=True)

        def redraw(force=False):
            if state['closed']:
                return
            now = time.monotonic()
            expired = [k for k, v in state['flash'].items() if now >= v[3]]
            for k in expired:
                state['flash'].pop(k, None)
            km_active = bool(self.keymap_session and (self.keymap_session.editing or (self.keymap_session.manual_enabled and self.keymap_session.profile is not None)))
            eco_on = bool(self.machine.eco_mode)
            shake_on = bool(getattr(self.machine, 'shaking', False))
            ontop_on = bool(getattr(self.machine, 'always_on_top', False))
            ready = bool(self.machine.running and self.machine.booted and not self.machine.busy)
            sig = (
                state['dock_w'], state['dock_h'], state['btn_h'], state['hover'], state['shake_dx'],
                shake_on, ontop_on, eco_on, km_active, ready, tuple(sorted(state['busy'])),
                tuple((k, v[0], v[1]) for k, v in sorted(state['flash'].items())),
            )
            if not force and sig == state['last_sig']:
                return
            state['last_sig'] = sig
            w = state['dock_w']
            h = state['dock_h']
            hh = state['header_h']
            bh = state['btn_h']

            if PIL_AVAILABLE:
                pil_img = _draw_aa_dock_image(
                    w, h, hh, bh, self.ITEMS, state['hover'], state['shake_dx'],
                    shake_on, ontop_on, eco_on, km_active, ready, state['busy'], state['flash'],
                )
                photo = ImageTk.PhotoImage(pil_img)
                state['photo_ref'] = photo
                if state['img_item'] is None:
                    state['img_item'] = canvas.create_image(0, 0, anchor='nw', image=photo)
                else:
                    canvas.itemconfig(state['img_item'], image=photo)
            else:
                canvas.delete('all')
                canvas.create_rectangle(0, 0, w, hh, fill='#0F1F38', outline='')
                canvas.create_text(w / 2, hh / 2, text='VD', fill='#38BDF8', font=('Segoe UI', 8, 'bold'))
                labels = {'shake': '📳', 'ontop': '📌', 'fullscreen': '⛶', 'keymap': '⌨', 'clean_ram': '✦', 'eco': '🌙', 'screenshot': '📷',
                          'open_shots': '📁', 'rotate': '↺', 'back': '◁', 'home': '○', 'recents': '▢'}
                for idx, (act, _lbl) in enumerate(self.ITEMS):
                    y0 = hh + idx * bh
                    cy = y0 + bh / 2
                    fg = '#FFFFFF' if state['hover'] == act else '#CBD5E1'
                    canvas.create_text(w / 2, cy, text=labels.get(act, '•'), fill=fg, font=('Segoe UI', 11))

        def run_shake_wiggle():
            # Smooth 1.4s wiggle synchronized with the 24-frame high-G shake
            offsets = (-3.5, 3.5, -3.5, 3.5, -3, 3, -3, 3, -2.5, 2.5, -2.5, 2.5, -2, 2, -1.5, 1.5, -1, 1, 0)
            step = state['shake_step']
            if state['closed'] or step >= len(offsets):
                state['shake_dx'] = 0
                state['shake_step'] = 0
                redraw(force=True)
                return
            state['shake_dx'] = offsets[step]
            state['shake_step'] = step + 1
            redraw(force=True)
            win.after(68, run_shake_wiggle)

        def trigger_action(act):
            if act == 'open_shots':
                def _open():
                    folder = self.screenshots_dir
                    if folder is None:
                        folder = Path.home() / 'Pictures' / 'VietDroid'
                    with contextlib.suppress(OSError):
                        Path(folder).mkdir(parents=True, exist_ok=True)
                    with contextlib.suppress(OSError):
                        os.startfile(str(folder))
                threading.Thread(target=_open, daemon=True).start()
                flash_item(act, (255, 255, 255, 255), (14, 165, 233, 95), (125, 211, 252, 210), 0.45)
                return

            if act == 'fullscreen':
                if self.machine.running and not self.machine.busy:
                    try:
                        _fs, msg = self.machine.toggle_fullscreen()
                        self._report(msg)
                        redraw(force=True)
                    except Exception as exc:
                        self._report(f'Lỗi toàn màn hình: {exc}')
                        flash_item(act, (254, 202, 202, 255), (239, 68, 68, 95), (248, 113, 113, 220), 0.9)
                return

            if act == 'ontop':
                if self.machine.running and not self.machine.busy:
                    try:
                        pinned, msg = self.machine.toggle_always_on_top()
                        self._report(msg)
                        if pinned:
                            flash_item(act, (254, 243, 199, 255), (245, 158, 11, 115), (251, 191, 36, 235), 0.45)
                        else:
                            flash_item(act, (203, 213, 225, 255), (148, 163, 184, 65), (148, 163, 184, 160), 0.35)
                        redraw(force=True)
                    except Exception as exc:
                        self._report(f'Lỗi ghim trên cùng: {exc}')
                        flash_item(act, (254, 202, 202, 255), (239, 68, 68, 95), (248, 113, 113, 220), 0.9)
                return

            if act == 'keymap':
                if self.keymap_session and self.machine.running:
                    ok, msg = self.keymap_session.toggle_editor()
                    self._report(msg)
                    if ok:
                        flash_item(act, (233, 213, 255, 255), (168, 85, 247, 90), (192, 132, 252, 210), 0.5)
                    else:
                        flash_item(act, (254, 202, 202, 255), (239, 68, 68, 90), (248, 113, 113, 210), 0.9)
                    redraw(force=True)
                return

            if not self.machine.running or not self.machine.booted or self.machine.busy:
                self._report('Chờ máy ảo khởi động xong để sử dụng nút điều khiển nhanh.')
                return

            if act == 'shake':
                def _toggle_shake():
                    try:
                        active, msg = self.machine.toggle_shaking()
                        self._report(msg)
                        if not active:
                            with contextlib.suppress(Exception):
                                win.after(0, lambda: flash_item('shake', (203, 213, 225, 255), (148, 163, 184, 65), (148, 163, 184, 160), 0.35))
                        with contextlib.suppress(Exception):
                            win.after(0, lambda: redraw(force=True))
                    except Exception as exc:
                        self._report(f'Lỗi lắc điện thoại: {exc}')
                        with contextlib.suppress(Exception):
                            win.after(0, lambda: flash_item('shake', (254, 202, 202, 255), (239, 68, 68, 95), (248, 113, 113, 220), 1.1))
                threading.Thread(target=_toggle_shake, daemon=True).start()
                return

            if act in state['busy']:
                return
            state['busy'].add(act)
            redraw(force=True)

            def _worker():
                ok = True
                msg = ''
                try:
                    if act == 'clean_ram':
                        ok, msg = self.machine.clean_ram()
                    elif act == 'eco':
                        ok, msg = self.machine.set_eco_mode(not self.machine.eco_mode)
                    elif act == 'screenshot':
                        out_path = self.machine.capture_screenshot()
                        msg = f'Đã lưu ảnh chụp: {out_path.name} (Pictures/VietDroid)'
                    elif act == 'rotate':
                        self.machine.rotate_display()
                        msg = 'Đã xoay màn hình 90°.'
                    elif act in ('back', 'home', 'recents'):
                        self.machine.send_quick_key(act)
                except Exception as exc:
                    ok = False
                    msg = f'Lỗi thao tác: {exc}'
                finally:
                    def _finish():
                        state['busy'].discard(act)
                        if not state['closed']:
                            if ok:
                                if act in ('clean_ram', 'screenshot'):
                                    flash_item(act, (110, 231, 183, 255), (16, 185, 129, 95), (52, 211, 153, 220), 0.9)
                                else:
                                    flash_item(act, (255, 255, 255, 255), (14, 165, 233, 95), (125, 211, 252, 210), 0.35)
                            else:
                                flash_item(act, (254, 202, 202, 255), (239, 68, 68, 95), (248, 113, 113, 220), 1.1)
                            redraw(force=True)
                    with contextlib.suppress(Exception):
                        win.after(0, _finish)
                    if msg:
                        self._report(msg)

            threading.Thread(target=_worker, daemon=True).start()

        def hit_action(y):
            idx = int((y - state['header_h']) // state['btn_h'])
            if 0 <= idx < len(self.ITEMS):
                return self.ITEMS[idx]
            return None

        def on_motion(event):
            hit = hit_action(event.y)
            act = hit[0] if hit else None
            if act != state['hover']:
                state['hover'] = act
                redraw(force=True)
                if hit:
                    show_tip(hit[0], hit[1])
                else:
                    hide_tip()

        def on_leave(_event):
            if state['hover'] is not None:
                state['hover'] = None
                redraw(force=True)
            hide_tip()

        def on_click(event):
            hit = hit_action(event.y)
            if hit:
                trigger_action(hit[0])

        def on_fs_exit(_evt=None):
            if state['closed']:
                return
            try:
                _fs, msg = self.machine.set_fullscreen(False)
                self._report(msg)
            except Exception as exc:
                self._report(f'Lỗi thoát toàn màn hình: {exc}')

        def on_fs_rotate(_evt=None):
            if state['closed']:
                return
            trigger_action('rotate')

        fs_exit_btn.bind('<Button-1>', on_fs_exit)
        fs_bg.bind('<Double-Button-1>', on_fs_exit)
        if fs_rot_btn is not None:
            fs_rot_btn.bind('<Button-1>', on_fs_rotate)

        def hide_fs_overlays():
            if fs_bg.state() != 'withdrawn':
                fs_bg.withdraw()
            if fs_pill.state() != 'withdrawn':
                fs_pill.withdraw()
            state['fs_bg_geom'] = None
            state['fs_pill_geom'] = None
            state['fs_pill_top'] = None

        canvas.bind('<Motion>', on_motion)
        canvas.bind('<Leave>', on_leave)
        canvas.bind('<Button-1>', on_click)

        def cleanup():
            if not state['closed']:
                state['closed'] = True
                self._attached = False
                state['photo_ref'] = None
                with contextlib.suppress(Exception):
                    fs_pill.destroy()
                with contextlib.suppress(Exception):
                    fs_bg.destroy()
                with contextlib.suppress(Exception):
                    tip.destroy()
                with contextlib.suppress(Exception):
                    win.destroy()

        def tick():
            if state['closed'] or self.stop_event.is_set() or not self.machine.running:
                cleanup()
                return
            try:
                hwnd = self.machine.window_handle()
                main_int = _hwnd_int(hwnd)
                mrect = _emulator_window_rect(main_int) if main_int else None
                if not mrect:
                    hide_tip()
                    hide_fs_overlays()
                    if win.state() != 'withdrawn':
                        win.withdraw()
                    win.after(120, tick)
                    return

                is_fs = bool(getattr(self.machine, 'fullscreen', False))
                if is_fs:
                    hide_tip()
                    if win.state() != 'withdrawn':
                        win.withdraw()
                    with contextlib.suppress(Exception):
                        self.machine.sync_fullscreen_layout()
                    mon_rect = getattr(self.machine, '_fullscreen_monitor', None)
                    if not mon_rect:
                        wl, wt, wr, wb = _monitor_work_rect(mrect[0], mrect[1])
                        mon_rect = (wl, wt, max(640, wr - wl), max(480, wb - wt))
                    mx, my, mw, mh = mon_rect
                    if not state['fs_bg_hwnd']:
                        state['fs_bg_hwnd'] = apply_noactivate_style(fs_bg, transparent=False, rounded=False)
                    if state['fs_bg_geom'] != mon_rect:
                        fs_bg.geometry(f'{mw}x{mh}+{mx}+{my}')
                        state['fs_bg_geom'] = mon_rect
                    if fs_bg.state() == 'withdrawn':
                        fs_bg.deiconify()
                        if not state['fs_bg_hwnd']:
                            state['fs_bg_hwnd'] = apply_noactivate_style(fs_bg, transparent=False, rounded=False)
                    if state['fs_bg_hwnd'] and main_int:
                        with contextlib.suppress(Exception):
                            USER32.SetWindowPos(
                                wintypes.HWND(state['fs_bg_hwnd']),
                                wintypes.HWND(main_int),
                                mx, my, mw, mh,
                                SWP_NOACTIVATE | 0x0040,  # SWP_SHOWWINDOW
                            )

                    exit_label = f"✕ {_t_tip('btn_fullscreen_exit', 'Thoát Full')} (F12)"
                    if state['fs_pill_text'] != exit_label:
                        fs_exit_btn.configure(text=exit_label)
                        state['fs_pill_text'] = exit_label
                        state['fs_pill_geom'] = None
                    fs_pill.update_idletasks()
                    pw = max(140, fs_pill.winfo_reqwidth())
                    ph = max(28, fs_pill.winfo_reqheight())
                    px = mx + mw - pw - 16
                    py = my + 14
                    pgeom = (px, py, pw, ph)
                    if not state['fs_pill_hwnd']:
                        state['fs_pill_hwnd'] = apply_noactivate_style(fs_pill, transparent=False, rounded=True)
                    if state['fs_pill_geom'] != pgeom:
                        fs_pill.geometry(f'{pw}x{ph}+{px}+{py}')
                        state['fs_pill_geom'] = pgeom
                    if fs_pill.state() == 'withdrawn':
                        fs_pill.deiconify()
                        if not state['fs_pill_hwnd']:
                            state['fs_pill_hwnd'] = apply_noactivate_style(fs_pill, transparent=False, rounded=True)
                    fg = _hwnd_int(USER32.GetForegroundWindow()) if IS_WINDOWS else 0
                    want_top = bool(getattr(self.machine, 'always_on_top', False)) or (
                        fg in (main_int, state['fs_bg_hwnd'], state['fs_pill_hwnd']) and fg != 0
                    )
                    if state['fs_pill_top'] != want_top:
                        fs_pill.attributes('-topmost', want_top)
                        state['fs_pill_top'] = want_top
                    if not want_top and state['fs_pill_hwnd'] and main_int:
                        _place_above_in_zorder(state['fs_pill_hwnd'], main_int)
                    win.after(90, tick)
                    return

                hide_fs_overlays()
                if self.machine.is_tv:
                    hide_tip()
                    if win.state() != 'withdrawn':
                        win.withdraw()
                    win.after(140, tick)
                    return

                now = time.monotonic()
                if (now - state['last_tb_poll']) >= 0.45 or state['cached_tb'] is None:
                    state['last_tb_poll'] = now
                    state['cached_tb'] = _find_emulator_toolbar_rect(main_int, mrect)
                tb = state['cached_tb']

                ml, mt, _mr, _mb = mrect
                if tb:
                    dock_w = max(44, min(68, int(tb[2] - tb[0])))
                    dock_top = int(tb[1])
                    tb_int = int(tb[4])
                else:
                    dock_w = 48
                    dock_top = mt + 32
                    tb_int = 0

                btn_h = max(36, min(46, int(round(dock_w * 0.84))))
                header_h = max(24, int(round(dock_w * 0.50)))
                dock_h = header_h + len(self.ITEMS) * btn_h + 4
                wl, wt, _wr, wb = _monitor_work_rect(ml, dock_top)
                dock_x = ml - dock_w - 6
                if dock_x < wl + 2:
                    dock_x = wl + 2
                if dock_top + dock_h > wb:
                    dock_top = max(wt + 2, wb - dock_h)

                geom = (dock_x, dock_top, dock_w, dock_h)
                state['dock_w'] = dock_w
                state['dock_h'] = dock_h
                state['btn_h'] = btn_h
                state['header_h'] = header_h

                if not state['dock_hwnd']:
                    state['dock_hwnd'] = apply_noactivate_style(win, transparent=False, rounded=True)
                if state['last_geom'] != geom:
                    win.geometry(f'{dock_w}x{dock_h}+{dock_x}+{dock_top}')
                    state['last_geom'] = geom
                    if state['hover'] is not None:
                        hide_tip()
                if win.state() == 'withdrawn':
                    win.deiconify()
                    if not state['dock_hwnd']:
                        state['dock_hwnd'] = apply_noactivate_style(win, transparent=False, rounded=True)

                fg = _hwnd_int(USER32.GetForegroundWindow()) if IS_WINDOWS else 0
                pinned_top = bool(getattr(self.machine, 'always_on_top', False))
                want_top = pinned_top or (fg in (main_int, tb_int, state['dock_hwnd']) and fg != 0)
                if state['is_topmost'] != want_top:
                    win.attributes('-topmost', want_top)
                    state['is_topmost'] = want_top
                if not want_top and state['dock_hwnd'] and main_int:
                    _place_above_in_zorder(state['dock_hwnd'], main_int)

                if getattr(self.machine, 'shaking', False):
                    wiggle = (-3.2, 3.2, -2.6, 2.6)
                    state['shake_dx'] = wiggle[state['shake_step'] % len(wiggle)]
                    state['shake_step'] += 1
                elif state['shake_dx'] != 0:
                    state['shake_dx'] = 0
                    state['shake_step'] = 0

                redraw(force=False)
            except Exception:
                pass
            win.after(60, tick)

        win.after(60, tick)
        return cleanup


class KeymapManager:
    """Registry holding one KeymapSession + symmetric Left Quick Dock per running Android machine."""

    def __init__(self, data_dir, on_action_msg=None, screenshots_dir=None):
        self.store = KeymapStore(data_dir)
        self.on_action_msg = on_action_msg
        self.screenshots_dir = screenshots_dir
        self.sessions = {}
        self.docks = {}
        self.lock = threading.Lock()

    def ensure_session(self, machine):
        with self.lock:
            sess = self.sessions.get(machine.index)
            if sess is None or sess.stop_event.is_set():
                sess = MachineKeymapSession(machine, self.store, on_action_msg=self.on_action_msg)
                self.sessions[machine.index] = sess
            dock = self.docks.get(machine.index)
            if (dock is None or dock.stop_event.is_set()) and IS_WINDOWS:
                dock = MachineSideDock(
                    machine,
                    sess,
                    on_action_msg=self.on_action_msg,
                    screenshots_dir=self.screenshots_dir,
                )
                self.docks[machine.index] = dock
                dock.start()
            return sess

    def open_editor(self, machine):
        sess = self.ensure_session(machine)
        return sess.open_editor()

    def toggle_editor(self, machine):
        sess = self.ensure_session(machine)
        return sess.toggle_editor()

    def get_summary(self, machine):
        with self.lock:
            sess = self.sessions.get(machine.index)
            if sess is None:
                return {'active': False, 'editing': False, 'package': '', 'has_profile': False, 'saved_count': len(self.store.list_saved_packages()), 'show_badges': True}
            return sess.get_summary()

    def stop_machine(self, index):
        with self.lock:
            sess = self.sessions.pop(index, None)
            dock = self.docks.pop(index, None)
        if dock is not None:
            dock.stop()
        if sess is not None:
            sess.stop()

    def stop_all(self):
        with self.lock:
            all_sess = list(self.sessions.values())
            all_docks = list(self.docks.values())
            self.sessions.clear()
            self.docks.clear()
        for dock in all_docks:
            dock.stop()
        for sess in all_sess:
            sess.stop()
        _OVERLAY_HOST.shutdown()
