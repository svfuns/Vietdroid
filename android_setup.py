import hashlib
import os
import platform
import shutil
import ssl
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path
from typing import NamedTuple


def _ssl_context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return None


IS_WINDOWS = sys.platform == 'win32'
IS_MACOS = sys.platform == 'darwin'
IS_LINUX = sys.platform.startswith('linux')
HOST_OS = 'macosx' if IS_MACOS else ('linux' if IS_LINUX else 'windows')
HOST_ARCH = 'aarch64' if (IS_MACOS and platform.machine().lower() in ('arm64', 'aarch64')) else 'x64'
ANDROID_ABI = 'arm64-v8a' if HOST_ARCH == 'aarch64' else 'x86_64'
TV_ABI = 'arm64-v8a' if HOST_ARCH == 'aarch64' else 'x86'
EXE_SUFFIX = '.exe' if IS_WINDOWS else ''

REPOSITORY_XML = 'https://dl.google.com/android/repository/repository2-3.xml'
PLAYSTORE_SYSIMG_XML = 'https://dl.google.com/android/repository/sys-img/google_apis_playstore/sys-img2-3.xml'
GOOGLE_APIS_SYSIMG_XML = 'https://dl.google.com/android/repository/sys-img/google_apis/sys-img2-3.xml'
ANDROID_TV_SYSIMG_XML = 'https://dl.google.com/android/repository/sys-img/android-tv/sys-img2-3.xml'
GOOGLE_TV_SYSIMG_XML = 'https://dl.google.com/android/repository/sys-img/google-tv/sys-img2-3.xml'
USER_AGENT = 'VietDroid/1.0'
MIN_FREE_BYTES_FULL = 9 * 1024 * 1024 * 1024  # 9 GiB needed to download + extract Android 14 (~7.3 GB) safely


class SetupCancelled(Exception):
    pass


class PackageSpec(NamedTuple):
    package_id: str
    label: str
    manifest_url: str
    target_rel: str
    check_rel: str
    extra_space_bytes: int


CORE_PACKAGES = (
    PackageSpec(
        'platform-tools',
        'Platform-Tools (ADB)',
        REPOSITORY_XML,
        'platform-tools',
        f'platform-tools/adb{EXE_SUFFIX}',
        40 * 1024 * 1024,
    ),
    PackageSpec(
        'emulator',
        'Android Emulator',
        REPOSITORY_XML,
        'emulator',
        f'emulator/emulator{EXE_SUFFIX}',
        1200 * 1024 * 1024,
    ),
)

PLAYSTORE_IMAGE_PACKAGE = PackageSpec(
    f'system-images;android-34;google_apis_playstore;{ANDROID_ABI}',
    f'Ảnh Android 14 Google Play ({ANDROID_ABI})',
    PLAYSTORE_SYSIMG_XML,
    f'system-images/android-34/google_apis_playstore/{ANDROID_ABI}',
    f'system-images/android-34/google_apis_playstore/{ANDROID_ABI}/system.img',
    4600 * 1024 * 1024,
)

PLAYSTORE_36_IMAGE_PACKAGE = PackageSpec(
    f'system-images;android-36;google_apis_playstore;{ANDROID_ABI}',
    f'Ảnh Android 16 Google Play ({ANDROID_ABI})',
    PLAYSTORE_SYSIMG_XML,
    f'system-images/android-36/google_apis_playstore/{ANDROID_ABI}',
    f'system-images/android-36/google_apis_playstore/{ANDROID_ABI}/system.img',
    5200 * 1024 * 1024,
)

ROOT_IMAGE_PACKAGE = PackageSpec(
    f'system-images;android-34;google_apis;{ANDROID_ABI}',
    f'Ảnh Android 14 Root ({ANDROID_ABI})',
    GOOGLE_APIS_SYSIMG_XML,
    f'system-images/android-34/google_apis/{ANDROID_ABI}',
    f'system-images/android-34/google_apis/{ANDROID_ABI}/system.img',
    4600 * 1024 * 1024,
)

