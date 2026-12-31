import base64
import contextlib
import ctypes
import json
import math
import os
import platform
import random
import re
import shlex
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
import unicodedata
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog, font, messagebox, ttk
from typing import NamedTuple, Optional
from uuid import uuid4

from analytics import AppAnalytics
from android_setup import ANDROID_ABI, EXE_SUFFIX, IS_LINUX, IS_MACOS, IS_WINDOWS, TV_ABI, SetupCancelled, install_android_sdk
from boot_model import profile_ramdisk
from proxy_bridge import LocalProxyBridge, LocalSocksBridge, PROXY_MODES, PROXY_MODE_LABELS, parse_proxy, test_proxy
from radio import RadioProfile, system_with_imei
from updater import UpdateCancelled, check_for_update, download_update
import i18n
import multi_sync
import mcp_server

if IS_WINDOWS:
    import msvcrt
    import winreg
    from ctypes import wintypes
else:
    import fcntl
    winreg = None


APP_DIR = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
APP_VERSION = '1.23.12.12.16.20'
APP_COPYRIGHT = '© 2026 Vietdroid.com'
CPU_ARCH = 'arm64' if ANDROID_ABI == 'arm64-v8a' else 'x86_64'
if IS_WINDOWS:
    DATA = Path(os.environ['LOCALAPPDATA']) / 'VietDroid'
    DEFAULT_NEW_AVDS = Path('D:/VietDroid-AVD')
elif IS_MACOS:
    DATA = Path.home() / 'Library' / 'Application Support' / 'VietDroid'
    DEFAULT_NEW_AVDS = Path.home() / 'VietDroid-AVD'
else:
    DATA = Path.home() / '.local' / 'share' / 'VietDroid'
    DEFAULT_NEW_AVDS = Path.home() / 'VietDroid-AVD'
SDK_PATH = DATA / 'sdk-path.txt'
MACHINES = DATA / 'machines.json'
LAUNCH_REQUEST = DATA / 'launch-request.txt'
AVDS = DATA / 'avd'
DEFAULT_API_LEVEL = 34
SUPPORTED_API_LEVELS = (34, 36)
ANDROID_VERSION_LABELS = {34: 'Android 14', 36: 'Android 16'}
IMAGE = f'system-images/android-34/google_apis_playstore/{ANDROID_ABI}/'
IMAGE_36 = f'system-images/android-36/google_apis_playstore/{ANDROID_ABI}/'
ROOT_IMAGE = f'system-images/android-34/google_apis/{ANDROID_ABI}/'
ANDROID_TV_IMAGE = f'system-images/android-34/android-tv/{TV_ABI}/'
GOOGLE_TV_IMAGE = f'system-images/android-34/google-tv/{TV_ABI}/'
PORT_LOCK = threading.Lock()
RESERVED_PORTS = set()
NO_WINDOW_FLAGS = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0
UI_FONT_FAMILY = 'Segoe UI' if IS_WINDOWS else ('Helvetica Neue' if IS_MACOS else 'DejaVu Sans')

if IS_WINDOWS:
    USER32 = ctypes.WinDLL('user32')
    USER32.FindWindowW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR)
    USER32.FindWindowW.restype = wintypes.HWND
    USER32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    USER32.GetWindowThreadProcessId.restype = wintypes.DWORD
    USER32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    USER32.SetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPCWSTR)
    USER32.MonitorFromPoint.argtypes = (wintypes.POINT, wintypes.DWORD)
    USER32.MonitorFromPoint.restype = wintypes.HMONITOR
    USER32.MonitorFromWindow.argtypes = (wintypes.HWND, wintypes.DWORD)
    USER32.MonitorFromWindow.restype = wintypes.HMONITOR
    USER32.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.c_void_p)
    GET_DPI_FOR_WINDOW = getattr(USER32, 'GetDpiForWindow', None)
    if GET_DPI_FOR_WINDOW is not None:
        GET_DPI_FOR_WINDOW.argtypes = (wintypes.HWND,)
    GET_DPI_FOR_SYSTEM = getattr(USER32, 'GetDpiForSystem', None)
    SET_DPI_AWARENESS_CONTEXT = getattr(USER32, 'SetProcessDpiAwarenessContext', None)
    USER32.IsHungAppWindow.argtypes = (wintypes.HWND,)
    USER32.RedrawWindow.argtypes = (wintypes.HWND, ctypes.c_void_p, wintypes.HRGN, wintypes.UINT)
    USER32.RedrawWindow.restype = wintypes.BOOL
    USER32.SetWindowPos.argtypes = (
        wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT
    )
    USER32.SetWindowPos.restype = wintypes.BOOL
    USER32.IsWindow.argtypes = (wintypes.HWND,)
    USER32.IsWindow.restype = wintypes.BOOL
    USER32.IsWindowVisible.argtypes = (wintypes.HWND,)
    USER32.IsWindowVisible.restype = wintypes.BOOL
    USER32.IsIconic.argtypes = (wintypes.HWND,)
    USER32.IsIconic.restype = wintypes.BOOL
    USER32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    USER32.GetWindowRect.restype = wintypes.BOOL
    USER32.GetClientRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    USER32.GetClientRect.restype = wintypes.BOOL
    USER32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
    USER32.GetWindowLongW.restype = ctypes.c_long
    USER32.SetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_long)
    USER32.SetWindowLongW.restype = ctypes.c_long
    USER32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
    USER32.ShowWindow.restype = wintypes.BOOL
    USER32.SetForegroundWindow.argtypes = (wintypes.HWND,)
    USER32.SetForegroundWindow.restype = wintypes.BOOL
    USER32.GetForegroundWindow.restype = wintypes.HWND
    _ENUM_WIN_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    try:
        SHCORE = ctypes.WinDLL('shcore')
        SHCORE.GetDpiForMonitor.argtypes = (wintypes.HMONITOR, ctypes.c_int,
                                            ctypes.POINTER(wintypes.UINT), ctypes.POINTER(wintypes.UINT))
    except (OSError, AttributeError):
        SHCORE = None
else:
    USER32 = None
    SHCORE = None
    GET_DPI_FOR_WINDOW = None
    GET_DPI_FOR_SYSTEM = None
    SET_DPI_AWARENESS_CONTEXT = None

PAGE = '#0D1728'
BANNER = '#121E31'
CARD = '#1B2A42'
CARD_BORDER = '#324968'
TEXT = '#EEF5FF'
MUTED = '#A8BCD7'
ART_DPIS = (96, 120, 144, 168, 192, 216, 240, 288)
ART_ICONS = ('sdk', 'book', 'log', 'trash', 'plus', 'start', 'stop', 'play', 'apk', 'restart', 'pencil')
MAX_MACHINE_NAME = 40
SCREENSHOTS_DIR = Path.home() / 'Pictures' / 'VietDroid'
QUICK_CONTROL_KEYS = {
    'back': 'KEYCODE_BACK',
    'home': 'KEYCODE_HOME',
    'recents': 'KEYCODE_APP_SWITCH',
    'volume_down': 'KEYCODE_VOLUME_DOWN',
    'volume_up': 'KEYCODE_VOLUME_UP',
    'power': 'KEYCODE_POWER',
}


def machine_name(value):
    if not isinstance(value, str):
        return None
    name = unicodedata.normalize('NFC', value.strip())
    if not 1 <= len(name) <= MAX_MACHINE_NAME or name.endswith('.'):
        return None
    if any(char in '<>:"/\\|?*' or unicodedata.category(char) in {'Cc', 'Cs'} for char in name):
        return None
    return name


class SimpleRect(NamedTuple):
    left: int
    top: int
    right: int
    bottom: int


if IS_WINDOWS:
    class MonitorInfo(ctypes.Structure):
        _fields_ = [('size', wintypes.DWORD), ('monitor', wintypes.RECT),
                    ('work', wintypes.RECT), ('flags', wintypes.DWORD)]


def display_monitor(window=None):
    if not IS_WINDOWS:
        return None
    nearest_monitor = 2  # MONITOR_DEFAULTTONEAREST
    if window is not None:
        return USER32.MonitorFromWindow(window, nearest_monitor)
    cursor = wintypes.POINT()
    USER32.GetCursorPos(ctypes.byref(cursor))
    return USER32.MonitorFromPoint(cursor, nearest_monitor)


def monitor_dpi(monitor):
    if not IS_WINDOWS:
        return 96
    if SHCORE is not None and monitor:
        x, y = wintypes.UINT(), wintypes.UINT()
        try:
            if SHCORE.GetDpiForMonitor(monitor, 0, ctypes.byref(x), ctypes.byref(y)) == 0 and y.value:
                return y.value
        except OSError:
            pass
    if GET_DPI_FOR_SYSTEM is not None:
        with contextlib.suppress(OSError):
            return GET_DPI_FOR_SYSTEM() or 96
    return 96


def monitor_work_area(root, monitor):
    if IS_WINDOWS:
        info = MonitorInfo(ctypes.sizeof(MonitorInfo))
        if USER32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return info.work
        return wintypes.RECT(0, 0, root.winfo_screenwidth(), root.winfo_screenheight())
    top_margin = 28 if IS_MACOS else 0
    return SimpleRect(0, top_margin, root.winfo_screenwidth(), root.winfo_screenheight())


