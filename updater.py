import hashlib
import json
import platform
import re
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import NamedTuple


def _ssl_context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return None


UPDATE_URL = 'https://vietdroid.com/update.json'
USER_AGENT = 'VietDroid-Updater/1.0'
ALLOWED_HOSTS = ('vietdroid.com', 'www.vietdroid.com', 'dl.vietdroid.com', 'github.com', 'objects.githubusercontent.com')


def current_platform_key():
    if sys.platform == 'darwin':
        arch = platform.machine().lower()
        return 'macos_arm64' if arch in ('arm64', 'aarch64') else 'macos_x64'
    if sys.platform.startswith('linux'):
        return 'linux_x64'
    return 'windows_x64'


def is_linux_deb_install():
    """Return True when running from a Debian/Ubuntu .deb package install."""
    if not sys.platform.startswith('linux'):
        return False
    if Path('/var/lib/dpkg/info/vietdroid.list').is_file():
        return True
    try:
        exe = str(Path(sys.executable).resolve())
        if (exe.startswith('/opt/vietdroid/') or exe.startswith('/usr/')) and shutil.which('dpkg'):
            return True
    except OSError:
        pass
    return False


def launch_linux_installer(installer_path):
    """Install .deb cleanly via pkexec (with xdg-open fallback), or open folder for .tar.gz."""
    inst = Path(installer_path)
    if not inst.is_file():
        return False
    if inst.suffix.lower() == '.deb':
        if shutil.which('pkexec'):
            try:
                cmd = (
                    'if pkexec apt-get install -y "$1" || pkexec dpkg -i "$1"; then '
                    'nohup vietdroid >/dev/null 2>&1 & '
                    'fi'
                )
                subprocess.Popen(['sh', '-c', cmd, '_', str(inst)], start_new_session=True)
                return True
            except OSError:
                pass
        try:
            subprocess.Popen(['xdg-open', str(inst)], start_new_session=True)
            return True
        except OSError:
            pass
    try:
        subprocess.Popen(['xdg-open', str(inst.parent)], start_new_session=True)
        return True
    except OSError:
        return False

# Official VietDroid Ed25519 release signing public key (private key stays offline on build PC).
RELEASE_PUBLIC_KEY_HEX = '78b008e2f876cade86c382ce6126461b033c7135cb8c31a37dca2d745a976602'