ANDROID_TV_IMAGE_PACKAGE = PackageSpec(
    f'system-images;android-34;android-tv;{TV_ABI}',
    f'Ảnh Android TV 14 ({TV_ABI})',
    ANDROID_TV_SYSIMG_XML,
    f'system-images/android-34/android-tv/{TV_ABI}',
    f'system-images/android-34/android-tv/{TV_ABI}/system.img',
    3600 * 1024 * 1024,
)

GOOGLE_TV_IMAGE_PACKAGE = PackageSpec(
    f'system-images;android-34;google-tv;{TV_ABI}',
    f'Ảnh Google TV 14 ({TV_ABI})',
    GOOGLE_TV_SYSIMG_XML,
    f'system-images/android-34/google-tv/{TV_ABI}',
    f'system-images/android-34/google-tv/{TV_ABI}/system.img',
    3600 * 1024 * 1024,
)

REQUIRED_PACKAGES = (*CORE_PACKAGES, PLAYSTORE_IMAGE_PACKAGE)
PLAYSTORE_36_REQUIRED_PACKAGES = (*CORE_PACKAGES, PLAYSTORE_36_IMAGE_PACKAGE)
ROOT_REQUIRED_PACKAGES = (*CORE_PACKAGES, ROOT_IMAGE_PACKAGE)
ANDROID_TV_REQUIRED_PACKAGES = (*CORE_PACKAGES, ANDROID_TV_IMAGE_PACKAGE)
GOOGLE_TV_REQUIRED_PACKAGES = (*CORE_PACKAGES, GOOGLE_TV_IMAGE_PACKAGE)
IMAGE_MODE_PACKAGES = {
    'playstore': REQUIRED_PACKAGES,
    'playstore_36': PLAYSTORE_36_REQUIRED_PACKAGES,
    'root': ROOT_REQUIRED_PACKAGES,
    'android_tv': ANDROID_TV_REQUIRED_PACKAGES,
    'google_tv': GOOGLE_TV_REQUIRED_PACKAGES,
}
IMAGE_MODE_LABELS = {
    'playstore': 'Android 14',
    'playstore_36': 'Android 16',
    'root': 'Android 14 Root',
    'android_tv': 'Android TV 14',
    'google_tv': 'Google TV 14',
}


class ResolvedPackage(NamedTuple):
    spec: PackageSpec
    version: str
    url: str
    size: int
    sha1: str


def _parse_revision(element):
    if element is None:
        return (0, 0, 0)
    values = []
    for tag in ('major', 'minor', 'micro'):
        text = element.findtext(tag)
        values.append(int(text) if text and text.isdigit() else 0)
    return tuple(values)


def _format_mb(byte_count):
    return f'{byte_count / (1024 * 1024):,.0f}'.replace(',', '.')


def missing_packages(sdk_dir, root_mode=False, image_mode=None):
    root = Path(sdk_dir)
    mode = image_mode or ('root' if root_mode else 'playstore')
    specs = IMAGE_MODE_PACKAGES.get(mode, REQUIRED_PACKAGES)
    return [spec for spec in specs if not (root / spec.check_rel).is_file()]


def is_image_mode_installed(sdk_dir, image_mode='playstore'):
    return not missing_packages(sdk_dir, image_mode=image_mode)


def _is_usable_dir(path):
    try:
        return Path(path).is_dir()
    except OSError:
        return False


