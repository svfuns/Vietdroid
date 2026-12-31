"""
VietDroid Multi-Device Synchronizer (Multi-Sync) & Macro Recorder
- Persistent ADB shell input pipes (low-latency ~10-25ms, zero process spawn per tap)
- Per-device worker queues (a slow VM never stalls other synced VMs)
- Aspect-ratio & orientation validator before starting sync
- Win32 low-level non-blocking mirror hook on Master emulator window
- Background Macro Recorder & Multi-Device Replay (never steals PC mouse!)
"""

import ctypes
from ctypes import wintypes
import json
import os
import queue
import random
import re
import subprocess
import threading
import time
from pathlib import Path

IS_WINDOWS = os.name == 'nt'
CREATE_NO_WINDOW = 0x08000000 if IS_WINDOWS else 0

if IS_WINDOWS:
    USER32 = ctypes.windll.user32
    KERNEL32 = ctypes.windll.kernel32
    WH_MOUSE_LL = 14
    WH_KEYBOARD_LL = 13
    WM_LBUTTONDOWN = 0x0201
    WM_LBUTTONUP = 0x0202
    WM_MOUSEMOVE = 0x0200
    WM_MOUSEWHEEL = 0x020A
    WM_KEYDOWN = 0x0100
    WM_SYSKEYDOWN = 0x0104
    WM_QUIT = 0x0012

    class _POINT(ctypes.Structure):
        _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long)]

    class _RECT(ctypes.Structure):
        _fields_ = [('left', ctypes.c_long), ('top', ctypes.c_long), ('right', ctypes.c_long), ('bottom', ctypes.c_long)]

    class _MSLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [
            ('pt', _POINT),
            ('mouseData', wintypes.DWORD),
            ('flags', wintypes.DWORD),
            ('time', wintypes.DWORD),
            ('dwExtraInfo', ctypes.c_size_t),
        ]

    class _KBDLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [
            ('vkCode', wintypes.DWORD),
            ('scanCode', wintypes.DWORD),
            ('flags', wintypes.DWORD),
            ('time', wintypes.DWORD),
            ('dwExtraInfo', ctypes.c_size_t),
        ]

    _LRESULT = ctypes.c_ssize_t
    _HOOKPROC = ctypes.WINFUNCTYPE(_LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
    USER32.SetWindowsHookExW.argtypes = [ctypes.c_int, _HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
    USER32.SetWindowsHookExW.restype = wintypes.HHOOK
    USER32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    USER32.CallNextHookEx.restype = _LRESULT
    USER32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
    USER32.UnhookWindowsHookEx.restype = wintypes.BOOL


# Map common Windows VK codes to Android keycodes for synchronized typing & navigation
_VK_TO_ANDROID_KEY = {
    0x08: 67,   # Backspace -> KEYCODE_DEL
    0x0D: 66,   # Enter -> KEYCODE_ENTER
    0x1B: 4,    # Escape -> KEYCODE_BACK
    0x20: 62,   # Space -> KEYCODE_SPACE
    0x25: 21,   # Left -> DPAD_LEFT
    0x26: 19,   # Up -> DPAD_UP
    0x27: 22,   # Right -> DPAD_RIGHT
    0x28: 20,   # Down -> DPAD_DOWN
    0x2E: 112,  # Delete -> KEYCODE_FORWARD_DEL
    0x09: 61,   # Tab -> KEYCODE_TAB
}
for _i in range(10):
    _VK_TO_ANDROID_KEY[0x30 + _i] = 7 + _i   # '0'-'9' -> KEYCODE_0..9
for _i in range(26):
    _VK_TO_ANDROID_KEY[0x41 + _i] = 29 + _i  # 'A'-'Z' -> KEYCODE_A..Z


def _hwnd_int(hwnd):
    if hwnd is None:
        return 0
    return int(getattr(hwnd, 'value', hwnd) or 0)


def _client_screen_rect(hwnd):
    """Return (left, top, width, height) in screen coordinates of the HWND client area."""
    if not IS_WINDOWS or not hwnd:
        return None
    h = wintypes.HWND(_hwnd_int(hwnd))
    if not USER32.IsWindow(h) or not USER32.IsWindowVisible(h):
        return None
    rc = _RECT()
    if not USER32.GetClientRect(h, ctypes.byref(rc)):
        return None
    w = int(rc.right - rc.left)
    h_px = int(rc.bottom - rc.top)
    if w < 40 or h_px < 40:
        return None
    pt = _POINT(0, 0)
    if not USER32.ClientToScreen(h, ctypes.byref(pt)):
        return None
    return int(pt.x), int(pt.y), w, h_px


def check_sync_compatibility(master_info, slave_infos, tolerance=0.05):
    """
    Validate screen aspect ratio & orientation between master and slave VMs.
    Each info dict: {'id', 'name', 'width', 'height', 'landscape': bool}
    Returns {'ok': bool, 'matched_ids': [...], 'mismatches': [...]}.
    """
    mw = max(1, int(master_info.get('width') or 1080))
    mh = max(1, int(master_info.get('height') or 1920))
    m_land = bool(master_info.get('landscape', mw > mh))
    if m_land and mw < mh:
        mw, mh = mh, mw
    elif not m_land and mw > mh:
        mw, mh = mh, mw
    m_ratio = mw / float(mh)

    matched_ids = []
    mismatches = []
    for s in slave_infos:
        sid = s.get('id')
        sw = max(1, int(s.get('width') or 1080))
        sh = max(1, int(s.get('height') or 1920))
        s_land = bool(s.get('landscape', sw > sh))
        if s_land and sw < sh:
            sw, sh = sh, sw
        elif not s_land and sw > sh:
            sw, sh = sh, sw
        s_ratio = sw / float(sh)
        diff = abs(s_ratio - m_ratio) / max(m_ratio, 0.01)
        if s_land != m_land:
            mismatches.append({
                'id': sid,
                'name': s.get('name') or str(sid),
                'reason': 'orientation',
                'master_orient': 'landscape' if m_land else 'portrait',
                'slave_orient': 'landscape' if s_land else 'portrait',
                'master_ratio': f'{mw}x{mh} ({m_ratio:.2f})',
                'slave_ratio': f'{sw}x{sh} ({s_ratio:.2f})',
                'diff_pct': round(diff * 100, 1),
            })
        elif diff > tolerance:
            mismatches.append({
                'id': sid,
                'name': s.get('name') or str(sid),
                'reason': 'aspect_ratio',
                'master_orient': 'landscape' if m_land else 'portrait',
                'slave_orient': 'landscape' if s_land else 'portrait',
                'master_ratio': f'{mw}x{mh} ({m_ratio:.2f})',
                'slave_ratio': f'{sw}x{sh} ({s_ratio:.2f})',
                'diff_pct': round(diff * 100, 1),
            })
        else:
            matched_ids.append(sid)
    return {
        'ok': len(mismatches) == 0,
        'master_ratio': f'{mw}x{mh} ({m_ratio:.2f})',
        'master_orient': 'landscape' if m_land else 'portrait',
        'matched_ids': matched_ids,
        'mismatches': mismatches,
    }


class PersistentAdbInput:
    """Keeps a persistent `adb -s <serial> shell` pipe open for ultra-low-latency input."""

    def __init__(self, adb_path, serial, width, height):
        self.adb_path = str(adb_path)
        self.serial = str(serial)
        self.width = max(1, int(width or 1080))
        self.height = max(1, int(height or 1920))
        self._proc = None
        self._queue = queue.Queue(maxsize=256)
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._worker, name=f'vd-sync-{serial}', daemon=True)
        self._thread.start()

    def _ensure_proc(self):
        if self._proc is not None and self._proc.poll() is None:
            return True
        self._close_proc()
        try:
            kwargs = {
                'stdin': subprocess.PIPE,
                'stdout': subprocess.DEVNULL,
                'stderr': subprocess.DEVNULL,
            }
            if IS_WINDOWS:
                kwargs['creationflags'] = CREATE_NO_WINDOW
            self._proc = subprocess.Popen([self.adb_path, '-s', self.serial, 'shell'], **kwargs)
            return True
        except OSError:
            self._proc = None
            return False

    def _close_proc(self):
        proc = self._proc
        self._proc = None
        if proc is not None:
            try:
                if proc.stdin:
                    proc.stdin.close()
            except Exception:
                pass
            try:
                proc.terminate()
            except Exception:
                pass

    def _worker(self):
        while not self._stop.is_set():
            try:
                delay_s, cmd = self._queue.get(timeout=0.35)
            except queue.Empty:
                continue
            if self._stop.is_set():
                break
            if delay_s > 0:
                time.sleep(delay_s)
            if self._stop.is_set():
                break
            with self._lock:
                if self._ensure_proc() and self._proc and self._proc.stdin:
                    try:
                        self._proc.stdin.write((cmd + '\n').encode('utf-8'))
                        self._proc.stdin.flush()
                    except OSError:
                        self._close_proc()

    def send_cmd(self, cmd, delay_ms=0):
        if self._stop.is_set():
            return
        try:
            self._queue.put_nowait((max(0, delay_ms) / 1000.0, cmd))
        except queue.Full:
            # Drop stale move event rather than piling up lag
            pass

    def _to_px(self, rx, ry, jitter_px=0):
        x = int(round(max(0.0, min(1.0, float(rx))) * self.width))
        y = int(round(max(0.0, min(1.0, float(ry))) * self.height))
        if jitter_px > 0:
            x = max(1, min(self.width - 1, x + random.randint(-jitter_px, jitter_px)))
            y = max(1, min(self.height - 1, y + random.randint(-jitter_px, jitter_px)))
        return x, y

    def motion(self, action, rx, ry, delay_ms=0, jitter_px=0):
        x, y = self._to_px(rx, ry, jitter_px=jitter_px)
        self.send_cmd(f'input motionevent {action} {x} {y}', delay_ms=delay_ms)

    def tap(self, rx, ry, delay_ms=0, jitter_px=0):
        x, y = self._to_px(rx, ry, jitter_px=jitter_px)
        self.send_cmd(f'input tap {x} {y}', delay_ms=delay_ms)

    def swipe(self, rx1, ry1, rx2, ry2, duration_ms=180, delay_ms=0, jitter_px=0):
        x1, y1 = self._to_px(rx1, ry1, jitter_px=jitter_px)
        x2, y2 = self._to_px(rx2, ry2, jitter_px=jitter_px)
        dur = max(40, min(3000, int(duration_ms)))
        self.send_cmd(f'input swipe {x1} {y1} {x2} {y2} {dur}', delay_ms=delay_ms)

    def keyevent(self, keycode, delay_ms=0):
        self.send_cmd(f'input keyevent {int(keycode)}', delay_ms=delay_ms)

    def close(self):
        self._stop.set()
        with self._lock:
            self._close_proc()


class MultiSyncController:
    """Mirrors real-time touch/drag/scroll/keyboard events from Master VM to Slave VMs."""

    def __init__(self):
        self._lock = threading.RLock()
        self.active = False
        self.master_id = None
        self.master_hwnd = 0
        self.slave_ids = []
        self.random_delay_ms = 0
        self.random_jitter_px = 0
        self._pipes = {}  # machine_id -> PersistentAdbInput
        self._hook_thread = None
        self._hook_tid = 0
        self._dragging = False
        self._last_move_ts = 0.0
        self._on_macro_event = None  # optional hook callback

    def status(self):
        with self._lock:
            return {
                'active': self.active,
                'master_id': self.master_id,
                'slave_ids': list(self.slave_ids),
                'random_delay_ms': self.random_delay_ms,
                'random_jitter_px': self.random_jitter_px,
            }

    def start(self, master_id, master_hwnd, adb_path, slaves, random_delay_ms=0, random_jitter_px=0):
        """
        slaves: list of dicts {'id', 'serial', 'width', 'height'}
        """
        self.stop()
        if not IS_WINDOWS:
            raise RuntimeError('Multi-Sync currently requires Windows.')
        if not master_hwnd:
            raise RuntimeError('Master emulator window not found.')
        if not slaves:
            raise RuntimeError('No slave devices selected.')
        with self._lock:
            self.master_id = master_id
            self.master_hwnd = _hwnd_int(master_hwnd)
            self.slave_ids = [s['id'] for s in slaves]
            self.random_delay_ms = max(0, min(1500, int(random_delay_ms or 0)))
            self.random_jitter_px = max(0, min(20, int(random_jitter_px or 0)))
            self._pipes = {
                s['id']: PersistentAdbInput(adb_path, s['serial'], s['width'], s['height'])
                for s in slaves
            }
            self.active = True
            self._dragging = False
            self._hook_thread = threading.Thread(target=self._run_hook_loop, name='vd-multisync-hook', daemon=True)
            self._hook_thread.start()
        return self.status()

    def stop(self):
        with self._lock:
            was_active = self.active
            self.active = False
            tid = self._hook_tid
            self._hook_tid = 0
            pipes = list(self._pipes.values())
            self._pipes.clear()
            self.master_id = None
            self.master_hwnd = 0
            self.slave_ids = []
            self._dragging = False
        if IS_WINDOWS and tid:
            try:
                USER32.PostThreadMessageW(tid, WM_QUIT, 0, 0)
            except Exception:
                pass
        for p in pipes:
            p.close()
        return was_active

    def broadcast_keyevent(self, keycode):
        with self._lock:
            if not self.active:
                return
            pipes = list(self._pipes.values())
            max_d = self.random_delay_ms
        for p in pipes:
            d = random.randint(0, max_d) if max_d > 0 else 0
            p.keyevent(keycode, delay_ms=d)

    def _broadcast_motion(self, action, rx, ry):
        with self._lock:
            if not self.active:
                return
            pipes = list(self._pipes.values())
            max_d = self.random_delay_ms
            jit = self.random_jitter_px
        for p in pipes:
            d = random.randint(0, max_d) if max_d > 0 else 0
            p.motion(action, rx, ry, delay_ms=d, jitter_px=jit)

    def _broadcast_swipe(self, rx1, ry1, rx2, ry2, duration_ms=160):
        with self._lock:
            if not self.active:
                return
            pipes = list(self._pipes.values())
            max_d = self.random_delay_ms
            jit = self.random_jitter_px
        for p in pipes:
            d = random.randint(0, max_d) if max_d > 0 else 0
            p.swipe(rx1, ry1, rx2, ry2, duration_ms=duration_ms, delay_ms=d, jitter_px=jit)

    def _is_master_foreground(self):
        fg = _hwnd_int(USER32.GetForegroundWindow())
        return fg != 0 and fg == self.master_hwnd

    def _run_hook_loop(self):
        self._hook_tid = int(KERNEL32.GetCurrentThreadId())

        def mouse_cb(nCode, wParam, lParam):
            try:
                if nCode >= 0 and self.active and self._is_master_foreground():
                    info = ctypes.cast(lParam, ctypes.POINTER(_MSLLHOOKSTRUCT)).contents
                    rect = _client_screen_rect(self.master_hwnd)
                    if rect:
                        left, top, w, h = rect
                        px, py = int(info.pt.x), int(info.pt.y)
                        inside = (left <= px <= left + w) and (top <= py <= top + h)
                        rx = max(0.0, min(1.0, (px - left) / float(w)))
                        ry = max(0.0, min(1.0, (py - top) / float(h)))
                        if wParam == WM_LBUTTONDOWN and inside:
                            self._dragging = True
                            self._last_move_ts = time.monotonic()
                            self._broadcast_motion('DOWN', rx, ry)
                        elif wParam == WM_MOUSEMOVE and self._dragging:
                            now = time.monotonic()
                            if now - self._last_move_ts >= 0.028:
                                self._last_move_ts = now
                                self._broadcast_motion('MOVE', rx, ry)
                        elif wParam == WM_LBUTTONUP and self._dragging:
                            self._dragging = False
                            self._broadcast_motion('UP', rx, ry)
                        elif wParam == WM_MOUSEWHEEL and inside:
                            delta = ctypes.c_short((info.mouseData >> 16) & 0xFFFF).value
                            dy = 0.22 if delta > 0 else -0.22
                            self._broadcast_swipe(rx, ry, rx, max(0.05, min(0.95, ry + dy)), duration_ms=140)
            except Exception:
                pass
            return USER32.CallNextHookEx(None, nCode, wParam, lParam)

        def kbd_cb(nCode, wParam, lParam):
            try:
                if nCode >= 0 and self.active and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN) and self._is_master_foreground():
                    info = ctypes.cast(lParam, ctypes.POINTER(_KBDLLHOOKSTRUCT)).contents
                    kc = _VK_TO_ANDROID_KEY.get(int(info.vkCode))
                    if kc is not None:
                        self.broadcast_keyevent(kc)
            except Exception:
                pass
            return USER32.CallNextHookEx(None, nCode, wParam, lParam)

        m_proc = _HOOKPROC(mouse_cb)
        k_proc = _HOOKPROC(kbd_cb)
        h_mouse = USER32.SetWindowsHookExW(WH_MOUSE_LL, m_proc, None, 0)
        h_kbd = USER32.SetWindowsHookExW(WH_KEYBOARD_LL, k_proc, None, 0)
        msg = wintypes.MSG()
        try:
            while self.active and USER32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                USER32.TranslateMessage(ctypes.byref(msg))
                USER32.DispatchMessageW(ctypes.byref(msg))
        finally:
            if h_mouse:
                USER32.UnhookWindowsHookEx(h_mouse)
            if h_kbd:
                USER32.UnhookWindowsHookEx(h_kbd)
            self._hook_tid = 0