# RFC 8032 Ed25519 curve constants (pure Python stdlib, zero extra runtime DLLs)
_ED_P = (1 << 255) - 19
_ED_L = (1 << 252) + 27742317777372353535851937790883648493
_ED_D = (-121665 * pow(121666, _ED_P - 2, _ED_P)) % _ED_P
_ED_I = pow(2, (_ED_P - 1) // 4, _ED_P)
_ED_IDENTITY = (0, 1, 1, 0)


def _ed_recover_x(y, sign):
    if y >= _ED_P:
        return None
    u = (y * y - 1) % _ED_P
    v = (_ED_D * y * y + 1) % _ED_P
    x2 = (u * pow(v, _ED_P - 2, _ED_P)) % _ED_P
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (_ED_P + 3) // 8, _ED_P)
    if (x * x - x2) % _ED_P != 0:
        x = (x * _ED_I) % _ED_P
    if (x * x - x2) % _ED_P != 0:
        return None
    if (x & 1) != sign:
        x = _ED_P - x
    return x


def _ed_decode_point(encoded):
    if len(encoded) != 32:
        return None
    y = int.from_bytes(encoded, 'little') & ((1 << 255) - 1)
    sign = encoded[31] >> 7
    x = _ed_recover_x(y, sign)
    if x is None:
        return None
    return (x, y, 1, (x * y) % _ED_P)


def _ed_point_add(p1, p2):
    x1, y1, z1, t1 = p1
    x2, y2, z2, t2 = p2
    a = ((y1 - x1) * (y2 - x2)) % _ED_P
    b = ((y1 + x1) * (y2 + x2)) % _ED_P
    c = (2 * _ED_D * t1 * t2) % _ED_P
    d = (2 * z1 * z2) % _ED_P
    e = (b - a) % _ED_P
    f = (d - c) % _ED_P
    g = (d + c) % _ED_P
    h = (b + a) % _ED_P
    return ((e * f) % _ED_P, (g * h) % _ED_P, (f * g) % _ED_P, (e * h) % _ED_P)


def _ed_scalar_mul(scalar, point):
    acc = _ED_IDENTITY
    addend = point
    while scalar > 0:
        if scalar & 1:
            acc = _ed_point_add(acc, addend)
        addend = _ed_point_add(addend, addend)
        scalar >>= 1
    return acc


def _ed_point_equal(p1, p2):
    return ((p1[0] * p2[2] - p2[0] * p1[2]) % _ED_P == 0
            and (p1[1] * p2[2] - p2[1] * p1[2]) % _ED_P == 0)


_ED_BY = (4 * pow(5, _ED_P - 2, _ED_P)) % _ED_P
_ED_BX = _ed_recover_x(_ED_BY, 0)
_ED_BASE = (_ED_BX, _ED_BY, 1, (_ED_BX * _ED_BY) % _ED_P)


def verify_ed25519(public_key_bytes, message, signature_bytes):
    if len(public_key_bytes) != 32 or len(signature_bytes) != 64:
        return False
    r_bytes = signature_bytes[:32]
    s = int.from_bytes(signature_bytes[32:], 'little')
    if s >= _ED_L:
        return False
    a_point = _ed_decode_point(public_key_bytes)
    r_point = _ed_decode_point(r_bytes)
    if a_point is None or r_point is None:
        return False
    k = int.from_bytes(hashlib.sha512(r_bytes + public_key_bytes + message).digest(), 'little') % _ED_L
    lhs = _ed_scalar_mul(s, _ED_BASE)
    rhs = _ed_point_add(r_point, _ed_scalar_mul(k, a_point))
    return _ed_point_equal(lhs, rhs)


def canonical_release_message(version, url, sha256, size_bytes, mandatory):
    flag = 'true' if bool(mandatory) else 'false'
    return (
        f'vietdroid-release-v1\n'
        f'version={version}\n'
        f'url={url}\n'
        f'sha256={sha256}\n'
        f'size_bytes={int(size_bytes)}\n'
        f'mandatory={flag}\n'
    ).encode('utf-8')


def verify_release_signature(payload, public_key_hex=RELEASE_PUBLIC_KEY_HEX):
    sig_hex = str(payload.get('signature', '')).strip().lower()
    if not re.fullmatch(r'[0-9a-f]{128}', sig_hex):
        return False
    try:
        version = str(payload['version']).strip()
        url = str(payload['url']).strip()
        sha256 = str(payload['sha256']).strip().lower()
        size_bytes = int(payload['size_bytes'])
        mandatory = bool(payload.get('mandatory', False))
        pub_bytes = bytes.fromhex(public_key_hex)
        sig_bytes = bytes.fromhex(sig_hex)
    except (KeyError, TypeError, ValueError):
        return False
    message = canonical_release_message(version, url, sha256, size_bytes, mandatory)
    return verify_ed25519(pub_bytes, message, sig_bytes)


class UpdateCancelled(Exception):
    pass


class ReleaseInfo(NamedTuple):
    version: str
    url: str
    sha256: str
    notes: str
    mandatory: bool = False


def parse_version(value):
    if not isinstance(value, str):
        return ()
    parts = re.findall(r'\d+', value)
    return tuple(int(part) for part in parts)


def is_newer(remote_version, current_version):
    remote = parse_version(remote_version)
    current = parse_version(current_version)
    if not remote or not current:
        return False
    width = max(len(remote), len(current))
    remote_padded = remote + (0,) * (width - len(remote))
    current_padded = current + (0,) * (width - len(current))
    return remote_padded > current_padded


def validate_download_url(url):
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or '').lower()
    if parsed.scheme != 'https':
        raise ValueError('Liên kết cập nhật phải dùng giao thức HTTPS.')
    if not any(host == allowed or host.endswith('.' + allowed) for allowed in ALLOWED_HOSTS):
        raise ValueError(f'Nguồn tải cập nhật không thuộc tên miền tin cậy ({host}).')
    return url