def centered_position(area, width, height):
    return (area.left + max(0, (area.right - area.left - width) // 2),
            area.top + max(0, (area.bottom - area.top - height) // 2))


if IS_WINDOWS:
    class MemoryStatusEx(ctypes.Structure):
        _fields_ = [
            ('dwLength', wintypes.DWORD),
            ('dwMemoryLoad', wintypes.DWORD),
            ('ullTotalPhys', ctypes.c_ulonglong),
            ('ullAvailPhys', ctypes.c_ulonglong),
            ('ullTotalPageFile', ctypes.c_ulonglong),
            ('ullAvailPageFile', ctypes.c_ulonglong),
            ('ullTotalVirtual', ctypes.c_ulonglong),
            ('ullAvailVirtual', ctypes.c_ulonglong),
            ('ullAvailExtendedVirtual', ctypes.c_ulonglong),
        ]


def host_memory_status():
    """Return {'total_mb', 'avail_phys_mb', 'avail_commit_mb', 'load_pct'} safely across platforms."""
    if IS_WINDOWS:
        status = MemoryStatusEx()
        status.dwLength = ctypes.sizeof(MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return {
                'total_mb': int(status.ullTotalPhys // (1024 * 1024)),
                'avail_phys_mb': int(status.ullAvailPhys // (1024 * 1024)),
                'avail_commit_mb': int(status.ullAvailPageFile // (1024 * 1024)),
                'load_pct': int(status.dwMemoryLoad),
            }
        return {'total_mb': 0, 'avail_phys_mb': 0, 'avail_commit_mb': 0, 'load_pct': 0}
    total = host_memory_mb()
    avail = 0
    if IS_LINUX:
        with contextlib.suppress(OSError):
            for ln in Path('/proc/meminfo').read_text(encoding='utf-8', errors='replace').splitlines():
                if ln.startswith('MemAvailable:'):
                    parts = ln.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        avail = int(parts[1]) // 1024
                    break
    return {'total_mb': total, 'avail_phys_mb': avail, 'avail_commit_mb': avail, 'load_pct': 0}


def host_memory_mb():
    if IS_WINDOWS:
        status = MemoryStatusEx()
        status.dwLength = ctypes.sizeof(MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.ullTotalPhys // (1024 * 1024)
        return 0
    if IS_MACOS:
        try:
            out = subprocess.check_output(['/usr/sbin/sysctl', '-n', 'hw.memsize'], text=True, timeout=3).strip()
            if out.isdigit():
                return int(out) // (1024 * 1024)
        except Exception:
            return 0
    try:
        pages = os.sysconf('SC_PHYS_PAGES')
        page_size = os.sysconf('SC_PAGE_SIZE')
        if pages > 0 and page_size > 0:
            return (pages * page_size) // (1024 * 1024)
    except Exception:
        pass
    return 0


def is_weak_host():
    ram_mb = host_memory_mb()
    cores = os.cpu_count() or 0
    return (0 < ram_mb <= 8704) or (0 < cores <= 4)


def recommended_profile():
    return 'Siêu nhẹ' if is_weak_host() else 'Mượt'


class Profile(NamedTuple):
    cores: int
    memory: int
    width: int
    max_density: int
    max_refresh_rate: int
    audio: bool
    quick_boot: bool
    unlimited: bool = False


PROFILES = {
    'Treo nhiều máy': Profile(2, 3072, 360, 160, 20, False, True),
    'Siêu nhẹ': Profile(2, 2048, 360, 160, 30, False, True),
    'Mượt': Profile(4, 3072, 480, 214, 60, True, False),
    'Chơi game': Profile(6, 4096, 720, 320, 60, True, False),
    'Tối đa': Profile(0, 0, 0, 640, 120, True, False, True),
}
GRAPHICS = {
    'GPU của máy': 'host',
    'GPU của máy (Vulkan)': 'vulkan',
    'Tự động': 'auto',
    'Phần mềm ổn định (SwANGLE - CPU)': 'swangle',
    'Kết xuất bằng CPU': 'software',
}
LEGACY_GRAPHICS_MAP = {
    'DirectX (ANGLE)': 'GPU của máy',
    'Tương thích (OpenGL)': 'GPU của máy',
    'angle_indirect': 'GPU của máy',
    'opengl': 'GPU của máy',
}
STORAGE_OPTIONS = (8, 16, 32, 64)
DEFAULT_STORAGE_GB = 16


class DeviceModel(NamedTuple):
    name: str
    width: int
    height: int
    diagonal: float
    max_refresh_rate: int
    code: str = ''
    manufacturer: str = 'Google'
    barometer: bool = True
    cpu_cores: int = 8
    cellular_speed: str = 'full'
    category: str = 'phone'

    @property
    def label(self):
        return f'{self.name} · {self.code}' if self.code else self.name

    @property
    def android_model(self):
        return self.code or self.name


DEVICE_CATEGORIES = (
    ('phone', 'Điện thoại'),
    ('tablet', 'Tablet'),
    ('android_tv', 'Android TV'),
    ('google_tv', 'Google TV'),
)
CATEGORY_DEFAULT_MODEL = {
    'phone': 'pixel_2',
    'tablet': 'galaxy_tab_s9_ultra',
    'android_tv': 'android_tv_1080p',
    'google_tv': 'google_tv_1080p',
}
CATEGORY_SHORT_LABELS = {
    'phone': '',
    'tablet': 'Tablet',
    'android_tv': 'Android TV',
    'google_tv': 'Google TV',
}


class DisplaySettings(NamedTuple):
    width: int
    height: int
    density: int
    refresh_rate: int


DEFAULT_MODEL = 'pixel_2'
DEVICE_MODELS = {
    # Google Pixel (15)
    'pixel_2': DeviceModel('Pixel 2', 1080, 1920, 5.0, 60, cellular_speed='lte'),
    'pixel_4a': DeviceModel('Pixel 4a', 1080, 2340, 5.8, 60, cellular_speed='lte'),
    'pixel_5': DeviceModel('Pixel 5', 1080, 2340, 6.0, 90),
    'pixel_6': DeviceModel('Pixel 6', 1080, 2400, 6.4, 90),
    'pixel_6a': DeviceModel('Pixel 6a', 1080, 2400, 6.1, 60),
    'pixel_6_pro': DeviceModel('Pixel 6 Pro', 1440, 3120, 6.7, 120),
    'pixel_7': DeviceModel('Pixel 7', 1080, 2400, 6.3, 90),
    'pixel_7a': DeviceModel('Pixel 7a', 1080, 2400, 6.1, 90),
    'pixel_7_pro': DeviceModel('Pixel 7 Pro', 1440, 3120, 6.7, 120),
    'pixel_8': DeviceModel('Pixel 8', 1080, 2400, 6.2, 120, cpu_cores=9),
    'pixel_8a': DeviceModel('Pixel 8a', 1080, 2400, 6.1, 120, cpu_cores=9),
    'pixel_8_pro': DeviceModel('Pixel 8 Pro', 1344, 2992, 6.7, 120, cpu_cores=9),
    'pixel_9': DeviceModel('Pixel 9', 1080, 2424, 6.3, 120),
    'pixel_9_pro': DeviceModel('Pixel 9 Pro', 1280, 2856, 6.3, 120),
    'pixel_9_pro_xl': DeviceModel('Pixel 9 Pro XL', 1344, 2992, 6.8, 120),
    # Samsung Galaxy (30)
    'galaxy_note10_plus': DeviceModel('Galaxy Note10+', 1440, 3040, 6.8, 60, 'SM-N975F', 'samsung',
                                      cellular_speed='lte'),
    'galaxy_note20': DeviceModel('Galaxy Note20', 1080, 2400, 6.7, 60, 'SM-N980F', 'samsung', cellular_speed='lte'),
    'galaxy_note20_ultra_5g': DeviceModel('Galaxy Note20 Ultra 5G', 1440, 3088, 6.9, 120, 'SM-N986B', 'samsung'),
    'galaxy_s20': DeviceModel('Galaxy S20', 1440, 3200, 6.2, 120, 'SM-G980F', 'samsung', cellular_speed='lte'),
    'galaxy_s20_fe': DeviceModel('Galaxy S20 FE', 1080, 2400, 6.5, 120, 'SM-G780G', 'samsung',
                                 barometer=False, cellular_speed='lte'),
    'galaxy_s21_5g': DeviceModel('Galaxy S21 5G', 1080, 2400, 6.2, 120, 'SM-G991B', 'samsung'),
    'galaxy_s21_plus_5g': DeviceModel('Galaxy S21+ 5G', 1080, 2400, 6.7, 120, 'SM-G996B', 'samsung'),
    'galaxy_s21_ultra_5g': DeviceModel('Galaxy S21 Ultra 5G', 1440, 3200, 6.8, 120, 'SM-G998B', 'samsung'),
    'galaxy_s21_fe_5g': DeviceModel('Galaxy S21 FE 5G', 1080, 2340, 6.4, 120, 'SM-G990B', 'samsung', barometer=False),
    'galaxy_s22_5g': DeviceModel('Galaxy S22 5G', 1080, 2340, 6.1, 120, 'SM-S901B', 'samsung'),
    'galaxy_s22_plus_5g': DeviceModel('Galaxy S22+ 5G', 1080, 2340, 6.6, 120, 'SM-S906B', 'samsung'),
    'galaxy_s22_ultra_5g': DeviceModel('Galaxy S22 Ultra 5G', 1440, 3088, 6.8, 120, 'SM-S908B', 'samsung'),
    'galaxy_s23': DeviceModel('Galaxy S23', 1080, 2340, 6.1, 120, 'SM-S911B', 'samsung'),
    'galaxy_s23_plus': DeviceModel('Galaxy S23+', 1080, 2340, 6.6, 120, 'SM-S916B', 'samsung'),
    'galaxy_s23_ultra': DeviceModel('Galaxy S23 Ultra', 1440, 3088, 6.8, 120, 'SM-S918B', 'samsung'),
    'galaxy_s23_fe': DeviceModel('Galaxy S23 FE', 1080, 2340, 6.4, 120, 'SM-S711B', 'samsung', barometer=False),
    'galaxy_s24': DeviceModel('Galaxy S24', 1080, 2340, 6.2, 120, 'SM-S921B', 'samsung', cpu_cores=10),
    'galaxy_s24_plus': DeviceModel('Galaxy S24+', 1440, 3120, 6.7, 120, 'SM-S926B', 'samsung', cpu_cores=10),
    'galaxy_s24_ultra': DeviceModel('Galaxy S24 Ultra', 1440, 3120, 6.8, 120, 'SM-S928B', 'samsung'),
    'galaxy_s24_fe': DeviceModel('Galaxy S24 FE', 1080, 2340, 6.7, 120, 'SM-S721B', 'samsung',
                                 barometer=False, cpu_cores=10),
    'galaxy_s25': DeviceModel('Galaxy S25', 1080, 2340, 6.2, 120, 'SM-S931B', 'samsung'),
    'galaxy_s25_plus': DeviceModel('Galaxy S25+', 1440, 3120, 6.7, 120, 'SM-S936B', 'samsung'),
    'galaxy_s25_ultra': DeviceModel('Galaxy S25 Ultra', 1440, 3120, 6.9, 120, 'SM-S938B', 'samsung'),
    'galaxy_a15': DeviceModel('Galaxy A15', 1080, 2340, 6.5, 90, 'SM-A155F', 'samsung',
                              barometer=False, cellular_speed='lte'),
    'galaxy_a25_5g': DeviceModel('Galaxy A25 5G', 1080, 2340, 6.5, 120, 'SM-A256E', 'samsung', barometer=False),
    'galaxy_a34_5g': DeviceModel('Galaxy A34 5G', 1080, 2340, 6.6, 120, 'SM-A346E', 'samsung', barometer=False),
    'galaxy_a35_5g': DeviceModel('Galaxy A35 5G', 1080, 2340, 6.6, 120, 'SM-A356B', 'samsung', barometer=False),
    'galaxy_a53_5g': DeviceModel('Galaxy A53 5G', 1080, 2400, 6.5, 120, 'SM-A536E', 'samsung', barometer=False),
    'galaxy_a54_5g': DeviceModel('Galaxy A54 5G', 1080, 2340, 6.4, 120, 'SM-A546B', 'samsung'),
    'galaxy_a55_5g': DeviceModel('Galaxy A55 5G', 1080, 2340, 6.6, 120, 'SM-A556B', 'samsung', barometer=False),
    # Xiaomi / Redmi / POCO (20)
    'xiaomi_12': DeviceModel('Xiaomi 12', 1080, 2400, 6.28, 120, '2201123G', 'Xiaomi'),
    'xiaomi_12_pro': DeviceModel('Xiaomi 12 Pro', 1440, 3200, 6.73, 120, '2201122G', 'Xiaomi'),
    'xiaomi_13': DeviceModel('Xiaomi 13', 1080, 2400, 6.36, 120, '2211133G', 'Xiaomi'),
    'xiaomi_13_pro': DeviceModel('Xiaomi 13 Pro', 1440, 3200, 6.73, 120, '2210132G', 'Xiaomi'),
    'xiaomi_13t': DeviceModel('Xiaomi 13T', 1220, 2712, 6.67, 144, '2306EPN60G', 'Xiaomi', barometer=False),
    'xiaomi_14': DeviceModel('Xiaomi 14', 1200, 2670, 6.36, 120, '23127PN0CG', 'Xiaomi'),
    'xiaomi_14_ultra': DeviceModel('Xiaomi 14 Ultra', 1440, 3200, 6.73, 120, '24030PN60G', 'Xiaomi'),
    'xiaomi_14t_pro': DeviceModel('Xiaomi 14T Pro', 1220, 2712, 6.67, 144, '2407FPN8EG', 'Xiaomi', barometer=False),
    'redmi_note_11': DeviceModel('Redmi Note 11', 1080, 2400, 6.43, 90, '2201117TG', 'Xiaomi',
                                 barometer=False, cellular_speed='lte'),
    'redmi_note_12': DeviceModel('Redmi Note 12', 1080, 2400, 6.67, 120, '23021RAAEG', 'Xiaomi',
                                 barometer=False, cellular_speed='lte'),
    'redmi_note_12_pro_5g': DeviceModel('Redmi Note 12 Pro 5G', 1080, 2400, 6.67, 120, '22101316G', 'Xiaomi',
                                        barometer=False),
    'redmi_note_13': DeviceModel('Redmi Note 13', 1080, 2400, 6.67, 120, '23129RAA4G', 'Xiaomi',
                                 barometer=False, cellular_speed='lte'),
    'redmi_note_13_pro_5g': DeviceModel('Redmi Note 13 Pro 5G', 1220, 2712, 6.67, 120, '2312DRA50G', 'Xiaomi',
                                        barometer=False),
    'redmi_note_13_pro_plus_5g': DeviceModel('Redmi Note 13 Pro+ 5G', 1220, 2712, 6.67, 120, '23090RA98G', 'Xiaomi',
                                             barometer=False),
    'redmi_13c': DeviceModel('Redmi 13C', 720, 1600, 6.74, 90, '23100RN82L', 'Xiaomi',
                             barometer=False, cellular_speed='lte'),
    'poco_f5': DeviceModel('POCO F5', 1080, 2400, 6.67, 120, '23049PCD8G', 'Xiaomi', barometer=False),
    'poco_f6': DeviceModel('POCO F6', 1220, 2712, 6.67, 120, '24069PC21G', 'Xiaomi', barometer=False),
    'poco_f6_pro': DeviceModel('POCO F6 Pro', 1440, 3200, 6.67, 120, '23113RKC6G', 'Xiaomi', barometer=False),
    'poco_x6_5g': DeviceModel('POCO X6 5G', 1220, 2712, 6.67, 120, '23122PCD1G', 'Xiaomi', barometer=False),
    'poco_x6_pro_5g': DeviceModel('POCO X6 Pro 5G', 1220, 2712, 6.67, 120, '2311DRK48G', 'Xiaomi', barometer=False),
    # OPPO (10)
    'oppo_find_x5_pro': DeviceModel('OPPO Find X5 Pro', 1440, 3216, 6.7, 120, 'CPH2305', 'OPPO'),
    'oppo_find_x6_pro': DeviceModel('OPPO Find X6 Pro', 1440, 3168, 6.82, 120, 'PGEM10', 'OPPO'),
    'oppo_find_x7_ultra': DeviceModel('OPPO Find X7 Ultra', 1440, 3168, 6.82, 120, 'PHY110', 'OPPO'),
    'oppo_find_x8_pro': DeviceModel('OPPO Find X8 Pro', 1264, 2780, 6.78, 120, 'CPH2659', 'OPPO'),
    'oppo_reno8_5g': DeviceModel('OPPO Reno8 5G', 1080, 2400, 6.4, 90, 'CPH2359', 'OPPO', barometer=False),
    'oppo_reno10_5g': DeviceModel('OPPO Reno10 5G', 1080, 2412, 6.7, 120, 'CPH2531', 'OPPO', barometer=False),
    'oppo_reno11_5g': DeviceModel('OPPO Reno11 5G', 1080, 2412, 6.7, 120, 'CPH2599', 'OPPO', barometer=False),
    'oppo_reno11_f_5g': DeviceModel('OPPO Reno11 F 5G', 1080, 2412, 6.7, 120, 'CPH2603', 'OPPO', barometer=False),
    'oppo_reno12_5g': DeviceModel('OPPO Reno12 5G', 1080, 2412, 6.7, 120, 'CPH2625', 'OPPO', barometer=False),
    'oppo_a78': DeviceModel('OPPO A78', 1080, 2400, 6.43, 90, 'CPH2565', 'OPPO',
                            barometer=False, cellular_speed='lte'),
    # vivo / iQOO (7)
    'vivo_v27_5g': DeviceModel('vivo V27 5G', 1080, 2400, 6.78, 120, 'V2231', 'vivo', barometer=False),
    'vivo_v29_5g': DeviceModel('vivo V29 5G', 1260, 2800, 6.78, 120, 'V2250', 'vivo', barometer=False),
    'vivo_v30_5g': DeviceModel('vivo V30 5G', 1260, 2800, 6.78, 120, 'V2318', 'vivo', barometer=False),
    'vivo_v40_5g': DeviceModel('vivo V40 5G', 1260, 2800, 6.78, 120, 'V2348', 'vivo', barometer=False),
    'vivo_x100_pro': DeviceModel('vivo X100 Pro', 1260, 2800, 6.78, 120, 'V2324A', 'vivo'),
    'vivo_y36': DeviceModel('vivo Y36', 1080, 2388, 6.64, 90, 'V2247', 'vivo',
                            barometer=False, cellular_speed='lte'),
    'iqoo_12': DeviceModel('iQOO 12', 1260, 2800, 6.78, 144, 'I2220', 'vivo'),
    # realme (5)
    'realme_11_pro_5g': DeviceModel('realme 11 Pro 5G', 1080, 2412, 6.7, 120, 'RMX3771', 'realme', barometer=False),
    'realme_12_pro_plus': DeviceModel('realme 12 Pro+ 5G', 1080, 2412, 6.7, 120, 'RMX3840', 'realme', barometer=False),
    'realme_gt_neo3': DeviceModel('realme GT Neo3', 1080, 2412, 6.7, 120, 'RMX3561', 'realme', barometer=False),
    'realme_gt6': DeviceModel('realme GT 6', 1264, 2780, 6.78, 120, 'RMX3851', 'realme', barometer=False),
    'realme_c55': DeviceModel('realme C55', 1080, 2400, 6.72, 90, 'RMX3710', 'realme',
                              barometer=False, cellular_speed='lte'),
    # OnePlus (5)
    'oneplus_10_pro': DeviceModel('OnePlus 10 Pro', 1440, 3216, 6.7, 120, 'NE2213', 'OnePlus'),
    'oneplus_11': DeviceModel('OnePlus 11', 1440, 3216, 6.7, 120, 'CPH2449', 'OnePlus'),
    'oneplus_12': DeviceModel('OnePlus 12', 1440, 3168, 6.82, 120, 'CPH2581', 'OnePlus'),
    'oneplus_12r': DeviceModel('OnePlus 12R', 1264, 2780, 6.78, 120, 'CPH2609', 'OnePlus', barometer=False),
    'oneplus_nord_3': DeviceModel('OnePlus Nord 3 5G', 1240, 2772, 6.74, 120, 'CPH2493', 'OnePlus', barometer=False),
    # Sony / ASUS / Motorola / Nothing / Honor (8)
    'sony_xperia_1_v': DeviceModel('Sony Xperia 1 V', 1644, 3840, 6.5, 120, 'XQ-DQ72', 'Sony'),
    'sony_xperia_5_v': DeviceModel('Sony Xperia 5 V', 1080, 2520, 6.1, 120, 'XQ-DE72', 'Sony'),
    'asus_zenfone_10': DeviceModel('ASUS Zenfone 10', 1080, 2400, 5.9, 144, 'ASUS_AI2302', 'asus'),
    'asus_rog_phone_8': DeviceModel('ASUS ROG Phone 8', 1080, 2400, 6.78, 165, 'ASUS_AI2401', 'asus'),
    'motorola_edge_50_pro': DeviceModel('Motorola Edge 50 Pro', 1220, 2712, 6.7, 144, 'XT2403-2', 'motorola',
                                        barometer=False),
    'nothing_phone_2': DeviceModel('Nothing Phone (2)', 1080, 2412, 6.7, 120, 'A065', 'Nothing', barometer=False),
    'nothing_phone_2a': DeviceModel('Nothing Phone (2a)', 1080, 2412, 6.7, 120, 'A142', 'Nothing', barometer=False),
    'honor_magic6_pro': DeviceModel('HONOR Magic6 Pro', 1280, 2800, 6.8, 120, 'BVL-N49', 'HONOR'),
    # Tablet (12) — uses shared Android 14 Google Play / Root image (0 MB extra download) with authentic spoofing
    'pixel_tablet': DeviceModel('Pixel Tablet', 2560, 1600, 10.95, 60, 'Pixel Tablet', 'Google',
                                barometer=False, category='tablet'),
    'galaxy_tab_s9': DeviceModel('Galaxy Tab S9', 2560, 1600, 11.0, 120, 'SM-X710', 'samsung',
                                 barometer=False, category='tablet'),
    'galaxy_tab_s9_plus': DeviceModel('Galaxy Tab S9+', 2800, 1752, 12.4, 120, 'SM-X810', 'samsung',
                                      barometer=False, category='tablet'),
    'galaxy_tab_s9_ultra': DeviceModel('Galaxy Tab S9 Ultra', 2960, 1848, 14.6, 120, 'SM-X910', 'samsung',
                                       barometer=False, category='tablet'),
    'galaxy_tab_s10_ultra': DeviceModel('Galaxy Tab S10 Ultra', 2960, 1848, 14.6, 120, 'SM-X920', 'samsung',
                                        barometer=False, category='tablet'),
    'galaxy_tab_a9_plus': DeviceModel('Galaxy Tab A9+', 1920, 1200, 11.0, 90, 'SM-X210', 'samsung',
                                      barometer=False, cellular_speed='lte', category='tablet'),
    'xiaomi_pad_6': DeviceModel('Xiaomi Pad 6', 2880, 1800, 11.0, 144, '23043RP34G', 'Xiaomi',
                                barometer=False, category='tablet'),
    'xiaomi_pad_6s_pro': DeviceModel('Xiaomi Pad 6S Pro', 3048, 2032, 12.4, 144, '24018RPACG', 'Xiaomi',
                                     barometer=False, category='tablet'),
    'redmi_pad_pro': DeviceModel('Redmi Pad Pro', 2560, 1600, 12.1, 120, '2405CRPFDG', 'Xiaomi',
                                 barometer=False, category='tablet'),
    'oppo_pad_2': DeviceModel('OPPO Pad 2', 2800, 2000, 11.61, 144, 'OPD2203', 'OPPO',
                              barometer=False, category='tablet'),
    'oneplus_pad_2': DeviceModel('OnePlus Pad 2', 3000, 2120, 12.1, 144, 'OPD2403', 'OnePlus',
                                 barometer=False, category='tablet'),
    'lenovo_tab_p12': DeviceModel('Lenovo Tab P12', 2944, 1840, 12.7, 60, 'TB370FU', 'LENOVO',
                                  barometer=False, category='tablet'),
    # Android TV (6) — official Google android-34;android-tv image (auto-downloaded on demand)
    'android_tv_1080p': DeviceModel('Android TV 1080p', 1920, 1080, 43.0, 60, 'Android TV 1080p', 'Google',
                                    barometer=False, cpu_cores=4, category='android_tv'),
    'android_tv_720p': DeviceModel('Android TV 720p', 1280, 720, 32.0, 60, 'Android TV 720p', 'Google',
                                   barometer=False, cpu_cores=4, category='android_tv'),
    'android_tv_4k': DeviceModel('Android TV 4K', 3840, 2160, 55.0, 60, 'Android TV 4K', 'Google',
                                 barometer=False, cpu_cores=6, category='android_tv'),
    'sony_bravia_x85l': DeviceModel('Sony Bravia 4K TV', 1920, 1080, 55.0, 60, 'KD-55X85L', 'Sony',
                                    barometer=False, cpu_cores=4, category='android_tv'),
    'xiaomi_tv_a_pro': DeviceModel('Xiaomi TV A Pro', 1920, 1080, 55.0, 60, 'L55M8-A2VN', 'Xiaomi',
                                   barometer=False, cpu_cores=4, category='android_tv'),
    'tcl_p745_tv': DeviceModel('TCL 4K Smart TV', 1920, 1080, 55.0, 60, '55P745', 'TCL',
                               barometer=False, cpu_cores=4, category='android_tv'),
    # Google TV (4) — official Google android-34;google-tv image (auto-downloaded on demand)
    'google_tv_1080p': DeviceModel('Google TV 1080p', 1920, 1080, 43.0, 60, 'Google TV 1080p', 'Google',
                                   barometer=False, cpu_cores=4, category='google_tv'),
    'google_tv_720p': DeviceModel('Google TV 720p', 1280, 720, 32.0, 60, 'Google TV 720p', 'Google',
                                  barometer=False, cpu_cores=4, category='google_tv'),
    'google_tv_4k': DeviceModel('Google TV 4K', 3840, 2160, 55.0, 60, 'Google TV 4K', 'Google',
                                barometer=False, cpu_cores=6, category='google_tv'),
    'chromecast_google_tv': DeviceModel('Chromecast with Google TV', 1920, 1080, 43.0, 60, 'G454V', 'Google',
                                        barometer=False, cpu_cores=4, category='google_tv'),
}


def storage_home(value):
    if value is None:
        return AVDS
    if isinstance(value, str) and Path(value).is_absolute():
        return Path(value)
    raise ValueError('Đường dẫn lưu máy ảo phải có tên ổ đĩa hoặc đường dẫn mạng đầy đủ.')


def is_writable_dir(path):
    path = Path(path)
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / '.vietdroid_write_test'
        probe.write_bytes(b'ok')
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def ensure_android_user_dir(env):
    """Ensure ~/.android exists so Android Emulator & adb never hang on clean Windows profiles."""
    primary = Path.home() / '.android'
    if is_writable_dir(primary):
        return primary
    fallback = DATA / '.android'
    if is_writable_dir(fallback):
        env.setdefault('ANDROID_USER_HOME', str(fallback))
        return fallback
    return primary


def default_new_avds_dir():
    if IS_WINDOWS:
        anchor = Path(DEFAULT_NEW_AVDS.anchor)
        if anchor.is_dir():
            probe_target = DEFAULT_NEW_AVDS if DEFAULT_NEW_AVDS.exists() else anchor
            try:
                probe = probe_target / '.vietdroid_write_test'
                probe.write_bytes(b'ok')
                probe.unlink(missing_ok=True)
                return DEFAULT_NEW_AVDS
            except OSError:
                return AVDS
        return AVDS
    return DEFAULT_NEW_AVDS if Path(DEFAULT_NEW_AVDS.anchor).is_dir() else AVDS


def normalize_api_level(value, strict=False):
    if value is None or value == '':
        return DEFAULT_API_LEVEL
    try:
        level = int(value)
    except (TypeError, ValueError) as exc:
        if strict:
            raise ValueError(f'Phiên bản Android ({value}) không hợp lệ.') from exc
        return DEFAULT_API_LEVEL
    if level not in SUPPORTED_API_LEVELS:
        if strict:
            raise ValueError(f'Phiên bản Android (API {level}) chưa được hỗ trợ trong VietDroid.')
        return DEFAULT_API_LEVEL
    return level


def avd_device_name(index, api_level=DEFAULT_API_LEVEL):
    ver_num = 16 if int(api_level) == 36 else 14
    return f'VietDroid_Android{ver_num}_{index}'


def external_storage(index, home, api_level=DEFAULT_API_LEVEL):
    if not home.is_dir():
        raise OSError(f'Không mở được thư mục lưu máy ảo {home}. Kiểm tra ổ đĩa rồi thử lại.')
    resolved_home = home.resolve()
    device = avd_device_name(index, api_level)
    paths = (home / f'{device}.avd', home / f'{device}.ini', home / f'.{device}.owner')
    for path in paths:
        if path.resolve().parent != resolved_home:
            raise ValueError(f'Đường dẫn máy ảo đã bị chuyển hướng ({path}).')
    return paths


def owns_storage(marker, key):
    return bool(key and marker.is_file() and marker.read_bytes() == key.encode('ascii'))


_EMU_CAPS_CACHE = {}


def _emulator_capabilities(emulator_path):
    """Detect supported CLI flags & advancedFeatures for the installed Emulator (handles 35.x/36.x/37.x safely)."""
    key = str(emulator_path)
    cached = _EMU_CAPS_CACHE.get(key)
    if cached is not None:
        return cached
    caps = {'crash_report_mode': False, 'allow_host_audio': False, 'features': set()}
    emu_path = Path(emulator_path)
    if emu_path.is_file():
        # 1. Read lib/advancedFeatures.ini (instant, 0ms) to know exact supported -feature names
        adv_ini = emu_path.parent / 'lib' / 'advancedFeatures.ini'
        with contextlib.suppress(OSError):
            for ln in adv_ini.read_text(encoding='utf-8', errors='replace').splitlines():
                s = ln.strip()
                if s and not s.startswith('#') and '=' in s:
                    caps['features'].add(s.split('=', 1)[0].strip())
        # 2. Check -help-all for supported CLI flags across Emulator 35.x / 36.x / 37.x
        try:
            proc = subprocess.run(
                [str(emu_path), '-help-all'],
                capture_output=True, text=True, encoding='utf-8', errors='replace',
                timeout=6, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW_FLAGS,
            )
            help_text = (proc.stdout or '') + (proc.stderr or '')
            caps['crash_report_mode'] = '-crash-report-mode' in help_text
            caps['allow_host_audio'] = '-allow-host-audio' in help_text
        except (OSError, subprocess.SubprocessError):
            caps['crash_report_mode'] = False
            caps['allow_host_audio'] = False
    _EMU_CAPS_CACHE[key] = caps
    return caps


def _ensure_high_perf_gpu_windows(exe_path):
    """Register High Performance discrete GPU preference (GpuPreference=2) in HKCU for dual-GPU Windows laptops."""
    if not IS_WINDOWS or winreg is None:
        return
    try:
        target = str(Path(exe_path).resolve())
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            r'Software\Microsoft\DirectX\UserGpuPreferences',
            0,
            winreg.KEY_READ | winreg.KEY_SET_VALUE,
        ) as key:
            try:
                current, _ = winreg.QueryValueEx(key, target)
            except FileNotFoundError:
                current = None
            if current != 'GpuPreference=2;':
                winreg.SetValueEx(key, target, 0, winreg.REG_SZ, 'GpuPreference=2;')
    except OSError:
        pass


def _set_process_priority(proc, level):
    """Adjust QEMU process priority on Windows ('above_normal', 'normal', 'below_normal')."""
    if not IS_WINDOWS or proc is None:
        return
    cls_map = {
        'above_normal': 0x00008000,
        'normal': 0x00000020,
        'below_normal': 0x00004000,
    }
    prio = cls_map.get(level)
    if not prio:
        return
    try:
        pid = proc.pid
        if not pid:
            return
        handle = ctypes.windll.kernel32.OpenProcess(0x0200, False, int(pid))
        if handle:
            try:
                ctypes.windll.kernel32.SetPriorityClass(handle, prio)
            finally:
                ctypes.windll.kernel32.CloseHandle(handle)
    except Exception:
        pass


class VirtualizationError(RuntimeError):
    """Raised when host hardware virtualization (WHPX/AEHD/BIOS VT-x/KVM/HVF) is not ready."""

    def __init__(self, message, kind='whpx_missing'):
        super().__init__(message)
        self.kind = kind


AEHD_RELEASE_URL = 'https://github.com/google/android-emulator-hypervisor-driver/releases/download/v2.2/aehd-windows_v2_2_0.zip'
AEHD_RELEASE_SHA256 = 'd3468debb88c706c5f45d2909d19a8db775ce9b31d9458579c705bdfc29d8a19'


def _prepare_google_aehd_dir():
    """Download and verify Google's official signed AEHD v2.2 driver (~172 KB) as fallback for Windows Ghost/Lite."""
    aehd_dir = DATA / 'aehd'
    bat = aehd_dir / 'silent_install.bat'
    if bat.is_file() and (aehd_dir / 'aehd.Sys').is_file():
        return aehd_dir
    try:
        import hashlib
        import urllib.request
        from android_setup import _ssl_context

        req = urllib.request.Request(AEHD_RELEASE_URL, headers={'User-Agent': f'VietDroid/{APP_VERSION}'})
        with urllib.request.urlopen(req, timeout=18, context=_ssl_context()) as resp:
            payload = resp.read()
        if hashlib.sha256(payload).hexdigest().lower() != AEHD_RELEASE_SHA256:
            return None
        tmp_dir = DATA / 'aehd.tmp'
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)
        tmp_dir.mkdir(parents=True, exist_ok=True)
        zip_path = tmp_dir / 'aehd.zip'
        zip_path.write_bytes(payload)
        with zipfile.ZipFile(zip_path) as zf:
            for member in zf.namelist():
                base = Path(member).name
                if base and not member.endswith('/'):
                    (tmp_dir / base).write_bytes(zf.read(member))
        with contextlib.suppress(OSError):
            zip_path.unlink()
        if aehd_dir.exists():
            shutil.rmtree(aehd_dir, ignore_errors=True)
        tmp_dir.replace(aehd_dir)
        return aehd_dir if bat.is_file() else None
    except Exception:
        return None


def launch_windows_whpx_fix():
    """Launch an elevated official Microsoft DISM + Google AEHD fallback helper to enable Windows virtualization."""
    if not IS_WINDOWS:
        return False, 'Chức năng bật ảo hóa tự động chỉ áp dụng trên Windows.'
    DATA.mkdir(parents=True, exist_ok=True)
    aehd_dir = _prepare_google_aehd_dir()
    aehd_bat = str(aehd_dir / 'silent_install.bat') if aehd_dir else ''
    script = DATA / 'enable-whpx.cmd'
    lines = [
        '@echo off',
        'chcp 65001 >nul',
        'title VietDroid - Bat ao hoa Windows (WHPX + AEHD)',
        'echo ==============================================================',
        'echo   VIETDROID - BAT TU DONG AO HOA WINDOWS (WHPX / GOOGLE AEHD)',
        'echo ==============================================================',
        'echo.',
        'set "WHPX_OK=0"',
        'echo [1/3] Dang bat Windows Hypervisor Platform (HypervisorPlatform)...',
        'dism /Online /Enable-Feature /FeatureName:HypervisorPlatform /All /NoRestart',
        'if %errorlevel%==0 set "WHPX_OK=1"',
        'if %errorlevel%==3010 set "WHPX_OK=1"',
        'echo.',
        'echo [2/3] Dang bat Virtual Machine Platform (VirtualMachinePlatform)...',
        'dism /Online /Enable-Feature /FeatureName:VirtualMachinePlatform /All /NoRestart',
        'echo.',
        'if "%WHPX_OK%"=="1" (',
        '  echo [3/3] Dang dat hypervisorlaunchtype = auto...',
        '  bcdedit /set hypervisorlaunchtype auto',
        '  echo.',
        '  echo ==============================================================',
        '  echo   DA BAT XONG WINDOWS HYPERVISOR PLATFORM (WHPX)!',
        '  echo   QUAN TRONG: Hay bam RESTART (Khoi dong lai) Windows 1 lan.',
        '  echo   (Khong bam Shut down vi Fast Startup se khong nap driver moi)',
        '  echo ==============================================================',
        ') else (',
        '  echo [!] Ban Windows nay khong co san tinh nang HypervisorPlatform (Windows Lite/Ghost).',
    ]
    if aehd_bat:
        lines.extend([
            '  echo [3/3] Dang tu dong cai driver ao hoa chinh chu Google (AEHD v2.2)...',
            f'  pushd "{aehd_dir}"',
            '  call silent_install.bat',
            '  popd',
            '  echo.',
            '  echo ==============================================================',
            '  echo   DA CHAY CAI DAT DRIVER GOOGLE AEHD!',
            '  echo   Neu thay "STATE: 4 RUNNING" la ban mo may ao duoc ngay.',
            '  echo   Neu bao loi xung dot Hyper-V, hay Restart Windows 1 lan.',
            '  echo ==============================================================',
        ])
    else:
        lines.extend([
            '  echo [!] Khong tai duoc goi du phong Google AEHD (kiem tra mang internet).',
        ])
    lines.extend([
        ')',
        'echo.',
        'echo Huong dan chi tiet (BIOS VT-x / SVM): https://vietdroid.com/va-loi/windows/loi-ao-hoa-whpx/',
        'echo.',
        'pause',
    ])
    script.write_bytes(('\r\n'.join(lines) + '\r\n').encode('utf-8'))
    rc = ctypes.windll.shell32.ShellExecuteW(None, 'runas', 'cmd.exe', f'/c "{script}"', None, 1)
    if rc <= 32:
        return False, 'Bạn đã hủy quyền Admin (UAC). Hãy bấm lại "⚡ Bật ảo hóa tự động" rồi chọn Yes, hoặc xem hướng dẫn tại vietdroid.com/va-loi/windows/loi-ao-hoa-whpx/.'
    return True, 'Đã mở cửa sổ Admin tự bật WHPX (có tự động cài dự phòng Google AEHD cho Windows Ghost/Lite). Chạy xong hãy bấm Restart (Khởi động lại) Windows 1 lần — xem thêm: vietdroid.com/va-loi/windows/loi-ao-hoa-whpx/.'


def classify_windows_accel_failure(output):
    """Classify emulator -accel-check output on Windows into ('bios_disabled' | 'whpx_missing', detail)."""
    lines = [
        ln.strip() for ln in str(output or '').splitlines()
        if ln.strip() and ln.strip().lower() not in ('accel', 'accel:')
    ]
    detail = ' '.join(lines)[:160]
    lower = detail.lower()
    first_code = lines[0] if lines and lines[0].isdigit() else ''
    if (
        first_code in ('1', '2', '3')
        or any(k in lower for k in ('bios', 'vt-x is disabled', 'svm is disabled', 'not supported by cpu', 'does not support'))
    ):
        return 'bios_disabled', detail
    return 'whpx_missing', detail


class Android:
    def __init__(self, sdk, index=1, settings=None):
        self.index = index
        self.log = DATA / 'logs' / f'May-{index}.log'
        settings = settings if isinstance(settings, dict) else {}
        model_id = settings.get('model')
        self.model_id = model_id if isinstance(model_id, str) and model_id in DEVICE_MODELS else DEFAULT_MODEL
        raw_api = settings.get('api_level', DEFAULT_API_LEVEL)
        self.api_level = normalize_api_level(raw_api, strict=True)
        if DEVICE_MODELS[self.model_id].category in ('android_tv', 'google_tv'):
            self.api_level = DEFAULT_API_LEVEL
        self._explicit_api_level = ('api_level' in settings) or (self.api_level != DEFAULT_API_LEVEL)
        self.device = avd_device_name(index, self.api_level)
        self.avd_home = storage_home(settings.get('avd_home'))
        self.device_dir = self.avd_home / f'{self.device}.avd'
        self.set_sdk(sdk)
        self.name = machine_name(settings.get('name')) or f'Máy {index}'
        self.profile = settings.get('profile', recommended_profile())
        raw_graphics = settings.get('graphics', 'Tự động' if IS_MACOS else 'GPU của máy')
        self.graphics = LEGACY_GRAPHICS_MAP.get(raw_graphics, raw_graphics)
        self.automatic_graphics = 'auto'
        self.report_model = settings.get('report_model') is True
        product = settings.get('fingerprint_product')
        self.fingerprint_product = product if product == 'android_x86_64' else None
        build_key = settings.get('build_key')
        self.build_key = build_key if isinstance(build_key, str) and re.fullmatch(r'[0-9a-f]{16}', build_key) else None
        self.active_fingerprint = None
        guest_serial = settings.get('guest_serial')
        self.guest_serial = guest_serial if isinstance(guest_serial, str) and re.fullmatch(r'VD[0-9A-F]{16}', guest_serial) else None
        self.radio = RadioProfile.from_settings(settings['radio']) if 'radio' in settings else None
        if self.profile not in PROFILES:
            self.profile = recommended_profile()
        if self.graphics not in GRAPHICS:
            self.graphics = 'Tự động'
        self.audio = settings.get('audio', PROFILES[self.profile].audio) is True
        self.mic_enabled = True
        self.camera_front = 'auto'
        self.camera_back = 'auto'
        raw_tags = settings.get('tags', [])
        if isinstance(raw_tags, list):
            self.tags = [str(x).strip()[:24] for x in raw_tags if str(x).strip()][:8]
        else:
            self.tags = []
        self.clipboard_sync = True
        self.mcp_enabled = settings.get('mcp_enabled') is True
        self.fullscreen = False
        self._pre_fullscreen = None
        self._fullscreen_monitor = None
        self._fs_last_orient = None
        self._fs_last_rescale_at = 0.0
        saved_storage = settings.get('storage_gb', DEFAULT_STORAGE_GB)
        try:
            saved_storage = int(saved_storage)
        except (TypeError, ValueError):
            saved_storage = DEFAULT_STORAGE_GB
        self.storage_gb = saved_storage if saved_storage in STORAGE_OPTIONS else DEFAULT_STORAGE_GB
        self.auto_clean_ram = settings.get('auto_clean_ram') is True
        self.eco_mode = False
        self.last_ram_clean = 0.0
        self.root_mode = (settings.get('root_mode') is True) and (self.api_level == DEFAULT_API_LEVEL) and not self.is_tv
        saved_proxy_mode = str(settings.get('proxy_mode', 'none')).strip().lower()
        self.proxy_mode = saved_proxy_mode if saved_proxy_mode in PROXY_MODE_LABELS else 'none'
        self.proxy_address = str(settings.get('proxy_address', '')).strip()
        self.proxy_bridge = None
        self.proxy_geo = None
        self.proxy_applied = False
        self.root_elevated = False
        self.process = None
        self.engine_alias = None
        self.direct_qemu = False
        self.abort_cleanup_attempted = False
        self.serial = None
        self.port = None
        self.started = 0
        self.booted = False
        self.eco_mode = False
        self.always_on_top = False
        self.fullscreen = False
        self._pre_fullscreen = None
        self._fullscreen_monitor = None
        self._fs_last_orient = None
        self._fs_last_rescale_at = 0.0
        self._applied_priority = None
        self._ramdisk_patched = False
        self.last_ram_clean = 0.0
        self.awaiting_ui = False
        self.reconnected = False
        self.window_centered = False
        self._centered_size = None
        self._centered_at = 0.0
        self.emulator_window = None
        self.emulator_thread = 0
        self.busy = False
        self.headless_task = False
        self._applied_priority = None
        self.gpu_fallback_tried = False
        self._ramdisk_patched = False
        self.probe = None
        self._shake_lock = threading.Lock()
        self.shaking = False
        self._shake_stop = threading.Event()
        self._shake_thread = None
        self.always_on_top = False
        self.status = ('Đã dừng', 'Bấm Khởi động, sau đó mở CH Play.')

    def set_sdk(self, sdk):
        self.sdk = sdk
        self.emulator = sdk / 'emulator' / f'emulator{EXE_SUFFIX}'
        self.adb = sdk / 'platform-tools' / f'adb{EXE_SUFFIX}'
        env = dict(os.environ, ANDROID_HOME=str(sdk), ANDROID_SDK_ROOT=str(sdk), ANDROID_AVD_HOME=str(self.avd_home))
        ensure_android_user_dir(env)
        if IS_MACOS:
            env.setdefault('ADB_LIBUSB', '1')
        self.env = env

    def settings(self):
        settings = {'index': self.index, 'model': self.model_id, 'report_model': self.report_model, 'profile': self.profile,
                    'graphics': self.graphics, 'audio': self.audio, 'storage_gb': self.storage_gb}
        if self.name != f'Máy {self.index}':
            settings['name'] = self.name
        if self.fingerprint_product:
            settings['fingerprint_product'] = self.fingerprint_product
        if self.guest_serial:
            settings['guest_serial'] = self.guest_serial
        if self.build_key:
            settings['build_key'] = self.build_key
        if self.radio:
            settings['radio'] = self.radio._asdict()
        if self._explicit_api_level:
            settings['api_level'] = self.api_level
        if self.avd_home != AVDS:
            settings['avd_home'] = str(self.avd_home)
        if self.root_mode and self.api_level == DEFAULT_API_LEVEL:
            settings['root_mode'] = True
        if self.auto_clean_ram:
            settings['auto_clean_ram'] = True
        if self.proxy_mode != 'none':
            settings['proxy_mode'] = self.proxy_mode
        if self.proxy_address:
            settings['proxy_address'] = self.proxy_address
        if self.tags:
            settings['tags'] = list(self.tags)
        if self.mcp_enabled:
            settings['mcp_enabled'] = True
        return settings

    @contextlib.contextmanager
    def reserve_storage(self):
        if self.avd_home == AVDS:
            yield
            return
        directory, descriptor, marker = external_storage(self.index, self.avd_home, self.api_level)
        if descriptor.exists():
            raise FileExistsError(f'Thư mục đã có cấu hình của máy số {self.index}. Hãy chọn nơi lưu khác.')
        directory.mkdir()
        created_marker = False
        try:
            with marker.open('xb') as owner:
                created_marker = True
                owner.write(self.build_key.encode('ascii'))
            yield
        except BaseException:
            if created_marker:
                with contextlib.suppress(OSError):
                    marker.unlink()
            with contextlib.suppress(OSError):
                directory.rmdir()
            raise

    @property
    def model(self):
        return DEVICE_MODELS[self.model_id]

    @property
    def category(self):
        return self.model.category

    @property
    def is_tv(self):
        return self.category in ('android_tv', 'google_tv')

    @property
    def is_tablet(self):
        return self.category == 'tablet'

    @property
    def android_version_label(self):
        return ANDROID_VERSION_LABELS.get(self.api_level, f'Android (API {self.api_level})')

    @property
    def api_label(self):
        return f'{self.android_version_label} · API {self.api_level}'

    @property
    def image_mode(self):
        if self.is_tv:
            return self.category
        if self.api_level == 36:
            return 'playstore_36'
        return 'root' if self.root_mode else 'playstore'

    @property
    def image_abi(self):
        return TV_ABI if self.is_tv else ANDROID_ABI

    @property
    def image_cpu_arch(self):
        if self.image_abi == 'arm64-v8a':
            return 'arm64'
        return 'x86' if self.image_abi == 'x86' else 'x86_64'

    def display_settings(self, profile):
        model = self.model
        if self.is_tv:
            if profile.unlimited or profile.width <= 0:
                width, height = model.width, model.height
                density = 640 if width >= 3840 else (320 if width >= 1920 else 213)
            elif profile.width >= 720:
                width, height, density = 1920, 1080, 320
            else:
                width, height, density = 1280, 720, 213
            return DisplaySettings(width, height, density, min(model.max_refresh_rate, profile.max_refresh_rate))
        if self.is_tablet:
            if profile.unlimited or profile.width <= 0:
                width, height = model.width, model.height
                raw_density = round(math.hypot(width, height) / model.diagonal)
            else:
                width = 1920 if profile.width >= 720 else (1280 if profile.width >= 480 else 1024)
                height = 2 * round(width * model.height / (2 * model.width))
                raw_density = round(math.hypot(width, height) / model.diagonal)
            # Keep smallest-width >= 600dp so Android 14 automatically activates real Tablet UI (taskbar, 2-pane Settings).
            max_tablet_dpi = max(120, int(min(width, height) * 160 / 600))
            density = max(120, min(raw_density, profile.max_density, max_tablet_dpi))
            return DisplaySettings(width, height, density, min(model.max_refresh_rate, profile.max_refresh_rate))
        if profile.unlimited or profile.width <= 0:
            width, height = model.width, model.height
            density = round(math.hypot(width, height) / model.diagonal)
            return DisplaySettings(width, height, min(density, profile.max_density),
                                   min(model.max_refresh_rate, profile.max_refresh_rate))
        height = 2 * round(profile.width * model.height / (2 * model.width))
        density = round(math.hypot(profile.width, height) / model.diagonal)
        return DisplaySettings(profile.width, height, min(density, profile.max_density),
                               min(model.max_refresh_rate, profile.max_refresh_rate))

    def allocated_cores(self, profile):
        host_cores = os.cpu_count() or 4
        if profile.unlimited or profile.cores <= 0:
            # Cap QEMU WHPX/KVM vCPUs at 8: >8 vCPUs degrades scheduling & stalls multi-VM hosts.
            return min(8, max(1, host_cores))
        return min(profile.cores, DEVICE_MODELS[self.model_id].cpu_cores, host_cores)

    def allocated_memory(self, profile):
        mem = host_memory_status()
        ram_mb = mem['total_mb'] or host_memory_mb()
        avail_phys = mem['avail_phys_mb']
        if not profile.unlimited and profile.memory > 0:
            # Give Balanced ('Mượt') 4 GB RAM on >= 12 GB hosts when >= 5.5 GB physical RAM is free
            if profile.memory == 3072 and profile.max_refresh_rate >= 60 and ram_mb >= 12288:
                if avail_phys <= 0 or avail_phys >= 5500:
                    return 4096
            return profile.memory
        if ram_mb <= 0:
            return 8192
        # Allocate up to ~75% of host RAM, capped at 12 GB (optimal ceiling for Android 14 x86_64)
        max_safe = min(ram_mb * 3 // 4, max(4096, ram_mb - 2048))
        rounded = (max_safe // 512) * 512
        return max(4096, min(12288, rounded))

    def _preferred_priority_level(self, profile=None):
        if self.eco_mode:
            return 'below_normal'
        prof = profile if profile is not None else PROFILES.get(self.profile)
        if prof is None:
            return 'normal'
        if prof.max_refresh_rate <= 24:
            return 'below_normal'
        if prof.unlimited or prof.max_refresh_rate >= 60:
            return 'above_normal'
        return 'normal'

    @property
    def renderer(self):
        return self.automatic_graphics if self.graphics == 'Tự động' else GRAPHICS[self.graphics]

    @property
    def image_dir(self):
        if self.category == 'android_tv':
            return ANDROID_TV_IMAGE
        if self.category == 'google_tv':
            return GOOGLE_TV_IMAGE
        if self.api_level == 36:
            return IMAGE_36
        return ROOT_IMAGE if self.root_mode else IMAGE

    def _check_avd_api_conflict(self):
        """Guard against silently switching Android API level on an existing AVD userdata directory."""
        expected_tag = f'android-{self.api_level}'
        ini_path = self.avd_home / f'{self.device}.ini'
        if ini_path.is_file():
            with contextlib.suppress(OSError):
                for ln in ini_path.read_text(encoding='utf-8', errors='replace').splitlines():
                    if ln.startswith('target='):
                        found = ln.split('=', 1)[1].strip()
                        if found.startswith('android-') and found != expected_tag:
                            raise RuntimeError(
                                f'Xung đột phiên bản Android tại {ini_path.name}: AVD hiện có đang là {found} '
                                f'nhưng cấu hình máy yêu cầu {expected_tag}. VietDroid đã dừng để bảo vệ dữ liệu cũ.'
                            )
        cfg_path = self.device_dir / 'config.ini'
        if cfg_path.is_file():
            with contextlib.suppress(OSError):
                for ln in cfg_path.read_text(encoding='utf-8', errors='replace').splitlines():
                    if ln.startswith('image.sysdir.1='):
                        sysdir = ln.split('=', 1)[1].strip().replace('\\', '/')
                        m = re.search(r'system-images/(android-\d+)/', sysdir)
                        if m and m.group(1) != expected_tag:
                            raise RuntimeError(
                                f'Xung đột phiên bản Android tại {self.device_dir.name}: dữ liệu hiện có thuộc {m.group(1)} '
                                f'nhưng cấu hình máy yêu cầu {expected_tag}. VietDroid đã dừng để bảo vệ dữ liệu cũ.'
                            )

    @property
    def installed(self):
        return all(path.is_file() for path in (self.emulator, self.adb, self.sdk / self.image_dir / 'system.img'))

    @staticmethod
    def _file_disk_bytes(path):
        try:
            if IS_WINDOWS:
                k32 = ctypes.WinDLL('kernel32', use_last_error=True)
                fn = k32.GetCompressedFileSizeW
                fn.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint32)]
                fn.restype = ctypes.c_uint32
                hi = ctypes.c_uint32(0)
                ctypes.set_last_error(0)
                lo = int(fn(str(path), ctypes.byref(hi)))
                if lo != 0xFFFFFFFF or ctypes.get_last_error() == 0:
                    return (int(hi.value) << 32) | (lo & 0xFFFFFFFF)
            st = path.stat()
            if hasattr(st, 'st_blocks'):
                return max(0, int(st.st_blocks) * 512)
            return max(0, int(st.st_size))
        except OSError:
            return 0

    def actual_storage_gb(self):
        """Read true virtual partition capacity (GB) from QCOW2 header in <0.1ms (works even while VM runs)."""
        qcow = self.device_dir / 'userdata-qemu.img.qcow2'
        if qcow.is_file():
            try:
                with qcow.open('rb') as fh:
                    hdr = fh.read(32)
                if len(hdr) >= 32 and hdr[:4] == b'QFI\xfb':
                    vsize = int.from_bytes(hdr[24:32], 'big')
                    if vsize >= 1024 ** 3:
                        return max(1, int(round(vsize / (1024 ** 3))))
            except OSError:
                pass
        return int(self.storage_gb)

    def disk_usage_bytes(self):
        if not self.device_dir.is_dir():
            return 0
        total = 0
        try:
            for root_dir, _dirs, files in os.walk(self.device_dir):
                root_path = Path(root_dir)
                for fname in files:
                    total += self._file_disk_bytes(root_path / fname)
        except OSError:
            return 0
        return total

    def memory_usage_mb(self):
        if not self.running or self.process is None:
            return 0
        pid = self.process.pid
        if IS_WINDOWS:
            try:
                class _PMC(ctypes.Structure):
                    _fields_ = [
                        ('cb', wintypes.DWORD),
                        ('PageFaultCount', wintypes.DWORD),
                        ('PeakWorkingSetSize', ctypes.c_size_t),
                        ('WorkingSetSize', ctypes.c_size_t),
                        ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                        ('PagefileUsage', ctypes.c_size_t),
                        ('PeakPagefileUsage', ctypes.c_size_t),
                    ]
                hproc = ctypes.windll.kernel32.OpenProcess(0x0400 | 0x0010, False, pid)
                if hproc:
                    try:
                        pmc = _PMC(cb=ctypes.sizeof(_PMC))
                        if ctypes.windll.psapi.GetProcessMemoryInfo(hproc, ctypes.byref(pmc), pmc.cb):
                            return int(round(pmc.WorkingSetSize / (1024 * 1024)))
                    finally:
                        ctypes.windll.kernel32.CloseHandle(hproc)
            except Exception:
                return 0
        elif IS_LINUX:
            with contextlib.suppress(OSError, ValueError):
                parts = Path(f'/proc/{pid}/statm').read_text().split()
                if len(parts) >= 2:
                    return int(round(int(parts[1]) * os.sysconf('SC_PAGE_SIZE') / (1024 * 1024)))
        elif IS_MACOS:
            with contextlib.suppress(Exception):
                out = subprocess.check_output(['ps', '-o', 'rss=', '-p', str(pid)], text=True, timeout=2).strip()
                if out.isdigit():
                    return int(round(int(out) / 1024))
        return 0

    def get_foreground_info(self):
        if not self.running or not self.booted or not self.serial:
            return '', 0, 0, 0
        code, out = self.run(
            [
                self.adb, '-s', self.serial, 'shell',
                'dumpsys window displays | grep -E "mCurrentFocus|mFocusedApp|mCurrentRotation|cur="; '
                'wm size',
            ],
            4,
        )
        if code != 0 or not out:
            return '', 0, 0, 0
        pkg = ''
        m = re.search(r'mCurrentFocus=Window\{[^\}]*\s+([A-Za-z0-9_.]+)/', out)
        if not m:
            m = re.search(r'mFocusedApp=ActivityRecord\{[^\}]*\s+([A-Za-z0-9_.]+)/', out)
        if m:
            pkg = m.group(1)
        rot = 0
        rm = re.search(r'mCurrentRotation=ROTATION_(\d+)', out)
        if rm:
            rot = {'0': 0, '90': 1, '180': 2, '270': 3}.get(rm.group(1), 0)
        w, h = 0, 0
        sm = re.search(r'cur=(\d+)x(\d+)', out)
        if sm:
            w, h = int(sm.group(1)), int(sm.group(2))
        else:
            sm2 = re.search(r'Physical size:\s*(\d+)x(\d+)', out)
            if sm2:
                w, h = int(sm2.group(1)), int(sm2.group(2))
                if rot in (1, 3):
                    w, h = h, w
        return pkg, rot, w, h

    def clean_ram(self):
        if not self.running or not self.booted or not self.serial:
            return False, 'Máy ảo chưa khởi động xong để dọn RAM.'
        fg_pkg, _, _, _ = self.get_foreground_info()
        with contextlib.suppress(Exception):
            self.run([self.adb, '-s', self.serial, 'shell', 'logcat', '-c'], 5)
        with contextlib.suppress(Exception):
            self.run([self.adb, '-s', self.serial, 'shell', 'pm', 'trim-caches', '512M'], 12)
        bg_candidates = (
            'com.google.android.gms',
            'com.android.vending',
            'com.android.chrome',
            'com.google.android.googlequicksearchbox',
            'com.google.android.apps.photos',
            'com.google.android.youtube',
        )
        trimmed = 0
        for pkg in bg_candidates:
            if pkg and pkg != fg_pkg:
                c, _ = self.run([self.adb, '-s', self.serial, 'shell', 'am', 'send-trim-memory', pkg, 'RUNNING_CRITICAL'], 3)
                if c == 0:
                    trimmed += 1
        self.last_ram_clean = time.monotonic()
        ram_now = self.memory_usage_mb()
        ram_txt = f' · RAM hiện tại {ram_now / 1024:.1f} GB' if ram_now else ''
        return True, f'Đã xả cache & dọn {trimmed} tiến trình nền (giữ nguyên game đang mở){ram_txt}.'

    def detect_actual_gpu_mode(self):
        """Inspect current emulator log to detect if GPU unexpectedly fell back to slow CPU software rendering."""
        if self.graphics in ('Phần mềm ổn định (SwANGLE - CPU)', 'Kết xuất bằng CPU'):
            return 'software_selected'
        try:
            if not self.log.is_file():
                return 'unknown'
            with self.log.open('r', encoding='utf-8', errors='replace') as fh:
                head = fh.read(32768).lower()
            if any(k in head for k in (
                'falling back to software',
                'swiftshader_indirect',
                'gpu mode swiftshader',
                'renderer: google swiftshader',
                'renderer: llvmpipe',
                'failed to initialize host gpu',
            )):
                return 'cpu_fallback'
            return 'gpu'
        except OSError:
            return 'unknown'

    def apply_performance_tuning(self):
        """One-shot safe Android guest tuning after boot: 2x snappier animations, native app freezer, less logging."""
        if not self.running or not self.booted or not self.serial:
            return False
        anim = '0' if self.eco_mode else '0.5'
        cmds = (
            f'settings put global window_animation_scale {anim}',
            f'settings put global transition_animation_scale {anim}',
            f'settings put global animator_duration_scale {anim}',
            'settings put global cached_apps_freezer enabled',
            'settings put global activity_starts_logging_enabled 0',
            'settings put secure send_action_app_error 0',
        )
        code, _ = self.command('shell', '; '.join(cmds), timeout=8)
        return code == 0

    def set_eco_mode(self, enabled):
        if not self.running or not self.booted or not self.serial:
            return False, 'Máy ảo chưa khởi động xong để bật chế độ Treo game.'
        enabled = bool(enabled)
        scale = '0' if enabled else '0.5'
        bright = '15' if enabled else '180'
        cmds = (
            f'settings put global window_animation_scale {scale}',
            f'settings put global transition_animation_scale {scale}',
            f'settings put global animator_duration_scale {scale}',
            f'settings put system screen_brightness {bright}',
        )
        self.run([self.adb, '-s', self.serial, 'shell', '; '.join(cmds)], 6)
        if enabled:
            self.clean_ram()
        self.eco_mode = enabled
        _set_process_priority(self.process, self._preferred_priority_level())
        if enabled:
            return True, 'Đã bật Treo game (Eco): tắt hiệu ứng, hạ ưu tiên CPU, xả cache & tự động dọn RAM mỗi 30 phút.'
        return True, 'Đã tắt Treo game (Eco): khôi phục hiệu năng, hiển thị và hiệu ứng bình thường.'

    def send_quick_key(self, action):
        self.require_connection()
        keycode = QUICK_CONTROL_KEYS.get(action)
        if not keycode:
            raise ValueError(f'Thao tác điều khiển không hợp lệ: {action}')
        code, output = self.command('shell', 'input', 'keyevent', keycode, timeout=6)
        if code != 0:
            raise RuntimeError(output or 'Không gửi được phím điều khiển tới máy ảo.')

    def rotate_display(self):
        self.require_connection()
        code, output = self.command('emu', 'rotate', timeout=6)
        if code != 0 or 'KO' in output:
            raise RuntimeError(output or 'Không xoay được màn hình máy ảo.')

    def _console_auth_token(self):
        candidates = [
            Path.home() / '.emulator_console_auth_token',
            self.avd_home.parent / '.emulator_console_auth_token',
        ]
        user_home = self.env.get('ANDROID_USER_HOME') if isinstance(self.env, dict) else ''
        if user_home:
            candidates.append(Path(user_home) / '.emulator_console_auth_token')
            candidates.append(Path(user_home).parent / '.emulator_console_auth_token')
        for path in candidates:
            if path.is_file():
                with contextlib.suppress(OSError):
                    token = path.read_text(encoding='utf-8').strip()
                    if token:
                        return token
        return ''

    def stop_shaking(self):
        with self._shake_lock:
            self._shake_stop.set()
            was = self.shaking
            self.shaking = False
        return was

    def toggle_shaking(self):
        """Toggle continuous natural randomized hand-shake ON/OFF."""
        with self._shake_lock:
            if self.shaking:
                self._shake_stop.set()
                self.shaking = False
                return False, 'Đã tắt lắc điện thoại.'
        self.require_connection()
        with self._shake_lock:
            if self.shaking:
                return True, 'Đang lắc điện thoại liên tục — bấm Lắc lần nữa để tắt.'
            self._shake_stop.clear()
            self.shaking = True
            t = threading.Thread(target=self._shake_loop, daemon=True)
            self._shake_thread = t
            t.start()
        return True, 'Đang lắc điện thoại liên tục (ngẫu nhiên như tay người) — bấm Lắc lần nữa để tắt.'

    def _shake_loop(self):
        """Continuous natural randomized 3-axis accelerometer + gyroscope shake until stopped."""
        was_auto_rotate = False
        try:
            rot_code, rot_out = self.command('shell', 'settings', 'get', 'system', 'accelerometer_rotation', timeout=3)
            if rot_code == 0 and rot_out.strip() == '1':
                was_auto_rotate = True
                with contextlib.suppress(Exception):
                    self.command('shell', 'settings', 'put', 'system', 'accelerometer_rotation', '0', timeout=3)

            rest_accel = '0:10:0'
            rest_gyro = '0:0:0'
            used_tcp = False

            def _next_natural_frame(step_idx):
                sign = 1 if (step_idx % 2 == 0) else -1
                # Subtle wave modulation + jitter so amplitude breathes naturally like a human wrist (~2.8g-4.5g)
                wave = 0.80 + 0.20 * math.sin(step_idx * 0.43 + random.uniform(-0.2, 0.2))
                intensity = max(0.68, min(1.12, wave + random.uniform(-0.08, 0.08)))
                ax = int(round(sign * random.uniform(20.0, 32.0) * intensity))
                ay = int(round(10.0 + sign * random.uniform(14.0, 24.0) * intensity))
                az_dir = sign if random.random() < 0.72 else -sign
                az = int(round(az_dir * random.uniform(16.0, 28.0) * intensity))
                gx = int(round(sign * random.uniform(4.0, 7.5) * intensity))
                gy = int(round(-sign * random.uniform(3.0, 6.5) * intensity))
                gz = int(round(az_dir * random.uniform(4.0, 7.5) * intensity))
                dt = random.uniform(0.052, 0.084)
                return f'{ax}:{ay}:{az}', f'{gx}:{gy}:{gz}', dt

            if self.port:
                sock = None
                try:
                    sock = socket.create_connection(('127.0.0.1', int(self.port)), timeout=1.5)
                    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    sock.settimeout(0.8)

                    def _read_resp():
                        chunks = []
                        while True:
                            try:
                                part = sock.recv(4096)
                            except socket.timeout:
                                break
                            if not part:
                                break
                            text = part.decode('utf-8', 'replace')
                            chunks.append(text)
                            joined = ''.join(chunks)
                            if re.search(r'(?:^|\r?\n)(?:OK|KO:)', joined):
                                break
                        return ''.join(chunks)

                    _read_resp()
                    token = self._console_auth_token()
                    if token:
                        sock.sendall(f'auth {token}\n'.encode('ascii'))
                        auth_resp = _read_resp()
                        if 'KO:' in auth_resp:
                            raise RuntimeError(auth_resp.strip())

                    sock.sendall(b'sensor get acceleration\n')
                    get_a = _read_resp()
                    ma = re.search(r'(-?\d+(?:[.,]\d+)?:-?\d+(?:[.,]\d+)?:-?\d+(?:[.,]\d+)?)', get_a)
                    if ma:
                        rest_accel = ma.group(1)

                    sock.sendall(b'sensor get gyroscope\n')
                    get_g = _read_resp()
                    mg = re.search(r'(-?\d+(?:[.,]\d+)?:-?\d+(?:[.,]\d+)?:-?\d+(?:[.,]\d+)?)', get_g)
                    if mg:
                        rest_gyro = mg.group(1)

                    avec0, gvec0, dt0 = _next_natural_frame(0)
                    sock.sendall(f'sensor set acceleration {avec0}\n'.encode('ascii'))
                    first_resp = _read_resp()
                    if 'KO:' in first_resp:
                        raise RuntimeError(first_resp.strip())
                    used_tcp = True
                    has_gyro = True
                    sock.sendall(f'sensor set gyroscope {gvec0}\n'.encode('ascii'))
                    if 'KO:' in _read_resp():
                        has_gyro = False

                    step = 1
                    try:
                        while not self._shake_stop.wait(dt0 if step == 1 else dt):
                            if not self.running or not self.booted:
                                break
                            avec, gvec, dt = _next_natural_frame(step)
                            step += 1
                            sock.sendall(f'sensor set acceleration {avec}\n'.encode('ascii'))
                            _read_resp()
                            if has_gyro:
                                sock.sendall(f'sensor set gyroscope {gvec}\n'.encode('ascii'))
                                _read_resp()
                    finally:
                        with contextlib.suppress(OSError):
                            sock.sendall(f'sensor set acceleration {rest_accel}\n'.encode('ascii'))
                            _read_resp()
                        if has_gyro:
                            with contextlib.suppress(OSError):
                                sock.sendall(f'sensor set gyroscope {rest_gyro}\n'.encode('ascii'))
                                _read_resp()
                except Exception:
                    if used_tcp:
                        pass
                finally:
                    if sock is not None:
                        with contextlib.suppress(OSError):
                            sock.close()

            if not used_tcp:
                step = 0
                try:
                    while not self._shake_stop.is_set() and self.running and self.booted:
                        avec, _gvec, dt = _next_natural_frame(step)
                        step += 1
                        code, out = self.command('emu', 'sensor', 'set', 'acceleration', avec, timeout=5)
                        if step == 1 and (code != 0 or 'KO' in out):
                            break
                        if self._shake_stop.wait(dt):
                            break
                finally:
                    with contextlib.suppress(Exception):
                        self.command('emu', 'sensor', 'set', 'acceleration', rest_accel, timeout=5)
        finally:
            if was_auto_rotate and self.running:
                with contextlib.suppress(Exception):
                    time.sleep(0.12)
                    self.command('shell', 'settings', 'put', 'system', 'accelerometer_rotation', '1', timeout=3)
            with self._shake_lock:
                self.shaking = False

    def shake_device(self):
        """Legacy one-shot helper: toggle continuous shake ON/OFF."""
        active, _msg = self.toggle_shaking()
        return active

    def capture_screenshot(self, out_dir=None):
        self.require_connection()
        target_dir = Path(out_dir) if out_dir else SCREENSHOTS_DIR
        target_dir.mkdir(parents=True, exist_ok=True)
        safe_stem = re.sub(r'[^A-Za-z0-9_-]+', '-', unicodedata.normalize('NFKD', self.name).encode('ascii', 'ignore').decode('ascii')).strip('-')
        safe_stem = safe_stem[:32] or f'May-{self.index}'
        stamp = time.strftime('%Y%m%d-%H%M%S')
        dest = target_dir / f'{safe_stem}-{stamp}.png'
        seq = 2
        while dest.exists():
            dest = target_dir / f'{safe_stem}-{stamp}-{seq}.png'
            seq += 1
        kwargs = {'creationflags': NO_WINDOW_FLAGS} if IS_WINDOWS else {}
        try:
            proc = subprocess.run(
                [str(self.adb), '-s', self.serial, 'exec-out', 'screencap', '-p'],
                env=self.env, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15, **kwargs,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError('Hết thời gian chờ chụp màn hình máy ảo.') from exc
        if proc.returncode != 0 or not proc.stdout.startswith(b'\x89PNG\r\n\x1a\n'):
            err_txt = proc.stderr.decode('utf-8', 'replace').strip()
            raise RuntimeError(err_txt or 'Máy ảo không trả về ảnh PNG hợp lệ.')
        dest.write_bytes(proc.stdout)
        return dest

    def compact_disk(self):
        if self.running:
            if self.booted and self.serial:
                with contextlib.suppress(Exception):
                    self.run([self.adb, '-s', self.serial, 'shell', 'sm', 'fstrim'], 20)
            self.stop()
            deadline = time.monotonic() + 15
            while self.running and time.monotonic() < deadline:
                time.sleep(0.25)
            if self.running:
                return False, 'Không dừng được máy ảo để thu gọn dung lượng. Hãy dừng máy thủ công rồi thử lại.'
        qemu_img = self.sdk / 'emulator' / f'qemu-img{EXE_SUFFIX}'
        if not qemu_img.is_file():
            return False, 'Không tìm thấy công cụ qemu-img trong thư mục Android SDK.'
        userdata = self.device_dir / 'userdata-qemu.img.qcow2'
        if not userdata.is_file():
            return False, 'Máy ảo này chưa có dữ liệu đĩa ảo để thu gọn.'
        before_bytes = userdata.stat().st_size
        tmp_path = self.device_dir / 'userdata-qemu.img.qcow2.compact'
        bak_path = self.device_dir / 'userdata-qemu.img.qcow2.bak'
        with contextlib.suppress(OSError):
            if tmp_path.exists():
                tmp_path.unlink()
        code, output = self.run([qemu_img, 'convert', '-O', 'qcow2', str(userdata), str(tmp_path)], 600)
        if code != 0 or not tmp_path.is_file():
            with contextlib.suppress(OSError):
                if tmp_path.exists():
                    tmp_path.unlink()
            return False, f'Không thu gọn được đĩa ảo: {output or "lỗi qemu-img convert"}'
        chk_code, chk_out = self.run([qemu_img, 'check', str(tmp_path)], 120)
        if chk_code != 0:
            with contextlib.suppress(OSError):
                tmp_path.unlink()
            return False, f'Kiểm tra toàn vẹn sau nén thất bại (dữ liệu gốc vẫn an toàn): {chk_out}'
        after_bytes = tmp_path.stat().st_size
        if after_bytes >= before_bytes - (20 * 1024 * 1024):
            with contextlib.suppress(OSError):
                tmp_path.unlink()
            return True, f'Ổ đĩa máy ảo đã gọn ({before_bytes / (1024 ** 3):.2f} GB) — giữ nguyên toàn bộ dữ liệu.'
        try:
            if bak_path.exists():
                bak_path.unlink()
            userdata.replace(bak_path)
            tmp_path.replace(userdata)
        except OSError as error:
            with contextlib.suppress(OSError):
                if not userdata.exists() and bak_path.exists():
                    bak_path.replace(userdata)
                if tmp_path.exists():
                    tmp_path.unlink()
            return False, f'Không thể thay thế tệp đĩa ảo (dữ liệu gốc vẫn an toàn): {error}'
        with contextlib.suppress(OSError):
            if bak_path.exists():
                bak_path.unlink()
        saved_mb = (before_bytes - after_bytes) / (1024 ** 2)
        return True, (
            f'Đã thu gọn từ {before_bytes / (1024 ** 3):.2f} GB → {after_bytes / (1024 ** 3):.2f} GB '
            f'(trả về {saved_mb:.0f} MB cho ổ cứng · giữ nguyên app & tài khoản).'
        )

    @property
    def running(self):
        return self.process is not None and self.process.poll() is None

    def run(self, arguments, timeout):
        kwargs = {'creationflags': NO_WINDOW_FLAGS} if IS_WINDOWS else {}
        try:
            result = subprocess.run(
                [str(arg) for arg in arguments], env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, encoding='utf-8', errors='replace', timeout=timeout,
                **kwargs,
            )
        except subprocess.TimeoutExpired:
            return -1, 'Đã hết thời gian chờ Android phản hồi.'
        return result.returncode, result.stdout.strip()

    def start(self, profile, graphics, audio, cold_boot=False, headless=False):
        if not self.installed:
            mode_labels = {
                'android_tv': 'Android TV 14',
                'google_tv': 'Google TV 14',
                'root': 'Android 14 Root (google_apis)',
                'playstore': 'Android 14 Google Play',
                'playstore_36': 'Android 16 Google Play',
            }
            label = mode_labels[self.image_mode]
            raise RuntimeError(f'Cần Android Emulator, Platform-Tools và {label} ({self.image_abi}).')
        self._check_avd_api_conflict()
        if self.running:
            raise RuntimeError('Android đang chạy.')
        code, output = self.run([self.emulator, '-accel-check'], 10)
        if code or '0' not in [line.strip() for line in output.splitlines()]:
            if IS_MACOS:
                raise VirtualizationError('Máy Mac chưa hỗ trợ Hypervisor.framework hoặc bản macOS quá cũ cho Android Emulator.', kind='other')
            if IS_LINUX:
                raise VirtualizationError('Máy Linux cần bật KVM (/dev/kvm). Chạy: sudo usermod -aG kvm $USER rồi đăng nhập lại.', kind='other')
            kind, detail = classify_windows_accel_failure(output)
            if kind == 'bios_disabled':
                raise VirtualizationError(
                    f'BIOS máy tính chưa bật ảo hóa CPU (VT-x / AMD SVM) ({detail or "cài đặt BIOS"}). '
                    'Đây là cài đặt phần cứng máy tính, không phải lỗi VietDroid — xem hướng dẫn bật BIOS tại vietdroid.com/va-loi/windows/loi-ao-hoa-whpx/.',
                    kind='bios_disabled',
                )
            raise VirtualizationError(
                'Windows chưa bật xong ảo hóa phần cứng (WHPX / Google AEHD) — đây là cài đặt của Windows, không phải lỗi VietDroid. '
                'Bấm "⚡ Bật ảo hóa tự động" ở thanh thông báo phía trên rồi bấm Restart Windows 1 lần (không bấm Shut down), hoặc xem vietdroid.com/va-loi/windows/loi-ao-hoa-whpx/.',
                kind='whpx_missing',
            )

        proxy_url = None
        bridge = None
        proxy_geo = None
        if self.proxy_mode != 'none':
            spec = parse_proxy(self.proxy_address, default_scheme=self.proxy_mode)
            if spec is None:
                raise RuntimeError('Bạn đã bật Proxy nhưng chưa nhập địa chỉ (ví dụ: ip:port hoặc ip:port:user:pass).')
            # Always route through LocalProxyBridge (both HTTP and SOCKS5) so Android global http_proxy
            # can use 10.0.2.2:<port> cleanly with zero auth prompts and zero Chrome QUIC/UDP leaks.
            bridge = LocalProxyBridge(spec)
            proxy_url = bridge.start()
            with contextlib.suppress(Exception):
                proxy_geo = test_proxy(spec, timeout=6)

        try:
            image_root = self.sdk / self.image_dir
            model = DEVICE_MODELS[self.model_id]
            boot_properties = {}
            if self.report_model:
                boot_properties['ro.product.model'] = model.android_model
                if model.code:
                    boot_properties['ro.product.brand'] = model.manufacturer
                    boot_properties['ro.product.manufacturer'] = model.manufacturer
                if self.is_tablet:
                    boot_properties['ro.build.characteristics'] = 'tablet'
                elif self.is_tv:
                    boot_properties['ro.build.characteristics'] = 'tv'
            self.active_fingerprint = None
            if self.build_key:
                base = dict(line.split('=', 1) for line in (image_root / 'build.prop').read_text(encoding='utf-8').splitlines()
                            if '=' in line and not line.startswith('#'))
                abi = self.image_abi
                default_product = 'android_arm64' if abi == 'arm64-v8a' else ('android_x86' if abi == 'x86' else 'android_x86_64')
                product = self.fingerprint_product or (self.model_id if self.report_model else default_product)
                device_tag = 'emu64a' if abi == 'arm64-v8a' else ('emux86' if abi == 'x86' else 'emu64xa')
                release = base.get('ro.build.version.release')
                build_id = base.get('ro.build.id')
                if not release or not build_id:
                    raise RuntimeError('Ảnh Android thiếu thông tin bản build để tạo fingerprint.')
                self.active_fingerprint = f'vietdroid/{product}/{device_tag}:{release}/{build_id}/{self.build_key}:user/dev-keys'
                boot_properties['ro.build.fingerprint'] = self.active_fingerprint
            boot_image = None
            self._ramdisk_patched = False
            if boot_properties:
                try:
                    boot_image = profile_ramdisk(image_root / 'ramdisk.img', DATA / 'model-ramdisks', boot_properties)
                    self._ramdisk_patched = boot_image is not None
                except ValueError:
                    if self.is_tv or self.api_level != DEFAULT_API_LEVEL:
                        boot_image = None
                        self._ramdisk_patched = False
                        self.active_fingerprint = None
                    else:
                        raise
            prev_storage_gb = 0
            cfg_file = self.device_dir / 'config.ini'
            if cfg_file.is_file():
                with contextlib.suppress(OSError, ValueError):
                    for ln in cfg_file.read_text(encoding='utf-8', errors='replace').splitlines():
                        if ln.startswith('disk.dataPartition.size='):
                            raw_sz = ln.split('=', 1)[1].strip().upper()
                            if raw_sz.endswith('G') and raw_sz[:-1].isdigit():
                                prev_storage_gb = int(raw_sz[:-1])
                            break
            cam_front, cam_back = self._auto_camera_modes(headless=False)
            hardware_changed = self.configure(
                profile, graphics,
                camera_front=cam_front,
                camera_back=cam_back,
                audio_output=bool(audio),
                audio_input=bool(not self.is_tv),
            )
            self._clear_saved_window_pos()
            userdata_img = self.device_dir / 'userdata-qemu.img'
            needs_partition_alloc = (not userdata_img.is_file()) or (self.storage_gb > prev_storage_gb > 0)
            if needs_partition_alloc:
                try:
                    free_bytes = shutil.disk_usage(self.avd_home).free
                except OSError:
                    free_bytes = None
                need_bytes = int(self.storage_gb * (1024 ** 3) * 1.22)
                if free_bytes is not None and free_bytes < need_bytes:
                    free_gb = free_bytes / (1024 ** 3)
                    drive = self.avd_home.drive or str(self.avd_home)
                    max_safe = max((gb for gb in STORAGE_OPTIONS if gb * 1.22 <= free_gb), default=8)
                    raise RuntimeError(
                        f'Ổ {drive} hiện chỉ còn {free_gb:.1f} GB trống, không đủ cho mức bộ nhớ trong {self.storage_gb} GB bạn đang chọn '
                        f'(giới hạn ổ cứng máy tính, không phải lỗi VietDroid). '
                        f'Hãy giảm Bộ nhớ trong xuống {max_safe} GB (thực tế 8–16 GB đã dư dùng) rồi bấm ▶ lại.'
                    )
            sim_path = None
            radio_disk = None
            if self.radio and not self.is_tv:
                sim_path = self.device_dir / 'vietdroid-sim.xml'
                template = image_root / 'data/misc/modem_simulator/iccprofile_for_sim0.xml'
                if template.is_file():
                    self.radio.write_sim(template, sim_path)
                else:
                    sim_path = None
                if self.radio.imei:
                    cache_dir = DATA / 'radio-images' / self.device
                    try:
                        radio_disk = system_with_imei(image_root / 'system.img', cache_dir, self.radio.imei)
                    except ValueError:
                        if self.image_abi == 'arm64-v8a' or self.root_mode or self.api_level != DEFAULT_API_LEVEL:
                            # ARM64, google_apis root, and Android 16+ images use a distinct radio HAL layout.
                            radio_disk = None
                        else:
                            raise
                cold_boot = cold_boot or not self.radio_marker.is_file()
            ensure_android_user_dir(self.env)
            port = claim_port(self.radio.console_port if self.radio else None)
            port_args = ('-port', str(port)) if port <= 5584 else ('-ports', f'{port},{port + 1}')
            mem_mb = self.allocated_memory(profile)
            graphics = LEGACY_GRAPHICS_MAP.get(graphics, graphics)
            if graphics in GRAPHICS:
                mapped = GRAPHICS[graphics]
                graphics = self.automatic_graphics if mapped == 'auto' else mapped
            if graphics == 'angle_indirect':
                graphics = 'host'
            gpu_arg = 'host' if graphics in ('opengl', 'vulkan') else graphics
            caps = _emulator_capabilities(self.emulator)
            avail_features = caps['features']
            feature_flags = ['-WiFiPacketStream']
            for opt_off in (
                'GLPipeChecksum', 'Uwb', 'NetsimWebUi',
                'XrModeUI', 'XrDimming', 'XrHandAndEyePointers', 'XrStatusLed', 'Nfc',
            ):
                if opt_off in avail_features:
                    feature_flags.append(f'-{opt_off}')
            # On Windows/Linux: disable Vulkan unless explicitly selected (prevents RTX/driver WebView glitches);
            # when Vulkan IS selected, explicitly pass 'Vulkan' so host Vulkan pipeline is enabled.
            # On macOS (Emulator 37.3+), leave Vulkan untouched (Vulkan-on-Metal prevents Intel Mac black screen).
            if not IS_MACOS:
                if graphics == 'vulkan':
                    feature_flags.append('Vulkan')
                else:
                    feature_flags.append('-Vulkan')
            arguments = [
                self.emulator, '@' + self.device, *port_args, '-accel', 'on', '-gpu', gpu_arg,
                '-cores', str(self.allocated_cores(profile)), '-memory', str(mem_mb),
                '-netspeed', model.cellular_speed,
                '-no-metrics', '-feature', ','.join(feature_flags),
            ]
            if IS_MACOS and caps['crash_report_mode']:
                arguments.extend(('-crash-report-mode', 'disabled'))
            if self.root_mode:
                arguments.append('-writable-system')
            if proxy_url:
                arguments.extend(('-http-proxy', proxy_url))
                tz = (proxy_geo or {}).get('timezone') or ''
                if tz:
                    arguments.extend(('-timezone', tz))
            if boot_image is not None:
                arguments.extend(('-ramdisk', boot_image))
            if sim_path is not None:
                arguments.extend(('-icc-profile', sim_path))
            if not profile.quick_boot or graphics in ('software', 'swangle'):
                arguments.append('-no-snapshot')
            elif cold_boot or hardware_changed or proxy_url:
                arguments.append('-no-snapshot-load')
            if mem_mb < 2560:
                arguments.append('-lowram')
            if headless:
                arguments.extend(('-no-window', '-no-audio', '-no-boot-anim', '-camera-front', 'none', '-camera-back', 'none'))
            else:
                if not self.is_tv and caps.get('allow_host_audio'):
                    arguments.append('-allow-host-audio')
                if cam_front and cam_front != 'none':
                    arguments.extend(('-camera-front', cam_front))
                if cam_back and cam_back != 'none':
                    arguments.extend(('-camera-back', cam_back))
            if radio_disk is not None:
                arguments.extend(('-qemu', '-set', f'drive.system.file={radio_disk.as_posix()}',
                                  '-set', 'drive.system.format=qcow2'))
            try:
                self.log.parent.mkdir(parents=True, exist_ok=True)
                with self.log.open('wb') as log:
                    self.process = self.launch_engine(
                        arguments, log,
                        prefer_discrete_gpu=(gpu_arg in ('host', 'auto')),
                        headless=headless,
                    )
                prio = self._preferred_priority_level(profile)
                _set_process_priority(self.process, prio)
                self._applied_priority = prio
            except OSError:
                release_port(port)
                raise
        except BaseException:
            if bridge is not None:
                bridge.stop()
            raise
        self.proxy_bridge = bridge
        self.proxy_geo = proxy_geo
        self.proxy_applied = False
        self.root_elevated = False
        self.port = port
        self.serial = f'emulator-{port}'
        self.started = time.monotonic()
        self.reconnected = False

    def launch_engine(self, arguments, log, prefer_discrete_gpu=True, headless=False):
        def spawn(args, env, executable=None, cwd=None):
            str_args = [str(arg) for arg in args]
            if IS_WINDOWS:
                command = subprocess.list2cmdline([str(executable) if executable else str_args[0], *str_args[1:]])
                kwargs = {'creationflags': NO_WINDOW_FLAGS}
            else:
                command = shlex.join([str(executable) if executable else str_args[0], *str_args[1:]])
                kwargs = {}
            log.write((command + '\n').encode('utf-8'))
            log.flush()
            return subprocess.Popen(str_args, env=env, executable=str(executable) if executable else None,
                                    cwd=str(cwd) if cwd else None, stdin=subprocess.DEVNULL,
                                    stdout=log, stderr=subprocess.STDOUT, **kwargs)

        if not IS_WINDOWS:
            return spawn(arguments, self.env)

        launcher = self.emulator.parent
        libraries = launcher / 'lib64'
        if headless:
            headless_exe = launcher / 'qemu' / 'windows-x86_64' / 'qemu-system-x86_64-headless.exe'
            if headless_exe.is_file():
                paths = (libraries / 'vulkan', libraries / 'gles_swiftshader', libraries, headless_exe.parent, launcher)
                env = dict(self.env, ANDROID_EMULATOR_LAUNCHER_DIR=str(launcher), LC_ALL='C',
                           PATH=os.pathsep.join((*map(str, paths), self.env.get('PATH', ''))))
                return spawn([headless_exe, *arguments[1:]], env, cwd=launcher)
            return spawn(arguments, self.env, cwd=launcher)
        qt = libraries / 'qt'
        original = launcher / 'qemu' / 'windows-x86_64' / 'qemu-system-x86_64.exe'
        if prefer_discrete_gpu and original.is_file():
            _ensure_high_perf_gpu_windows(original)
        ascii_name = unicodedata.normalize('NFKD', self.name).encode('ascii', 'ignore').decode('ascii')
        safe_slug = re.sub(r'[^A-Za-z0-9_-]+', '_', ascii_name).strip('_')[:24]
        alias_label = f'{self.index}_{safe_slug}' if safe_slug else f'May_{self.index}'
        alias = original.with_name(f'VietDroid_{alias_label}.exe')
        try:
            os.link(original, alias)
        except FileExistsError:
            try:
                same_engine = alias.samefile(original)
            except OSError:
                same_engine = False
            if not same_engine:
                return spawn(arguments, self.env)
        except OSError:
            return spawn(arguments, self.env)
        else:
            self.engine_alias = alias
        if prefer_discrete_gpu:
            _ensure_high_perf_gpu_windows(alias)

        # Keep the SDK's executable and DLLs intact. The process image uses the hard link,
        # while argv[0] and the library paths let QEMU find the original runtime files.
        paths = (qt / 'lib', qt / 'bin', libraries / 'vulkan', libraries / 'gles_swiftshader',
                 libraries, launcher / 'bin64', original.parent, launcher)
        env = dict(self.env, ANDROID_EMULATOR_LAUNCHER_DIR=str(launcher), QT_PLUGIN_PATH=str(qt / 'plugins'),
                   QT_QPA_PLATFORM_PLUGIN_PATH=str(qt / 'plugins' / 'platforms'), LC_ALL='C',
                   PATH=os.pathsep.join((*map(str, paths), self.env.get('PATH', ''))))
        try:
            process = spawn([original, *arguments[1:]], env, executable=alias, cwd=launcher)
        except OSError as error:
            reason = str(error)
        else:
            try:
                code = process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.direct_qemu = True
                return process
            reason = f'exit code {code}'
        self.remove_engine_alias()
        log.write(f'Named emulator could not start ({reason}). Retrying with the SDK launcher.\n'.encode('utf-8'))
        return spawn(arguments, self.env)

    def remove_engine_alias(self):
        if self.engine_alias:
            with contextlib.suppress(OSError):
                self.engine_alias.unlink(missing_ok=True)
            self.engine_alias = None

    def _auto_camera_modes(self, headless=False):
        if headless or self.is_tv:
            return 'none', 'none'
        cams = list_pc_webcams(self.sdk)
        if len(cams) >= 2:
            return cams[0]['id'], cams[1]['id']
        if len(cams) == 1:
            return cams[0]['id'], cams[0]['id']
        return 'emulated', 'emulated'

    def configure(self, profile, graphics, camera_front=None, camera_back=None, audio_output=None, audio_input=None):
        self._check_avd_api_conflict()
        if self.avd_home == AVDS:
            self.device_dir.mkdir(parents=True, exist_ok=True)
        else:
            directory, _, marker = external_storage(self.index, self.avd_home, self.api_level)
            if not directory.is_dir() or not owns_storage(marker, self.build_key):
                raise OSError(f'Không tìm thấy dữ liệu của {self.name} tại {self.avd_home}.')
        model = DEVICE_MODELS[self.model_id]
        display = self.display_settings(profile)
        mem_mb = self.allocated_memory(profile)
        if graphics == 'angle_indirect':
            graphics = 'host'
        gpu_mode = 'host' if graphics in ('opengl', 'vulkan') else graphics
        hardware = {
            'hw.cpu.ncore': self.allocated_cores(profile), 'hw.ramSize': mem_mb,
            'hw.gpu.mode': gpu_mode,
            'hw.lcd.width': display.width, 'hw.lcd.height': display.height,
            'hw.lcd.density': display.density, 'hw.lcd.vsync': display.refresh_rate,
            'hw.dPad': 'yes' if self.is_tv else 'no', 'hw.trackBall': 'no',
            'hw.sensors.pressure': 'yes' if model.barometer else 'no',
            'hw.sensors.magnetic_field': 'no',
            'hw.sensors.proximity': 'no',
            'hw.sensors.light': 'no',
            'hw.sensors.hinge': 'no',
        }
        tag_map = {
            'android_tv': ('android-tv', 'Android TV'),
            'google_tv': ('google-tv', 'Google TV'),
            'root': ('google_apis', 'Google APIs'),
            'playstore': ('google_apis_playstore', 'Google Play'),
            'playstore_36': ('google_apis_playstore', 'Google Play'),
        }
        tag_id, tag_display = tag_map[self.image_mode]
        data_size = f'{self.storage_gb}G'
        if camera_front is None or camera_back is None:
            auto_f, auto_b = self._auto_camera_modes(headless=False)
            camera_front = auto_f if camera_front is None else camera_front
            camera_back = auto_b if camera_back is None else camera_back
        want_audio_in = (not self.is_tv) if audio_input is None else bool(audio_input)
        want_audio_out = self.audio if audio_output is None else bool(audio_output)
        config = {
            'AvdId': self.device, 'avd.ini.displayname': f'VietDroid - {self.name}', 'avd.ini.encoding': 'UTF-8',
            'abi.type': self.image_abi,
            'tag.id': tag_id,
            'tag.display': tag_display,
            'image.sysdir.1': self.image_dir, 'hw.cpu.arch': self.image_cpu_arch,
            'hw.gpu.enabled': 'yes', 'hw.gsmModem': 'no' if self.is_tv else 'yes', **hardware,
            'hw.initialOrientation': 'Landscape' if (self.is_tablet or self.is_tv) else 'Portrait',
            'hw.keyboard': 'yes', 'hw.mainKeys': 'no',
            'hw.device.name': self.model_id, 'hw.device.manufacturer': model.manufacturer,
            'hw.audioInput': 'yes' if want_audio_in else 'no',
            'hw.audioOutput': 'yes' if want_audio_out else 'no',
            'hw.camera.back': camera_back or 'none', 'hw.camera.front': camera_front or 'none',
            'disk.dataPartition.size': data_size,
            'showDeviceFrame': 'no', 'skin.dynamic': 'yes',
            'PlayStore.enabled': 'false' if (self.root_mode and not self.is_tv) else 'true',
        }
        if self.guest_serial:
            config['kernel.parameters'] = f'androidboot.serialno={self.guest_serial}'
        config_path = self.device_dir / 'config.ini'
        try:
            previous = set(config_path.read_text(encoding='utf-8').splitlines())
        except FileNotFoundError:
            previous = set()
        write_config(config_path, config)
        write_config(self.avd_home / f'{self.device}.ini',
                     {'avd.ini.encoding': 'UTF-8', 'path': self.device_dir, 'target': f'android-{self.api_level}'})
        tracked = {
            **hardware,
            'image.sysdir.1': self.image_dir,
            'tag.id': config['tag.id'],
            'hw.audioInput': config['hw.audioInput'],
            'hw.camera.front': config['hw.camera.front'],
            'hw.camera.back': config['hw.camera.back'],
        }
        return any(f'{key}={value}' not in previous for key, value in tracked.items())

    def command(self, *arguments, timeout=4):
        serial = self.serial
        if not serial:
            return -1, 'Android chưa kết nối.'
        return self.run([self.adb, '-s', serial, *arguments], timeout)

    def owns_endpoint(self):
        if not self.running:
            return False
        code, output = self.command('emu', 'avd', 'name')
        return code == 0 and self.device in output.splitlines()

    @property
    def radio_marker(self):
        return self.device_dir / f'profile-{self.radio.iccid}-{self.radio.imei}-{self.build_key}.ready'

    def ready(self):
        if not self.owns_endpoint():
            return 'starting'
        code, output = self.command('shell', 'getprop', 'sys.boot_completed')
        if code and 'device offline' in output and not self.reconnected and time.monotonic() - self.started > 150:
            self.reconnected = True
            self.command('reconnect')
        if code or output != '1':
            return 'starting'
        code, state = self.command('shell', 'am', 'get-started-user-state', '0')
        if code or 'RUNNING_UNLOCKED' not in state:
            return 'starting'
        strict_identity = (self.api_level == DEFAULT_API_LEVEL) and self._ramdisk_patched and not self.is_tv
        if self.report_model:
            code, model = self.command('shell', 'getprop', 'ro.product.model')
            if code:
                return 'starting'
            expected_model = DEVICE_MODELS[self.model_id].android_model
            if strict_identity and model != expected_model:
                return 'model_mismatch'
            target_dev_name = model if (not strict_identity and model) else expected_model
            code, device_name = self.command('shell', 'settings', 'get', 'global', 'device_name')
            if code:
                return 'starting'
            if not device_name or device_name == 'null' or device_name.startswith('sdk_gphone'):
                code, _ = self.command('shell', f'settings put global device_name {shlex.quote(target_dev_name)}')
                if strict_identity:
                    if code:
                        return 'device_name_error'
                    code, device_name = self.command('shell', 'settings', 'get', 'global', 'device_name')
                    if code or device_name != target_dev_name:
                        return 'device_name_error'
        if strict_identity and self.active_fingerprint:
            code, fingerprint = self.command('shell', 'getprop', 'ro.build.fingerprint')
            if code:
                return 'starting'
            if fingerprint != self.active_fingerprint:
                return 'fingerprint_mismatch'
        if strict_identity and self.guest_serial:
            code, serial = self.command('shell', 'getprop', 'ro.serialno')
            if code:
                return 'starting'
            if serial != self.guest_serial:
                return 'serial_mismatch'
        focus = self.focused_window()
        if 'Application Not Responding' in focus:
            return 'waiting'
        has_real_window = (
            'mCurrentFocus=Window{' in focus
            or 'mFocusedApp=ActivityRecord{' in focus
        )
        if not has_real_window or 'FallbackHome' in focus:
            return 'starting'
        if self.radio and not self.radio_marker.is_file():
            write_text(self.radio_marker, '')
        if self.root_mode and not self.root_elevated:
            self.command('root', timeout=10)
            self.root_elevated = True
        if not self.proxy_applied:
            self.apply_proxy_environment()
        return 'ready'

    def apply_proxy_environment(self):
        self.proxy_applied = True
        if self.proxy_mode != 'none' and self.proxy_bridge is not None and self.proxy_bridge.guest_address:
            guest_proxy = self.proxy_bridge.guest_address
            # Explicit Android global http_proxy disables Chrome QUIC/UDP bypass and routes all apps cleanly.
            self.command('shell', 'settings', 'put', 'global', 'http_proxy', guest_proxy, timeout=6)
            geo = self.proxy_geo or {}
            if geo.get('timezone'):
                self.command('shell', 'settings', 'put', 'global', 'auto_time_zone', '0', timeout=4)
            lat, lon = geo.get('lat'), geo.get('lon')
            if lat is not None and lon is not None:
                # Android Emulator geo fix takes LONGITUDE first, then LATITUDE
                self.command('emu', 'geo', 'fix', f'{lon:.6f}', f'{lat:.6f}', timeout=5)
        else:
            self.command('shell', 'settings', 'put', 'global', 'http_proxy', ':0', timeout=4)
            self.command('shell', 'settings', 'delete', 'global', 'http_proxy', timeout=4)
            self.command('shell', 'settings', 'put', 'global', 'auto_time_zone', '1', timeout=4)

    def focused_window(self):
        code, output = self.command('shell', 'dumpsys window displays | grep -E "mCurrentFocus|mFocusedApp"', timeout=6)
        if code == 0 and output:
            return output
        code, output = self.command('shell', 'dumpsys window | grep mCurrentFocus', timeout=6)
        return output if code == 0 else ''

    def qemu_abort_logged(self):
        if not self.direct_qemu:
            return False
        try:
            with self.log.open('rb') as log:
                length = log.seek(0, os.SEEK_END)
                log.seek(max(0, length - 8192))
                tail = log.read(8192)
        except OSError:
            return False
        return re.search(rb'(?m)^Bail out! ERROR:[^\r\n]*[\\/]glib[\\/]gmain\.c:\d+:'
                         rb'g_main_context_check_unlocked: assertion failed:', tail) is not None

    def _read_log_tail(self, max_bytes=16384):
        try:
            with self.log.open('rb') as log:
                length = log.seek(0, os.SEEK_END)
                log.seek(max(0, length - max_bytes))
                return log.read(max_bytes).decode('utf-8', errors='replace')
        except OSError:
            return ''

    def is_gpu_crash_recoverable(self, exit_code=None):
        """Return True when hardware GPU mode crashed early before boot and can safely auto-fallback to SwANGLE/CPU."""
        if self.gpu_fallback_tried or self.booted or self.started <= 0:
            return False
        if (time.monotonic() - self.started) > 25.0:
            return False
        if self.graphics not in ('Tự động', 'GPU của máy', 'GPU của máy (Vulkan)'):
            return False
        if exit_code in (-1073741515, 3221225781):
            return False
        text = self._read_log_tail()
        if re.search(r'Not enough space to create userdata partition', text):
            return False
        if re.search(r'(?i)(WHPX|HAXM|AEHD|VT-x|AMD-V|hypervisor|virtualization).{0,80}(not|fail|error|unavailable|disabled)', text):
            return False
        if re.search(r'(?i)(Cannot allocate memory|Failed to allocate|not enough memory|insufficient memory)', text):
            return False
        if re.search(r'(?i)(VCRUNTIME140|MSVCP140|0xc0000135)', text):
            return False
        return True

    def failure_hint(self, exit_code=None):
        """Parse emulator log for actionable Vietnamese error reasons (disk full, virtualization, DLL, RAM, GPU, raw ERROR)."""
        text = self._read_log_tail()
        m = re.search(
            r'Not enough space to create userdata partition\.\s*Available:\s*([0-9.]+)\s*MB[^,]*,\s*need\s*([0-9.]+)\s*MB',
            text,
        )
        if m:
            avail_gb = float(m.group(1)) / 1024.0
            drive = self.avd_home.drive or str(self.avd_home)
            max_safe = max((gb for gb in STORAGE_OPTIONS if gb * 1.22 <= avail_gb), default=8)
            return (
                f'Ổ {drive} chỉ còn {avail_gb:.1f} GB trống, không đủ cho mức bộ nhớ trong {self.storage_gb} GB bạn đang chọn '
                f'(giới hạn ổ cứng máy tính, không phải lỗi VietDroid). Hãy giảm xuống {max_safe} GB là chạy ngay.'
            )
        if re.search(r'(?i)(WHPX|HAXM|AEHD|VT-x|AMD-V|hypervisor|virtualization).{0,80}(not|fail|error|unavailable|disabled)', text):
            return 'Máy tính chưa bật ảo hóa CPU (VT-x / AMD-V) hoặc Windows Hypervisor Platform.'
        if exit_code in (-1073741515, 3221225781) or re.search(r'(?i)(VCRUNTIME140|MSVCP140|0xc0000135)', text):
            return 'Máy Windows đang thiếu thư viện Microsoft Visual C++ Redistributable (x64). Hãy cài bản VC++ mới nhất từ Microsoft rồi mở lại.'
        if re.search(r'(?i)(Cannot allocate memory|Failed to allocate|not enough memory|insufficient memory)', text):
            return 'Máy tính không đủ RAM trống cho cấu hình hiện tại. Hãy đổi Chế độ hiệu năng sang Siêu nhẹ (2 GB RAM) rồi chạy lại.'
        if re.search(r'(?i)(ANDROID_AVD_HOME is defined but there is no file|Unknown AVD name|unknown virtual device name)', text):
            return 'Emulator không đọc được cấu hình tại thư mục lưu (tránh lưu thẳng ở gốc ổ đĩa như D:\\ hoặc E:\\ — hãy tạo máy vào thư mục con như E:\\VietDroid-AVD).'
        if re.search(r'(?i)(hasSufficientHwGpu.{0,80}fail|libgfxstream|Could not create OpenGL|Failed to initialize opengles|Vulkan.{0,40}fail)', text):
            return 'Driver card đồ họa máy tính không tương thích. Hãy đổi mục Đồ họa sang Phần mềm ổn định (SwANGLE - CPU) hoặc Kết xuất bằng CPU.'
        # Extract last actionable ERROR / FATAL / PANIC line from log so users and support immediately see the real cause.
        raw_err = ''
        for line in reversed(text.splitlines()):
            s = line.strip()
            if not s:
                continue
            if re.match(r'^(ERROR|FATAL|PANIC)\b', s) or 'FATAL:' in s or 'PANIC:' in s:
                cleaned = re.sub(r'^(ERROR|FATAL)\s*\|\s*', '', s).strip()
                if cleaned and 'adb: device offline' not in cleaned.lower():
                    raw_err = cleaned[:170]
                    break
        if raw_err:
            return f'Chi tiết lỗi: {raw_err} (thử đổi Đồ họa sang Phần mềm ổn định (SwANGLE - CPU) hoặc xem Nhật ký).'
        if exit_code is not None and exit_code not in (0, 1):
            hex_code = f'0x{exit_code & 0xFFFFFFFF:08X}'
            return f'Tiến trình máy ảo dừng đột ngột (mã {hex_code}). Thử đổi Đồ họa sang Phần mềm ổn định (SwANGLE - CPU) hoặc xem Nhật ký.'
        return ''

    def close_aborted_qemu(self):
        if self.running:
            # The startup handle belongs to this QEMU process and remains valid if its window disappears.
            self.process.kill()
            self.process.wait(timeout=10)

    def stop(self):
        self.stop_shaking()
        if not self.running:
            return
        for _ in range(6):
            if not self.running:
                return
            if self.qemu_abort_logged():
                self.close_aborted_qemu()
                return
            if self.owns_endpoint():
                self.command('shell', 'sync', timeout=12)
                self.command('emu', 'kill', timeout=5)
                try:
                    self.process.wait(timeout=60)
                    return
                except subprocess.TimeoutExpired:
                    break
            time.sleep(1)
        if self.qemu_abort_logged():
            self.close_aborted_qemu()
            return
        raise RuntimeError('Android vẫn đang chạy. Hãy đóng trực tiếp cửa sổ Android rồi thử lại.')

    def reap(self):
        self.stop_shaking()
        release_port(self.port)
        self.remove_engine_alias()
        if self.proxy_bridge is not None:
            self.proxy_bridge.stop()
            self.proxy_bridge = None
        self.proxy_geo = None
        self.proxy_applied = False
        self.root_elevated = False
        self.process = self.port = self.serial = self.probe = None
        self.direct_qemu = False
        self.abort_cleanup_attempted = False
        self.booted = False
        self.eco_mode = False
        self.always_on_top = False
        self.fullscreen = False
        self._pre_fullscreen = None
        self._fullscreen_monitor = None
        self._fs_last_orient = None
        self._fs_last_rescale_at = 0.0
        self._applied_priority = None
        self._ramdisk_patched = False
        self.last_ram_clean = 0.0
        self.awaiting_ui = False
        self.window_centered = False
        self._centered_size = None
        self._centered_at = 0.0
        self.emulator_window = None
        self.emulator_thread = 0

    def open_store(self):
        self.require_connection()
        if 'Application Not Responding' in self.focused_window():
            raise RuntimeError('Android đang hiện thông báo chậm phản hồi. Hãy bấm Wait trong cửa sổ Android rồi mở CH Play lại.')
        code, output = self.command(
            'shell', 'am', 'start', '-W', '-a', 'android.intent.action.MAIN',
            '-c', 'android.intent.category.LAUNCHER', '-p', 'com.android.vending', timeout=30,
        )
        if code == -1 or 'Status: timeout' in output:
            raise RuntimeError('CH Play đang khởi động chậm. Hãy đợi Android tải xong rồi thử lại.')
        if code or 'Status: ok' not in output:
            raise RuntimeError(output or 'Android không mở được CH Play.')

    def window_handle(self):
        if not IS_WINDOWS or self.port is None:
            return None
        if (
            self.emulator_window
            and USER32.IsWindow(self.emulator_window)
            and USER32.GetWindowThreadProcessId(self.emulator_window, None) == self.emulator_thread
        ):
            return self.emulator_window
        window = USER32.FindWindowW(None, f'Android Emulator - {self.device}:{self.port}')
        if not window:
            window = USER32.FindWindowW(None, f'VietDroid_{self.name}')
        self.emulator_window = wintypes.HWND(window) if window else None
        self.emulator_thread = USER32.GetWindowThreadProcessId(self.emulator_window, None) if window else 0
        return self.emulator_window

    def update_window_title(self, window):
        if not IS_WINDOWS:
            return
        title = f'VietDroid_{self.name}'
        current = ctypes.create_unicode_buffer(256)
        USER32.GetWindowTextW(window, current, len(current))
        if current.value != title:
            USER32.SetWindowTextW(window, title)

    def _clear_saved_window_pos(self):
        ini = self.device_dir / 'emulator-user.ini'
        if not ini.is_file():
            return
        with contextlib.suppress(OSError):
            lines = ini.read_text(encoding='utf-8', errors='replace').splitlines()
            kept = [ln for ln in lines if not ln.strip().startswith(('window.x', 'window.y'))]
            if len(kept) != len(lines):
                write_text(ini, '\n'.join(kept) + '\n')

    def center_window(self, window, area):
        if not IS_WINDOWS:
            return
        if not USER32.IsWindowVisible(window) or USER32.IsIconic(window):
            return
        bounds = wintypes.RECT()
        if USER32.GetWindowRect(window, ctypes.byref(bounds)):
            width, height = bounds.right - bounds.left, bounds.bottom - bounds.top
            if width < 220 or height < 220:
                return
            x, y = centered_position(area, width, height)
            if abs(bounds.left - x) > 2 or abs(bounds.top - y) > 2:
                flags = 0x4015  # SWP_ASYNCWINDOWPOS | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE
                if USER32.SetWindowPos(window, None, x, y, 0, 0, flags):
                    with contextlib.suppress(Exception):
                        USER32.RedrawWindow(window, None, None, 0x0481)  # RDW_INVALIDATE | RDW_ALLCHILDREN | RDW_FRAME
            now = time.monotonic()
            prev_size = getattr(self, '_centered_size', None)
            if prev_size != (width, height):
                self._centered_size = (width, height)
                self._centered_at = now
            # Keep re-checking for 4.5s after first visible size in case Qt Emulator resizes/repositions itself
            if now - getattr(self, '_centered_at', now) >= 4.5 or self.booted:
                self.window_centered = True

    def _emulator_sibling_toolbars(self, main_hwnd, include_hidden=False):
        """Find Qt side toolbar windows belonging to the same emulator PID."""
        if not IS_WINDOWS or not main_hwnd:
            return []
        main_pid = wintypes.DWORD(0)
        USER32.GetWindowThreadProcessId(main_hwnd, ctypes.byref(main_pid))
        if not main_pid.value:
            return []
        main_val = getattr(main_hwnd, 'value', main_hwnd) or 0
        main_rc = wintypes.RECT()
        if not USER32.GetWindowRect(main_hwnd, ctypes.byref(main_rc)):
            return []
        found = []

        def _cb(hwnd, _lp):
            hval = getattr(hwnd, 'value', hwnd) or 0
            if hval == main_val or USER32.IsIconic(hwnd):
                return True
            if not include_hidden and not USER32.IsWindowVisible(hwnd):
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
            if 26 <= w <= 110 and h >= 180 and h > w * 2.2:
                if include_hidden or ((main_rc.right - 24) <= rc.left <= (main_rc.right + 48)):
                    found.append(wintypes.HWND(hval))
            return True

        with contextlib.suppress(Exception):
            USER32.EnumWindows(_ENUM_WIN_PROC(_cb), 0)
        return found

    def set_always_on_top(self, enabled):
        """Pin or unpin this Android Emulator window (and its right toolbar) always on top."""
        if not IS_WINDOWS:
            raise RuntimeError('Ghim cửa sổ trên cùng (On-Top) hiện mới hỗ trợ trên Windows.')
        if not self.running:
            raise RuntimeError('Hãy khởi động máy ảo trước khi ghim trên cùng.')
        win = self.window_handle()
        if not win:
            raise RuntimeError('Chưa tìm thấy cửa sổ máy ảo — hãy chờ thêm vài giây.')
        enabled = bool(enabled)
        hwnd_after = wintypes.HWND(-1 if enabled else -2)  # HWND_TOPMOST / HWND_NOTOPMOST
        flags = 0x0013  # SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
        ok = bool(USER32.SetWindowPos(win, hwnd_after, 0, 0, 0, 0, flags))
        if not ok:
            raise RuntimeError('Không thể thay đổi trạng thái ghim trên cùng của cửa sổ máy ảo.')
        for tb in self._emulator_sibling_toolbars(win):
            with contextlib.suppress(Exception):
                USER32.SetWindowPos(tb, hwnd_after, 0, 0, 0, 0, flags)
        self.always_on_top = enabled
        msg = 'Đã ghim máy ảo luôn nằm trên cùng (On-Top).' if enabled else 'Đã bỏ ghim máy ảo trên cùng.'
        return enabled, msg

    def toggle_always_on_top(self):
        return self.set_always_on_top(not self.always_on_top)

    def _compute_fullscreen_rect(self, win, mon_rect):
        """Fit Emulator window to monitor preserving its Android aspect ratio and centering cleanly."""
        mx, my, mw, mh = mon_rect
        cr = wintypes.RECT()
        cw = ch = 0
        if USER32.GetClientRect(win, ctypes.byref(cr)):
            cw = int(cr.right - cr.left)
            ch = int(cr.bottom - cr.top)
        if cw < 120 or ch < 120:
            wr = wintypes.RECT()
            if USER32.GetWindowRect(win, ctypes.byref(wr)):
                cw = int(wr.right - wr.left)
                ch = int(wr.bottom - wr.top)
        if cw < 120 or ch < 120:
            return mx, my, mw, mh
        scale = min(mw / float(cw), mh / float(ch))
        fit_w = max(240, min(mw, int(round(cw * scale))))
        fit_h = max(240, min(mh, int(round(ch * scale))))
        fit_x = mx + (mw - fit_w) // 2
        fit_y = my + (mh - fit_h) // 2
        return fit_x, fit_y, fit_w, fit_h

    def sync_fullscreen_layout(self, force_scale=False):
        """Keep borderless fullscreen Emulator fitted & dead-center (also adapts cleanly after Rotate)."""
        if not IS_WINDOWS or not self.running or not self.fullscreen:
            return
        mon_rect = self._fullscreen_monitor
        if not mon_rect:
            return
        win = self.window_handle()
        if not win or not USER32.IsWindow(win) or USER32.IsIconic(win):
            return
        mx, my, mw, mh = mon_rect
        rc = wintypes.RECT()
        if not USER32.GetWindowRect(win, ctypes.byref(rc)):
            return
        ax, ay = int(rc.left), int(rc.top)
        aw = max(1, int(rc.right - rc.left))
        ah = max(1, int(rc.bottom - rc.top))
        orient = 'land' if aw > ah else 'port'
        now = time.monotonic()
        orient_changed = (self._fs_last_orient is not None and orient != self._fs_last_orient)
        need_rescale = force_scale or orient_changed or (
            aw < mw - 24 and ah < mh - 24 and (now - self._fs_last_rescale_at) >= 0.8
        )
        if need_rescale and (force_scale or (now - self._fs_last_rescale_at) >= 0.45):
            self._fs_last_orient = orient
            self._fs_last_rescale_at = now
            fx, fy, fw, fh = self._compute_fullscreen_rect(win, mon_rect)
            USER32.SetWindowPos(
                win, None, fx, fy, fw, fh,
                0x0014 | 0x0040,  # SWP_NOZORDER | SWP_NOACTIVATE | SWP_SHOWWINDOW
            )
            return
        self._fs_last_orient = orient
        cx = mx + (mw - aw) // 2
        cy = my + (mh - ah) // 2
        if abs(ax - cx) > 3 or abs(ay - cy) > 3:
            USER32.SetWindowPos(
                win, None, cx, cy, 0, 0,
                0x0015,  # SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE
            )

    def set_fullscreen(self, enabled):
        """Toggle Cinema borderless Fullscreen centered on active monitor (restores window & toolbars cleanly)."""
        if not IS_WINDOWS:
            raise RuntimeError('Chế độ Fullscreen tràn viền hiện mới hỗ trợ trên Windows.')
        if not self.running:
            raise RuntimeError('Hãy khởi động máy ảo trước khi bật Toàn màn hình.')
        win = self.window_handle()
        if not win or not USER32.IsWindow(win):
            raise RuntimeError('Chưa tìm thấy cửa sổ máy ảo — hãy chờ thêm vài giây.')
        enabled = bool(enabled)
        if enabled == self.fullscreen:
            return self.fullscreen, ('Đang ở chế độ Toàn màn hình.' if enabled else 'Đã thoát Toàn màn hình.')

        GWL_STYLE = -16
        WS_CAPTION = 0x00C00000
        WS_THICKFRAME = 0x00040000
        WS_MINIMIZEBOX = 0x00020000
        WS_MAXIMIZEBOX = 0x00010000
        WS_SYSMENU = 0x00080000
        SWP_FRAMECHANGED = 0x0020
        SWP_SHOWWINDOW = 0x0040
        SW_HIDE = 0
        SW_RESTORE = 9
        SW_SHOWNOACTIVATE = 4

        if enabled:
            if USER32.IsIconic(win):
                USER32.ShowWindow(win, SW_RESTORE)
            orig_style = int(USER32.GetWindowLongW(win, GWL_STYLE))
            rc = wintypes.RECT()
            USER32.GetWindowRect(win, ctypes.byref(rc))
            mon = USER32.MonitorFromWindow(win, 2)  # MONITOR_DEFAULTTONEAREST
            minfo = MonitorInfo(ctypes.sizeof(MonitorInfo))
            if not USER32.GetMonitorInfoW(mon, ctypes.byref(minfo)):
                raise RuntimeError('Không đọc được kích thước màn hình hiện tại.')
            m_rc = minfo.monitor
            w_rc = minfo.work
            mon_rect = (
                int(m_rc.left), int(m_rc.top),
                max(640, int(m_rc.right - m_rc.left)),
                max(480, int(m_rc.bottom - m_rc.top)),
            )
            work_rect = (
                int(w_rc.left), int(w_rc.top),
                max(640, int(w_rc.right - w_rc.left)),
                max(480, int(w_rc.bottom - w_rc.top)),
            )
            toolbars = self._emulator_sibling_toolbars(win)
            for tb in toolbars:
                with contextlib.suppress(Exception):
                    USER32.ShowWindow(tb, SW_HIDE)
            fit_x, fit_y, fit_w, fit_h = self._compute_fullscreen_rect(win, mon_rect)
            self._pre_fullscreen = (
                orig_style,
                int(rc.left), int(rc.top),
                max(200, int(rc.right - rc.left)),
                max(200, int(rc.bottom - rc.top)),
                [int(getattr(tb, 'value', tb) or 0) for tb in toolbars],
                mon_rect,
                work_rect,
            )
            self._fullscreen_monitor = mon_rect
            self._fs_last_orient = 'land' if fit_w > fit_h else 'port'
            self._fs_last_rescale_at = time.monotonic()

            u_new = (orig_style & 0xFFFFFFFF) & ~(WS_CAPTION | WS_THICKFRAME | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_SYSMENU)
            USER32.SetWindowLongW(win, GWL_STYLE, ctypes.c_long(u_new).value)
            hwnd_after = wintypes.HWND(-1 if self.always_on_top else 0)  # HWND_TOPMOST or HWND_TOP
            USER32.SetWindowPos(
                win, hwnd_after,
                fit_x, fit_y, fit_w, fit_h,
                SWP_FRAMECHANGED | SWP_SHOWWINDOW,
            )
            USER32.SetForegroundWindow(win)
            self.fullscreen = True

            # Follow-up center check after Qt finishes its async resizeEvent
            def _post_center():
                time.sleep(0.11)
                with contextlib.suppress(Exception):
                    self.sync_fullscreen_layout(force_scale=False)

            threading.Thread(target=_post_center, daemon=True).start()
            return True, 'Đã bật Toàn màn hình (nhấn Alt+Enter, F12 hoặc nút Thoát góc phải trên).'

        saved = self._pre_fullscreen
        self._pre_fullscreen = None
        self._fullscreen_monitor = None
        self._fs_last_orient = None
        self.fullscreen = False
        if saved:
            orig_style, left, top, w, h, tb_ints = saved[:6]
            work_rect = saved[7] if len(saved) >= 8 else None
            cur_rc = wintypes.RECT()
            cur_w, cur_h = w, h
            if USER32.GetWindowRect(win, ctypes.byref(cur_rc)):
                cur_w = max(1, int(cur_rc.right - cur_rc.left))
                cur_h = max(1, int(cur_rc.bottom - cur_rc.top))
            # If user rotated screen while in fullscreen, swap restored dimensions cleanly
            if (cur_w > cur_h) != (w > h):
                w, h = h, w
                if work_rect:
                    wl, wt, ww, wh = work_rect
                    left = wl + max(0, (ww - w) // 2)
                    top = wt + max(0, (wh - h) // 2)
            elif work_rect:
                wl, wt, ww, wh = work_rect
                w = min(w, ww)
                h = min(h, wh)
                left = max(wl, min(wl + ww - w, left))
                top = max(wt, min(wt + wh - h, top))

            USER32.SetWindowLongW(win, GWL_STYLE, ctypes.c_long(orig_style).value)
            hwnd_after = wintypes.HWND(-1 if self.always_on_top else -2)
            USER32.SetWindowPos(win, hwnd_after, left, top, w, h, SWP_FRAMECHANGED | SWP_SHOWWINDOW)
            with contextlib.suppress(Exception):
                USER32.RedrawWindow(win, None, None, 0x0581)  # RDW_INVALIDATE | RDW_ALLCHILDREN | RDW_FRAME | RDW_UPDATENOW
            shown = set()
            for tb_val in tb_ints:
                if tb_val and USER32.IsWindow(wintypes.HWND(tb_val)):
                    shown.add(tb_val)
                    with contextlib.suppress(Exception):
                        USER32.ShowWindow(wintypes.HWND(tb_val), SW_SHOWNOACTIVATE)
            for tb in self._emulator_sibling_toolbars(win, include_hidden=True):
                tb_val = int(getattr(tb, 'value', tb) or 0)
                if tb_val and tb_val not in shown:
                    with contextlib.suppress(Exception):
                        USER32.ShowWindow(tb, SW_SHOWNOACTIVATE)
            with contextlib.suppress(Exception):
                USER32.SetForegroundWindow(win)

            def _post_restore():
                time.sleep(0.12)
                if self.running and not self.fullscreen and USER32.IsWindow(win):
                    with contextlib.suppress(Exception):
                        USER32.SetWindowPos(win, None, 0, 0, 0, 0, 0x0037)  # SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED
                        USER32.RedrawWindow(win, None, None, 0x0581)

            threading.Thread(target=_post_restore, daemon=True).start()
        return False, 'Đã thoát chế độ Toàn màn hình.'

    def toggle_fullscreen(self):
        return self.set_fullscreen(not self.fullscreen)

    def push_files(self, file_paths):
        """Push files from PC into Android VM: installs .apk/.xapk/.apkm/.apks, puts media in DCIM/VietDroid, others in Download/VietDroid."""
        self.require_connection()
        media_exts = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp', '.heic', '.mp4', '.mov', '.mkv', '.webm', '.mp3', '.wav', '.m4a'}
        apk_exts = {'.apk', '.xapk', '.apkm', '.apks'}
        pushed, installed, errors = [], [], []
        for raw in file_paths:
            p = Path(raw)
            if not p.is_file():
                continue
            ext = p.suffix.lower()
            try:
                if ext in apk_exts:
                    self.install(p)
                    installed.append(p.name)
                else:
                    is_media = ext in media_exts
                    remote_dir = '/sdcard/DCIM/VietDroid' if is_media else '/sdcard/Download/VietDroid'
                    self.command('shell', 'mkdir', '-p', remote_dir, timeout=6)
                    safe_name = re.sub(r'[^\w.\-\u00C0-\u1EF9 ]+', '_', p.name).strip() or f'file{ext}'
                    remote_path = f'{remote_dir}/{safe_name}'
                    code, out = self.command('push', str(p), remote_path, timeout=180)
                    if code != 0:
                        raise RuntimeError(out or 'adb push failed')
                    if is_media:
                        self.command(
                            'shell', 'am', 'broadcast',
                            '-a', 'android.intent.action.MEDIA_SCANNER_SCAN_FILE',
                            '-d', f'file://{remote_path}',
                            timeout=6,
                        )
                    pushed.append(p.name)
            except Exception as exc:
                errors.append(f'{p.name}: {exc}')
        parts = []
        if installed:
            parts.append(f'Đã cài {len(installed)} ứng dụng ({", ".join(installed[:3])})')
        if pushed:
            parts.append(f'Đã chuyển {len(pushed)} tệp vào máy ảo (DCIM/Download · {", ".join(pushed[:3])})')
        if errors:
            parts.append(f'Lỗi {len(errors)} tệp: {errors[0]}')
        if not parts:
            return False, 'Không có tệp hợp lệ nào để chuyển vào máy ảo.'
        return len(errors) == 0, ' · '.join(parts)

    def get_screen_info(self):
        """Return display geometry, orientation & HWND for Multi-Sync, Macro, and Arrange Grid."""
        disp = self.display_settings(PROFILES.get(self.profile) or PROFILES['Mượt'])
        w, h, rot = disp.width, disp.height, 0
        if self.running and self.booted:
            _pkg, fw, fh, frot = self.get_foreground_info()
            if fw > 0 and fh > 0:
                w, h, rot = fw, fh, frot
        win = self.window_handle() if (IS_WINDOWS and self.running) else None
        return {
            'id': self.index,
            'name': self.name,
            'serial': self.serial or '',
            'width': int(w),
            'height': int(h),
            'landscape': bool(w > h or rot in (1, 3)),
            'hwnd': int(getattr(win, 'value', win) or 0) if win else 0,
        }

    def capture_screenshot_bytes(self):
        self.require_connection()
        kwargs = {'creationflags': NO_WINDOW_FLAGS} if IS_WINDOWS else {}
        proc = subprocess.run(
            [str(self.adb), '-s', self.serial, 'exec-out', 'screencap', '-p'],
            env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=15, **kwargs,
        )
        if proc.returncode != 0 or not proc.stdout.startswith(b'\x89PNG'):
            raise RuntimeError('Không chụp được màn hình máy ảo.')
        return proc.stdout

    def dump_ui_xml(self):
        self.require_connection()
        code, out = self.command('shell', 'uiautomator', 'dump', '/sdcard/vd_ui.xml', timeout=12)
        if code != 0 and 'UI hierchary dumped' not in out and 'UI hierarchy dumped' not in out:
            raise RuntimeError(out or 'Không đọc được cây giao diện UI.')
        code2, xml_txt = self.command('shell', 'cat', '/sdcard/vd_ui.xml', timeout=10)
        if code2 != 0 or '<hierarchy' not in xml_txt:
            raise RuntimeError('Không tải được XML giao diện.')
        return xml_txt

    def input_utf8_text(self, text):
        self.require_connection()
        raw = str(text or '')
        if not raw:
            return
        if all(32 <= ord(c) <= 126 for c in raw):
            escaped = raw.replace('\\', '\\\\').replace(' ', '%s').replace('"', '\\"').replace("'", "\\'").replace('&', '\\&').replace(';', '\\;').replace('(', '\\(').replace(')', '\\)')
            self.command('shell', 'input', 'text', escaped, timeout=8)
            return
        # UTF-8 / Vietnamese safe paste via Android clipboard + KEYCODE_PASTE (279)
        self.set_android_clipboard(raw)
        self.command('shell', 'input', 'keyevent', '279', timeout=5)

    def get_android_clipboard(self):
        if not self.running or not self.booted or not self.serial:
            return ''
        code, out = self.command('shell', 'cmd', 'clipboard', 'get-text', timeout=3)
        if code == 0 and out and 'Error' not in out and 'Unknown command' not in out:
            return out.strip()
        return ''

    def set_android_clipboard(self, text):
        if not self.running or not self.booted or not self.serial:
            return False
        b64 = base64.b64encode(str(text).encode('utf-8')).decode('ascii')
        cmd = f"printf '%s' '{b64}' | base64 -d | cmd clipboard set-text 2>/dev/null || true"
        code, _ = self.command('shell', cmd, timeout=4)
        return code == 0

    def list_third_party_apps(self):
        self.require_connection()
        code, out = self.command('shell', 'pm', 'list', 'packages', '-3', timeout=10)
        if code != 0:
            return []
        return sorted(ln.split(':', 1)[1].strip() for ln in out.splitlines() if ln.startswith('package:'))

    @staticmethod
    def _friendly_app_name(package):
        known = {
            'com.shopee.vn': 'Shopee',
            'com.shopee.id': 'Shopee ID',
            'com.shopee.th': 'Shopee TH',
            'com.shopee.br': 'Shopee BR',
            'com.zing.zalo': 'Zalo',
            'com.facebook.katana': 'Facebook',
            'com.facebook.orca': 'Messenger',
            'com.facebook.lite': 'Facebook Lite',
            'com.instagram.android': 'Instagram',
            'com.ss.android.ugc.trill': 'TikTok',
            'com.zhiliaoapp.musically': 'TikTok',
            'org.telegram.messenger': 'Telegram',
            'com.whatsapp': 'WhatsApp',
            'com.lazada.android': 'Lazada',
            'vn.tiki.app.tikiandroid': 'Tiki',
            'com.grabtaxi.passenger': 'Grab',
            'com.mservice.momotransfer': 'MoMo',
            'com.garena.game.kgvn': 'Liên Quân Mobile',
            'com.dts.freefireth': 'Free Fire',
            'com.dts.freefiremax': 'Free Fire MAX',
            'com.vng.pubgmobile': 'PUBG Mobile VN',
            'com.tencent.ig': 'PUBG Mobile',
            'com.roblox.client': 'Roblox',
            'com.miHoYo.GenshinImpact': 'Genshin Impact',
            'com.mobile.legends': 'Mobile Legends',
            'com.supercell.clashofclans': 'Clash of Clans',
            'com.netflix.mediaclient': 'Netflix',
            'com.spotify.music': 'Spotify',
            'com.v2ray.ang': 'v2rayNG',
            'org.mozilla.firefox': 'Firefox',
        }
        if package in known:
            return known[package]
        parts = [p for p in str(package).split('.') if p and p.lower() not in ('com', 'org', 'net', 'io', 'vn', 'android', 'app', 'mobile', 'client', 'game', 'games')]
        if not parts:
            parts = str(package).split('.')[-1:]
        pick = parts[-1] if len(parts[-1]) >= 3 else '_'.join(parts[-2:])
        return re.sub(r'[_\-]+', ' ', pick).strip().title() or package

    def list_installed_apps_detailed(self):
        self.require_connection()
        code, out = self.command('shell', 'pm', 'list', 'packages', '-3', '-f', timeout=15)
        if code != 0:
            return []
        pkg_paths = {}
        for ln in out.splitlines():
            line = ln.strip()
            if not line.startswith('package:'):
                continue
            rest = line[len('package:'):]
            if '=' not in rest:
                continue
            apk_path, pkg = rest.rsplit('=', 1)
            pkg = pkg.strip()
            if re.fullmatch(r'[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+', pkg):
                pkg_paths[pkg] = apk_path.strip()
        if not pkg_paths:
            return []

        # 1. Try Android dumpsys diskstats for exact App + Data + Cache sizes (works without root!)
        diskstats_sizes = {}
        ds_code, ds_out = self.command('shell', 'dumpsys', 'diskstats', timeout=10)
        if ds_code == 0 and ds_out:
            def _parse_json_line(prefix):
                for raw in ds_out.splitlines():
                    s = raw.strip()
                    if s.startswith(prefix):
                        try:
                            return json.loads(s[len(prefix):].strip())
                        except Exception:
                            return None
                return None
            pnames = _parse_json_line('Package Names:')
            asizes = _parse_json_line('App Sizes:')
            dsizes = _parse_json_line('App Data Sizes:')
            csizes = _parse_json_line('Cache Sizes:')
            if isinstance(pnames, list):
                for idx_p, pname in enumerate(pnames):
                    if pname not in pkg_paths:
                        continue
                    a_b = int(asizes[idx_p]) if isinstance(asizes, list) and idx_p < len(asizes) else 0
                    d_b = int(dsizes[idx_p]) if isinstance(dsizes, list) and idx_p < len(dsizes) else 0
                    c_b = int(csizes[idx_p]) if isinstance(csizes, list) and idx_p < len(csizes) else 0
                    total_b = max(0, a_b) + max(0, d_b) + max(0, c_b)
                    if total_b > 0:
                        diskstats_sizes[pname] = total_b

        # 2. Fallback / supplement via 1 fast batched `du -sk` for packages missing from diskstats
        missing = [p for p in pkg_paths if p not in diskstats_sizes]
        du_sizes = {}
        if missing:
            # Query APK dir + external Android/data + obb + media in a single shell invocation
            cmds = []
            for p in missing[:80]:
                apk_dir = pkg_paths[p].rsplit('/', 1)[0] if '/' in pkg_paths[p] else ''
                targets = []
                if apk_dir and apk_dir.startswith('/data/app/'):
                    targets.append(f'"{apk_dir}"')
                targets.append(f'"/sdcard/Android/data/{p}"')
                targets.append(f'"/sdcard/Android/obb/{p}"')
                targets.append(f'"/sdcard/Android/media/{p}"')
                cmds.append(f'k=$(du -sk {" ".join(targets)} 2>/dev/null | awk \'{{s+=$1}} END {{print s+0}}\'); echo "{p}|$k"')
            du_code, du_out = self.command('shell', 'sh', '-c', '; '.join(cmds), timeout=20)
            if du_code == 0 and du_out:
                for ln in du_out.splitlines():
                    if '|' in ln:
                        p_name, kb_str = ln.strip().split('|', 1)
                        try:
                            du_sizes[p_name] = max(0, int(kb_str.strip())) * 1024
                        except ValueError:
                            pass

        apps = []
        for pkg in sorted(pkg_paths.keys()):
            size_bytes = diskstats_sizes.get(pkg) or du_sizes.get(pkg, 0)
            apps.append({
                'package': pkg,
                'name': self._friendly_app_name(pkg),
                'size_bytes': int(size_bytes),
                'size_mb': round(size_bytes / (1024 * 1024), 1),
            })
        apps.sort(key=lambda item: (-item['size_bytes'], item['name'].lower()))
        self.save_cached_apps(apps)
        return apps

    @property
    def _apps_cache_file(self):
        return self.device_dir / 'vietdroid_apps_cache.json'

    def save_cached_apps(self, apps):
        try:
            self.device_dir.mkdir(parents=True, exist_ok=True)
            payload = {
                'updated_at': int(time.time()),
                'apps': list(apps or []),
            }
            self._apps_cache_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
        except OSError:
            pass

    def load_cached_apps(self):
        try:
            if not self._apps_cache_file.is_file():
                return []
            data = json.loads(self._apps_cache_file.read_text(encoding='utf-8'))
            apps = data.get('apps') if isinstance(data, dict) else []
            return apps if isinstance(apps, list) else []
        except Exception:
            return []

    def uninstall_apps_offline_and_reclaim(self, packages):
        """Boot VM truly headless (qemu-headless, zero window), uninstall apps + wipe OBB/cache + fstrim, stop VM & compact qcow2."""
        if self.running and self.booted:
            return self.uninstall_apps_and_reclaim(packages, compact_after=True)
        started_headless = False
        self.headless_task = True
        try:
            profile_obj = PROFILES.get(self.profile) or PROFILES['Mượt']
            self.start(profile_obj, self.graphics or 'GPU của máy', False, cold_boot=False, headless=True)
            started_headless = True
            deadline = time.monotonic() + 140
            boot_ok = False
            while time.monotonic() < deadline:
                if not self.running:
                    return False, 'Không thể xóa ứng dụng lúc này.', []
                if self.owns_endpoint():
                    code, out = self.command('shell', 'getprop', 'sys.boot_completed', timeout=5)
                    if code == 0 and out.strip() == '1':
                        c2, st = self.command('shell', 'am', 'get-started-user-state', '0', timeout=5)
                        if c2 == 0 and 'RUNNING_UNLOCKED' in st:
                            boot_ok = True
                            self.booted = True
                            break
                time.sleep(1.2)
            if not boot_ok:
                return False, 'Hết thời gian chờ xóa ứng dụng.', []
            return self.uninstall_apps_and_reclaim(packages, compact_after=True)
        finally:
            if started_headless:
                if self.running:
                    with contextlib.suppress(Exception):
                        self.stop()
                if not self.running:
                    with contextlib.suppress(Exception):
                        self.reap()
            self.headless_task = False

    def uninstall_apps_and_reclaim(self, packages, compact_after=True):
        self.require_connection()
        clean_pkgs = []
        for raw in (packages or []):
            pkg = str(raw or '').strip()
            if re.fullmatch(r'[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+', pkg) and pkg not in clean_pkgs:
                clean_pkgs.append(pkg)
        if not clean_pkgs:
            return False, 'Chưa chọn ứng dụng nào để xóa.', []

        removed = []
        failed = []
        for pkg in clean_pkgs:
            with contextlib.suppress(Exception):
                self.command('shell', 'am', 'force-stop', pkg, timeout=6)
            with contextlib.suppress(Exception):
                self.command('shell', 'pm', 'clear', pkg, timeout=10)
            code, out = self.command('shell', 'pm', 'uninstall', pkg, timeout=25)
            if code != 0 and 'Success' not in (out or ''):
                code2, out2 = self.command('shell', 'pm', 'uninstall', '--user', '0', pkg, timeout=25)
                if code2 == 0 or 'Success' in (out2 or ''):
                    code = 0
                else:
                    out = out2 or out
            # Wipe leftover external app data / OBB / media folders on sdcard
            with contextlib.suppress(Exception):
                self.command(
                    'shell', 'rm', '-rf',
                    f'/sdcard/Android/data/{pkg}',
                    f'/sdcard/Android/obb/{pkg}',
                    f'/sdcard/Android/media/{pkg}',
                    timeout=12,
                )
            if code == 0 or 'Success' in (out or ''):
                removed.append(pkg)
            else:
                failed.append(f'{pkg}: {out or "không gỡ được"}')

        # Reclaim caches and issue TRIM inside Android so freed blocks can be reclaimed
        with contextlib.suppress(Exception):
            self.command('shell', 'pm', 'trim-caches', '999999999999', timeout=15)
        with contextlib.suppress(Exception):
            self.command('shell', 'sm', 'fstrim', timeout=20)

        if not removed:
            return False, 'Không gỡ được ứng dụng đã chọn: ' + '; '.join(failed[:3]), removed

        # Update local cached app list immediately after removal
        removed_set = set(removed)
        cached = self.load_cached_apps()
        if cached:
            self.save_cached_apps([a for a in cached if a.get('package') not in removed_set])

        summary = f'Đã xóa {len(removed)} ứng dụng ({", ".join(self._friendly_app_name(p) for p in removed[:4])}{"…" if len(removed) > 4 else ""}).'
        if compact_after:
            ok_c, msg_c = self.compact_disk()
            if ok_c:
                return True, f'{summary} {msg_c}', removed
            return True, summary, removed
        return True, summary, removed

    def launch_package(self, package):
        self.require_connection()
        code, out = self.command('shell', 'monkey', '-p', package, '-c', 'android.intent.category.LAUNCHER', '1', timeout=10)
        if code != 0:
            raise RuntimeError(out or f'Không mở được {package}')
        return f'Đã mở {package}'

    def stop_package(self, package):
        self.require_connection()
        self.command('shell', 'am', 'force-stop', package, timeout=8)
        return f'Đã dừng {package}'

    def open_url_in_android(self, url):
        self.require_connection()
        self.command('shell', 'am', 'start', '-a', 'android.intent.action.VIEW', '-d', url, timeout=10)
        return f'Đã mở {url}'

    def reveal_window(self):
        if IS_WINDOWS:
            window = self.window_handle()
            if window:
                if USER32.IsIconic(window):
                    USER32.ShowWindow(window, 9)
                USER32.SetForegroundWindow(window)
        elif IS_MACOS and self.running:
            with contextlib.suppress(OSError):
                subprocess.Popen(
                    ['osascript', '-e', 'tell application "System Events" to set frontmost of every process whose name contains "qemu-system" to true'],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )

    @staticmethod
    def _apk_error_message(output, fallback):
        text = (output or '').strip()
        if 'INSTALL_FAILED_UPDATE_INCOMPATIBLE' in text:
            return 'Ứng dụng này đã có bản cài sẵn khác chữ ký số (ví dụ bản CH Play vs bản Debug). Hãy gỡ bản cũ trên máy ảo rồi cài lại.'
        if 'INSTALL_FAILED_VERSION_DOWNGRADE' in text:
            return 'Tệp APK này cũ hơn phiên bản đang cài trên máy ảo. Hãy gỡ bản mới hơn trên máy ảo trước khi cài.'
        if 'INSTALL_FAILED_NO_MATCHING_ABIS' in text:
            return 'Tệp APK không hỗ trợ kiến trúc CPU của máy ảo này (ARM64/x86_64). Hãy tải bản APK tương ứng hoặc tệp .xapk đầy đủ.'
        if 'INSTALL_FAILED_INSUFFICIENT_STORAGE' in text:
            return 'Bộ nhớ trong máy ảo không đủ chỗ trống. Hãy tăng ổ cứng máy ảo hoặc bấm Thu gọn dung lượng rồi thử lại.'
        return text or fallback

    def install(self, apk):
        self.require_connection()
        apk_path = Path(apk)
        if not apk_path.is_file():
            raise RuntimeError(f'Không tìm thấy tệp cài đặt: {apk_path.name}')
        ext = apk_path.suffix.lower()
        if ext in ('.xapk', '.apkm', '.apks'):
            with tempfile.TemporaryDirectory(prefix='vd-xapk-') as tmp_dir:
                tmp_root = Path(tmp_dir)
                try:
                    with zipfile.ZipFile(apk_path, 'r') as zf:
                        zf.extractall(tmp_root)
                except zipfile.BadZipFile as exc:
                    raise RuntimeError(f'Tệp {apk_path.name} bị hỏng hoặc không đúng định dạng nén.') from exc
                apks = sorted(p for p in tmp_root.rglob('*.apk') if p.is_file())
                if not apks:
                    raise RuntimeError(f'Không tìm thấy tệp .apk nào bên trong {apk_path.name}.')
                if len(apks) == 1:
                    code, output = self.command('install', '-r', str(apks[0]), timeout=240)
                else:
                    code, output = self.command('install-multiple', '-r', *(str(p) for p in apks), timeout=240)
                if code or 'Success' not in output.splitlines():
                    raise RuntimeError(self._apk_error_message(output, f'Android không cài được {apk_path.name}.'))
                # Push OBB data files if bundled inside XAPK (Android/obb/<pkg>/*.obb)
                for obb in sorted(p for p in tmp_root.rglob('*.obb') if p.is_file()):
                    pkg_dir = obb.parent.name
                    if pkg_dir and pkg_dir.lower() != 'obb':
                        self.command('shell', 'mkdir', '-p', f'/sdcard/Android/obb/{pkg_dir}', timeout=10)
                        self.command('push', str(obb), f'/sdcard/Android/obb/{pkg_dir}/{obb.name}', timeout=180)
            return
        code, output = self.command('install', '-r', str(apk_path), timeout=240)
        if code or 'Success' not in output.splitlines():
            raise RuntimeError(self._apk_error_message(output, 'Android không cài được APK.'))

    def install_apk(self, apk):
        return self.install(apk)

    def require_connection(self):
        if not self.owns_endpoint():
            raise RuntimeError('Android đã ngắt kết nối. Hãy khởi động lại rồi thử lại.')

    def export_backup(self, destination, progress_callback=None):
        """Export this stopped VM (settings, IMEI/Serial, apps & userdata) into a portable .vdbak archive."""
        if self.running:
            raise RuntimeError('Hãy dừng máy ảo này trước khi sao lưu.')
        if not self.device_dir.is_dir():
            raise RuntimeError('Máy ảo này chưa có dữ liệu (hãy khởi động ít nhất 1 lần trước khi sao lưu).')
        dest = Path(destination)
        if dest.suffix.lower() != '.vdbak':
            dest = dest.with_suffix('.vdbak')
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp_dest = dest.with_name(dest.name + '.tmp')

        skip_dirs = {'snapshots'}
        skip_names = {'multiinstance.lock', 'hardware-qemu.ini.lock', 'emulator-user.ini'}
        files_to_pack = []
        total_bytes = 0
        for root_dir, dirs, files in os.walk(self.device_dir):
            dirs[:] = [d for d in dirs if d.lower() not in skip_dirs]
            rpath = Path(root_dir)
            for fname in files:
                low = fname.lower()
                if low in skip_names or low.endswith(('.lock', '.pid')) or low.startswith('cache.img'):
                    continue
                fpath = rpath / fname
                try:
                    sz = fpath.stat().st_size
                except OSError:
                    continue
                rel = fpath.relative_to(self.device_dir).as_posix()
                files_to_pack.append((fpath, f'avd/{rel}', sz))
                total_bytes += sz

        backup_settings = dict(self.settings())
        backup_settings['api_level'] = self.api_level
        manifest = {
            'format': 'vietdroid-backup-v1',
            'app_version': APP_VERSION,
            'exported_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
            'settings': backup_settings,
        }
        done_bytes = 0
        try:
            with zipfile.ZipFile(tmp_dest, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=1, allowZip64=True) as zf:
                zf.writestr('vietdroid-backup.json', json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8'))
                for fpath, arcname, sz in files_to_pack:
                    if progress_callback:
                        frac = (done_bytes / total_bytes) if total_bytes > 0 else 0.0
                        progress_callback(f'Đang sao lưu “{self.name}”…', f'{fpath.name} ({done_bytes / (1024**3):.2f} / {total_bytes / (1024**3):.2f} GB)', frac)
                    with fpath.open('rb') as src, zf.open(arcname, 'w', force_zip64=(sz >= (1 << 31))) as dst:
                        while True:
                            chunk = src.read(4 * 1024 * 1024)
                            if not chunk:
                                break
                            dst.write(chunk)
                            done_bytes += len(chunk)
                            if progress_callback and total_bytes > 0:
                                progress_callback(
                                    f'Đang sao lưu “{self.name}”…',
                                    f'{fpath.name} ({done_bytes / (1024**3):.2f} / {total_bytes / (1024**3):.2f} GB)',
                                    min(0.99, done_bytes / total_bytes),
                                )
            tmp_dest.replace(dest)
        except BaseException:
            with contextlib.suppress(OSError):
                tmp_dest.unlink(missing_ok=True)
            raise
        out_size = dest.stat().st_size
        return dest, out_size


def read_backup_manifest(backup_path):
    path = Path(backup_path)
    if not path.is_file():
        raise RuntimeError('Không tìm thấy tệp sao lưu .vdbak.')
    try:
        with zipfile.ZipFile(path, 'r') as zf:
            if 'vietdroid-backup.json' not in zf.namelist():
                raise RuntimeError('Tệp không phải bản sao lưu VietDroid hợp lệ (.vdbak).')
            data = json.loads(zf.read('vietdroid-backup.json').decode('utf-8'))
    except (zipfile.BadZipFile, ValueError, OSError) as exc:
        raise RuntimeError(f'Không đọc được tệp sao lưu: {exc}') from exc
    if not isinstance(data, dict) or data.get('format') != 'vietdroid-backup-v1' or not isinstance(data.get('settings'), dict):
        raise RuntimeError('Định dạng bản sao lưu không hợp lệ hoặc bị hỏng.')
    raw_api = data['settings'].get('api_level', DEFAULT_API_LEVEL)
    try:
        normalize_api_level(raw_api, strict=True)
    except ValueError as exc:
        raise RuntimeError(str(exc)) from exc
    return data


def extract_backup_avd(backup_path, dest_avd_dir, machine_name_label='', progress_callback=None):
    dest_root = Path(dest_avd_dir).resolve()
    dest_root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(backup_path, 'r') as zf:
        members = [m for m in zf.infolist() if m.filename.startswith('avd/') and not m.is_dir()]
        total_bytes = sum(m.file_size for m in members)
        done_bytes = 0
        for m in members:
            rel = m.filename[4:]
            if not rel or rel.startswith(('/', '\\')) or '..' in Path(rel).parts:
                raise RuntimeError(f'Đường dẫn không an toàn trong tệp sao lưu: {m.filename}')
            target = (dest_root / rel).resolve()
            if dest_root not in target.parents and target != dest_root:
                raise RuntimeError(f'Đường dẫn không hợp lệ trong tệp sao lưu: {m.filename}')
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(m, 'r') as src, target.open('wb') as dst:
                while True:
                    chunk = src.read(4 * 1024 * 1024)
                    if not chunk:
                        break
                    dst.write(chunk)
                    done_bytes += len(chunk)
                    if progress_callback and total_bytes > 0:
                        progress_callback(
                            f'Đang khôi phục “{machine_name_label}”…',
                            f'{target.name} ({done_bytes / (1024**3):.2f} / {total_bytes / (1024**3):.2f} GB)',
                            min(0.99, done_bytes / total_bytes),
                        )


def claim_port(preferred=None):
    with PORT_LOCK:
        port = available_port(preferred)
        RESERVED_PORTS.add(port)
        return port


def release_port(port):
    with PORT_LOCK:
        RESERVED_PORTS.discard(port)


def available_port(preferred=None):
    # Try preferred console port first, then automatically fall back to any free even port pair
    # so VietDroid can run side-by-side with MuMu, LDPlayer, Nox, or BlueStacks without port conflicts.
    fallback_ports = (*range(5554, 5585, 2), *range(20000, 20200, 2))
    ports = ([preferred] if preferred is not None else []) + [p for p in fallback_ports if p != preferred]
    for port in ports:
        if port in RESERVED_PORTS:
            continue
        with contextlib.ExitStack() as handles:
            try:
                for candidate in (port, port + 1):
                    listener = handles.enter_context(socket.socket())
                    if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                    listener.bind(('127.0.0.1', candidate))
                return port
            except OSError:
                continue
    raise RuntimeError('Đã hết cổng trống cho máy ảo Android. Hãy đóng bớt giả lập khác rồi thử lại.')


def write_config(path, entries):
    write_text(path, ''.join(f'{key}={value}\n' for key, value in entries.items()))


def write_text(path, content):
    temp = path.with_suffix('.tmp')
    temp.write_text(content, encoding='utf-8')
    temp.replace(path)


def find_sdk():
    if IS_WINDOWS:
        default = Path(os.environ['LOCALAPPDATA']) / 'Android' / 'Sdk'
    elif IS_MACOS:
        default = Path.home() / 'Library' / 'Android' / 'sdk'
    else:
        default = Path.home() / 'Android' / 'Sdk'
    try:
        saved = SDK_PATH.read_text(encoding='utf-8-sig').strip()
    except OSError:
        saved = None
    extra_win = []
    app_drive_sdk = None
    if IS_WINDOWS:
        # If user explicitly installed VietDroid on a non-C drive (e.g. D:\VietDroid), check & prefer <drive>:\VietDroid-SDK
        if getattr(sys, 'frozen', False):
            with contextlib.suppress(OSError):
                app_drv = Path(sys.executable).resolve().drive.upper()
                if app_drv and app_drv != 'C:':
                    app_drive_sdk = Path(app_drv + '\\') / 'VietDroid-SDK'
                    extra_win.append(app_drive_sdk)
        extra_win.append(Path('D:\\VietDroid-SDK'))
    candidates = [
        Path(loc)
        for loc in (saved, os.environ.get('ANDROID_HOME'), os.environ.get('ANDROID_SDK_ROOT'), default, *extra_win)
        if loc
    ]
    for path in candidates:
        if Android(path).installed:
            return path
    for path in candidates:
        try:
            if (path.is_dir()
                    and ((path / 'emulator' / f'emulator{EXE_SUFFIX}').is_file()
                         or (path / 'platform-tools' / f'adb{EXE_SUFFIX}').is_file())):
                return path
        except OSError:
            continue
    if IS_WINDOWS and app_drive_sdk is not None:
        with contextlib.suppress(OSError):
            if shutil.disk_usage(app_drive_sdk.anchor).free >= 9 * 1024 * 1024 * 1024:
                return app_drive_sdk
    return default


class PendingDeletion(NamedTuple):
    name: str
    home: Path
    key: Optional[str]
    api_level: int = DEFAULT_API_LEVEL


def load_machines(sdk):
    try:
        data = json.loads(MACHINES.read_text(encoding='utf-8'))
    except FileNotFoundError:
        data = [{}]
    if isinstance(data, list):
        entries, next_index, deleting = data, 1, []
        deleting_names, deleting_storage = {}, {}
    elif isinstance(data, dict):
        entries, next_index, deleting = data['machines'], data['next_index'], data['deleting']
        deleting_names = data.get('deleting_names', {})
        deleting_storage = data.get('deleting_storage', {})
    else:
        raise ValueError('Danh sách máy Android không hợp lệ.')
    if (not isinstance(entries, list) or not isinstance(deleting, list)
            or not isinstance(deleting_names, dict) or not isinstance(deleting_storage, dict)):
        raise ValueError('Danh sách máy Android không hợp lệ.')
    machines = []
    indices = set()
    for position, settings in enumerate(entries, 1):
        index = settings.get('index', position)
        if type(index) is not int or index < 1 or index in indices:
            raise ValueError('Mã máy Android không hợp lệ.')
        indices.add(index)
        machines.append(Android(sdk, index, settings))
    if (type(next_index) is not int or next_index < 1
            or any(type(index) is not int or index < 1 or index in indices for index in deleting)):
        raise ValueError('Thông tin máy đã xóa không hợp lệ.')
    pending = {}
    for index in sorted(set(deleting)):
        name = machine_name(deleting_names.get(str(index))) or f'Máy {index}'
        location = deleting_storage.get(str(index), {})
        home = storage_home(location.get('avd_home'))
        key = location.get('key')
        del_api = normalize_api_level(location.get('api_level', DEFAULT_API_LEVEL))
        if home != AVDS and (not isinstance(key, str) or not re.fullmatch(r'[0-9a-f]{16}', key)):
            raise ValueError('Thông tin nơi lưu của máy đã xóa không hợp lệ.')
        pending[index] = PendingDeletion(name, home, key, del_api)
    return machines, max(next_index, max(indices.union(deleting), default=0) + 1), pending


def purge_machine(index, pending):
    device = avd_device_name(index, pending.api_level)
    paths = (DATA / 'logs' / f'May-{index}.log', DATA / 'radio-images' / device)
    if pending.home == AVDS:
        paths += (AVDS / f'{device}.avd', AVDS / f'{device}.ini')
    root = DATA.resolve()
    for path in paths:
        if path.resolve() != root / path.relative_to(DATA):
            raise ValueError('Tệp dữ liệu máy đang trỏ ra ngoài thư mục VietDroid.')
    if pending.home != AVDS:
        directory, descriptor, marker = external_storage(index, pending.home, pending.api_level)
        if owns_storage(marker, pending.key):
            paths += (descriptor, directory, marker)
        elif any(path.exists() for path in (directory, descriptor, marker)):
            raise ValueError('Chưa xác nhận được thư mục dữ liệu thuộc máy đã chọn.')

    def remove_readonly(remove, entry, error):
        if not isinstance(error, PermissionError):
            raise error
        entry = Path(entry)
        try:
            info = entry.lstat()
        except FileNotFoundError:
            return
        attributes = info.st_file_attributes
        if (not attributes & stat.FILE_ATTRIBUTE_READONLY or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or not entry.resolve().is_relative_to(target) or info.st_nlink != 1):
            raise error
        entry.chmod(info.st_mode | stat.S_IWRITE)
        remove(entry)

    def remove_path(path):
        if path.is_dir():
            if sys.version_info >= (3, 12):
                shutil.rmtree(path, onexc=remove_readonly)
            else:
                shutil.rmtree(path, onerror=lambda remove, entry, error: remove_readonly(remove, entry, error[1]))
        else:
            try:
                path.unlink(missing_ok=True)
            except PermissionError as error:
                remove_readonly(os.unlink, path, error)

    # Android Emulator's shutdown helpers can hold file handles after QEMU exits.
    deadline = time.monotonic() + 25
    for path in paths:
        target = path.resolve()
        while True:
            try:
                remove_path(path)
            except PermissionError as error:
                if getattr(error, 'winerror', None) not in (32, 33) or time.monotonic() >= deadline:
                    raise
                time.sleep(0.5)
            else:
                break


def update_machine_shortcuts(index, name, *, create=False, previous_name=None):
    if IS_MACOS:
        desktop = Path.home() / 'Desktop'
        if not desktop.is_dir():
            if create:
                raise RuntimeError('Không tìm thấy thư mục Desktop trên macOS.')
            return
        marker = f'# VIETDROID_MACHINE={index}'
        target_path = desktop / f'VietDroid - {name}.command'
        owned = []
        for candidate in desktop.glob('VietDroid - *.command'):
            try:
                if marker in candidate.read_text(encoding='utf-8', errors='ignore'):
                    owned.append(candidate)
            except OSError:
                continue
        if not create and not owned:
            return
        current = next((item for item in owned if item.name == target_path.name), None)
        if target_path.exists() and current is None:
            raise RuntimeError('Đã có một lối tắt khác trùng tên.')
        if current is None and owned:
            prev_name = f'VietDroid - {previous_name}.command' if previous_name else None
            current = next((item for item in owned if item.name == prev_name), owned[0])
        if current is not None and current != target_path:
            current.rename(target_path)
            return
        if current is None and create:
            if getattr(sys, 'frozen', False):
                launch_cmd = f'{shlex.quote(str(Path(sys.executable).resolve()))} --machine {index} >/dev/null 2>&1 &'
            else:
                launch_cmd = (f'{shlex.quote(sys.executable)} {shlex.quote(str(Path(__file__).resolve()))} '
                              f'--machine {index} >/dev/null 2>&1 &')
            script_body = f'#!/bin/bash\n{marker}\n{launch_cmd}\n'
            write_text(target_path, script_body)
            os.chmod(target_path, 0o755)
        return
    if IS_LINUX:
        desktop = Path.home() / 'Desktop'
        apps_dir = Path.home() / '.local' / 'share' / 'applications'
        target_dir = desktop if desktop.is_dir() else apps_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        marker = f'# VIETDROID_MACHINE={index}'
        target_path = target_dir / f'VietDroid - {name}.desktop'
        owned = []
        for folder in (desktop, apps_dir):
            if not folder.is_dir():
                continue
            for candidate in folder.glob('VietDroid - *.desktop'):
                try:
                    if marker in candidate.read_text(encoding='utf-8', errors='ignore'):
                        owned.append(candidate)
                except OSError:
                    continue
        if not create and not owned:
            return
        current = next((item for item in owned if item.name == target_path.name), None)
        if target_path.exists() and current is None:
            raise RuntimeError('Đã có một lối tắt khác trùng tên.')
        if current is None and owned:
            prev_name = f'VietDroid - {previous_name}.desktop' if previous_name else None
            current = next((item for item in owned if item.name == prev_name), owned[0])
        if current is not None and current != target_path:
            current.rename(current.with_name(target_path.name))
            return
        if current is None and create:
            if getattr(sys, 'frozen', False):
                exec_cmd = f'{shlex.quote(str(Path(sys.executable).resolve()))} --machine {index}'
            else:
                exec_cmd = f'{shlex.quote(sys.executable)} {shlex.quote(str(Path(__file__).resolve()))} --machine {index}'
            icon_path = APP_DIR / 'VietDroid-icon.png'
            icon_line = f'Icon={icon_path}\n' if icon_path.is_file() else ''
            body = (
                '[Desktop Entry]\n'
                f'{marker}\n'
                'Type=Application\n'
                f'Name=VietDroid - {name}\n'
                f'Exec={exec_cmd}\n'
                f'{icon_line}'
                'Terminal=false\n'
                'Categories=Development;Utility;\n'
            )
            write_text(target_path, body)
            os.chmod(target_path, 0o755)
        return
    if not IS_WINDOWS:
        return
    args = ['--machine', str(index)]
    target = Path(sys.executable)
    if not getattr(sys, 'frozen', False):
        target = target.with_name('pythonw.exe')
        args.insert(0, str(Path(__file__).resolve()))
    request = {'target': str(target), 'args': subprocess.list2cmdline(args),
               'directory': str(target.parent if getattr(sys, 'frozen', False) else APP_DIR),
               'icon': str(target if getattr(sys, 'frozen', False) else APP_DIR / 'VietDroid.ico'),
               'name': f'VietDroid - {name}.lnk', 'create': create,
               'previous': f'VietDroid - {previous_name}.lnk' if previous_name else None}
    script = """
$ErrorActionPreference = 'Stop'
$entry = [Console]::In.ReadToEnd() | ConvertFrom-Json
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
if ($entry.create -and !$desktop) { exit 3 }
$folders = if ($entry.create) { @($desktop) } else { @($desktop, [Environment]::GetFolderPath('Programs')) }
$shell = New-Object -ComObject WScript.Shell
$explorer = New-Object -ComObject Shell.Application
foreach ($folder in $folders) {
    if (!$folder -or !(Test-Path -LiteralPath $folder -PathType Container)) { continue }
    $path = [IO.Path]::Combine($folder, [string]$entry.name)
    $view = $explorer.NameSpace([string]$folder)
    if (!$view) { exit 3 }
    $owned = @(Get-ChildItem -LiteralPath $folder -File -Filter 'VietDroid - *.lnk' | Where-Object {
        $item = $view.ParseName($_.Name)
        if ($item -and $item.IsLink) {
            $link = $item.GetLink
            $link.Path -ieq $entry.target -and $link.Arguments -ceq $entry.args
        } else { $false }
    })
    if (!$entry.create -and !$owned.Count) { continue }
    $current = $owned | Where-Object Name -ieq $entry.name | Select-Object -First 1
    if ((Test-Path -LiteralPath $path) -and !$current) { exit 2 }
    if (!$current -and $owned.Count) {
        $current = $owned | Where-Object Name -ieq $entry.previous | Select-Object -First 1
        if (!$current -and $owned.Count -ne 1) { exit 4 }
        if (!$current) { $current = $owned[0] }
    }
    if ($current -and $current.Name -cne $entry.name) {
        if ($current.Name -ieq $entry.name) {
            $temp = Join-Path $folder ('VietDroid - ' + [guid]::NewGuid().ToString('N') + '.lnk')
            [IO.File]::Move($current.FullName, $temp)
            try { [IO.File]::Move($temp, $path) }
            catch { [IO.File]::Move($temp, $current.FullName); throw }
        } else {
            [IO.File]::Move($current.FullName, $path)
        }
    } elseif (!$current -and $entry.create) {
        $temp = Join-Path $folder ('VietDroid - ' + [guid]::NewGuid().ToString('N') + '.lnk')
        try {
            $shortcut = $shell.CreateShortcut($temp)
            $shortcut.TargetPath = $entry.target
            $shortcut.Arguments = $entry.args
            $shortcut.WorkingDirectory = $entry.directory
            $shortcut.IconLocation = $entry.icon + ',0'
            $shortcut.Save()
            [IO.File]::Move($temp, $path)
        } finally {
            if (Test-Path -LiteralPath $temp -PathType Leaf) { [IO.File]::Delete($temp) }
        }
    }
}
"""
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script],
                            input=json.dumps(request), text=True, timeout=12, capture_output=True,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode == 2:
        raise RuntimeError('Đã có một lối tắt khác trùng tên.')
    if result.returncode == 4:
        raise RuntimeError('Có nhiều lối tắt mang tên cũ của máy.')
    if result.returncode:
        raise RuntimeError('Windows chưa lưu được thay đổi cho lối tắt.')


def queue_launch(index):
    temp = DATA / f'launch-{uuid4().hex}.tmp'
    try:
        temp.write_text(str(index), encoding='ascii')
        temp.replace(LAUNCH_REQUEST)
    finally:
        temp.unlink(missing_ok=True)


def take_launch():
    claimed = LAUNCH_REQUEST.with_suffix('.claimed')
    try:
        LAUNCH_REQUEST.replace(claimed)
    except FileNotFoundError:
        return None
    try:
        if time.time() - claimed.stat().st_mtime <= 15:
            raw = claimed.read_text(encoding='ascii')
            if re.fullmatch(r'[1-9][0-9]{0,8}', raw):
                return int(raw)
    finally:
        claimed.unlink(missing_ok=True)


class Window:
    def __init__(self, root):
        self.root = root
        self.monitor = display_monitor()
        self.dpi = monitor_dpi(self.monitor)
        self.fonts = {}
        if IS_WINDOWS:
            root.tk.call('tk', 'scaling', self.dpi / 72)
        self.sdk = find_sdk()
        self.machines, self.next_index, self.deleting = load_machines(self.sdk)
        self.selected = self.machines[0] if self.machines else None
        self.creating_machine = False
        self.renaming_machine = None
        self.delete_candidate = None
        self.deletion = None
        self.delete_failures = set()
        self.shortcut_job = None
        self.sdk_install_job = None
        self.sdk_install_cancel = None
        self.sdk_install_state = None
        self.proxy_test_job = None
        self.update_check_job = None
        self.update_download_job = None
        self.update_download_cancel = None
        self.update_download_state = None
        self.available_update = None
        self.update_prompted_version = None
        self.pending_update_installer = None
        self.create_category = 'phone'
        self.create_api_level = DEFAULT_API_LEVEL
        self.category_buttons = {}
        self.api_buttons = {}
        self.uninstaller = self.find_uninstaller()
        self.analytics = AppAnalytics(DATA, APP_VERSION)
        self.work = ThreadPoolExecutor(max_workers=12)
        self.closing = False

        root.title('VietDroid')
        root.configure(bg=PAGE)
        if IS_WINDOWS:
            root.iconbitmap(default=str(APP_DIR / 'VietDroid.ico'))
        else:
            icon_png = APP_DIR / 'VietDroid-icon.png'
            if icon_png.is_file():
                with contextlib.suppress(tk.TclError):
                    self._app_icon = tk.PhotoImage(file=str(icon_png))
                    root.iconphoto(True, self._app_icon)
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.progressing = False
        self.progress_fraction = None
        self.progress_job = None
        self.progress_bounds = (0, 0, 0)
        self.device_size = None
        self.selected_box = None
        self.list_name_width = None
        self.art_dpi = None
        self.icon_buttons = []

        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('.', font=self.ui_font(11), background=PAGE)
        self.theme_images = []
        button_colors = (
            ('TButton', '#243752', '#203047', '#416081', '#305579', TEXT),
            ('Primary.TButton', '#1579D6', '#146FCA', '#359CE8', '#2291EB', 'white'),
            ('Danger.TButton', '#342B42', '#2B2B40', '#966577', '#563954', '#FFB9BF'),
            ('Utility.TButton', '#17243A', BANNER, '#25384F', '#273D59', TEXT),
        )
        for kind, top, base, edge, hover, foreground in button_colors:
            if not IS_WINDOWS:
                style.configure(kind, background=base, foreground=foreground, bordercolor=edge,
                                lightcolor=edge, darkcolor=edge, borderwidth=1, relief='solid',
                                focusthickness=0, padding=(10, 7),
                                anchor='w' if kind == 'Utility.TButton' else 'center')
                style.map(kind,
                          background=[('disabled', '#1B283B'), ('pressed', hover), ('active', hover)],
                          bordercolor=[('disabled', '#324760'), ('active', '#70C9FF')],
                          lightcolor=[('disabled', '#324760'), ('active', '#70C9FF')],
                          darkcolor=[('disabled', '#324760'), ('active', '#70C9FF')],
                          foreground=[('disabled', '#8FA2BB'), ('active', '#FFFFFF')])
            else:
                self.style_surface(style, kind, top, base, edge, kind='Button', hover=hover)
                ambient = BANNER if kind == 'Utility.TButton' else PAGE
                style.configure(kind, background=ambient, foreground=foreground, padding=(10, 7),
                                anchor='w' if kind == 'Utility.TButton' else 'center')
                style.map(kind, background=[('disabled', ambient), ('active', ambient)],
                          foreground=[('disabled', '#8FA2BB'), ('active', '#FFFFFF')])
        if not IS_WINDOWS:
            style.configure('Performance.TFrame', background=CARD, bordercolor='#466382', lightcolor='#466382',
                            darkcolor='#466382', borderwidth=1, relief='solid')
            style.configure('ActiveMachine.TFrame', background='#1B3050', bordercolor='#4A6A90', lightcolor='#4A6A90',
                            darkcolor='#4A6A90', borderwidth=1, relief='solid')
            style.configure('Machines.TFrame', background=CARD, bordercolor='#3C5877', lightcolor='#3C5877',
                            darkcolor='#3C5877', borderwidth=1, relief='solid')
            style.configure('StatePill.TLabel', background='#1B3552', foreground='#9CDDFF', bordercolor='#58BCEB',
                            borderwidth=1, relief='solid', font=self.ui_font(11, True), padding=(9, 2))
        else:
            self.style_surface(style, 'Performance.TFrame', '#1C2C45', CARD, '#466382')
            self.style_surface(style, 'ActiveMachine.TFrame', '#1D3455', '#1B3050', '#4A6A90')
            self.style_surface(style, 'Machines.TFrame', '#1D2E46', CARD, '#3C5877')
            self.style_surface(style, 'StatePill.TLabel', '#264766', '#1B3552', '#58BCEB', kind='Label')
            style.configure('StatePill.TLabel', background='#1D3556', foreground='#9CDDFF', font=self.ui_font(11, True), padding=(9, 2))
            style.configure('Performance.TFrame', background=BANNER)
        style.configure('TCombobox', padding=(6, 4), arrowsize=13, background='#243953', fieldbackground=PAGE,
                        foreground=TEXT, arrowcolor=MUTED, bordercolor=CARD_BORDER, lightcolor=PAGE, darkcolor=PAGE)
        style.configure('MachineName.TEntry', fieldbackground='#18263C', foreground=TEXT, insertcolor=TEXT,
                        bordercolor=CARD_BORDER, lightcolor=PAGE, darkcolor=PAGE, padding=(8, 5))
        style.map('TCombobox', fieldbackground=[('disabled', '#1B273B'), ('readonly', '#18263C')],
                  foreground=[('disabled', '#8495AE'), ('readonly', TEXT)],
                  selectbackground=[('readonly', '#18263C')], selectforeground=[('readonly', TEXT)])
        for option, value in (('font', self.ui_font(11)), ('background', '#18263C'), ('foreground', TEXT),
                              ('selectBackground', '#244B70'), ('selectForeground', 'white')):
            root.option_add(f'*TCombobox*Listbox.{option}', value)
        style.configure('TCheckbutton', background=CARD, foreground=TEXT, indicatorcolor=PAGE)
        style.map('TCheckbutton', background=[('active', CARD)], foreground=[('disabled', '#8495AE')],
                  indicatorcolor=[('selected', '#2395ED')])
        style.configure('Small.TButton', background='#243953', foreground='#9CDDFF', bordercolor='#466382',
                        lightcolor='#466382', darkcolor='#466382', borderwidth=1, relief='solid',
                        focusthickness=0, padding=(8, 2), anchor='center', font=self.ui_font(9, True))
        style.map('Small.TButton',
                  background=[('disabled', '#1B283B'), ('pressed', '#146FCA'), ('active', '#305579')],
                  foreground=[('disabled', '#6F849E'), ('active', '#FFFFFF')])
        style.configure('Category.TButton', background='#1B2940', foreground=MUTED, bordercolor='#324760',
                        lightcolor='#324760', darkcolor='#324760', borderwidth=1, relief='solid',
                        focusthickness=0, padding=(9, 4), anchor='center', font=self.ui_font(10))
        style.map('Category.TButton',
                  background=[('pressed', '#1E4E7E'), ('active', '#253B5B')],
                  foreground=[('active', '#FFFFFF')])
        style.configure('CategoryActive.TButton', background='#1579D6', foreground='#FFFFFF', bordercolor='#58BCEB',
                        lightcolor='#58BCEB', darkcolor='#58BCEB', borderwidth=1, relief='solid',
                        focusthickness=0, padding=(9, 4), anchor='center', font=self.ui_font(10, True))
        style.map('CategoryActive.TButton',
                  background=[('pressed', '#146FCA'), ('active', '#2291EB')],
                  foreground=[('active', '#FFFFFF')])
        style.configure('Machine.Treeview', rowheight=round(43 * self.dpi / 96), borderwidth=0,
                        background='#17263C', fieldbackground='#17263C', foreground=TEXT, padding=0)
        style.layout('Machine.Treeview', [('Treeview.treearea', {'sticky': 'nswe'})])
        style.layout('Machine.Treeview.Item', [('Treeitem.padding', {'sticky': 'nswe', 'children': [
            ('Treeitem.text', {'side': 'left', 'sticky': 'w'}),
            ('Treeitem.image', {'side': 'left', 'sticky': 'w'}),
        ]})])
        style.configure('Machine.Treeview.Item', padding=(12, 0, 4, 0))
        style.map('Machine.Treeview', background=[('selected', '#22486B')], foreground=[('selected', '#DFF3FF')])
        style.configure('Vertical.TScrollbar', background='#304968', troughcolor=CARD, bordercolor=CARD,
                        arrowcolor=MUTED, lightcolor='#304968', darkcolor='#304968', arrowsize=11)
        sidebar_shell = tk.Frame(root, bg=BANNER, highlightthickness=1, highlightbackground=CARD_BORDER)
        sidebar_shell.pack(side='left', fill='y')
        sidebar_canvas = tk.Canvas(sidebar_shell, bg=BANNER, highlightthickness=0, borderwidth=0)
        sidebar_scroll = ttk.Scrollbar(sidebar_shell, orient='vertical', command=sidebar_canvas.yview)
        sidebar_canvas.configure(yscrollcommand=sidebar_scroll.set)
        sidebar_canvas.pack(side='left', fill='both', expand=True)
        sidebar = tk.Frame(sidebar_canvas, bg=BANNER, padx=15, pady=10)
        sidebar_window = sidebar_canvas.create_window((0, 0), window=sidebar, anchor='nw')

        def sync_sidebar_scroll(_event=None):
            req_w = max(sidebar.winfo_reqwidth(), round(238 * self.dpi / 96))
            req_h = sidebar.winfo_reqheight()
            vis_h = sidebar_canvas.winfo_height()
            if int(float(sidebar_canvas.cget('width'))) != req_w:
                sidebar_canvas.configure(width=req_w)
            sidebar_canvas.itemconfigure(sidebar_window, width=req_w, height=max(req_h, vis_h))
            sidebar_canvas.configure(scrollregion=(0, 0, req_w, max(req_h, vis_h)))
            need_scroll = vis_h > 10 and req_h > vis_h + 2
            if need_scroll and not sidebar_scroll.winfo_manager():
                sidebar_scroll.pack(side='right', fill='y')
            elif not need_scroll and sidebar_scroll.winfo_manager():
                sidebar_scroll.pack_forget()
                sidebar_canvas.yview_moveto(0)

        def scroll_sidebar_wheel(event):
            if sidebar_scroll.winfo_manager():
                delta = -1 if event.delta > 0 else 1
                sidebar_canvas.yview_scroll(delta, 'units')

        sidebar.bind('<Configure>', sync_sidebar_scroll)
        sidebar_canvas.bind('<Configure>', sync_sidebar_scroll)
        sidebar_canvas.bind('<MouseWheel>', scroll_sidebar_wheel)
        sidebar.bind('<MouseWheel>', scroll_sidebar_wheel)
        if IS_LINUX:
            for w in (sidebar_canvas, sidebar):
                w.bind('<Button-4>', lambda _e: sidebar_canvas.yview_scroll(-1, 'units') if sidebar_scroll.winfo_manager() else None)
                w.bind('<Button-5>', lambda _e: sidebar_canvas.yview_scroll(1, 'units') if sidebar_scroll.winfo_manager() else None)

        self.logo_view = tk.Label(sidebar, bg=BANNER, borderwidth=0)
        self.logo_view.pack(pady=(0, 2))
        self.label(sidebar, 'VietDroid', 21, bg=BANNER, bold=True).pack()
        self.label(sidebar, 'Android 14 · SDK 34 · CH Play', 9, MUTED, BANNER).pack(pady=(0, 8))
        self.new_button = self.button(sidebar, '+ Tạo máy', self.show_create_panel, True)
        self.new_button.pack(fill='x', pady=(0, 8))

        performance = ttk.Frame(sidebar, style='Performance.TFrame', padding=(11, 8))
        performance.pack(fill='x')
        self.label(performance, 'Hiệu năng', 13, bold=True).pack(anchor='w', pady=(0, 4))
        self.label(performance, 'Chế độ', 10, MUTED).pack(anchor='w')
        self.profile = ttk.Combobox(performance, values=tuple(PROFILES), state='readonly', width=19)
        self.profile.pack(fill='x', pady=(2, 3))
        self.profile.bind('<<ComboboxSelected>>', self.profile_changed)
        self.specs = self.label(performance, '', 9, '#BBD3E8', justify='left')
        self.specs.pack(anchor='w', pady=(0, 5))
        self.graphics_label = self.label(performance, 'Đồ họa', 10, MUTED)
        self.graphics_label.pack(anchor='w')
        self.graphics = ttk.Combobox(performance, values=tuple(GRAPHICS), state='readonly', width=19)
        self.graphics.pack(fill='x', pady=(2, 4))
        self.graphics.bind('<<ComboboxSelected>>', lambda _event: self.save_options())
        self.sound = tk.BooleanVar()
        self.audio = ttk.Checkbutton(performance, text='Bật âm thanh', variable=self.sound, command=self.save_options)
        self.audio.pack(anchor='w')
        self.root_var = tk.BooleanVar()
        self.root_check = ttk.Checkbutton(performance, text='Bật Root (adb root / su)', variable=self.root_var,
                                          command=self.root_toggled)
        self.root_check.pack(anchor='w', pady=(2, 4))

        proxy_head = tk.Frame(performance, bg=CARD)
        proxy_head.pack(fill='x', pady=(1, 2))
        self.label(proxy_head, 'Proxy riêng', 10, MUTED).pack(side='left')
        self.proxy_test_button = ttk.Button(proxy_head, text='Test', command=self.test_selected_proxy,
                                            style='Small.TButton', width=5)
        self.proxy_test_button.pack(side='right')
        self.proxy_mode_box = ttk.Combobox(performance, values=tuple(PROXY_MODES), state='readonly', width=19)
        self.proxy_mode_box.pack(fill='x', pady=(0, 3))
        self.proxy_mode_box.bind('<<ComboboxSelected>>', lambda _event: self.save_options())
        self.proxy_addr_var = tk.StringVar()
        self.proxy_entry = ttk.Entry(performance, textvariable=self.proxy_addr_var, style='MachineName.TEntry', width=19)
        self.proxy_entry.pack(fill='x', pady=(0, 1))
        self.proxy_entry.bind('<FocusOut>', lambda _event: self.save_options())
        self.proxy_entry.bind('<Return>', lambda _event: self.save_options())

        self.sdk_button = self.button(sidebar, 'Chọn Android SDK', self.pick_sdk)
        guide = self.button(sidebar, 'Hướng dẫn', lambda: self.open_text(APP_DIR / 'README.md'))
        self.log_button = self.button(sidebar, 'Nhật ký máy', lambda: self.open_text(self.selected.log))
        self.update_button = self.button(sidebar, 'Kiểm tra cập nhật', self.handle_update_click)
        utility_icons = [(self.sdk_button, 'sdk'), (guide, 'book'), (self.log_button, 'log'),
                         (self.update_button, 'restart')]
        self.uninstall_button = None
        if self.uninstaller is not None:
            self.uninstall_button = self.button(sidebar, 'Gỡ cài đặt', self.uninstall_app)
            utility_icons.append((self.uninstall_button, 'trash'))
        for item, icon in utility_icons:
            item.configure(style='Utility.TButton', compound='left')
            self.icon_buttons.append((item, icon))
            item.pack(fill='x', pady=(3, 0))
        self.label(sidebar, f'v{APP_VERSION} · {APP_COPYRIGHT}', 9, MUTED, BANNER).pack(side='bottom', pady=(8, 0))

        main = tk.Frame(root, bg=PAGE, padx=16, pady=13)
        main.pack(side='left', fill='both', expand=True)
        machine_actions = tk.Frame(main, bg=PAGE)
        machine_actions.pack(fill='x', pady=(0, 9))
        self.delete_button = self.button(machine_actions, 'Xóa máy', self.delete_selected)
        self.delete_button.configure(style='Danger.TButton', compound='left')
        self.icon_buttons.append((self.delete_button, 'trash'))
        self.delete_button.pack(side='right')
        self.shortcut_button = self.button(machine_actions, 'Thêm vào Desktop', self.add_shortcut)
        self.shortcut_button.configure(compound='left')
        self.icon_buttons.append((self.shortcut_button, 'plus'))
        self.shortcut_button.pack(side='right', padx=(0, 7))

        device = ttk.Frame(main, style='ActiveMachine.TFrame', padding=(15, 12))
        device.pack(fill='x')
        self.device_canvas = tk.Canvas(device, bg='#1B3050', height=round(155 * self.dpi / 96), highlightthickness=0)
        self.device_canvas.pack(fill='x')
        if not IS_WINDOWS:
            self.glow_image = None
            self.device_glow = None
        else:
            self.glow_image = tk.PhotoImage(master=root, file=str(APP_DIR / 'VietDroid-glow.png'))
            self.device_glow = self.device_canvas.create_image(0, 0, image=self.glow_image)
        self.device_phone = self.device_canvas.create_image(0, 0, anchor='nw')
        self.device_title = self.device_canvas.create_text(0, 0, anchor='nw', fill=TEXT, font=self.ui_font(18, True))
        self.stage = ttk.Label(self.device_canvas, style='StatePill.TLabel')
        self.stage_window = self.device_canvas.create_window(0, 0, anchor='nw', window=self.stage)
        self.progress_canvas = tk.Canvas(self.device_canvas, bg='#102037', highlightthickness=0, borderwidth=0)
        self.progress_window = self.device_canvas.create_window(0, 0, anchor='nw', window=self.progress_canvas, state='hidden')
        self.progress_track = self.progress_canvas.create_rectangle(0, 0, 0, 0, outline='#415B78')
        self.progress_glow = self.progress_canvas.create_line(0, 0, 0, 0, fill='#327EAC', capstyle='round')
        self.progress_bar = self.progress_canvas.create_line(0, 0, 0, 0, fill='#66D8FF', capstyle='round')
        self.detail = self.device_canvas.create_text(0, 0, anchor='nw', fill='#D0DFF2', font=self.ui_font(11))
        self.device_canvas.bind('<Configure>', self.paint_device)

        controls = tk.Frame(main, bg=PAGE)
        controls.pack(fill='x', pady=9)
        self.start_button = self.button(controls, 'Khởi động', self.start, True)
        self.stop_button = self.button(controls, 'Dừng', self.stop)
        self.stop_button.configure(style='Danger.TButton')
        self.play_button = self.button(controls, 'CH Play', self.open_store)
        self.apk_button = self.button(controls, 'Cài APK', self.install_apk)
        self.cold_button = self.button(controls, 'Khởi động lại', lambda: self.start(cold_boot=True))
        controls_with_icons = ((self.start_button, 'start'), (self.stop_button, 'stop'), (self.play_button, 'play'),
                               (self.apk_button, 'apk'), (self.cold_button, 'restart'))
        for column, (item, icon) in enumerate(controls_with_icons):
            controls.columnconfigure(column, weight=1)
            item.configure(compound='top')
            self.icon_buttons.append((item, icon))
            item.grid(row=0, column=column, sticky='ew', padx=(0, 6 if column < 4 else 0), ipady=5)

        machines = ttk.Frame(main, style='Machines.TFrame', padding=(13, 10))
        machines.pack(fill='both', expand=True)
        self.machine_heading = self.label(machines, 'Máy ảo', 14, bold=True)
        self.machine_heading.pack(anchor='w', pady=(0, 6))
        table = tk.Frame(machines, bg=CARD)
        self.machine_table = table
        table.pack(fill='both', expand=True)
        self.selector = ttk.Treeview(table, columns=('model',), show='tree', height=3,
                                     selectmode='browse', style='Machine.Treeview')
        self.selector.column('#0', width=148, minwidth=100)
        self.selector.column('model', width=250, minwidth=150, anchor='e')
        scrollbar = ttk.Scrollbar(table, orient='vertical', command=self.selector.yview)
        self.selector.pack(side='left', fill='both', expand=True)

        scroll_position = None

        def scroll_range(first, last):
            nonlocal scroll_position
            if scroll_position == (first, last):
                return
            scroll_position = (first, last)
            scrollbar.set(first, last)
            fits = float(first) == 0 and float(last) == 1
            if fits and scrollbar.winfo_manager():
                scrollbar.pack_forget()
            elif not fits and not scrollbar.winfo_manager():
                scrollbar.pack(side='right', fill='y', before=self.selector)
            self.root.after_idle(self.highlight_selection)

        self.selector.configure(yscrollcommand=scroll_range)
        self.selector.bind('<<TreeviewSelect>>', self.select_row)
        self.selector.bind('<Button-1>', self.click_rename)
        self.selector.bind('<F2>', lambda _event: self.begin_rename(self.selector.focus()))
        self.selected_outline = [tk.Frame(self.selector, bg='#60BCFC', borderwidth=0) for _ in range(4)]
        self.selector.bind('<Configure>', self.update_list_geometry, add='+')
        self.selector.bind('<<TreeviewSelect>>', lambda _event: self.highlight_selection(), add='+')

        self.rename_panel = tk.Frame(machines, bg=CARD)
        self.rename_entry = ttk.Entry(self.rename_panel, style='MachineName.TEntry')
        self.rename_entry.pack(side='left', fill='x', expand=True, padx=(0, 7))
        self.label(self.rename_panel, 'Tên máy', 10, MUTED).pack(side='left', before=self.rename_entry, padx=(0, 7))
        self.button(self.rename_panel, 'Lưu', self.save_rename, True).pack(side='left', padx=(0, 7))
        self.button(self.rename_panel, 'Hủy', self.cancel_rename).pack(side='left')
        self.rename_entry.bind('<Return>', self.save_rename)
        self.rename_entry.bind('<Escape>', self.cancel_rename)

        self.delete_panel = tk.Frame(machines, bg=CARD)
        self.delete_prompt = self.label(self.delete_panel, '', 10, MUTED, anchor='w', justify='left')
        self.delete_prompt.pack(fill='x', pady=(0, 5))
        self.delete_prompt.bind('<Configure>', lambda event: self.delete_prompt.configure(wraplength=event.width))
        delete_actions = tk.Frame(self.delete_panel, bg=CARD)
        delete_actions.pack(fill='x')
        self.delete_code = tk.StringVar()
        self.delete_entry = ttk.Entry(delete_actions, textvariable=self.delete_code, style='MachineName.TEntry')
        self.delete_entry.pack(side='left', fill='x', expand=True, padx=(0, 7))
        self.confirm_delete_button = self.button(delete_actions, 'Xóa hẳn', self.confirm_delete_selected)
        self.confirm_delete_button.configure(style='Danger.TButton')
        self.confirm_delete_button.pack(side='right')
        self.button(delete_actions, 'Hủy', self.cancel_delete).pack(side='right', padx=(0, 7))
        self.delete_entry.bind('<Escape>', self.cancel_delete)
        self.delete_code.trace_add('write', self.refresh_delete_confirmation)

        self.create_panel = tk.Frame(machines, bg=CARD)
        category_row = tk.Frame(self.create_panel, bg=CARD)
        category_row.pack(side='top', fill='x', pady=(0, 6))
        self.label(category_row, 'Loại máy', 10, MUTED).pack(side='left', padx=(0, 7))
        for cat_key, cat_label in DEVICE_CATEGORIES:
            btn = ttk.Button(
                category_row, text=cat_label,
                style='CategoryActive.TButton' if cat_key == self.create_category else 'Category.TButton',
                command=lambda key=cat_key: self.select_create_category(key),
                cursor='hand2',
            )
            btn.pack(side='left', padx=(0, 5))
            self.category_buttons[cat_key] = btn
        self.api_row = tk.Frame(self.create_panel, bg=CARD)
        self.api_row.pack(side='top', fill='x', pady=(0, 6))
        self.label(self.api_row, 'Android', 10, MUTED).pack(side='left', padx=(0, 7))
        for api_val, api_txt in ((34, 'Android 14 · API 34 (Mặc định)'), (36, 'Android 16 · API 36 (Mới)')):
            abtn = ttk.Button(
                self.api_row, text=api_txt,
                style='CategoryActive.TButton' if api_val == self.create_api_level else 'Category.TButton',
                command=lambda lvl=api_val: self.select_create_api(lvl),
                cursor='hand2',
            )
            abtn.pack(side='left', padx=(0, 5))
            self.api_buttons[api_val] = abtn
        self.api_status_label = self.label(self.api_row, '', 9, MUTED)
        self.api_status_label.pack(side='left', padx=(6, 0))
        search_row = tk.Frame(self.create_panel, bg=CARD)
        search_row.pack(side='top', fill='x', pady=(0, 6))
        self.label(search_row, 'Tìm mẫu', 10, MUTED).pack(side='left', padx=(0, 7))
        self.model_search = tk.StringVar()
        self.model_search_entry = ttk.Entry(search_row, textvariable=self.model_search, style='MachineName.TEntry')
        self.model_count_label = self.label(search_row, f'{len(DEVICE_MODELS)} mẫu', 10, MUTED)
        self.model_count_label.pack(side='right', padx=(7, 0))
        self.model_search_entry.pack(side='left', fill='x', expand=True)
        self.model_search_entry.bind('<Return>', lambda _event: self.confirm_create.invoke())
        self.model_search.trace_add('write', self.filter_models)
        create_actions = tk.Frame(self.create_panel, bg=CARD)
        create_actions.pack(side='bottom', fill='x', pady=(7, 0))
        self.confirm_create = self.button(create_actions, 'Tạo', self.add_machine, True)
        self.confirm_create.pack(side='right')
        self.button(create_actions, 'Hủy', self.cancel_create).pack(side='right', padx=(0, 7))
        location_row = tk.Frame(self.create_panel, bg=CARD)
        location_row.pack(side='bottom', fill='x', pady=(7, 0))
        self.label(location_row, 'Nơi lưu', 10, MUTED).pack(side='left', padx=(0, 7))
        self.create_location = tk.StringVar()
        location_entry = ttk.Entry(location_row, textvariable=self.create_location, style='MachineName.TEntry')
        self.button(location_row, 'Chọn…', self.choose_create_location).pack(side='right', padx=(7, 0))
        location_entry.pack(side='left', fill='x', expand=True)
        location_entry.bind('<Return>', lambda _event: self.confirm_create.invoke())
        self.model_selector = ttk.Treeview(self.create_panel, show='tree', height=4,
                                           selectmode='browse', style='Machine.Treeview')
        self.model_selector.column('#0', width=300, minwidth=180)
        model_scrollbar = ttk.Scrollbar(self.create_panel, orient='vertical', command=self.model_selector.yview)
        model_scrollbar.pack(side='right', fill='y')
        self.model_selector.configure(yscrollcommand=model_scrollbar.set)
        self.model_selector.pack(side='left', fill='both', expand=True)
        self.filter_models()
        self.model_selector.bind('<Return>', lambda _event: self.confirm_create.invoke())
        root.bind('<Escape>', self.cancel_create, add='+')

        self.notice = self.label(main, '', 10, MUTED, PAGE, anchor='w', justify='left', wraplength=600)
        self.notice.pack(fill='x', pady=(4, 0))
        main.bind('<Configure>', lambda ev: self.notice.configure(wraplength=max(240, ev.width - 36)))
        self.refresh_art()
        self.rebuild_list()
        root.bind('<Configure>', self.update_dpi, add='+')
        root.after(1800, self.tick)

    def show_centered(self):
        root = self.root
        root.resizable(True, True)
        root.update_idletasks()
        area = monitor_work_area(root, self.monitor)
        scale = self.dpi / 96
        if IS_WINDOWS:
            get_sm_dpi = getattr(USER32, 'GetSystemMetricsForDpi', None)
            if get_sm_dpi is not None:
                border = get_sm_dpi(32, self.dpi) + get_sm_dpi(92, self.dpi)
                title_height = get_sm_dpi(4, self.dpi)
            else:
                border = USER32.GetSystemMetrics(32) + USER32.GetSystemMetrics(92)
                title_height = USER32.GetSystemMetrics(4)
            extra_width, extra_height = 2 * border, 2 * border + title_height
        else:
            extra_width, extra_height = 16, 48
        max_width = max(480, area.right - area.left - extra_width)
        max_height = max(420, area.bottom - area.top - extra_height)
        min_width = min(round(760 * scale), max_width)
        min_height = min(round(540 * scale), max_height)
        wanted_w = round(1120 * scale)
        wanted_h = round(700 * scale)
        size_file = DATA / 'window-size.json'
        try:
            saved = json.loads(size_file.read_text(encoding='utf-8'))
            if isinstance(saved, dict):
                sw, sh = int(saved.get('width', 0)), int(saved.get('height', 0))
                if sw >= min_width and sh >= min_height:
                    wanted_w, wanted_h = sw, sh
        except (OSError, ValueError, TypeError):
            pass
        width = min(max(wanted_w, min_width), max_width)
        height = min(max(wanted_h, min_height), max_height)
        x, y = centered_position(area, width + extra_width, height + extra_height)
        root.minsize(min_width, min_height)
        root.geometry(f'{width}x{height}+{x}+{y}')
        root.deiconify()
        if IS_WINDOWS:
            with contextlib.suppress(Exception):
                USER32.GetAncestor.restype = wintypes.HWND
                frame = USER32.GetAncestor(wintypes.HWND(root.winfo_id()), 2)  # GA_ROOT
                dark_titlebar = wintypes.BOOL(True)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(frame), 20, ctypes.byref(dark_titlebar), ctypes.sizeof(dark_titlebar))

    def update_dpi(self, event):
        if not IS_WINDOWS or GET_DPI_FOR_WINDOW is None or event.widget is not self.root:
            return
        dpi = GET_DPI_FOR_WINDOW(self.root.winfo_id())
        if dpi and dpi != self.dpi:
            self.dpi = dpi
            self.root.tk.call('tk', 'scaling', dpi / 72)
            for (points, _bold), ui_font in self.fonts.items():
                ui_font.configure(size=-round(points * dpi / 72))
            ttk.Style(self.root).configure('Machine.Treeview', rowheight=round(43 * dpi / 96))
            self.device_canvas.configure(height=round(155 * dpi / 96))
            self.refresh_art()

    def ui_font(self, points, bold=False):
        key = (points, bold)
        if key not in self.fonts:
            self.fonts[key] = font.Font(root=self.root, family=UI_FONT_FAMILY, size=-round(points * self.dpi / 72),
                                        weight='bold' if bold else 'normal')
        return self.fonts[key]

    def surface_image(self, top, bottom, edge, ambient, kind):
        scale = self.dpi / 96
        radius = round((8 if kind == 'Label' else 10) * scale)
        # The ttk image element tiles its center. A wider tile avoids hundreds of small native blits.
        width = round((512 if not kind else 192) * scale)
        height = round((192 if not kind else 64) * scale)
        upper = bytes.fromhex(top[1:])
        lower = bytes.fromhex(bottom[1:])
        border = bytes.fromhex(edge[1:])
        background = bytes.fromhex(ambient[1:])
        pixels = bytearray()
        for y in range(height):
            fraction = min(1, y / (32 * scale))
            fill = tuple(a + (b - a) * fraction for a, b in zip(upper, lower))
            dy = max(radius - y - .5, y + .5 - height + radius, 0)

            def pixel(x):
                dx = max(radius - x - .5, 0)
                margin = min(radius - math.hypot(dx, dy), x + .5, y + .5, height - y - .5)
                outer = min(1, max(0, margin + .5))
                inner = min(1, max(0, margin - scale + .5))
                return bytes(round(bg * (1 - outer) + fg * inner + line * (outer - inner))
                             for bg, fg, line in zip(background, fill, border))

            side = [pixel(x) for x in range(radius + 1)]
            pixels.extend(b''.join(side))
            pixels.extend(pixel(radius + 1) * (width - 2 * len(side)))
            pixels.extend(b''.join(reversed(side)))
        header = f'P6\n{width} {height}\n255\n'.encode('ascii')
        image = tk.PhotoImage(master=self.root, data=header + pixels, format='PPM')
        self.theme_images.append(image)
        return image

    def style_surface(self, style, name, top, base, edge, kind=None, hover=None):
        compact = kind == 'Label'
        ambient = '#1D3556' if compact else BANNER if name in ('Utility.TButton', 'Performance.TFrame') else PAGE
        normal = self.surface_image(top, base, edge, ambient, kind)
        element = f'{name}.surface'
        options = ()
        if hover:
            active = self.surface_image(hover, base, '#70C9FF', ambient, kind)
            pressed = self.surface_image(base, hover, '#65C4FF', ambient, kind)
            disabled = self.surface_image('#202D43', '#1B283B', '#324760', ambient, kind)
            options = (('disabled', disabled), ('pressed', pressed), ('active', active), ('focus', active))
        border = round((9 if compact else 11) * self.dpi / 96)
        style.element_create(element, 'image', normal, *options, border=border, width=0, height=0, sticky='nsew')
        layout = {'sticky': 'nsew'}
        if kind:
            layout['children'] = [(f'{kind}.padding', {'sticky': 'nsew', 'children': [(f'{kind}.label', {'sticky': 'nsew'})]})]
        style.layout(name, [(element, layout)])

    def refresh_art(self):
        dpi = min(ART_DPIS, key=lambda value: abs(value - self.dpi))
        if dpi == self.art_dpi:
            return
        atlas = tk.PhotoImage(master=self.root, file=str(APP_DIR / 'VietDroid-ui.png'))
        band = sum(round(104 * value / 96) for value in ART_DPIS if value < dpi)

        def pixels(value):
            return round(value * dpi / 96)

        artwork = []

        def cut(x, y, width, height):
            image = tk.PhotoImage(master=self.root)
            image.tk.call(image, 'copy', atlas, '-from', x, y, x + width, y + height)
            artwork.append(image)
            return image

        logo = cut(0, band, pixels(80), pixels(80))
        self.logo_view.configure(image=logo)
        phone = cut(pixels(82), band, pixels(48), pixels(96))
        self.device_canvas.itemconfigure(self.device_phone, image=phone)
        size = pixels(20)
        for button, icon in self.icon_buttons:
            x = pixels(134) + size * ART_ICONS.index(icon)
            normal = cut(x, band, size, size)
            disabled = cut(x, band + pixels(24), size, size)
            button.configure(image=(normal, 'disabled', disabled))
        pencil_x = pixels(134) + size * ART_ICONS.index('pencil')
        self.rename_art = cut(pencil_x, band, size, size)
        for row in self.selector.get_children():
            self.selector.item(row, image=self.rename_art)
        self.artwork = artwork
        self.art_dpi = dpi
        self.list_name_width = None
        self.update_list_geometry()

    def paint_device(self, event):
        size = event.width, event.height
        if size != self.device_size:
            self.device_size = size
            if self.device_glow is not None:
                self.device_canvas.coords(self.device_glow, event.width / 2, event.height / 2)
            self.position_device_text(event.width)

    def position_device_text(self, width):
        canvas = self.device_canvas
        scale = self.dpi / 96
        x = round(76 * scale)
        canvas.coords(self.device_title, 2, 0)
        canvas.itemconfigure(self.device_title, width=max(1, width - 4))
        stage_y = round(43 * scale)
        title_box = canvas.bbox(self.device_title)
        if width > 4 and title_box:
            stage_y = max(stage_y, title_box[3] + round(5 * scale))
        canvas.coords(self.device_phone, round(8 * scale), stage_y)
        canvas.coords(self.stage_window, x, stage_y)
        detail_y = stage_y + self.stage.winfo_reqheight() + round(8 * scale)
        if self.progressing:
            height = round(7 * scale)
            track_width = max(height, width - x - 8)
            canvas.coords(self.progress_window, x, detail_y)
            canvas.itemconfigure(self.progress_window, width=track_width, height=height)
            self.progress_canvas.coords(self.progress_track, 0, 0, track_width - 1, height - 1)
            self.progress_canvas.itemconfigure(self.progress_glow, width=round(5 * scale))
            self.progress_canvas.itemconfigure(self.progress_bar, width=round(3 * scale))
            self.progress_bounds = (height / 2, track_width - height / 2, height / 2)
            if self.progress_fraction is not None:
                left, right, y = self.progress_bounds
                if right > left:
                    end = left + (right - left) * max(0.02, min(self.progress_fraction, 1.0))
                    self.progress_canvas.coords(self.progress_glow, left, y, end, y)
                    self.progress_canvas.coords(self.progress_bar, left, y, end, y)
            detail_y += height + round(8 * scale)
        canvas.coords(self.detail, x, detail_y)
        canvas.itemconfigure(self.detail, width=max(1, width - x - 8))

    def update_progress(self, progressing, fraction=None):
        was_progressing = self.progressing
        self.progress_fraction = fraction
        if progressing != self.progressing:
            self.progressing = progressing
            self.position_device_text(self.device_canvas.winfo_width())
            self.device_canvas.itemconfigure(self.progress_window, state='normal' if progressing else 'hidden')
        if not progressing:
            if self.progress_job is not None:
                self.root.after_cancel(self.progress_job)
                self.progress_job = None
            return
        if fraction is not None:
            if self.progress_job is not None:
                self.root.after_cancel(self.progress_job)
                self.progress_job = None
            left, right, y = self.progress_bounds
            if right > left:
                end = left + (right - left) * max(0.02, min(fraction, 1.0))
                self.progress_canvas.coords(self.progress_glow, left, y, end, y)
                self.progress_canvas.coords(self.progress_bar, left, y, end, y)
            return
        if not was_progressing or self.progress_job is None:
            self.progress_epoch = time.monotonic()
            self.animate_progress()

    def animate_progress(self):
        if self.progress_fraction is not None or not self.progressing:
            self.progress_job = None
            return
        if not self.progress_canvas.winfo_viewable():
            self.progress_job = self.root.after(100, self.animate_progress)
            return
        left, right, y = self.progress_bounds
        length = right - left
        segment = length * .24
        phase = (time.monotonic() - self.progress_epoch) % 1.65 / 1.65
        head = left + phase * (length + segment)
        start, end = max(left, head - segment), min(right, head)
        self.progress_canvas.coords(self.progress_glow, start, y, end, y)
        self.progress_canvas.coords(self.progress_bar, start, y, end, y)
        self.progress_job = self.root.after(50 if not IS_WINDOWS else 16, self.animate_progress)

    def highlight_selection(self):
        rows = self.selector.selection()
        box = (self.selector.bbox(rows[0]) or None) if rows else None
        if box == self.selected_box:
            return
        self.selected_box = box
        if box:
            x, y, width, height = box
            for line, (left, top, line_width, line_height) in zip(self.selected_outline, (
                (x, y, width, 1), (x, y + height - 1, width, 1),
                (x, y, 1, height), (x + width - 1, y, 1, height),
            )):
                line.place(x=left, y=top, width=line_width, height=line_height)
        else:
            for line in self.selected_outline:
                line.place_forget()

    def label(self, parent, text, size, color=TEXT, bg=CARD, bold=False, **options):
        return tk.Label(parent, text=text, bg=bg, fg=color, font=self.ui_font(size, bold), **options)

    @staticmethod
    def button(parent, title, command, primary=False):
        return ttk.Button(parent, text=title, command=command, style='Primary.TButton' if primary else 'TButton')

    def can_switch(self):
        return not self.closing and self.sdk_install_job is None and self.update_download_job is None

    def model_column_text(self, machine):
        model = DEVICE_MODELS[machine.model_id].name
        if not machine.report_model:
            model = f'Màn hình {model}'
        badge = CATEGORY_SHORT_LABELS.get(machine.category, '')
        if badge and badge.casefold() not in model.casefold():
            model = f'{model} · {badge}'
        if machine.running:
            return f'● Đang chạy · {model}'
        return model

    def model_label(self, machine):
        model = DEVICE_MODELS[machine.model_id]
        return model.label if machine.report_model else f'Màn hình {model.name}'

    def list_label(self, name):
        available = self.selector.column('#0', 'width') - self.rename_art.width() - 20
        font = self.ui_font(11)
        if font.measure(name) <= available:
            return name
        while name and font.measure(name + '…') > available:
            name = name[:-1]
        return name.rstrip() + '…'

    def update_list_geometry(self, _event=None):
        width = self.selector.column('#0', 'width')
        if width != self.list_name_width:
            self.list_name_width = width
            for machine in self.machines:
                row = str(machine.index)
                if self.selector.exists(row):
                    self.selector.item(row, text=self.list_label(machine.name))
        self.highlight_selection()

    def rebuild_list(self):
        self.selector.delete(*self.selector.get_children())
        for machine in self.machines:
            self.selector.insert('', 'end', iid=str(machine.index), text=self.list_label(machine.name),
                                 image=self.rename_art, values=(self.model_column_text(machine),))
        self.select_machine(self.selected)

    def select_machine(self, machine):
        if self.delete_candidate is not None and self.delete_candidate is not machine:
            self.clear_notice()
        self.selected = machine
        if machine:
            row = str(machine.index)
            self.selector.selection_set(row)
            self.selector.focus(row)
            self.selector.see(row)
        self.show_machine()

    def select_row(self, _event):
        rows = self.selector.selection()
        if not rows:
            return
        if not self.can_switch():
            if self.selected and rows != (str(self.selected.index),):
                self.selector.selection_set(str(self.selected.index))
            return
        machine = next((entry for entry in self.machines if str(entry.index) == rows[0]), None)
        if machine and machine is not self.selected:
            self.cancel_rename()
            self.clear_notice()
            self.select_machine(machine)

    def click_rename(self, event):
        if self.selector.identify_column(event.x) == '#0' and self.selector.identify_element(event.x, event.y) == 'image':
            row = self.selector.identify_row(event.y)
            if row:
                return self.begin_rename(row)

    def begin_rename(self, row):
        machine = next((entry for entry in self.machines if str(entry.index) == row), None)
        if not machine or self.closing or self.creating_machine:
            return
        if self.shortcut_job:
            self.notice.configure(text='Đợi VietDroid cập nhật lối tắt rồi thử đổi tên lại.')
            return 'break'
        self.clear_notice()
        if self.can_switch() and machine is not self.selected:
            self.select_machine(machine)
        self.renaming_machine = machine
        self.rename_entry.delete(0, 'end')
        self.rename_entry.insert(0, machine.name)
        self.rename_entry.select_range(0, 'end')
        self.rename_panel.pack(fill='x', before=self.machine_table, pady=(0, 6))
        self.rename_entry.focus_set()
        self.refresh()
        return 'break'

    def cancel_rename(self, _event=None):
        if self.renaming_machine:
            self.renaming_machine = None
            self.rename_panel.pack_forget()
            self.clear_notice()
            self.selector.focus_set()
            self.refresh()
        return 'break'

    def save_rename(self, _event=None):
        machine = self.renaming_machine
        if not machine or self.closing or self.shortcut_job:
            return 'break'
        name = machine_name(self.rename_entry.get())
        if not name:
            self.notice.configure(text=f'Nhập tên từ 1 đến {MAX_MACHINE_NAME} ký tự, hợp lệ cho tên tệp Windows.')
            return 'break'
        if any(entry is not machine and entry.name.casefold() == name.casefold() for entry in self.machines):
            self.notice.configure(text='Tên này đã được dùng cho một máy khác.')
            return 'break'
        previous = machine.name
        machine.name = name
        try:
            self.save_machines()
        except OSError:
            machine.name = previous
            self.notice.configure(text='Chưa lưu được tên máy. Hãy thử lại.')
            return 'break'
        window = machine.window_handle() if machine.running else None
        if window:
            machine.update_window_title(window)
        self.selector.item(str(machine.index), text=self.list_label(name))
        self.cancel_rename()
        self.show_machine()
        self.notice.configure(text=f'Đã lưu tên “{name}”. Đang kiểm tra lối tắt…')
        self.shortcut_job = (name, False, self.work.submit(update_machine_shortcuts, machine.index, name, previous_name=previous))
        self.refresh()
        return 'break'

    def clear_notice(self):
        if self.delete_candidate is not None:
            self.delete_candidate = None
            self.delete_panel.pack_forget()
            self.delete_code.set('')
        self.notice.configure(text='')

    def update_specs(self, profile):
        machine = self.selected
        display = machine.display_settings(profile)
        model = DEVICE_MODELS[machine.model_id]
        modem = 'Giới hạn LTE' if model.cellular_speed == 'lte' else 'Tốc độ đầy đủ'
        memory = f'{machine.allocated_memory(profile):,}'.replace(',', '.')
        snapshot = ' · Snapshot' if profile.quick_boot and machine.renderer != 'software' else ''
        gpu_note = ' · Vulkan' if machine.renderer == 'vulkan' else (' · OpenGL' if machine.renderer in ('host', 'opengl') else '')
        max_note = ' · Toàn bộ phần cứng' if profile.unlimited else ''
        weak_note = ' · Tự động máy yếu' if is_weak_host() and machine.profile == 'Siêu nhẹ' else ''
        extra_tags = []
        if machine.root_mode:
            extra_tags.append('Root')
        if machine.proxy_mode != 'none' and machine.proxy_address:
            extra_tags.append(f'Proxy {machine.proxy_mode.upper()}')
        tag_suffix = (' · ' + ' · '.join(extra_tags)) if extra_tags else ''
        self.specs.configure(text=f'{machine.api_label} · {machine.allocated_cores(profile)} nhân CPU · {memory} MB RAM{snapshot}{max_note}\n'
                                  f'{display.width} × {display.height} · {display.density} dpi · {display.refresh_rate} Hz{gpu_note}\n'
                                  f'Mạng ảo · {modem}{weak_note}{tag_suffix}')

    def update_graphics_label(self):
        renderer = self.selected.renderer if self.selected else None
        host_gpu = 'GPU Windows' if IS_WINDOWS else ('GPU macOS' if IS_MACOS else 'GPU Linux')
        label = {'software': 'CPU', 'swangle': 'SwANGLE · CPU', 'host': f'{host_gpu} · OpenGL',
                 'vulkan': f'{host_gpu} · Vulkan', 'opengl': f'{host_gpu} · OpenGL'}.get(renderer)
        self.graphics_label.configure(text=f'Đồ họa · {label}' if label else 'Đồ họa')

    def show_machine(self):
        machine = self.selected
        self.device_canvas.itemconfigure(self.device_title, text=f'{machine.name} · {self.model_label(machine)}' if machine else 'Chưa có máy ảo')
        if self.device_size:
            self.position_device_text(self.device_size[0])
        self.profile.set(machine.profile if machine else '')
        self.graphics.set(machine.graphics if machine else '')
        self.update_graphics_label()
        self.sound.set(bool(machine and machine.audio))
        self.root_var.set(bool(machine and machine.root_mode))
        self.proxy_mode_box.set(PROXY_MODE_LABELS.get(machine.proxy_mode, 'Không dùng') if machine else 'Không dùng')
        self.proxy_addr_var.set(machine.proxy_address if machine else '')
        if machine:
            self.update_specs(PROFILES[machine.profile])
        else:
            self.specs.configure(text='')
        self.refresh()

    def select_create_api(self, api_level):
        if self.create_category in ('android_tv', 'google_tv'):
            api_level = DEFAULT_API_LEVEL
        self.create_api_level = normalize_api_level(api_level)
        for lvl, btn in self.api_buttons.items():
            btn.configure(style='CategoryActive.TButton' if lvl == self.create_api_level else 'Category.TButton')
        if self.create_api_level == 36:
            has_36 = Android(self.sdk, settings={'api_level': 36}).installed
            self.api_status_label.configure(
                text='Đã có sẵn trên máy' if has_36 else 'Chưa có — sẽ tải ~1.8 GB'
            )
        else:
            self.api_status_label.configure(text='')

    def select_create_category(self, category):
        self.create_category = category
        for cat_key, btn in self.category_buttons.items():
            btn.configure(style='CategoryActive.TButton' if cat_key == category else 'Category.TButton')
        if category in ('android_tv', 'google_tv'):
            self.create_api_level = DEFAULT_API_LEVEL
            self.api_row.pack_forget()
        else:
            if not self.api_row.winfo_ismapped():
                self.api_row.pack(side='top', fill='x', pady=(0, 6), before=self.model_search_entry.master)
            self.select_create_api(self.create_api_level)
        self.model_search.set('')
        self.filter_models()
        target = CATEGORY_DEFAULT_MODEL.get(category, DEFAULT_MODEL)
        if self.model_selector.exists(target):
            self.model_selector.selection_set(target)
            self.model_selector.focus(target)
            self.model_selector.see(target)

    def show_create_panel(self):
        if not self.can_switch():
            return
        if not self.creating_machine:
            self.cancel_rename()
            self.clear_notice()
            self.creating_machine = True
            self.create_api_level = DEFAULT_API_LEVEL
            self.machine_table.pack_forget()
            default = default_new_avds_dir()
            self.create_location.set(str(default))
            self.select_create_category('phone')
            self.create_panel.pack(fill='both', expand=True)
            self.refresh()
        self.model_search_entry.focus_set()

    def filter_models(self, *_args):
        query = self.model_search.get().strip().casefold()
        category = self.create_category
        current = self.model_selector.selection()
        default_for_cat = CATEGORY_DEFAULT_MODEL.get(category, DEFAULT_MODEL)
        selected_id = current[0] if current else default_for_cat
        self.model_selector.delete(*self.model_selector.get_children())
        category_models = {mid: m for mid, m in DEVICE_MODELS.items() if m.category == category}
        matched = []
        for model_id, model in category_models.items():
            haystack = f'{model.label} {model.manufacturer} {model_id}'.casefold()
            if not query or query in haystack:
                self.model_selector.insert('', 'end', iid=model_id, text=model.label)
                matched.append(model_id)
        total = len(category_models)
        count_text = f'{len(matched)}/{total} mẫu' if query else f'{total} mẫu'
        self.model_count_label.configure(text=count_text)
        if matched:
            target = selected_id if selected_id in matched else (default_for_cat if default_for_cat in matched else matched[0])
            self.model_selector.selection_set(target)
            self.model_selector.focus(target)
            self.model_selector.see(target)

    def choose_create_location(self):
        initial = Path(self.create_location.get())
        if not initial.is_absolute() or not initial.is_dir():
            initial = Path(initial.anchor) if initial.anchor else DATA
        folder = filedialog.askdirectory(parent=self.root, initialdir=initial if initial.is_dir() else DATA,
                                         title='Chọn thư mục lưu máy ảo', mustexist=True)
        if folder:
            self.create_location.set(folder)

    def cancel_create(self, _event=None):
        if not self.creating_machine:
            return
        self.creating_machine = False
        self.clear_notice()
        self.create_panel.pack_forget()
        self.machine_table.pack(fill='both', expand=True)
        self.selector.focus_set()
        self.refresh()
        return 'break'

    def add_machine(self):
        if not self.creating_machine or not self.can_switch():
            return
        selection = self.model_selector.selection()
        if not selection:
            self.notice.configure(text='Chọn một dòng máy để tiếp tục.')
            return
        model_id = selection[0]
        index = self.next_index
        try:
            home = storage_home(self.create_location.get().strip())
            if not Path(home.anchor).is_dir():
                raise OSError(f'Không tìm thấy ổ đĩa hoặc thư mục gốc {home.anchor}.')
            home = home.resolve()
            if any(path.suffix.lower() == '.avd' for path in (home, *home.parents)):
                raise ValueError('Hãy chọn thư mục bên ngoài thư mục dữ liệu của các máy ảo (.avd).')
            home.mkdir(parents=True, exist_ok=True)
            if home == AVDS.resolve():
                home = AVDS
            radio = RadioProfile.create(index, (entry.radio for entry in self.machines))
        except (OSError, ValueError) as error:
            self.notice.configure(text=f'Chưa tạo được máy Android. {error}')
            return
        chosen_api = DEFAULT_API_LEVEL if DEVICE_MODELS[model_id].category in ('android_tv', 'google_tv') else self.create_api_level
        settings = {'model': model_id, 'api_level': chosen_api, 'report_model': True,
                    'guest_serial': 'VD' + uuid4().hex[:16].upper(),
                    'build_key': uuid4().hex[:16], 'radio': radio._asdict(), 'avd_home': str(home)}
        machine = Android(self.sdk, index, settings)
        used_names = {entry.name.casefold() for entry in self.machines}
        default_name = machine.name
        suffix = 2
        while machine.name.casefold() in used_names:
            machine.name = f'{default_name} ({suffix})'
            suffix += 1
        try:
            with machine.reserve_storage():
                self.machines.append(machine)
                self.next_index += 1
                try:
                    self.save_machines()
                except OSError:
                    self.machines.pop()
                    self.next_index -= 1
                    raise
        except (OSError, ValueError) as error:
            self.notice.configure(text=f'Chưa lưu được máy Android. {error}')
            return
        self.selected = machine
        self.analytics.track('machine_create', model_id=model_id, profile=machine.profile)
        self.cancel_create()
        self.rebuild_list()

    def delete_selected(self):
        machine = self.selected
        if (not machine or self.delete_candidate or not self.can_switch()
                or machine.running or machine.busy
                or self.creating_machine or self.renaming_machine):
            return
        self.clear_notice()
        self.delete_candidate = machine
        self.delete_prompt.configure(text=f'Nhập xoamay_{machine.name} để xóa máy và toàn bộ dữ liệu Android của máy này.')
        self.delete_code.set('')
        self.delete_panel.pack(fill='x', before=self.machine_table, pady=(0, 6))
        self.delete_entry.focus_set()
        self.refresh()

    def delete_confirmed(self):
        machine = self.delete_candidate
        return (machine is not None and machine is self.selected and self.can_switch()
                and not machine.running and not machine.busy
                and not self.creating_machine and not self.renaming_machine
                and unicodedata.normalize('NFC', self.delete_code.get()) == f'xoamay_{machine.name}')

    def refresh_delete_confirmation(self, *_args):
        self.confirm_delete_button.state(['!disabled' if self.delete_confirmed() else 'disabled'])

    def cancel_delete(self, _event=None):
        self.clear_notice()
        self.selector.focus_set()
        self.refresh()
        return 'break'

    def confirm_delete_selected(self):
        if not self.delete_confirmed():
            return
        machine = self.delete_candidate
        position = self.machines.index(machine)
        self.machines.pop(position)
        self.deleting[machine.index] = PendingDeletion(machine.name, machine.avd_home, machine.build_key, machine.api_level)
        try:
            self.save_machines()
        except OSError as error:
            self.deleting.pop(machine.index)
            self.machines.insert(position, machine)
            self.notice.configure(text=f'Chưa xóa được {machine.name}. {error}')
            return
        self.clear_notice()
        self.selected = self.machines[min(position, len(self.machines) - 1)] if self.machines else None
        self.rebuild_list()
        self.notice.configure(text=f'Đang xóa dữ liệu của {machine.name}…')
        self.poll_deletions()

    def poll_deletions(self):
        if self.deletion:
            index, future = self.deletion
            if not future.done():
                return
            self.deletion = None
            pending = self.deleting[index]
            try:
                future.result()
                self.deleting.pop(index)
                try:
                    self.save_machines()
                except OSError:
                    self.deleting[index] = pending
                    raise
            except (OSError, ValueError):
                self.delete_failures.add(index)
                self.notice.configure(text=f'Dữ liệu của {pending.name} chưa xóa hết. VietDroid sẽ thử lại khi mở lần sau.')
            else:
                self.notice.configure(text=f'Đã xóa {pending.name} và dữ liệu của máy đó.')
        index = next((entry for entry in self.deleting if entry not in self.delete_failures), None)
        if index is not None:
            self.deletion = (index, self.work.submit(purge_machine, index, self.deleting[index]))

    def add_shortcut(self):
        machine = self.selected
        if not machine or self.shortcut_job or self.closing:
            return
        self.clear_notice()
        self.shortcut_job = (machine.name, True, self.work.submit(update_machine_shortcuts, machine.index, machine.name, create=True))
        self.refresh()

    def open_requested(self, index):
        self.root.deiconify()
        self.root.lift()
        self.clear_notice()
        machine = next((entry for entry in self.machines if entry.index == index), None)
        if not machine:
            self.notice.configure(text=f'Máy {index} không còn trong danh sách.')
        elif machine.running:
            machine.reveal_window()
        elif not self.can_switch() or self.root.grab_current():
            self.notice.configure(text=f'Hãy dừng máy đang chạy hoặc hoàn tất thao tác trước khi mở {machine.name}.')
        else:
            self.cancel_rename()
            self.cancel_create()
            self.select_machine(machine)
            if machine.installed:
                self.start()

    def profile_changed(self, _event):
        selected_name = self.profile.get()
        profile = PROFILES[selected_name]
        self.sound.set(profile.audio)
        if selected_name in ('Chơi game', 'Tối đa'):
            self.graphics.set('GPU của máy')
        self.save_options()
        self.update_specs(profile)

    def root_toggled(self):
        machine = self.selected
        if not machine or machine.running or machine.busy:
            return
        if machine.api_level != DEFAULT_API_LEVEL or machine.is_tv:
            self.root_var.set(False)
            self.notice.configure(text='Root hiện chỉ hỗ trợ Android 14 (Điện thoại / Tablet).')
            return
        self.save_options()
        if machine.root_mode:
            self.notice.configure(
                text='Đã bật Root (Android 14 Google APIs: adb root & su). Nên tạo máy riêng cho Root để không xung đột dữ liệu CH Play.'
            )
        else:
            self.notice.configure(text='Đã tắt Root (quay lại chế độ Android 14 Google Play sạch).')

    def test_selected_proxy(self):
        machine = self.selected
        if not machine or self.closing or self.proxy_test_job is not None:
            return
        self.save_options()
        if machine.proxy_mode == 'none':
            self.notice.configure(text='Chọn loại Proxy (HTTP hoặc SOCKS5) và nhập ip:port[:user:pass] để kiểm tra.')
            return
        try:
            spec = parse_proxy(machine.proxy_address, default_scheme=machine.proxy_mode)
        except ValueError as error:
            self.notice.configure(text=f'Proxy chưa hợp lệ: {error}')
            return
        if spec is None:
            self.notice.configure(text='Nhập địa chỉ proxy (ví dụ: ip:port hoặc ip:port:user:pass) rồi bấm Test.')
            return
        self.notice.configure(text=f'Đang kiểm tra {spec.redacted_label()}…')
        future = self.work.submit(test_proxy, spec, 12)
        self.proxy_test_job = future
        self.refresh()

        def poll_proxy():
            if not future.done():
                self.root.after(150, poll_proxy)
                return
            self.proxy_test_job = None
            try:
                info = future.result()
            except Exception as error:
                self.notice.configure(text=f'Proxy lỗi: {error}')
            else:
                country = f' ({info["country"]})' if info.get('country') else ''
                isp = f' · {info["isp"]}' if info.get('isp') else ''
                self.notice.configure(
                    text=f'Proxy hoạt động · IP: {info["ip"]}{country}{isp} · {info["latency_ms"]} ms'
                )
            self.refresh()

        self.root.after(150, poll_proxy)

    def save_options(self):
        machine = self.selected
        if not machine or machine.running or machine.busy:
            return
        machine.profile = self.profile.get()
        machine.graphics = self.graphics.get()
        machine.audio = self.sound.get()
        machine.root_mode = bool(self.root_var.get()) and machine.api_level == DEFAULT_API_LEVEL and not machine.is_tv
        machine.proxy_mode = PROXY_MODES.get(self.proxy_mode_box.get(), 'none')
        machine.proxy_address = self.proxy_addr_var.get().strip()
        self.update_graphics_label()
        self.update_specs(PROFILES[machine.profile])
        try:
            self.save_machines()
        except OSError as error:
            messagebox.showwarning('VietDroid', str(error), parent=self.root)
        self.refresh()

    def save_machines(self):
        data = {'next_index': self.next_index, 'deleting': sorted(self.deleting),
                'machines': [machine.settings() for machine in self.machines]}
        deleting_names = {str(index): entry.name for index, entry in self.deleting.items() if entry.name != f'Máy {index}'}
        if deleting_names:
            data['deleting_names'] = deleting_names
        deleting_storage = {
            str(index): {
                'avd_home': str(entry.home),
                'key': entry.key,
                **({'api_level': entry.api_level} if entry.api_level != DEFAULT_API_LEVEL else {}),
            }
            for index, entry in self.deleting.items()
            if entry.home != AVDS or entry.api_level != DEFAULT_API_LEVEL
        }
        if deleting_storage:
            data['deleting_storage'] = deleting_storage
        write_text(MACHINES, json.dumps(data, ensure_ascii=False, indent=2))

    def refresh(self):
        if self.creating_machine:
            heading = 'Chọn dòng máy'
        else:
            running_count = sum(entry.running for entry in self.machines)
            heading = f'Máy ảo ({running_count}/{len(self.machines)})'
        if self.machine_heading.cget('text') != heading:
            self.machine_heading.configure(text=heading)
        for entry in self.machines:
            row = str(entry.index)
            if self.selector.exists(row):
                wanted = self.model_column_text(entry)
                if self.selector.set(row, 'model') != wanted:
                    self.selector.set(row, 'model', wanted)

        machine = self.selected
        sdk_installing = self.sdk_install_job is not None
        updating = self.update_download_job is not None
        busy_overlay = sdk_installing or updating
        running = bool(machine and machine.running)
        installed = bool(machine and machine.installed)
        editable = bool(machine and not self.closing and not busy_overlay and not machine.busy and not running)
        available = bool(machine and not self.closing and not busy_overlay and not machine.busy and running)
        connected = available and machine.booted
        can_switch_machine = self.can_switch() and not busy_overlay
        can_manage = can_switch_machine and not self.creating_machine and not self.renaming_machine
        can_change_sdk = can_manage and not any(entry.running or entry.busy for entry in self.machines)
        can_start_selected = bool(can_manage and editable)
        title, message = machine.status if machine else ('', 'Bấm Tạo máy để thêm một máy Android.')
        progress_fraction = None
        if updating and self.update_download_state is not None:
            title, message, progress_fraction = self.update_download_state
        elif sdk_installing and self.sdk_install_state is not None:
            title, message, progress_fraction = self.sdk_install_state
        elif machine and not installed and not machine.busy and not running:
            if machine.image_mode == 'android_tv':
                title = 'Chưa cài gói Android TV 14'
                message = 'Bấm Cài Android TV để tự động tải ảnh Android TV 14 chính chủ từ Google.'
            elif machine.image_mode == 'google_tv':
                title = 'Chưa cài gói Google TV 14'
                message = 'Bấm Cài Google TV để tự động tải ảnh Google TV 14 chính chủ từ Google.'
            elif machine.image_mode == 'playstore_36':
                title = 'Chưa cài gói Android 16'
                message = 'Bấm Cài Android 16 để tự động tải ảnh Android 16 Google Play (~1.8 GB) chính chủ từ Google.'
            elif machine.root_mode:
                title = 'Chưa cài gói Android 14 Root'
                message = 'Bấm Cài gói Root để tự động tải ảnh Android 14 Google APIs (~1.5 GB, có sẵn adb root & su).'
            else:
                title = 'Chưa cài Android 14'
                message = 'Bấm Cài Android 14 để tự động tải và cài Android 14 (~2 GB), không cần Android Studio.'
        if connected and IS_WINDOWS:
            window = machine.window_handle()
            if window and USER32.IsHungAppWindow(window):
                title, message = 'Cửa sổ Android đang treo', 'Bấm Dừng để đóng máy, sau đó khởi động lại.'
                connected = False
        if self.stage.cget('text') != title:
            self.stage.configure(text=title)
        if self.device_canvas.itemcget(self.detail, 'text') != message:
            self.device_canvas.itemconfigure(self.detail, text=message)
        if busy_overlay:
            self.update_progress(True, progress_fraction)
        else:
            self.update_progress(title in ('Đang mở Android', 'Đang khởi động', 'Đang chờ Android'))
        settings_state = 'readonly' if editable else 'disabled'
        for choice in (self.profile, self.graphics, self.proxy_mode_box):
            if str(choice.cget('state')) != settings_state:
                choice.configure(state=settings_state)
        proxy_active = bool(editable and machine and machine.proxy_mode != 'none')
        proxy_entry_state = 'normal' if proxy_active else 'disabled'
        if str(self.proxy_entry.cget('state')) != proxy_entry_state:
            self.proxy_entry.configure(state=proxy_entry_state)
        selectmode = 'browse' if can_switch_machine else 'none'
        if str(self.selector.cget('selectmode')) != selectmode:
            self.selector.configure(selectmode=selectmode)
        if sdk_installing or (machine and not installed):
            if machine and machine.image_mode == 'android_tv':
                start_text = 'Cài Android TV'
            elif machine and machine.image_mode == 'google_tv':
                start_text = 'Cài Google TV'
            elif machine and machine.image_mode == 'playstore_36':
                start_text = 'Cài Android 16'
            elif machine and machine.root_mode:
                start_text = 'Cài gói Root'
            else:
                start_text = 'Cài Android 14'
        else:
            start_text = 'Khởi động'
        if self.start_button.cget('text') != start_text:
            self.start_button.configure(text=start_text)
        stop_text = 'Hủy tải' if busy_overlay else 'Dừng'
        if self.stop_button.cget('text') != stop_text:
            self.stop_button.configure(text=stop_text)
        update_text = (f'Cập nhật {self.available_update.version}' if self.available_update is not None
                       else ('Đang kiểm tra…' if self.update_check_job is not None else 'Kiểm tra cập nhật'))
        if self.update_button.cget('text') != update_text:
            self.update_button.configure(text=update_text)
        play_text = 'Hiện Android' if machine and machine.awaiting_ui else 'CH Play'
        if self.play_button.cget('text') != play_text:
            self.play_button.configure(text=play_text)
        for button, active in (
            (self.audio, editable), (self.root_check, editable and machine and not machine.is_tv and machine.api_level == DEFAULT_API_LEVEL),
            (self.proxy_test_button, proxy_active and self.proxy_test_job is None),
            (self.sdk_button, can_change_sdk), (self.new_button, can_switch_machine),
            (self.confirm_create, self.creating_machine and can_switch_machine),
            (self.delete_button, can_start_selected and self.delete_candidate is None),
            (self.log_button, machine),
            (self.update_button, not self.closing and not busy_overlay and self.update_check_job is None),
            (self.uninstall_button, not self.closing and not busy_overlay and not any(entry.busy for entry in self.machines)),
            (self.shortcut_button, machine and not self.creating_machine and not self.renaming_machine and not self.closing and not self.shortcut_job),
            (self.start_button, (can_start_selected and installed) or (can_manage and machine and not installed and not busy_overlay)),
            (self.cold_button, can_start_selected and installed and PROFILES[machine.profile].quick_boot
             and machine.renderer != 'software'),
            (self.stop_button, busy_overlay or available),
            (self.play_button, (connected and not machine.root_mode) or (available and machine.awaiting_ui)),
            (self.apk_button, connected),
        ):
            if button is None:
                continue
            disabled = not active
            if button.instate(('disabled',)) != disabled:
                button.state(['disabled' if disabled else '!disabled'])
        if self.delete_candidate:
            self.refresh_delete_confirmation()

    def submit(self, machine, task, progress, success, reap=False, reveal=False, show_error=True):
        if machine.busy or self.closing:
            return
        machine.busy = True
        machine.status = progress
        self.refresh()
        future = self.work.submit(task)

        def finish():
            if not future.done():
                self.root.after(120, finish)
                return
            machine.busy = False
            try:
                future.result()
            except Exception as error:
                machine.status = ('Thao tác chưa hoàn tất', str(error))
                if show_error:
                    messagebox.showwarning(f'VietDroid · {machine.name}', str(error), parent=self.root)
            else:
                if reap:
                    machine.reap()
                if reveal:
                    machine.reveal_window()
                machine.status = success
            self.refresh()

        self.root.after(120, finish)

    def start(self, cold_boot=False):
        machine = self.selected
        if (not machine or not self.can_switch() or machine.running or machine.busy
                or self.sdk_install_job is not None or self.update_download_job is not None):
            return
        if not machine.installed:
            self.start_sdk_setup(root_mode=machine.root_mode, image_mode=machine.image_mode)
            return
        self.clear_notice()
        previous_radio = machine.radio
        previous_build_key = machine.build_key
        if previous_radio is None or previous_radio.imei is None or previous_build_key is None:
            try:
                profiles = [entry.radio for entry in self.machines]
                machine.radio = (previous_radio.with_imei(profiles) if previous_radio
                                 else RadioProfile.create(machine.index, profiles))
                if previous_build_key is None:
                    machine.build_key = uuid4().hex[:16]
                self.save_machines()
            except (OSError, ValueError) as error:
                machine.radio = previous_radio
                machine.build_key = previous_build_key
                machine.status = ('Chưa lưu được thông tin máy', str(error))
                self.refresh()
                return
        machine.reap()
        profile = PROFILES[machine.profile]
        graphics = machine.renderer
        audio = machine.audio
        self.submit(machine, lambda: machine.start(profile, graphics, audio, cold_boot),
                    ('Đang mở Android', 'Đang kiểm tra tăng tốc ảo hóa.'),
                    ('Đang khởi động', 'Đợi màn hình chính của Android xuất hiện.'), show_error=False)
        self.analytics.track('machine_start', model_id=machine.model_id, profile=machine.profile,
                             graphics=graphics, cold_boot=cold_boot)

    def tick(self):
        if not self.closing:
            try:
                requested = take_launch()
            except OSError:
                requested = None
            if requested is not None:
                self.open_requested(requested)
            self.poll_deletions()
            if self.shortcut_job and self.shortcut_job[2].done():
                name, created, future = self.shortcut_job
                self.shortcut_job = None
                try:
                    future.result()
                except Exception as error:
                    prefix = 'Chưa tạo được lối tắt.' if created else f'Đã lưu tên “{name}”. Lối tắt chưa đổi tên.'
                    self.notice.configure(text=f'{prefix} {error}')
                else:
                    message = f'Đã thêm lối tắt VietDroid - {name} lên Desktop.' if created else f'Đã lưu tên “{name}”.'
                    self.notice.configure(text=message)
            for machine in self.machines:
                self.poll_machine(machine)
            self.refresh()
        self.root.after(1800, self.tick)

    def poll_machine(self, machine):
        if machine.busy or machine.process is None:
            return
        if not machine.running:
            failed = machine.process.returncode != 0 or machine.qemu_abort_logged()
            machine.reap()
            machine.status = (('Android thoát do lỗi', 'Xem Nhật ký máy hoặc bấm Khởi động để mở lại.') if failed
                              else ('Android đã dừng', 'Bấm Khởi động để mở lại.'))
            return
        if not machine.abort_cleanup_attempted and machine.qemu_abort_logged():
            machine.abort_cleanup_attempted = True
            self.submit(machine, machine.close_aborted_qemu,
                        ('QEMU gặp lỗi', 'Đang đóng tiến trình máy ảo đã sập.'),
                        ('Đã đóng máy ảo gặp lỗi', 'Bạn có thể bấm Khởi động để mở lại máy này.'),
                        reap=True, show_error=False)
            return
        window = machine.window_handle()
        if window:
            machine.update_window_title(window)
            if not machine.window_centered:
                monitor = display_monitor(self.root.winfo_id())
                area = monitor_work_area(self.root, monitor)
                machine.center_window(window, area)
        if not machine.booted and machine.probe is None:
            machine.probe = self.work.submit(machine.ready)
        elif machine.probe is not None and machine.probe.done():
            try:
                readiness = machine.probe.result()
            except OSError:
                readiness = 'starting'
            machine.probe = None
            machine.awaiting_ui = readiness == 'waiting'
            if readiness == 'ready':
                machine.booted = True
                if machine.root_mode:
                    machine.status = ('Android Root sẵn sàng', 'Đã bật quyền Root (adb root & su). Dùng Cài APK để cài ứng dụng.')
                else:
                    machine.status = ('Android sẵn sàng', 'Mở CH Play để tìm và cài ứng dụng.')
            elif readiness == 'waiting':
                machine.status = ('Android đang chậm phản hồi', 'Bấm Wait trong cửa sổ Android để tiếp tục.')
            elif readiness == 'model_mismatch':
                model = DEVICE_MODELS[machine.model_id].label
                machine.status = ('Model Android chưa đúng', f'Android chưa nhận {model}. Hãy dừng máy và khởi động từ đầu.')
            elif readiness == 'device_name_error':
                machine.status = ('Chưa cập nhật được tên trong Cài đặt', 'Android đã nhận model, đang thử cập nhật lại tên máy.')
            elif readiness == 'fingerprint_mismatch':
                machine.status = ('Fingerprint chưa đúng', 'Android chưa nạp fingerprint của máy. Hãy dừng máy và khởi động từ đầu.')
            elif readiness == 'serial_mismatch':
                machine.status = ('Serial Android chưa đúng', 'Dừng máy rồi khởi động từ đầu để nạp đúng serial.')
            elif time.monotonic() - machine.started > 120:
                machine.status = ('Đang chờ Android', 'Thử đổi Đồ họa sang OpenGL/CPU hoặc chọn Siêu nhẹ. Xem Nhật ký máy.')

    def start_sdk_setup(self, automatic=False, root_mode=False, image_mode=None):
        if self.sdk_install_job is not None or self.closing:
            return
        mode = image_mode or ('root' if root_mode else 'playstore')
        if mode in ('android_tv', 'google_tv'):
            probe_model = CATEGORY_DEFAULT_MODEL[mode]
            if Android(self.sdk, settings={'model': probe_model}).installed:
                return
        elif mode == 'playstore_36':
            if Android(self.sdk, settings={'api_level': 36}).installed:
                return
        else:
            probe_settings = {'root_mode': True} if mode == 'root' else None
            if Android(self.sdk, settings=probe_settings).installed:
                return
        self.clear_notice()
        cancel = threading.Event()
        self.sdk_install_cancel = cancel
        mode_titles = {
            'android_tv': 'Android TV 14',
            'google_tv': 'Google TV 14',
            'root': 'Android 14 Root',
            'playstore': 'Android 14',
            'playstore_36': 'Android 16',
        }
        pkg_title = mode_titles[mode]
        self.sdk_install_state = (f'Đang chuẩn bị cài {pkg_title}', 'Đang kết nối máy chủ Google Android SDK…', 0.02)

        def on_progress(title, detail, fraction):
            self.sdk_install_state = (title, detail, fraction)

        future = self.work.submit(install_android_sdk, self.sdk, cancel, on_progress, mode == 'root', mode)
        self.sdk_install_job = future
        self.analytics.track('android_setup_start', automatic=automatic, root_mode=(mode == 'root'), image_mode=mode)
        if automatic:
            self.notice.configure(text='Máy chưa có Android 14. VietDroid đang tự động tải và cài đặt (~2 GB)…')
        elif mode == 'playstore_36':
            self.notice.configure(text='Đang tải gói Android 16 Google Play (~1.8 GB) chính chủ từ máy chủ Google…')
        elif mode == 'root':
            self.notice.configure(text='Đang tải gói Android 14 Root (Google APIs ~1.5 GB) từ máy chủ Google…')
        elif mode in ('android_tv', 'google_tv'):
            self.notice.configure(text=f'Đang tải gói {pkg_title} chính chủ từ máy chủ Google…')
        self.refresh()

        def poll_setup():
            if not future.done():
                self.refresh()
                self.root.after(150, poll_setup)
                return
            self.sdk_install_job = None
            self.sdk_install_cancel = None
            self.sdk_install_state = None
            try:
                installed_sdk = future.result()
            except SetupCancelled:
                self.notice.configure(text=f'Đã tạm dừng tải {pkg_title}. Bấm Cài {pkg_title} để tải tiếp phần còn lại.')
            except Exception as error:
                self.notice.configure(text=f'Chưa cài được {pkg_title}: {error}')
                if not self.closing:
                    messagebox.showwarning('VietDroid', f'Chưa cài được {pkg_title}.\n\n{error}', parent=self.root)
            else:
                self.sdk = Path(installed_sdk)
                for entry in self.machines:
                    entry.set_sdk(self.sdk)
                try:
                    write_text(SDK_PATH, str(self.sdk))
                except OSError:
                    pass
                probe = Android(self.sdk)
                accel_code, accel_out = probe.run([probe.emulator, '-accel-check'], 10)
                accel_ok = accel_code == 0 and '0' in [line.strip() for line in accel_out.splitlines()]
                if accel_ok:
                    status = (f'{pkg_title} đã sẵn sàng', 'Bấm Khởi động để mở máy ảo Android.')
                    self.notice.configure(text=f'Đã tự động tải và cài xong {pkg_title}.')
                elif IS_MACOS:
                    status = (f'Đã cài {pkg_title}', 'Android Emulator báo máy Mac này chưa sẵn sàng tăng tốc ảo hóa.')
                    self.notice.configure(text='Đã cài Android 14 nhưng kiểm tra Hypervisor.framework chưa đạt.')
                elif IS_LINUX:
                    status = ('Đã cài Android 14', 'Hãy bật KVM (/dev/kvm) và chạy: sudo usermod -aG kvm $USER rồi đăng nhập lại.')
                    self.notice.configure(text='Đã cài Android 14 nhưng tài khoản Linux chưa có quyền truy cập /dev/kvm.')
                else:
                    status = ('Đã cài Android 14', 'Hãy bật Windows Hypervisor Platform trong Windows Features rồi khởi động lại Windows.')
                    self.notice.configure(text='Đã cài Android 14 nhưng Windows chưa bật tăng tốc ảo hóa (WHPX).')
                self.analytics.track('android_setup_complete', accel_ok=accel_ok)
                if self.selected:
                    self.selected.status = status
            self.refresh()

        self.root.after(150, poll_setup)

    def stop(self):
        if self.update_download_job is not None:
            if self.update_download_cancel is not None:
                self.update_download_cancel.set()
            self.update_download_state = ('Đang hủy cập nhật', 'Đang dừng tải bản cập nhật…', self.progress_fraction)
            self.refresh()
            return
        if self.sdk_install_job is not None:
            if self.sdk_install_cancel is not None:
                self.sdk_install_cancel.set()
            self.sdk_install_state = ('Đang hủy tải Android 14', 'Đang dừng tải an toàn…', self.progress_fraction)
            self.refresh()
            return
        machine = self.selected
        self.submit(machine, machine.stop, ('Đang dừng Android', 'Đang đóng thiết bị và lưu trạng thái nếu khả dụng.'),
                    ('Android đã dừng', 'Dữ liệu được giữ lại cho lần mở sau.'), reap=True)

    def handle_update_click(self):
        if self.available_update is not None:
            self.prompt_install_update(self.available_update)
        else:
            self.check_updates(silent=False)

    def check_updates(self, silent=True):
        if self.closing or self.update_check_job is not None or self.update_download_job is not None:
            return
        future = self.work.submit(check_for_update, APP_VERSION)
        self.update_check_job = future
        if not silent:
            self.notice.configure(text='Đang kiểm tra phiên bản mới từ vietdroid.com…')
        self.refresh()

        def poll_check():
            if not future.done():
                self.root.after(150, poll_check)
                return
            self.update_check_job = None
            try:
                release = future.result()
            except Exception as error:
                if not silent:
                    self.notice.configure(text=f'Chưa kiểm tra được cập nhật: {error}')
            else:
                if release is not None:
                    self.available_update = release
                    self.notice.configure(text=f'Đã có VietDroid {release.version}. Bấm Cập nhật ở thanh bên trái để nâng cấp.')
                    should_popup = (
                        not silent
                        or (
                            self.update_prompted_version != release.version
                            and not self.closing
                            and self.sdk_install_job is None
                            and not any(machine.busy for machine in self.machines)
                        )
                    )
                    if should_popup:
                        self.update_prompted_version = release.version
                        self.root.after(120, lambda r=release: self.prompt_install_update(r))
                elif not silent:
                    self.notice.configure(text=f'Bạn đang dùng phiên bản mới nhất (v{APP_VERSION}).')
            self.refresh()

        self.root.after(150, poll_check)

    def prompt_install_update(self, release):
        if self.closing or self.update_download_job is not None or self.sdk_install_job is not None:
            return
        if any(machine.busy for machine in self.machines):
            messagebox.showinfo('Cập nhật VietDroid', 'Đợi thao tác hiện tại kết thúc rồi cập nhật lại.', parent=self.root)
            return
        details = f'\n\nThay đổi mới:\n{release.notes}' if release.notes else ''
        prompt = (f'Đã có phiên bản VietDroid {release.version} (hiện tại: {APP_VERSION}).{details}\n\n'
                  'VietDroid sẽ tự tải bộ cài, xác thực SHA-256 và nâng cấp tự động '
                  '(giữ nguyên toàn bộ máy ảo hiện có). Bạn có muốn cập nhật ngay không?')
        if not messagebox.askyesno('Cập nhật VietDroid', prompt, parent=self.root):
            return
        cancel = threading.Event()
        self.update_download_cancel = cancel
        self.update_download_state = (f'Đang tải VietDroid {release.version}', 'Đang kết nối máy chủ vietdroid.com…', 0.02)

        def on_progress(title, detail, fraction):
            self.update_download_state = (title, detail, fraction)

        update_dir = Path(tempfile.gettempdir()) / 'VietDroid-Update'
        future = self.work.submit(download_update, release, update_dir, cancel, on_progress)
        self.update_download_job = future
        self.analytics.track('app_update_start', target_version=release.version)
        self.refresh()

        def poll_download():
            if not future.done():
                self.refresh()
                self.root.after(150, poll_download)
                return
            self.update_download_job = None
            self.update_download_cancel = None
            self.update_download_state = None
            try:
                installer_path = future.result()
            except UpdateCancelled:
                self.notice.configure(text='Đã hủy tải bản cập nhật.')
                self.refresh()
            except Exception as error:
                self.notice.configure(text=f'Chưa tải được bản cập nhật: {error}')
                if not self.closing:
                    messagebox.showwarning('Cập nhật VietDroid', f'Chưa thể cập nhật.\n\n{error}', parent=self.root)
                self.refresh()
            else:
                self.pending_update_installer = installer_path
                if IS_MACOS:
                    messagebox.showinfo(
                        'Cập nhật VietDroid',
                        f'Đã tải và xác thực chữ ký số cho VietDroid {release.version}.\n\n'
                        'VietDroid sẽ đóng lại và mở tệp .dmg. Hãy kéo VietDroid vào thư mục Applications để hoàn tất nâng cấp.',
                        parent=self.root,
                    )
                elif IS_LINUX:
                    messagebox.showinfo(
                        'Cập nhật VietDroid',
                        f'Đã tải và xác thực chữ ký số cho VietDroid {release.version} tại:\n{installer_path}\n\n'
                        'VietDroid sẽ đóng lại và mở thư mục chứa bản cập nhật để bạn cài đặt.',
                        parent=self.root,
                    )
                self.close(launch_update=True)

        self.root.after(150, poll_download)

    def open_store(self):
        machine = self.selected
        if machine.awaiting_ui:
            machine.reveal_window()
            return
        self.submit(machine, machine.open_store, ('Đang mở CH Play', 'Đang chờ Android phản hồi.'),
                    ('Đã mở CH Play', 'Đăng nhập Google trong cửa sổ Android để cài ứng dụng.'),
                    reveal=True, show_error=False)

    def install_apk(self):
        machine = self.selected
        apk = filedialog.askopenfilename(parent=self.root, title='Chọn APK', filetypes=[('Ứng dụng Android', '*.apk')])
        if apk:
            self.analytics.track('apk_install')
            self.submit(machine, lambda: machine.install(apk), ('Đang cài APK', 'Đang chờ Android phản hồi.'),
                        ('Đã cài đặt', Path(apk).name))

    def pick_sdk(self):
        initial = self.sdk if self.sdk.is_dir() else DATA
        folder = filedialog.askdirectory(parent=self.root, title='Chọn thư mục Android SDK', initialdir=initial)
        if folder:
            self.sdk = Path(folder)
            for machine in self.machines:
                machine.set_sdk(self.sdk)
            try:
                write_text(SDK_PATH, folder)
            except OSError as error:
                messagebox.showwarning('VietDroid', str(error), parent=self.root)
            self.refresh()

    def open_text(self, file):
        if file.is_file():
            if IS_WINDOWS:
                subprocess.Popen(['notepad.exe', str(file)])
            elif IS_MACOS:
                subprocess.Popen(['open', '-t', str(file)])
            else:
                subprocess.Popen(['xdg-open', str(file)])
        else:
            messagebox.showinfo('VietDroid', 'Chưa có tệp để mở.', parent=self.root)

    @staticmethod
    def find_uninstaller():
        if not getattr(sys, 'frozen', False):
            return None
        exe_path = Path(sys.executable).resolve()
        if IS_WINDOWS:
            install_dir = exe_path.parent
            candidates = sorted(install_dir.glob('unins*.exe'))
            return candidates[0] if candidates else None
        if IS_MACOS:
            for parent in exe_path.parents:
                if parent.suffix == '.app':
                    return parent
        return None

    def uninstall_app(self):
        if self.closing or self.uninstaller is None or not self.uninstaller.exists():
            return
        if self.sdk_install_job is not None or any(machine.busy for machine in self.machines):
            messagebox.showinfo('VietDroid', 'Đợi thao tác đang thực hiện kết thúc rồi thử gỡ cài đặt lại.', parent=self.root)
            return
        running_any = any(machine.running for machine in self.machines)
        if IS_MACOS:
            prompt = ('Bạn có muốn dừng máy ảo đang chạy và chuyển ứng dụng VietDroid.app vào Thùng rác không?\n\n'
                      'Dữ liệu máy ảo của bạn vẫn được giữ lại.' if running_any else
                      'Bạn có muốn chuyển ứng dụng VietDroid.app vào Thùng rác không?\n\n'
                      'Dữ liệu máy ảo của bạn vẫn được giữ lại.')
        else:
            prompt = ('Bạn có muốn dừng máy ảo đang chạy và mở trình gỡ cài đặt VietDroid không?\n\n'
                      'Dữ liệu máy ảo của bạn sẽ vẫn được giữ lại.' if running_any else
                      'Bạn có muốn mở trình gỡ cài đặt VietDroid không?\n\n'
                      'Dữ liệu máy ảo của bạn sẽ vẫn được giữ lại.')
        if not messagebox.askyesno('Gỡ cài đặt VietDroid', prompt, parent=self.root):
            return
        self.analytics.track('app_uninstall')
        self.close(launch_uninstaller=True)

    def close(self, launch_uninstaller=False, launch_update=False):
        if self.closing:
            return
        if self.update_download_job is not None:
            if not messagebox.askyesno('VietDroid', 'Đang tải bản cập nhật VietDroid. Bạn có muốn hủy tải và thoát không?',
                                       parent=self.root):
                return
            if self.update_download_cancel is not None:
                self.update_download_cancel.set()
            self.closing = True
            self.shutdown()
            return
        if self.sdk_install_job is not None:
            if not messagebox.askyesno('VietDroid', 'Đang tải và cài Android 14. Bạn có muốn tạm dừng tải và thoát không?',
                                       parent=self.root):
                return
            if self.sdk_install_cancel is not None:
                self.sdk_install_cancel.set()
            self.closing = True
            self.shutdown()
            return
        if any(machine.busy for machine in self.machines):
            messagebox.showinfo('VietDroid', 'Đợi thao tác đang thực hiện kết thúc rồi đóng lại.', parent=self.root)
            return
        self.closing = True
        pending = {machine: self.work.submit(machine.stop) for machine in self.machines if machine.running}
        if not pending:
            self.shutdown(launch_uninstaller=launch_uninstaller, launch_update=launch_update)
            return
        for machine in pending:
            machine.status = ('Đang dừng Android', 'Đang đóng thiết bị trước khi thoát.')
        self.refresh()

        def wait_for_stop():
            if not all(result.done() for result in pending.values()):
                self.root.after(150, wait_for_stop)
                return
            failed = []
            for machine, result in pending.items():
                try:
                    result.result()
                except Exception:
                    failed.append(machine.name)
                    machine.status = ('Android vẫn đang chạy', 'Hãy đóng trực tiếp cửa sổ Android.')
                else:
                    machine.reap()
                    machine.status = ('Android đã dừng', 'Dữ liệu được giữ lại cho lần mở sau.')
            if failed:
                self.closing = False
                self.refresh()
                messagebox.showwarning('VietDroid', 'Hãy đóng cửa sổ Android của ' + ', '.join(failed) + '.', parent=self.root)
            else:
                self.shutdown(launch_uninstaller=launch_uninstaller, launch_update=launch_update)

        self.root.after(150, wait_for_stop)

    def shutdown(self, launch_uninstaller=False, launch_update=False):
        if self.progress_job is not None:
            self.root.after_cancel(self.progress_job)
        with contextlib.suppress(OSError, tk.TclError):
            if self.root.state() == 'normal':
                write_text(DATA / 'window-size.json', json.dumps({
                    'width': self.root.winfo_width(),
                    'height': self.root.winfo_height(),
                }))
        self.work.shutdown(wait=False, cancel_futures=True)
        uninstaller = self.uninstaller if launch_uninstaller else None
        installer = self.pending_update_installer if launch_update else None
        self.root.destroy()
        if installer is not None and installer.is_file():
            if IS_WINDOWS:
                try:
                    ctypes.windll.shell32.ShellExecuteW(
                        None, 'open', str(installer),
                        '/SILENT /CLOSEAPPLICATIONS /LAUNCHAFTERUPDATE',
                        str(installer.parent), 1,
                    )
                except OSError:
                    pass
            elif IS_MACOS:
                with contextlib.suppress(OSError):
                    subprocess.Popen(['open', str(installer)])
            elif IS_LINUX:
                with contextlib.suppress(Exception):
                    import updater
                    updater.launch_linux_installer(installer)
        elif uninstaller is not None and uninstaller.exists():
            if IS_WINDOWS:
                try:
                    os.startfile(str(uninstaller))
                except OSError:
                    pass
            elif IS_MACOS:
                escaped = str(uninstaller).replace('\\', '\\\\').replace('"', '\\"')
                with contextlib.suppress(OSError):
                    subprocess.Popen(['osascript', '-e', f'tell application "Finder" to delete POSIX file "{escaped}"'])


def _acquire_instance_lock(lock_file):
    lock_file.seek(0)
    if IS_WINDOWS:
        msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _run_self_test():
    info = {
        'version': APP_VERSION,
        'platform': sys.platform,
        'machine': platform.machine(),
        'abi': ANDROID_ABI,
        'cpu_arch': CPU_ARCH,
        'image': IMAGE,
        'ram_mb': host_memory_mb(),
        'recommended_profile': recommended_profile(),
        'model_count': len(DEVICE_MODELS),
        'phone_count': sum(1 for m in DEVICE_MODELS.values() if m.category == 'phone'),
        'tablet_count': sum(1 for m in DEVICE_MODELS.values() if m.category == 'tablet'),
        'tv_count': sum(1 for m in DEVICE_MODELS.values() if m.category in ('android_tv', 'google_tv')),
        'data_dir': str(DATA),
    }
    print(json.dumps(info, ensure_ascii=False))
    raise SystemExit(0)


_WEBCAMS_CACHE = (0.0, [])


def list_pc_webcams(sdk):
    """Query Android Emulator for available host webcams (includes real webcams & OBS Virtual Camera)."""
    global _WEBCAMS_CACHE
    now = time.monotonic()
    if now - _WEBCAMS_CACHE[0] < 5.0:
        return list(_WEBCAMS_CACHE[1])
    emulator = Path(sdk) / 'emulator' / f'emulator{EXE_SUFFIX}'
    if not emulator.is_file():
        return []
    kwargs = {'creationflags': NO_WINDOW_FLAGS} if IS_WINDOWS else {}
    env = dict(os.environ, ANDROID_HOME=str(sdk), ANDROID_SDK_ROOT=str(sdk))
    try:
        res = subprocess.run(
            [str(emulator), '-webcam-list'],
            cwd=str(emulator.parent), env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding='utf-8', errors='replace', timeout=6, **kwargs,
        )
        cams = []
        seen = set()
        for ln in (res.stdout or '').splitlines():
            low_ln = ln.lower()
            if 'unsupported' in low_ln:
                continue
            m0 = re.search(r"Camera\s+'([^']+)'\s+can be specified by label as\s+'(webcam\d+)'", ln, re.I)
            if m0 and m0.group(2).lower() not in seen:
                wid = m0.group(2).lower()
                seen.add(wid)
                cams.append({'id': wid, 'label': f'{m0.group(1)} ({wid})'})
                continue
            m = re.search(r"Camera\s+'(webcam\d+)'\s+is connected to device\s+'([^']+)'", ln, re.I)
            if m and m.group(1).lower() not in seen:
                wid = m.group(1).lower()
                seen.add(wid)
                cams.append({'id': wid, 'label': f'{m.group(2)} ({wid})'})
                continue
            m2 = re.search(r"\b(webcam\d+)\s*[:\-]\s*(.+)", ln, re.I)
            if m2 and m2.group(1).lower() not in seen:
                wid = m2.group(1).lower()
                seen.add(wid)
                cams.append({'id': wid, 'label': f'{m2.group(2).strip()} ({wid})'})
                continue
            m3 = re.search(r"'(webcam\d+)'", ln, re.I)
            if m3 and m3.group(1).lower() not in seen:
                wid = m3.group(1).lower()
                seen.add(wid)
                cams.append({'id': wid, 'label': f'Webcam PC ({wid})'})
        _WEBCAMS_CACHE = (time.monotonic(), cams)
        return list(cams)
    except Exception:
        return []


def arrange_running_windows(machines, mode='grid', anchor_hwnd=None):
    """Arrange all running Android Emulator windows into a neat Grid or Cascade on the active monitor."""
    if not IS_WINDOWS:
        return False, 'Sắp xếp cửa sổ tự động hiện mới hỗ trợ trên Windows.'
    running = [m for m in machines if m.running and not getattr(m, 'fullscreen', False)]
    targets = []
    for m in running:
        win = m.window_handle()
        if win:
            targets.append((m, win))
    if not targets:
        return False, 'Không có máy ảo nào đang chạy để sắp xếp.'

    mon = display_monitor(anchor_hwnd) if anchor_hwnd else USER32.MonitorFromWindow(targets[0][1], 2)
    minfo = MonitorInfo(ctypes.sizeof(MonitorInfo))
    if not USER32.GetMonitorInfoW(mon, ctypes.byref(minfo)):
        return False, 'Không lấy được kích thước vùng làm việc màn hình.'
    work = minfo.work
    wl, wt, wr, wb = int(work.left), int(work.top), int(work.right), int(work.bottom)
    aw = max(640, wr - wl)
    ah = max(480, wb - wt)
    n = len(targets)

    SWP_NOACTIVATE = 0x0010
    SWP_SHOWWINDOW = 0x0040
    SW_RESTORE = 9

    if mode == 'cascade':
        step_x, step_y = 48, 36
        for idx, (m, win) in enumerate(targets):
            if USER32.IsIconic(win):
                USER32.ShowWindow(win, SW_RESTORE)
            rc = wintypes.RECT()
            USER32.GetWindowRect(win, ctypes.byref(rc))
            cw = max(280, min(aw - 140, int(rc.right - rc.left)))
            ch = max(360, min(ah - 80, int(rc.bottom - rc.top)))
            x = wl + 56 + (idx * step_x) % max(100, aw - cw - 110)
            y = wt + 16 + (idx * step_y) % max(80, ah - ch - 40)
            hwnd_after = wintypes.HWND(-1 if m.always_on_top else 0)
            USER32.SetWindowPos(win, hwnd_after, x, y, cw, ch, SWP_NOACTIVATE | SWP_SHOWWINDOW)
        return True, f'Đã xếp bậc thang {n} máy ảo đang chạy.'

    # Grid mode: pick cleanest rows x cols preserving aspect ratio & strictly reserving VD dock + Qt toolbar
    def _win_dpi_scale(hwnd):
        try:
            dpi = int(USER32.GetDpiForWindow(hwnd))
            if dpi >= 96:
                return dpi / 96.0
        except Exception:
            pass
        return 1.0

    dpi_scale = _win_dpi_scale(targets[0][1])
    dock_left = int(round(68 * dpi_scale))      # Left VD Liquid Glass Side Dock + gap
    toolbar_right = int(round(64 * dpi_scale))  # Right Android Emulator Qt toolbar + gap
    gap_x = int(round(14 * dpi_scale))
    gap_y = int(round(14 * dpi_scale))
    title_h = int(round(36 * dpi_scale))

    min_slot_w = dock_left + int(round(240 * dpi_scale)) + toolbar_right + gap_x
    max_cols_fit = max(1, (aw - gap_x) // max(200, min_slot_w))
    if n <= 4:
        cols = min(n, max_cols_fit)
    else:
        cols = min(max_cols_fit, max(1, math.ceil(math.sqrt(n * (aw / max(1.0, float(ah)))))))
    rows = max(1, math.ceil(n / cols))
    cell_w = max(220, (aw - gap_x * (cols + 1)) // cols)
    cell_h = max(240, (ah - gap_y * (rows + 1)) // rows)

    row_cursor_x = {}
    for idx, (m, win) in enumerate(targets):
        if USER32.IsIconic(win):
            USER32.ShowWindow(win, SW_RESTORE)
        r = idx // cols
        c = idx % cols
        rc = wintypes.RECT()
        USER32.GetWindowRect(win, ctypes.byref(rc))
        cur_w = max(200, int(rc.right - rc.left))
        cur_h = max(200, int(rc.bottom - rc.top))
        # Prefer model screen aspect ratio (client area) + title bar so Qt never widens beyond target_w
        try:
            mdl = MODELS.get(m.model_id)
            if mdl and mdl.width > 0 and mdl.height > 0:
                screen_aspect = float(mdl.width) / float(mdl.height)
                if cur_w > cur_h and screen_aspect < 1.0:
                    screen_aspect = 1.0 / screen_aspect
            else:
                screen_aspect = cur_w / max(1.0, float(cur_h - title_h))
        except Exception:
            screen_aspect = cur_w / max(1.0, float(cur_h - title_h))

        avail_w = max(180, cell_w - dock_left - toolbar_right)
        avail_h = max(220, cell_h)
        target_h = avail_h
        target_w = int(round((target_h - title_h) * screen_aspect))
        if target_w > avail_w:
            target_w = avail_w
            target_h = min(avail_h, max(220, int(round(target_w / max(screen_aspect, 0.25))) + title_h))
        target_w = max(200, target_w)
        target_h = max(240, target_h)

        cell_x = wl + gap_x + c * (cell_w + gap_x)
        cell_y = wt + gap_y + r * (cell_h + gap_y)
        min_x_no_overlap = row_cursor_x.get(r, wl + gap_x) + dock_left
        win_x = max(cell_x + dock_left, min_x_no_overlap)
        # Keep inside right monitor boundary
        max_x = wr - target_w - toolbar_right - gap_x
        if win_x > max_x and max_x >= wl + dock_left:
            win_x = max_x
        win_y = cell_y + max(0, (avail_h - target_h) // 2)
        hwnd_after = wintypes.HWND(-1 if m.always_on_top else 0)
        USER32.SetWindowPos(win, hwnd_after, win_x, win_y, target_w, target_h, SWP_NOACTIVATE | SWP_SHOWWINDOW)

        # Read back actual post-resize right edge (Qt may enforce exact client aspect) so next VM never overlaps
        actual_rc = wintypes.RECT()
        if USER32.GetWindowRect(win, ctypes.byref(actual_rc)):
            real_right = max(win_x + target_w, int(actual_rc.right))
        else:
            real_right = win_x + target_w
        row_cursor_x[r] = real_right + toolbar_right + gap_x

    return True, f'Đã sắp xếp {n} máy ảo thành lưới {cols}×{rows} gọn gàng (không chồng thanh VD).'


def _win_get_clipboard_text():
    if not IS_WINDOWS:
        return ''
    CF_UNICODETEXT = 13
    try:
        if not USER32.OpenClipboard(None):
            return ''
        try:
            handle = USER32.GetClipboardData(CF_UNICODETEXT)
            if not handle:
                return ''
            k32 = ctypes.windll.kernel32
            k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
            k32.GlobalLock.restype = ctypes.c_void_p
            k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
            ptr = k32.GlobalLock(handle)
            if not ptr:
                return ''
            try:
                return ctypes.wstring_at(ptr)
            finally:
                k32.GlobalUnlock(handle)
        finally:
            USER32.CloseClipboard()
    except Exception:
        return ''


def _win_set_clipboard_text(text):
    if not IS_WINDOWS:
        return False
    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    try:
        raw = (str(text) + '\0').encode('utf-16-le')
        k32 = ctypes.windll.kernel32
        k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        k32.GlobalAlloc.restype = wintypes.HGLOBAL
        k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        k32.GlobalLock.restype = ctypes.c_void_p
        k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        hmem = k32.GlobalAlloc(GMEM_MOVEABLE, len(raw))
        if not hmem:
            return False
        ptr = k32.GlobalLock(hmem)
        if not ptr:
            return False
        ctypes.memmove(ptr, raw, len(raw))
        k32.GlobalUnlock(hmem)
        if not USER32.OpenClipboard(None):
            return False
        try:
            USER32.EmptyClipboard()
            USER32.SetClipboardData(CF_UNICODETEXT, hmem)
            return True
        finally:
            USER32.CloseClipboard()
    except Exception:
        return False


class ClipboardSyncService:
    """Zero-overhead 2-way UTF-8 clipboard sync: lock-free Win32 sequence check + pull on VM focus-leave."""

    def __init__(self, get_machines_fn):
        self._get_machines = get_machines_fn
        self._stop = threading.Event()
        self._last_pc = ''
        self._last_seq = -1
        self._last_vm = {}  # index -> str
        self._prev_fg_vm = None  # Machine index that was previously in foreground
        self._thread = threading.Thread(target=self._loop, name='vd-clipboard-sync', daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _loop(self):
        if not IS_WINDOWS:
            return
        get_seq = getattr(USER32, 'GetClipboardSequenceNumber', None)
        if get_seq is not None:
            with contextlib.suppress(Exception):
                self._last_seq = int(get_seq())
        self._last_pc = _win_get_clipboard_text()
        while not self._stop.wait(0.8):
            try:
                machines = [m for m in self._get_machines() if m.running and m.booted and not getattr(m, 'headless_task', False)]
                if not machines:
                    self._prev_fg_vm = None
                    continue
                # 1. PC -> Android: lock-free sequence counter check (0ms, zero clipboard locking when idle)
                seq_changed = True
                if get_seq is not None:
                    cur_seq = int(get_seq())
                    seq_changed = (cur_seq != self._last_seq)
                    if seq_changed:
                        self._last_seq = cur_seq
                if seq_changed:
                    cur_pc = _win_get_clipboard_text()
                    if cur_pc and cur_pc != self._last_pc and len(cur_pc) <= 8192:
                        self._last_pc = cur_pc
                        for m in machines:
                            if m.set_android_clipboard(cur_pc):
                                self._last_vm[m.index] = cur_pc
                        continue
                # 2. Android -> PC: pull ONCE only when focus LEAVES a VM window (0 ADB calls while using VM!)
                fg = int(getattr(USER32.GetForegroundWindow(), 'value', USER32.GetForegroundWindow()) or 0)
                cur_fg_vm = None
                by_idx = {}
                for m in machines:
                    by_idx[m.index] = m
                    win = m.window_handle()
                    if win and int(getattr(win, 'value', win) or 0) == fg:
                        cur_fg_vm = m.index
                if self._prev_fg_vm is not None and self._prev_fg_vm != cur_fg_vm:
                    left_vm = by_idx.get(self._prev_fg_vm)
                    if left_vm is not None:
                        vm_txt = left_vm.get_android_clipboard()
                        prev_vm = self._last_vm.get(left_vm.index, '')
                        if vm_txt and vm_txt != prev_vm and vm_txt != self._last_pc and len(vm_txt) <= 8192:
                            self._last_vm[left_vm.index] = vm_txt
                            if _win_set_clipboard_text(vm_txt):
                                self._last_pc = vm_txt
                                if get_seq is not None:
                                    with contextlib.suppress(Exception):
                                        self._last_seq = int(get_seq())
                self._prev_fg_vm = cur_fg_vm
            except Exception:
                pass


class HeadlessMcpBackend:
    """Backend adapter for `VietDroid.exe --mcp` stdio mode (attaches to running/offline VMs cleanly)."""

    def __init__(self, sdk=None):
        self.sdk = Path(sdk) if sdk else find_sdk()
        self.machines, _, _ = load_machines(self.sdk)

    def _refresh_serials(self):
        adb = self.sdk / 'platform-tools' / f'adb{EXE_SUFFIX}'
        if not adb.is_file():
            return {}
        kwargs = {'creationflags': NO_WINDOW_FLAGS} if IS_WINDOWS else {}
        try:
            res = subprocess.run([str(adb), 'devices'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace', timeout=5, **kwargs)
        except Exception:
            return {}
        avd_to_serial = {}
        for ln in (res.stdout or '').splitlines():
            parts = ln.split()
            if len(parts) >= 2 and parts[1] == 'device' and parts[0].startswith('emulator-'):
                ser = parts[0]
                try:
                    r2 = subprocess.run([str(adb), '-s', ser, 'emu', 'avd', 'name'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace', timeout=3, **kwargs)
                    for nm in (r2.stdout or '').splitlines():
                        nm = nm.strip()
                        if nm and nm != 'OK':
                            avd_to_serial[nm] = ser
                            break
                except Exception:
                    pass
        for m in self.machines:
            ser = avd_to_serial.get(m.device)
            if ser:
                m.serial = ser
                m.booted = True
                m.port = int(ser.split('-')[1]) if '-' in ser and ser.split('-')[1].isdigit() else m.port
        return avd_to_serial

    def _find(self, ref):
        self.machines, _, _ = load_machines(self.sdk)
        avd_map = self._refresh_serials()
        low = str(ref).strip().lower()
        for m in self.machines:
            if str(m.index) == low or m.name.lower() == low or m.device.lower() == low:
                if not getattr(m, 'mcp_enabled', False):
                    raise PermissionError(f'MCP chưa được bật cho máy "{m.name}". Hãy mở VietDroid -> Điều khiển nhanh -> MCP để bật quyền cho máy này.')
                return m, m.device in avd_map
        raise ValueError(f'Machine not found: {ref}')

    def mcp_list_machines(self):
        self.machines, _, _ = load_machines(self.sdk)
        avd_map = self._refresh_serials()
        out = []
        for m in self.machines:
            if not getattr(m, 'mcp_enabled', False):
                continue
            disp = m.display_settings(PROFILES.get(m.profile) or PROFILES['Mượt'])
            out.append({
                'index': m.index,
                'name': m.name,
                'model': m.model.name,
                'android_api': m.api_level,
                'screen': f'{disp.width}x{disp.height}',
                'running': m.device in avd_map,
                'serial': avd_map.get(m.device, ''),
                'tags': list(m.tags),
                'proxy': m.proxy_mode,
            })
        return out

    def mcp_start_machine(self, ref):
        m, is_up = self._find(ref)
        if is_up:
            return f'{m.name} is already running ({m.serial}).'
        m.start(PROFILES.get(m.profile) or PROFILES['Mượt'], m.graphics, m.audio)
        return f'Started {m.name} ({m.serial}).'

    def mcp_stop_machine(self, ref):
        m, is_up = self._find(ref)
        if not is_up:
            return f'{m.name} is already stopped.'
        m.command('emu', 'kill', timeout=8)
        return f'Stopped {m.name}.'

    def mcp_restart_machine(self, ref):
        m, is_up = self._find(ref)
        if is_up:
            m.command('emu', 'kill', timeout=8)
            time.sleep(1.5)
        m.start(PROFILES.get(m.profile) or PROFILES['Mượt'], m.graphics, m.audio)
        return f'Restarted {m.name} ({m.serial}).'

    def _require_up(self, ref):
        m, is_up = self._find(ref)
        if not is_up or not m.serial:
            raise RuntimeError(f'{m.name} is not running.')
        return m

    def mcp_screenshot_bytes(self, ref):
        m = self._require_up(ref)
        kwargs = {'creationflags': NO_WINDOW_FLAGS} if IS_WINDOWS else {}
        proc = subprocess.run([str(m.adb), '-s', m.serial, 'exec-out', 'screencap', '-p'], env=m.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15, **kwargs)
        if proc.returncode != 0 or not proc.stdout.startswith(b'\x89PNG'):
            raise RuntimeError('Screenshot failed.')
        return proc.stdout

    def mcp_dump_ui_xml(self, ref):
        m = self._require_up(ref)
        m.command('shell', 'uiautomator', 'dump', '/sdcard/vd_ui.xml', timeout=12)
        code, xml_txt = m.command('shell', 'cat', '/sdcard/vd_ui.xml', timeout=10)
        if code != 0 or '<hierarchy' not in xml_txt:
            raise RuntimeError('UI tree dump failed.')
        return xml_txt

    def mcp_tap(self, ref, x, y):
        m = self._require_up(ref)
        m.command('shell', 'input', 'tap', str(x), str(y), timeout=5)
        return f'Tapped ({x}, {y}) on {m.name}.'

    def mcp_swipe(self, ref, x1, y1, x2, y2, dur):
        m = self._require_up(ref)
        m.command('shell', 'input', 'swipe', str(x1), str(y1), str(x2), str(y2), str(max(40, dur)), timeout=8)
        return f'Swiped ({x1},{y1})->({x2},{y2}) on {m.name}.'

    def mcp_input_text(self, ref, text):
        m = self._require_up(ref)
        raw = str(text or '')
        if not raw:
            return f'Input text on {m.name}.'
        if all(32 <= ord(c) <= 126 for c in raw):
            escaped = (
                raw.replace('\\', '\\\\').replace(' ', '%s').replace('"', '\\"').replace("'", "\\'")
                .replace('&', '\\&').replace(';', '\\;').replace('(', '\\(').replace(')', '\\)')
            )
            m.command('shell', 'input', 'text', escaped, timeout=8)
        else:
            b64 = base64.b64encode(raw.encode('utf-8')).decode('ascii')
            m.command('shell', f'printf %s {b64} | base64 -d | cmd clipboard set-text', timeout=6)
            m.command('shell', 'input', 'keyevent', '279', timeout=5)
        return f'Input text on {m.name}.'

    def mcp_press_key(self, ref, kc):
        m = self._require_up(ref)
        m.command('shell', 'input', 'keyevent', str(kc), timeout=5)
        return f'Pressed keycode {kc} on {m.name}.'

    def mcp_shake_device(self, ref, enabled):
        m = self._require_up(ref)
        if enabled:
            m.command('emu', 'sensor', 'set', 'acceleration', '26.5:18.2:15.4', timeout=5)
            time.sleep(0.08)
            m.command('emu', 'sensor', 'set', 'acceleration', '-25.4:-16.8:14.1', timeout=5)
            time.sleep(0.08)
            m.command('emu', 'sensor', 'set', 'acceleration', '0:9.77622:0.813417', timeout=5)
        return f'Shake triggered ({enabled}) on {m.name}.'

    def mcp_rotate_screen(self, ref):
        m = self._require_up(ref)
        m.command('emu', 'rotate', timeout=5)
        return f'Rotated {m.name}.'

    def mcp_list_apps(self, ref):
        m = self._require_up(ref)
        code, out = m.command('shell', 'pm', 'list', 'packages', '-3', timeout=10)
        return sorted(ln.split(':', 1)[1].strip() for ln in out.splitlines() if ln.startswith('package:')) if code == 0 else []

    def mcp_launch_app(self, ref, pkg):
        m = self._require_up(ref)
        m.command('shell', 'monkey', '-p', pkg, '-c', 'android.intent.category.LAUNCHER', '1', timeout=10)
        return f'Launched {pkg} on {m.name}.'

    def mcp_stop_app(self, ref, pkg):
        m = self._require_up(ref)
        m.command('shell', 'am', 'force-stop', pkg, timeout=8)
        return f'Stopped {pkg} on {m.name}.'

    def mcp_open_url(self, ref, url):
        m = self._require_up(ref)
        m.command('shell', 'am', 'start', '-a', 'android.intent.category.VIEW', '-d', url, timeout=10)
        return f'Opened {url} on {m.name}.'

    def mcp_install_apk(self, ref, apk_path):
        m = self._require_up(ref)
        p = Path(apk_path)
        if not p.is_file():
            raise FileNotFoundError(f'APK not found: {apk_path}')
        if p.suffix.lower() == '.apk':
            code, out = m.command('install', '-r', '-d', str(p), timeout=180)
            if code != 0:
                raise RuntimeError(out or 'adb install failed')
        else:
            m.install(p)
        return f'Installed {p.name} on {m.name}.'


if __name__ == '__main__':
    if '--self-test' in sys.argv[1:]:
        _run_self_test()
    DATA.mkdir(parents=True, exist_ok=True)
    i18n.detect_initial_language(DATA, sys.argv[1:])
    if '--mcp' in sys.argv[1:]:
        if IS_WINDOWS and getattr(sys, 'frozen', False):
            with contextlib.suppress(Exception):
                ctypes.windll.kernel32.SetDllDirectoryW(None)
        try:
            mcp_server.run_stdio_server(HeadlessMcpBackend(), server_version=APP_VERSION)
            raise SystemExit(0)
        except SystemExit:
            raise
        except Exception as _mcp_err:
            with contextlib.suppress(Exception):
                if sys.stderr:
                    sys.stderr.write(f'VietDroid MCP fatal error: {_mcp_err}\n')
                    sys.stderr.flush()
            raise SystemExit(1)
    if IS_WINDOWS:
        # Set per-monitor DPI awareness before creating windows (with fallback for older Windows).
        if SET_DPI_AWARENESS_CONTEXT is not None:
            with contextlib.suppress(OSError):
                SET_DPI_AWARENESS_CONTEXT(ctypes.c_void_p(-4))  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
        elif SHCORE is not None:
            with contextlib.suppress(OSError, AttributeError):
                SHCORE.SetProcessDpiAwareness(2)
        else:
            with contextlib.suppress(OSError, AttributeError):
                USER32.SetProcessDPIAware()
    requested = None
    auto_setup = '--auto-setup' in sys.argv[1:]
    if len(sys.argv) >= 3 and sys.argv[1] == '--machine' and re.fullmatch(r'[1-9][0-9]{0,8}', sys.argv[2]):
        requested = int(sys.argv[2])
    DATA.mkdir(parents=True, exist_ok=True)
    with (DATA / 'window.lock').open('a+b') as lock:
        try:
            _acquire_instance_lock(lock)
        except OSError:
            if requested is not None:
                queue_launch(requested)
            if IS_WINDOWS:
                window = USER32.FindWindowW(None, 'VietDroid')
                if window:
                    USER32.SetForegroundWindow(wintypes.HWND(window))
            elif IS_MACOS:
                with contextlib.suppress(OSError):
                    subprocess.Popen(['osascript', '-e', 'tell application "VietDroid" to activate'])
        else:
            if IS_WINDOWS and getattr(sys, 'frozen', False):
                # External Android SDK tools need the normal Windows DLL search path.
                ctypes.windll.kernel32.SetDllDirectoryW(None)
            use_liquid = '--legacy-ui' not in sys.argv[1:]
            launched_liquid = False
            webview_fallback_notice = ''
            if use_liquid:
                try:
                    import liquid_glass_ui
                    launched_liquid = bool(liquid_glass_ui.run_liquid_glass_app(
                        sys.modules[__name__],
                        requested=requested,
                        auto_setup=auto_setup,
                    ))
                    if not launched_liquid:
                        webview_fallback_notice = (
                            'Đã tự chuyển sang giao diện dự phòng do Edge WebView2 trên máy chưa sẵn sàng. '
                            'Cài lại Microsoft Edge WebView2 Runtime để dùng giao diện Liquid Glass.'
                        )
                except Exception:
                    import traceback
                    with contextlib.suppress(OSError):
                        log_dir = DATA / 'logs'
                        log_dir.mkdir(parents=True, exist_ok=True)
                        (log_dir / 'liquid-ui-error.log').write_text(traceback.format_exc(), encoding='utf-8')
                    launched_liquid = False
            if not launched_liquid:
                root = tk.Tk()
                root.withdraw()
                app = Window(root)
                app.show_centered()
                if webview_fallback_notice:
                    app.notice.configure(text=webview_fallback_notice)
                app.analytics.track(
                    'app_open',
                    weak_host=is_weak_host(),
                    machine_count=len(app.machines),
                    sdk_installed=Android(app.sdk).installed,
                    installed_build=app.uninstaller is not None,
                )
                if auto_setup and not Android(app.sdk).installed:
                    root.after(300, lambda: app.start_sdk_setup(automatic=True))
                elif requested is not None:
                    root.after_idle(lambda: app.open_requested(requested))
                root.after(2200, lambda: app.check_updates(silent=True))
                root.mainloop()