class MacroManager:
    """Records & replays normalized (%) Android input macros in background across 1 or N devices."""

    def __init__(self, macros_dir):
        self.macros_dir = Path(macros_dir)
        self.macros_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.recording = False
        self.record_machine_id = None
        self.record_hwnd = 0
        self._record_events = []
        self._record_start_ts = 0.0
        self._record_down = None  # (rx, ry, ts)
        self._rec_tid = 0

        self.playing = False
        self.playing_name = ''
        self.playing_targets = []
        self._play_stop = threading.Event()

    def _safe_slug(self, name):
        clean = re.sub(r'[^0-9A-Za-z_\-\u00C0-\u1EF9 ]+', '', str(name or '').strip())
        clean = re.sub(r'\s+', '_', clean).strip('_')
        return clean[:48] or f'macro_{int(time.time())}'

    def list_macros(self):
        items = []
        for p in sorted(self.macros_dir.glob('*.json'), key=lambda f: f.stat().st_mtime, reverse=True):
            try:
                data = json.loads(p.read_text(encoding='utf-8'))
                items.append({
                    'id': p.stem,
                    'name': data.get('name') or p.stem,
                    'events_count': len(data.get('events', [])),
                    'duration_s': round(float(data.get('duration_s', 0.0)), 1),
                    'created': data.get('created', ''),
                })
            except Exception:
                continue
        return items

    def status(self):
        with self._lock:
            return {
                'recording': self.recording,
                'record_machine_id': self.record_machine_id,
                'recorded_events': len(self._record_events),
                'playing': self.playing,
                'playing_name': self.playing_name,
                'playing_targets': list(self.playing_targets),
                'macros': self.list_macros(),
            }

    def start_recording(self, machine_id, hwnd):
        if not IS_WINDOWS:
            raise RuntimeError('Macro recording requires Windows.')
        if not hwnd:
            raise RuntimeError('Emulator window not found.')
        self.stop_recording(save_name=None)
        with self._lock:
            self.recording = True
            self.record_machine_id = machine_id
            self.record_hwnd = _hwnd_int(hwnd)
            self._record_events = []
            self._record_start_ts = time.monotonic()
            self._record_down = None
            t = threading.Thread(target=self._record_loop, name='vd-macro-rec', daemon=True)
            t.start()
        return self.status()

    def stop_recording(self, save_name=None):
        with self._lock:
            was_rec = self.recording
            self.recording = False
            tid = self._rec_tid
            self._rec_tid = 0
            events = list(self._record_events)
            dur = max(0.0, time.monotonic() - self._record_start_ts) if was_rec else 0.0
            self._record_events = []
            self.record_machine_id = None
            self.record_hwnd = 0
        if IS_WINDOWS and tid:
            try:
                USER32.PostThreadMessageW(tid, WM_QUIT, 0, 0)
            except Exception:
                pass
        saved_id = None
        if was_rec and save_name and events:
            slug = self._safe_slug(save_name)
            payload = {
                'name': str(save_name).strip(),
                'duration_s': round(dur, 2),
                'created': time.strftime('%Y-%m-%d %H:%M:%S'),
                'events': events,
            }
            (self.macros_dir / f'{slug}.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
            saved_id = slug
        return saved_id, len(events)

    def delete_macro(self, macro_id):
        p = self.macros_dir / f'{Path(str(macro_id)).name}.json'
        if p.is_file():
            p.unlink()
            return True
        return False

    def _record_loop(self):
        self._rec_tid = int(KERNEL32.GetCurrentThreadId())

        def mouse_cb(nCode, wParam, lParam):
            try:
                if nCode >= 0 and self.recording:
                    fg = _hwnd_int(USER32.GetForegroundWindow())
                    if fg == self.record_hwnd:
                        info = ctypes.cast(lParam, ctypes.POINTER(_MSLLHOOKSTRUCT)).contents
                        rect = _client_screen_rect(self.record_hwnd)
                        if rect:
                            left, top, w, h = rect
                            px, py = int(info.pt.x), int(info.pt.y)
                            inside = (left <= px <= left + w) and (top <= py <= top + h)
                            rx = round(max(0.0, min(1.0, (px - left) / float(w))), 4)
                            ry = round(max(0.0, min(1.0, (py - top) / float(h))), 4)
                            now = time.monotonic()
                            t_rel = round(now - self._record_start_ts, 3)
                            if wParam == WM_LBUTTONDOWN and inside:
                                self._record_down = (rx, ry, now, t_rel)
                            elif wParam == WM_LBUTTONUP and self._record_down is not None:
                                rx0, ry0, ts0, t0 = self._record_down
                                self._record_down = None
                                dur_ms = max(40, int((now - ts0) * 1000))
                                dist = ((rx - rx0) ** 2 + (ry - ry0) ** 2) ** 0.5
                                if dist < 0.015 and dur_ms < 380:
                                    self._record_events.append({'t': t0, 'type': 'tap', 'rx': rx0, 'ry': ry0})
                                else:
                                    self._record_events.append({
                                        't': t0, 'type': 'swipe',
                                        'rx1': rx0, 'ry1': ry0, 'rx2': rx, 'ry2': ry,
                                        'dur_ms': min(3000, dur_ms),
                                    })
            except Exception:
                pass
            return USER32.CallNextHookEx(None, nCode, wParam, lParam)

        def kbd_cb(nCode, wParam, lParam):
            try:
                if nCode >= 0 and self.recording and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                    fg = _hwnd_int(USER32.GetForegroundWindow())
                    if fg == self.record_hwnd:
                        info = ctypes.cast(lParam, ctypes.POINTER(_KBDLLHOOKSTRUCT)).contents
                        kc = _VK_TO_ANDROID_KEY.get(int(info.vkCode))
                        if kc is not None:
                            t_rel = round(time.monotonic() - self._record_start_ts, 3)
                            self._record_events.append({'t': t_rel, 'type': 'key', 'keycode': kc})
            except Exception:
                pass
            return USER32.CallNextHookEx(None, nCode, wParam, lParam)

        m_proc = _HOOKPROC(mouse_cb)
        k_proc = _HOOKPROC(kbd_cb)
        h_mouse = USER32.SetWindowsHookExW(WH_MOUSE_LL, m_proc, None, 0)
        h_kbd = USER32.SetWindowsHookExW(WH_KEYBOARD_LL, k_proc, None, 0)
        msg = wintypes.MSG()
        try:
            while self.recording and USER32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                USER32.TranslateMessage(ctypes.byref(msg))
                USER32.DispatchMessageW(ctypes.byref(msg))
        finally:
            if h_mouse:
                USER32.UnhookWindowsHookEx(h_mouse)
            if h_kbd:
                USER32.UnhookWindowsHookEx(h_kbd)
            self._rec_tid = 0

    def stop_play(self):
        self._play_stop.set()
        with self._lock:
            self.playing = False
            self.playing_name = ''
            self.playing_targets = []

    def play_macro(self, macro_id, adb_path, targets, loops=1, random_delay_ms=40, random_jitter_px=2, on_done=None):
        """
        Replay a saved macro across 1 or multiple devices in background without stealing PC mouse.
        targets: list of dicts {'id', 'serial', 'width', 'height'}
        """
        p = self.macros_dir / f'{Path(str(macro_id)).name}.json'
        if not p.is_file():
            raise RuntimeError(f'Macro not found: {macro_id}')
        data = json.loads(p.read_text(encoding='utf-8'))
        events = data.get('events', [])
        if not events:
            raise RuntimeError('Macro has no recorded actions.')
        if not targets:
            raise RuntimeError('No running devices selected for Macro replay.')

        self.stop_play()
        self._play_stop.clear()
        loops = max(0, int(loops))
        max_d = max(0, min(1500, int(random_delay_ms or 0)))
        jit = max(0, min(20, int(random_jitter_px or 0)))

        with self._lock:
            self.playing = True
            self.playing_name = data.get('name') or macro_id
            self.playing_targets = [t['id'] for t in targets]

        def _runner():
            pipes = [PersistentAdbInput(adb_path, t['serial'], t['width'], t['height']) for t in targets]
            try:
                iteration = 0
                while not self._play_stop.is_set() and (loops == 0 or iteration < loops):
                    iteration += 1
                    prev_t = 0.0
                    for ev in events:
                        if self._play_stop.is_set():
                            break
                        ev_t = float(ev.get('t', 0.0))
                        wait_s = max(0.0, ev_t - prev_t)
                        prev_t = ev_t
                        if wait_s > 0:
                            if self._play_stop.wait(wait_s):
                                break
                        etype = ev.get('type')
                        for pipe in pipes:
                            d = random.randint(0, max_d) if max_d > 0 else 0
                            if etype == 'tap':
                                pipe.tap(ev['rx'], ev['ry'], delay_ms=d, jitter_px=jit)
                            elif etype == 'swipe':
                                pipe.swipe(ev['rx1'], ev['ry1'], ev['rx2'], ev['ry2'], duration_ms=ev.get('dur_ms', 180), delay_ms=d, jitter_px=jit)
                            elif etype == 'key':
                                pipe.keyevent(ev['keycode'], delay_ms=d)
                    if not self._play_stop.is_set() and (loops == 0 or iteration < loops):
                        self._play_stop.wait(0.6)
            finally:
                for pipe in pipes:
                    pipe.close()
                with self._lock:
                    self.playing = False
                    self.playing_name = ''
                    self.playing_targets = []
                if callable(on_done):
                    try:
                        on_done()
                    except Exception:
                        pass

        threading.Thread(target=_runner, name='vd-macro-play', daemon=True).start()
        return self.status()