def _best_windows_sdk_drive(min_free_bytes=MIN_FREE_BYTES_FULL, exclude_anchor=None):
    """Find the best writable non-system Windows drive (preferring the drive where VietDroid is installed)."""
    if not IS_WINDOWS:
        return None
    excl = (exclude_anchor or '').rstrip('\\/').upper()
    seen = set()
    ordered_anchors = []
    # Prefer the drive where VietDroid itself was installed (e.g. D:\VietDroid -> D:\VietDroid-SDK)
    try:
        app_root = Path(sys.executable).resolve() if getattr(sys, 'frozen', False) else Path(__file__).resolve()
        app_drive = app_root.drive.upper()
        if app_drive and app_drive != 'C:' and app_drive != excl:
            ordered_anchors.append(app_drive + '\\')
            seen.add(app_drive)
    except OSError:
        pass
    # Scan other writable drives sorted by largest free space
    others = []
    for letter in 'DEFGHIJKLMNOPQRSTUVWXYZ':
        drv = f'{letter}:'
        if drv in seen or drv == excl:
            continue
        anchor = Path(drv + '\\')
        if not _is_usable_dir(anchor):
            continue
        try:
            free = shutil.disk_usage(anchor).free
        except OSError:
            continue
        others.append((free, drv + '\\'))
    others.sort(reverse=True)
    ordered_anchors.extend(a for _, a in others)

    for anchor_str in ordered_anchors:
        anchor = Path(anchor_str)
        if not _is_usable_dir(anchor):
            continue
        try:
            if shutil.disk_usage(anchor).free < min_free_bytes:
                continue
        except OSError:
            continue
        candidate = anchor / 'VietDroid-SDK'
        if _can_use_or_create_dir(candidate):
            return candidate
    return None


def _fallback_sdk_dir(min_free_bytes=MIN_FREE_BYTES_FULL, exclude_anchor=None):
    if IS_WINDOWS:
        best = _best_windows_sdk_drive(min_free_bytes=min_free_bytes, exclude_anchor=exclude_anchor)
        if best is not None:
            return best
        return Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'VietDroid' / 'Sdk'
    if IS_MACOS:
        return Path.home() / 'Library' / 'Application Support' / 'VietDroid' / 'Sdk'
    return Path.home() / '.local' / 'share' / 'VietDroid' / 'Sdk'


def _can_use_or_create_dir(path):
    path = Path(path)
    try:
        if path.is_symlink() and not path.is_dir():
            return False
        if path.exists():
            return path.is_dir()
        path.mkdir(parents=True, exist_ok=True)
        probe = path / '.vietdroid_write_test'
        probe.write_bytes(b'ok')
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def _ensure_sdk_dir(path):
    path = Path(path)
    if path.is_symlink() and not _is_usable_dir(path):
        raise OSError(f'Đường dẫn {path} là symlink/junction bị hỏng.')
    if path.exists() and not _is_usable_dir(path):
        raise OSError(f'Đường dẫn {path} đang bị trùng với một tệp tin.')
    try:
        path.mkdir(parents=True, exist_ok=True)
    except FileExistsError as error:
        if not _is_usable_dir(path):
            raise OSError(f'Không tạo được thư mục {path} ({error}).') from error
    probe = path / '.vietdroid_write_test'
    probe.write_bytes(b'ok')
    probe.unlink(missing_ok=True)
    return path


def choose_install_sdk(preferred):
    preferred = Path(preferred)
    # If preferred path is a broken symlink/junction, colliding file, or unusable, fall back safely.
    try:
        exists_or_link = preferred.exists() or preferred.is_symlink()
    except OSError:
        exists_or_link = True
    if exists_or_link and not _is_usable_dir(preferred):
        return _fallback_sdk_dir()

    if ((preferred / 'emulator' / f'emulator{EXE_SUFFIX}').is_file()
            or (preferred / 'platform-tools' / f'adb{EXE_SUFFIX}').is_file()):
        return preferred
    try:
        probe = preferred if preferred.exists() else preferred.anchor
        free = shutil.disk_usage(probe).free
    except OSError:
        free = MIN_FREE_BYTES_FULL
    if free >= MIN_FREE_BYTES_FULL:
        return preferred
    if IS_WINDOWS:
        best = _best_windows_sdk_drive(min_free_bytes=MIN_FREE_BYTES_FULL, exclude_anchor=preferred.anchor)
        if best is not None:
            return best
    return preferred