def check_for_update(current_version, url=UPDATE_URL, timeout=10, public_key_hex=RELEASE_PUBLIC_KEY_HEX,
                     platform_key=None):
    request = urllib.request.Request(
        url,
        headers={'User-Agent': USER_AGENT, 'Accept': 'application/json', 'Cache-Control': 'no-cache'},
    )
    with urllib.request.urlopen(request, timeout=timeout, context=_ssl_context()) as response:
        payload = json.loads(response.read(256 * 1024).decode('utf-8'))
    if not isinstance(payload, dict):
        raise ValueError('Dữ liệu cập nhật không hợp lệ.')
    target_platform = platform_key or current_platform_key()
    notes_default = str(payload.get('notes', '')).strip()
    if target_platform != 'windows_x64':
        platforms = payload.get('platforms')
        if not isinstance(platforms, dict):
            return None
        chosen_key = target_platform
        if target_platform == 'linux_x64' and is_linux_deb_install() and isinstance(platforms.get('linux_x64_deb'), dict):
            chosen_key = 'linux_x64_deb'
        if not isinstance(platforms.get(chosen_key), dict):
            return None
        entry = platforms[chosen_key]
    else:
        entry = payload
    version = str(entry.get('version', '')).strip()
    download_url = str(entry.get('url', '')).strip()
    sha256 = str(entry.get('sha256', '')).strip().lower()
    notes = str(entry.get('notes', notes_default)).strip()
    mandatory = bool(entry.get('mandatory', False))
    if not version or not download_url:
        raise ValueError('Thiếu thông tin phiên bản hoặc liên kết tải.')
    validate_download_url(download_url)
    if not re.fullmatch(r'[0-9a-f]{64}', sha256):
        raise ValueError('Thiếu mã xác thực SHA-256 hợp lệ.')
    if not verify_release_signature(entry, public_key_hex=public_key_hex):
        raise ValueError('Chữ ký số Ed25519 của bản cập nhật không hợp lệ. Đã từ chối để bảo vệ máy.')
    if not is_newer(version, current_version):
        return None
    return ReleaseInfo(version, download_url, sha256, notes, mandatory)


def download_update(release, target_dir, cancel_event, progress_callback):
    validate_download_url(release.url)
    target_dir = Path(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_ver = re.sub(r'[^0-9A-Za-z._-]', '_', release.version)
    url_name = Path(urllib.parse.urlparse(release.url).path).name
    lower_name = url_name.lower()
    if lower_name.endswith('.tar.gz'):
        suffix = '.tar.gz'
    else:
        suffix = Path(url_name).suffix.lower() if url_name else ''
        if suffix not in ('.exe', '.dmg', '.pkg', '.deb', '.zip'):
            if sys.platform == 'darwin':
                suffix = '.dmg'
            elif sys.platform.startswith('linux'):
                suffix = '.tar.gz'
            else:
                suffix = '.exe'
    if suffix == '.dmg':
        prefix = 'VietDroid-macOS-'
    elif suffix in ('.tar.gz', '.deb'):
        prefix = 'VietDroid-Linux-'
    else:
        prefix = 'VietDroid-Setup-'
    final_path = target_dir / f'{prefix}{safe_ver}{suffix}'
    part_path = target_dir / f'{prefix}{safe_ver}{suffix}.part'

    if final_path.is_file() and _sha256_file(final_path, cancel_event) == release.sha256:
        progress_callback('Bản cập nhật đã sẵn sàng', f'Đã xác thực VietDroid {release.version}.', 1.0)
        return final_path

    progress_callback(f'Đang tải VietDroid {release.version}', 'Đang kết nối máy chủ vietdroid.com…', 0.02)
    request = urllib.request.Request(release.url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(request, timeout=30, context=_ssl_context()) as response:
        total_header = response.headers.get('Content-Length')
        total_size = int(total_header) if total_header and total_header.isdigit() else 0
        downloaded = 0
        started = time.monotonic()
        last_report = 0.0
        digest = hashlib.sha256()
        with part_path.open('wb') as out:
            while True:
                if cancel_event.is_set():
                    raise UpdateCancelled()
                chunk = response.read(128 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                digest.update(chunk)
                downloaded += len(chunk)
                now = time.monotonic()
                if now - last_report >= 0.15:
                    elapsed = max(now - started, 0.05)
                    speed_mb = (downloaded / (1024 * 1024)) / elapsed
                    if total_size > 0:
                        frac = min(downloaded / total_size, 0.98)
                        pct = int(round(frac * 100))
                        detail = (f'{downloaded / (1024 * 1024):.1f} / {total_size / (1024 * 1024):.1f} MB'
                                  f' · {speed_mb:.1f} MB/s')
                        progress_callback(f'Đang tải cập nhật ({pct}%)', detail, frac)
                    else:
                        detail = f'Đã tải {downloaded / (1024 * 1024):.1f} MB · {speed_mb:.1f} MB/s'
                        progress_callback('Đang tải cập nhật', detail, 0.5)
                    last_report = now

    if digest.hexdigest().lower() != release.sha256:
        part_path.unlink(missing_ok=True)
        raise RuntimeError('Tệp cập nhật không khớp mã bảo mật SHA-256. Đã hủy cài đặt để bảo vệ máy.')

    part_path.replace(final_path)
    progress_callback('Đang khởi chạy cài đặt bản mới', f'Đã xác thực chữ ký số & SHA-256 cho VietDroid {release.version}.', 1.0)
    return final_path


def _sha256_file(path, cancel_event):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        while True:
            if cancel_event.is_set():
                raise UpdateCancelled()
            chunk = handle.read(512 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest().lower()
