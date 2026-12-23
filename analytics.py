import json
import os
import platform
import re
import ssl
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
from uuid import uuid4


def _ssl_context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return None


GA_MEASUREMENT_ID = 'G-9WRP6ZZSDX'
GA_API_SECRET = os.environ.get('VIETDROID_GA_API_SECRET', 'zexu3GJ0QfSVTzjQjGN2Ww')
GA_COLLECT_URL = 'https://www.google-analytics.com/mp/collect'
GA_DEBUG_URL = 'https://www.google-analytics.com/debug/mp/collect'


def _platform_info():
    if sys.platform == 'darwin':
        arch = platform.machine().lower()
        if arch in ('arm64', 'aarch64'):
            return 'macos_arm64_app', 'VietDroid-App/1.0 (Macintosh; Apple Silicon Mac OS X)'
        return 'macos_x64_app', 'VietDroid-App/1.0 (Macintosh; Intel Mac OS X)'
    if sys.platform.startswith('linux'):
        return 'linux_x64_app', 'VietDroid-App/1.0 (X11; Linux x86_64)'
    return 'windows_app', 'VietDroid-App/1.0 (Windows NT 10.0; Win64; x64)'


PLATFORM_TAG, USER_AGENT = _platform_info()


class AppAnalytics:
    def __init__(self, data_dir, app_version):
        self.data_dir = Path(data_dir)
        self.app_version = str(app_version)
        self.session_id = int(time.time())
        self.started = time.monotonic()
        self.client_id = self._load_or_create_client_id()

    def _load_or_create_client_id(self):
        id_file = self.data_dir / 'analytics-id.txt'
        try:
            if id_file.is_file():
                saved = id_file.read_text(encoding='utf-8').strip()
                if re.fullmatch(r'[0-9a-f-]{16,64}', saved):
                    return saved
        except OSError:
            pass
        generated = str(uuid4())
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            id_file.write_text(generated, encoding='utf-8')
        except OSError:
            pass
        return generated

    def build_payload(self, event_name, params=None):
        safe_name = re.sub(r'[^a-z0-9_]', '_', str(event_name).lower())[:40]
        elapsed_ms = max(100, min(int((time.monotonic() - self.started) * 1000), 3600000))
        event_params = {
            'session_id': self.session_id,
            'engagement_time_msec': elapsed_ms,
            'platform': PLATFORM_TAG,
            'app_version': self.app_version,
        }
        if isinstance(params, dict):
            for key, value in params.items():
                if value is None:
                    continue
                k = re.sub(r'[^a-z0-9_]', '_', str(key).lower())[:40]
                if isinstance(value, bool):
                    event_params[k] = 1 if value else 0
                elif isinstance(value, (int, float)):
                    event_params[k] = value
                else:
                    event_params[k] = str(value)[:100]
        return {
            'client_id': self.client_id,
            'events': [{'name': safe_name, 'params': event_params}],
        }

    def send_sync(self, event_name, params=None, debug=False, timeout=6):
        if not GA_MEASUREMENT_ID or not GA_API_SECRET:
            return None
        base = GA_DEBUG_URL if debug else GA_COLLECT_URL
        query = urllib.parse.urlencode({
            'measurement_id': GA_MEASUREMENT_ID,
            'api_secret': GA_API_SECRET,
        })
        body = json.dumps(self.build_payload(event_name, params)).encode('utf-8')
        request = urllib.request.Request(
            f'{base}?{query}',
            data=body,
            headers={'Content-Type': 'application/json', 'User-Agent': USER_AGENT},
            method='POST',
        )
        with urllib.request.urlopen(request, timeout=timeout, context=_ssl_context()) as response:
            raw = response.read().decode('utf-8', errors='replace')
            return response.status, raw

    def track(self, event_name, **params):
        def worker():
            try:
                self.send_sync(event_name, params=params, debug=False, timeout=6)
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()