def resolve_packages(specs, timeout=25, target_os=HOST_OS, target_arch=HOST_ARCH):
    manifests = {}
    for spec in specs:
        if spec.manifest_url not in manifests:
            request = urllib.request.Request(spec.manifest_url, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(request, timeout=timeout, context=_ssl_context()) as response:
                manifests[spec.manifest_url] = ET.fromstring(response.read())

    resolved = []
    for spec in specs:
        root = manifests[spec.manifest_url]
        candidates = []
        for pkg in root.findall('.//remotePackage'):
            if pkg.attrib.get('path') != spec.package_id:
                continue
            channel_el = pkg.find('channelRef')
            channel = channel_el.attrib.get('ref', '') if channel_el is not None else ''
            revision = _parse_revision(pkg.find('revision'))
            for archive in pkg.findall('.//archive'):
                host_os = archive.findtext('host-os')
                if host_os not in (None, target_os):
                    continue
                host_arch = archive.findtext('host-arch')
                if host_arch is not None and host_arch != target_arch:
                    continue
                complete = archive.find('complete')
                if complete is None:
                    continue
                raw_url = complete.findtext('url')
                size_text = complete.findtext('size')
                checksum = (complete.findtext('checksum') or '').strip().lower()
                if not raw_url or not size_text or not size_text.isdigit():
                    continue
                url = urllib.parse.urljoin(spec.manifest_url, raw_url)
                # Prefer channel-0 (Stable), then exact host-arch match, then highest revision.
                arch_match = 1 if host_arch == target_arch else 0
                priority = (1 if channel == 'channel-0' else 0, arch_match, revision)
                version = '.'.join(str(part) for part in revision if part) or str(revision[0])
                candidates.append((priority, ResolvedPackage(spec, version, url, int(size_text), checksum)))
        if not candidates:
            raise RuntimeError(f'Không tìm thấy gói {spec.label} từ máy chủ Google Android SDK.')
        candidates.sort(key=lambda item: item[0], reverse=True)
        resolved.append(candidates[0][1])
    return resolved


def _verify_sha1(path, expected_sha1, cancel_event):
    if not expected_sha1:
        return True
    digest = hashlib.sha1()
    with path.open('rb') as handle:
        while True:
            if cancel_event.is_set():
                raise SetupCancelled()
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest().lower() == expected_sha1


def _download_file(pkg, destination, cancel_event, on_progress):
    destination.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(2):
        existing = destination.stat().st_size if destination.is_file() else 0
        if existing > pkg.size:
            destination.unlink(missing_ok=True)
            existing = 0

        if existing < pkg.size:
            headers = {'User-Agent': USER_AGENT}
            if existing > 0:
                headers['Range'] = f'bytes={existing}-'
            request = urllib.request.Request(pkg.url, headers=headers)
            try:
                response = urllib.request.urlopen(request, timeout=30, context=_ssl_context())
            except urllib.error.HTTPError as error:
                if error.code == 416 and existing > 0:
                    destination.unlink(missing_ok=True)
                    existing = 0
                    request = urllib.request.Request(pkg.url, headers={'User-Agent': USER_AGENT})
                    response = urllib.request.urlopen(request, timeout=30, context=_ssl_context())
                else:
                    raise
            with response:
                status = getattr(response, 'status', 200)
                content_range = response.headers.get('Content-Range', '')
                valid_resume = (
                    status == 206
                    and existing > 0
                    and (not content_range or content_range.lower().startswith(f'bytes {existing}-'))
                )
                mode = 'ab' if valid_resume else 'wb'
                downloaded = existing if mode == 'ab' else 0
                started = time.monotonic()
                session_bytes = 0
                last_report = 0.0
                with destination.open(mode) as out:
                    while True:
                        if cancel_event.is_set():
                            raise SetupCancelled()
                        chunk = response.read(256 * 1024)
                        if not chunk:
                            break
                        out.write(chunk)
                        downloaded += len(chunk)
                        session_bytes += len(chunk)
                        now = time.monotonic()
                        if now - last_report >= 0.2 or downloaded >= pkg.size:
                            elapsed = max(now - started, 0.05)
                            speed_mb = (session_bytes / (1024 * 1024)) / elapsed
                            on_progress(downloaded, pkg.size, speed_mb)
                            last_report = now

        on_progress(pkg.size, pkg.size, None)
        if _verify_sha1(destination, pkg.sha1, cancel_event):
            return
        destination.unlink(missing_ok=True)
        if attempt == 1:
            raise RuntimeError(f'Tệp tải về cho {pkg.spec.label} bị lỗi kiểm tra SHA-1. Hãy thử tải lại.')


def _extract_archive_macos(archive_path, staging_dir, cancel_event, on_progress):
    # Use macOS ditto so Qt frameworks, dylib symlinks, and executable bits are preserved faithfully.
    raw_dir = staging_dir.parent / (staging_dir.name + '.raw')
    if raw_dir.exists():
        shutil.rmtree(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.Popen(
            ['/usr/bin/ditto', '-x', '-k', str(archive_path), str(raw_dir)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        progress = 0.1
        while proc.poll() is None:
            if cancel_event.is_set():
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                raise SetupCancelled()
            progress = min(progress + 0.04, 0.92)
            on_progress(progress)
            time.sleep(0.2)
        if proc.returncode != 0:
            err = proc.stderr.read().decode('utf-8', 'replace').strip() if proc.stderr else ''
            raise RuntimeError(f'Không thể giải nén gói SDK trên macOS ({err or proc.returncode}).')
        entries = [item for item in raw_dir.iterdir() if item.name != '__MACOSX']
        if len(entries) == 1 and entries[0].is_dir():
            if staging_dir.exists():
                shutil.rmtree(staging_dir)
            entries[0].replace(staging_dir)
        else:
            if staging_dir.exists():
                shutil.rmtree(staging_dir)
            raw_dir.replace(staging_dir)
            raw_dir = None
        on_progress(1.0)
    finally:
        if raw_dir is not None and raw_dir.exists():
            shutil.rmtree(raw_dir, ignore_errors=True)


def _extract_archive(archive_path, target_dir, cancel_event, on_progress):
    staging_dir = target_dir.parent / (target_dir.name + '.staging')
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)
    staging_root = staging_dir.resolve()
    try:
        extracted_ok = False
        if IS_MACOS and Path('/usr/bin/ditto').is_file():
            try:
                _extract_archive_macos(archive_path, staging_dir, cancel_event, on_progress)
                extracted_ok = True
            except RuntimeError:
                shutil.rmtree(staging_dir, ignore_errors=True)
                staging_dir.mkdir(parents=True, exist_ok=True)
        if not extracted_ok:
            with zipfile.ZipFile(archive_path, 'r') as zf:
                infos = zf.infolist()
                non_empty = [info.filename.replace('\\', '/').lstrip('/') for info in infos if info.filename.strip('/')]
                top_parts = {name.split('/', 1)[0] for name in non_empty if '/' in name}
                strip_prefix = (next(iter(top_parts)) + '/') if len(top_parts) == 1 and all(
                    name == next(iter(top_parts)) or name.startswith(next(iter(top_parts)) + '/')
                    for name in non_empty
                ) else ''

                total_bytes = sum(max(info.file_size, 0) for info in infos) or 1
                extracted_bytes = 0
                last_report = 0.0

                for info in infos:
                    if cancel_event.is_set():
                        raise SetupCancelled()
                    rel = info.filename.replace('\\', '/').lstrip('/')
                    if strip_prefix:
                        if rel == strip_prefix.rstrip('/'):
                            continue
                        if rel.startswith(strip_prefix):
                            rel = rel[len(strip_prefix):]
                    if not rel:
                        continue
                    out_path = (staging_dir / rel).resolve()
                    if out_path != staging_root and staging_root not in out_path.parents:
                        raise RuntimeError('Gói tải về chứa đường dẫn không hợp lệ.')
                    if info.is_dir():
                        out_path.mkdir(parents=True, exist_ok=True)
                        continue
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    mode = info.external_attr >> 16
                    if not IS_WINDOWS and stat.S_ISLNK(mode):
                        link_target = zf.read(info).decode('utf-8')
                        if out_path.is_symlink() or out_path.exists():
                            out_path.unlink()
                        os.symlink(link_target, out_path)
                        extracted_bytes += max(info.file_size, 0)
                        continue
                    with zf.open(info, 'r') as src, out_path.open('wb') as dst:
                        while True:
                            if cancel_event.is_set():
                                raise SetupCancelled()
                            buf = src.read(512 * 1024)
                            if not buf:
                                break
                            dst.write(buf)
                            extracted_bytes += len(buf)
                            now = time.monotonic()
                            if now - last_report >= 0.2:
                                on_progress(min(extracted_bytes / total_bytes, 1.0))
                                last_report = now
                    if not IS_WINDOWS and mode:
                        os.chmod(out_path, stat.S_IMODE(mode))
                on_progress(1.0)

        if target_dir.exists():
            backup = target_dir.parent / (target_dir.name + '.old')
            if backup.exists():
                shutil.rmtree(backup)
            target_dir.replace(backup)
            try:
                staging_dir.replace(target_dir)
            except BaseException:
                backup.replace(target_dir)
                raise
            shutil.rmtree(backup, ignore_errors=True)
        else:
            target_dir.parent.mkdir(parents=True, exist_ok=True)
            staging_dir.replace(target_dir)
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise


def install_android_sdk(sdk_dir, cancel_event, progress_callback, root_mode=False, image_mode=None):
    mode = image_mode or ('root' if root_mode else 'playstore')
    mode_label = IMAGE_MODE_LABELS.get(mode, 'Android 14')
    sdk_dir = choose_install_sdk(sdk_dir)
    needed = missing_packages(sdk_dir, root_mode=root_mode, image_mode=mode)
    if not needed:
        _ensure_sdk_dir(sdk_dir / 'platforms')
        progress_callback(f'{mode_label} đã sẵn sàng', 'Đã có đủ Android Emulator, Platform-Tools và ảnh hệ điều hành.', 1.0)
        return sdk_dir

    progress_callback(f'Đang kiểm tra gói {mode_label}',
                      'Đang kết nối máy chủ Google Android SDK…', 0.02)
    resolved = resolve_packages(needed)

    # Ensure target SDK dir is usable (handles WinError 183 / broken junctions / read-only drives).
    try:
        sdk_dir = _ensure_sdk_dir(sdk_dir)
    except OSError:
        fallback = _fallback_sdk_dir()
        if fallback == sdk_dir:
            raise
        sdk_dir = _ensure_sdk_dir(fallback)

    needed_space = sum(pkg.size + pkg.spec.extra_space_bytes for pkg in resolved)
    downloads_dir = sdk_dir / '.vietdroid-downloads'
    existing_parts = sum(
        (downloads_dir / (Path(urllib.parse.urlparse(pkg.url).path).name + '.part')).stat().st_size
        for pkg in resolved
        if (downloads_dir / (Path(urllib.parse.urlparse(pkg.url).path).name + '.part')).is_file()
    )
    required_free = max(needed_space - existing_parts, 512 * 1024 * 1024)
    free_bytes = shutil.disk_usage(sdk_dir).free
    if free_bytes < required_free:
        # If this is a fresh SDK install on Windows and current drive lacks space, automatically switch
        # to the best writable alternate drive (e.g. D:\VietDroid-SDK or E:\VietDroid-SDK).
        has_core = (
            (sdk_dir / 'emulator' / f'emulator{EXE_SUFFIX}').is_file()
            or (sdk_dir / 'platform-tools' / f'adb{EXE_SUFFIX}').is_file()
        )
        switched = None
        if IS_WINDOWS and not has_core:
            alt = _best_windows_sdk_drive(min_free_bytes=required_free, exclude_anchor=sdk_dir.anchor)
            if alt is not None:
                try:
                    switched = _ensure_sdk_dir(alt)
                except OSError:
                    switched = None
        if switched is not None:
            sdk_dir = switched
            downloads_dir = sdk_dir / '.vietdroid-downloads'
            free_bytes = shutil.disk_usage(sdk_dir).free
        else:
            need_gb = required_free / (1024 ** 3)
            free_gb = free_bytes / (1024 ** 3)
            raise RuntimeError(
                f'Ổ {sdk_dir.anchor} còn trống {free_gb:.1f} GB, cần khoảng {need_gb:.1f} GB để tải và cài {mode_label}. '
                'Hãy bấm nút SDK trên thanh trên cùng để chọn ổ đĩa khác còn trống nhiều hơn (vd: D:\\VietDroid-SDK).'
            )

    total_weight = sum(pkg.size for pkg in resolved) or 1
    completed_weight = 0

    for pkg in resolved:
        if cancel_event.is_set():
            raise SetupCancelled()
        filename = Path(urllib.parse.urlparse(pkg.url).path).name
        part_path = downloads_dir / (filename + '.part')
        pkg_share = pkg.size / total_weight
        pkg_base = 0.03 + 0.96 * (completed_weight / total_weight)
        target_dir = sdk_dir / pkg.spec.target_rel

        def report_download(done, size, speed_mb):
            pkg_frac = min(done / max(size, 1), 1.0)
            overall = min(pkg_base + 0.96 * pkg_share * 0.75 * pkg_frac, 0.99)
            pct = int(round(overall * 100))
            if speed_mb is None:
                detail = f'Đang kiểm tra toàn vẹn {pkg.spec.label} ({_format_mb(size)} MB)…'
            else:
                detail = f'{pkg.spec.label}: {_format_mb(done)} / {_format_mb(size)} MB · {speed_mb:.1f} MB/s'
            progress_callback(f'Đang tải {mode_label} ({pct}%)', detail, overall)

        def report_extract(extract_fraction):
            overall = min(pkg_base + 0.96 * pkg_share * (0.75 + 0.25 * extract_fraction), 0.99)
            pct = int(round(overall * 100))
            detail = f'Đang giải nén {pkg.spec.label} ({int(round(extract_fraction * 100))}%)…'
            progress_callback(f'Đang cài {mode_label} ({pct}%)', detail, overall)

        for extract_attempt in range(2):
            _download_file(pkg, part_path, cancel_event, report_download)
            try:
                _extract_archive(part_path, target_dir, cancel_event, report_extract)
                break
            except (zipfile.BadZipFile, zlib.error, EOFError) as corrupt_err:
                part_path.unlink(missing_ok=True)
                if extract_attempt == 0:
                    progress_callback(
                        f'Đang tải lại gói {mode_label}',
                        f'Phát hiện tệp tải về bị lỗi CRC ({pkg.spec.label}), đang tự tải lại sạch…',
                        pkg_base,
                    )
                    continue
                raise RuntimeError(
                    f'Tệp {pkg.spec.label} bị hỏng khi giải nén ({corrupt_err}). '
                    'Đã xóa bản tải lỗi — hãy thử tắt tạm phần mềm diệt virus hoặc đổi mạng rồi bấm cài lại.'
                ) from corrupt_err

        part_path.unlink(missing_ok=True)
        completed_weight += pkg.size

    (sdk_dir / 'platforms').mkdir(parents=True, exist_ok=True)
    if downloads_dir.is_dir():
        try:
            downloads_dir.rmdir()
        except OSError:
            pass
    progress_callback(f'{mode_label} đã sẵn sàng', f'Đã cài xong Android Emulator, Platform-Tools và ảnh {mode_label}.', 1.0)
    return sdk_dir
