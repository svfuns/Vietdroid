import base64
import json
import re
import select
import socket
import socketserver
import ssl
import struct
import threading
import time
import urllib.parse
from typing import NamedTuple, Optional

try:
    import certifi
except Exception:
    certifi = None


PROXY_MODES = {
    'Không dùng': 'none',
    'HTTP': 'http',
    'SOCKS5': 'socks5',
}
PROXY_MODE_LABELS = {value: label for label, value in PROXY_MODES.items()}


class ProxySpec(NamedTuple):
    scheme: str  # 'http' or 'socks5'
    host: str
    port: int
    username: str = ''
    password: str = ''

    def emulator_url(self):
        host_fmt = f'[{self.host}]' if ':' in self.host else self.host
        if self.username:
            user = urllib.parse.quote(self.username, safe='')
            pwd = urllib.parse.quote(self.password, safe='')
            return f'http://{user}:{pwd}@{host_fmt}:{self.port}'
        return f'http://{host_fmt}:{self.port}'

    def redacted_label(self):
        auth = f'{self.username}@' if self.username else ''
        return f'{self.scheme}://{auth}{self.host}:{self.port}'


def _is_valid_port_token(raw: str) -> bool:
    s = (raw or '').strip()
    return s.isdigit() and 1 <= int(s) <= 65535


def _looks_like_host_port(addr: str) -> bool:
    s = (addr or '').strip()
    if s.startswith('[') and ']:' in s:
        host, port_s = s[1:].split(']:', 1)
        return bool(host.strip()) and _is_valid_port_token(port_s)
    if ':' not in s:
        return False
    host, port_s = s.rsplit(':', 1)
    host = host.strip()
    return bool(host) and re.fullmatch(r'[0-9A-Za-z._-]+', host) is not None and _is_valid_port_token(port_s)


def parse_proxy(raw_text, default_scheme='http') -> Optional[ProxySpec]:
    text = (raw_text or '').strip()
    if not text:
        return None
    # Strip accidental zero-width / control whitespace pasted from chat/Excel
    text = re.sub(r'[\r\n\t\u200b\ufeff]+', '', text).strip()
    if not text:
        return None
    scheme = default_scheme if default_scheme in ('http', 'socks5') else 'http'

    if '://' in text:
        parsed = urllib.parse.urlparse(text)
        raw_scheme = (parsed.scheme or '').lower()
        if raw_scheme in ('http', 'https'):
            scheme = 'http'
        elif raw_scheme in ('socks5', 'socks5h', 'socks'):
            scheme = 'socks5'
        else:
            raise ValueError('Chỉ hỗ trợ proxy giao thức HTTP hoặc SOCKS5.')
        host = (parsed.hostname or '').strip()
        port = parsed.port
        username = urllib.parse.unquote(parsed.username or '')
        password = urllib.parse.unquote(parsed.password or '')
    elif text.startswith('[') and ']:' in text:
        # IPv6 literal: [::1]:8080 or [::1]:8080:user:pass
        host_part, rest = text[1:].split(']:', 1)
        host = host_part.strip()
        rparts = rest.split(':', 2)
        port = _parse_port(rparts[0])
        if len(rparts) == 1:
            username, password = '', ''
        elif len(rparts) == 3:
            username, password = rparts[1], rparts[2]
        else:
            raise ValueError('Định dạng proxy IPv6 không hợp lệ. Dùng: [ipv6]:port hoặc [ipv6]:port:user:pass')
    else:
        parts = text.split(':', 3)
        if (
            len(parts) == 4
            and '@' not in parts[0]
            and ('.' in parts[0] or parts[0].strip().lower() == 'localhost')
            and _is_valid_port_token(parts[1])
        ):
            # Standard host:port:user:pass (password may safely contain '@' or ':')
            host, port = parts[0].strip(), _parse_port(parts[1])
            username, password = parts[2], parts[3]
        elif '@' in text and _looks_like_host_port(text.rsplit('@', 1)[1]):
            creds, addr = text.rsplit('@', 1)
            if ':' in creds:
                username, password = creds.split(':', 1)
            else:
                username, password = creds, ''
            host, port = _split_host_port(addr)
        elif len(parts) == 2:
            host, port = parts[0].strip(), _parse_port(parts[1])
            username, password = '', ''
        elif len(parts) == 4 and _is_valid_port_token(parts[3]):
            # Also accept user:pass:host:port format
            username, password = parts[0], parts[1]
            host, port = parts[2].strip(), _parse_port(parts[3])
        else:
            raise ValueError('Định dạng proxy không hợp lệ. Dùng: ip:port hoặc ip:port:user:pass')

    if not host or any(ch.isspace() for ch in host) or not re.fullmatch(r'[0-9A-Za-z._:-]+', host):
        raise ValueError('Địa chỉ máy chủ proxy không hợp lệ.')
    if port is None or not 1 <= port <= 65535:
        raise ValueError('Cổng proxy phải nằm trong khoảng 1–65535.')
    return ProxySpec(scheme, host, port, username, password)


def _parse_port(raw):
    text = raw.strip()
    if not text.isdigit():
        raise ValueError('Cổng proxy phải là số nguyên (1–65535).')
    port = int(text)
    if not 1 <= port <= 65535:
        raise ValueError('Cổng proxy phải nằm trong khoảng 1–65535.')
    return port


def _split_host_port(addr):
    addr = addr.strip()
    if addr.startswith('[') and ']:' in addr:
        host, port_s = addr[1:].split(']:', 1)
        return host.strip(), _parse_port(port_s)
    if ':' not in addr:
        raise ValueError('Thiếu cổng proxy (:port).')
    host, port_s = addr.rsplit(':', 1)
    return host.strip(), _parse_port(port_s)


def _connect_tcp(host: str, port: int, timeout=12) -> socket.socket:
    """Connect TCP preferring IPv4 first to avoid broken-IPv6 timeouts on ISP networks."""
    deadline = time.monotonic() + max(1.0, float(timeout))
    try:
        infos = socket.getaddrinfo(host, port, socket.AF_UNSPEC, socket.SOCK_STREAM)
    except OSError as exc:
        raise OSError(f'Không phân giải được máy chủ proxy "{host}": {exc}') from exc

    # Prefer IPv4 addresses first, then IPv6
    infos.sort(key=lambda item: 0 if item[0] == socket.AF_INET else 1)
    last_err = None
    for family, socktype, proto, _canon, sockaddr in infos:
        remaining = deadline - time.monotonic()
        if remaining <= 0.15:
            break
        s = socket.socket(family, socktype, proto)
        try:
            # Cap single attempt so a dead IPv6/IPv4 candidate still leaves time for fallback
            per_try = remaining if len(infos) == 1 else min(remaining, max(3.0, timeout * 0.6))
            s.settimeout(per_try)
            s.connect(sockaddr)
            try:
                s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError:
                pass
            return s
        except OSError as exc:
            last_err = exc
            s.close()
    if last_err is not None:
        raise last_err
    raise socket.timeout('timed out')


def _recv_exact(sock, length):
    buf = bytearray()
    while len(buf) < length:
        chunk = sock.recv(length - len(buf))
        if not chunk:
            raise ConnectionError('Proxy đã đóng kết nối đột ngột.')
        buf.extend(chunk)
    return bytes(buf)


def _encode_socks5_target(target_host: str, target_port: int) -> bytes:
    """Encode SOCKS5 address using ATYP=1 for IPv4, ATYP=4 for IPv6, ATYP=3 for domain names."""
    clean = target_host.strip('[]')
    try:
        ip4 = socket.inet_pton(socket.AF_INET, clean)
        return b'\x01' + ip4 + struct.pack('!H', target_port)
    except OSError:
        pass
    try:
        ip6 = socket.inet_pton(socket.AF_INET6, clean)
        return b'\x04' + ip6 + struct.pack('!H', target_port)
    except OSError:
        pass
    host_bytes = clean.encode('idna')
    if len(host_bytes) > 255:
        raise RuntimeError('Tên miền đích quá dài.')
    return b'\x03' + bytes([len(host_bytes)]) + host_bytes + struct.pack('!H', target_port)


def open_socks5_tunnel(spec: ProxySpec, target_host: str, target_port: int, timeout=15) -> socket.socket:
    sock = _connect_tcp(spec.host, spec.port, timeout=timeout)
    try:
        sock.settimeout(timeout)
        if spec.username:
            sock.sendall(b'\x05\x02\x00\x02')
        else:
            sock.sendall(b'\x05\x01\x00')
        ver, method = _recv_exact(sock, 2)
        if ver != 5:
            raise RuntimeError('Máy chủ không phải SOCKS5 (hãy thử chuyển sang loại HTTP).')
        if method == 0xFF:
            raise RuntimeError('Proxy SOCKS5 từ chối phương thức xác thực (kiểm tra user/pass).')
        if method == 0x02:
            u = spec.username.encode('utf-8')
            p = spec.password.encode('utf-8')
            if len(u) > 255 or len(p) > 255:
                raise RuntimeError('Tài khoản hoặc mật khẩu proxy quá dài.')
            sock.sendall(bytes([1, len(u)]) + u + bytes([len(p)]) + p)
            auth_ver, auth_status = _recv_exact(sock, 2)
            if auth_ver != 1 or auth_status != 0:
                raise RuntimeError('Sai tài khoản hoặc mật khẩu proxy SOCKS5.')
        elif method != 0x00:
            raise RuntimeError(f'Proxy SOCKS5 yêu cầu phương thức xác thực không hỗ trợ ({method}).')

        req = b'\x05\x01\x00' + _encode_socks5_target(target_host, target_port)
        sock.sendall(req)

        rep_ver, rep_code, _rsv, atyp = _recv_exact(sock, 4)
        if rep_ver != 5 or rep_code != 0:
            raise RuntimeError(f'Proxy SOCKS5 không kết nối được tới {target_host}:{target_port} (mã {rep_code}).')
        if atyp == 1:
            _recv_exact(sock, 4 + 2)
        elif atyp == 3:
            alen = _recv_exact(sock, 1)[0]
            _recv_exact(sock, alen + 2)
        elif atyp == 4:
            _recv_exact(sock, 16 + 2)
        return sock
    except BaseException:
        sock.close()
        raise


def open_http_tunnel(spec: ProxySpec, target_host: str, target_port: int, timeout=15):
    """Open HTTPS/TCP CONNECT tunnel via upstream HTTP proxy; returns (sock, leftover_bytes)."""
    sock = _connect_tcp(spec.host, spec.port, timeout=timeout)
    try:
        sock.settimeout(timeout)
        auth_header = ''
        if spec.username:
            token = base64.b64encode(f'{spec.username}:{spec.password}'.encode('utf-8')).decode('ascii')
            auth_header = f'Proxy-Authorization: Basic {token}\r\n'
        host_fmt = f'[{target_host}]' if ':' in target_host else target_host
        req = (
            f'CONNECT {host_fmt}:{target_port} HTTP/1.1\r\n'
            f'Host: {host_fmt}:{target_port}\r\n'
            f'{auth_header}'
            'Proxy-Connection: keep-alive\r\n\r\n'
        ).encode('latin-1')
        sock.sendall(req)
        resp = bytearray()
        while b'\r\n\r\n' not in resp:
            chunk = sock.recv(4096)
            if not chunk:
                raise ConnectionError('Proxy HTTP đã đóng kết nối khi tạo đường hầm CONNECT.')
            resp.extend(chunk)
            if len(resp) > 32768:
                raise RuntimeError('Phản hồi CONNECT từ proxy HTTP quá lớn.')
        end_idx = resp.index(b'\r\n\r\n') + 4
        head = bytes(resp[:end_idx])
        leftover = bytes(resp[end_idx:])
        status_line = head.split(b'\r\n', 1)[0].decode('latin-1', 'replace')
        parts = status_line.split(' ', 2)
        if len(parts) < 2:
            raise RuntimeError('Máy chủ không phải HTTP proxy hợp lệ (hãy thử chuyển sang SOCKS5).')
        if parts[1] == '407':
            raise RuntimeError('Proxy HTTP báo sai tài khoản hoặc mật khẩu (407).')
        if not parts[1].startswith('2'):
            raise RuntimeError(f'Proxy HTTP từ chối CONNECT ({status_line}).')
        return sock, leftover
    except BaseException:
        sock.close()
        raise


def _relay_bidirectional(client_sock, remote_sock):
    """Full-duplex TCP relay supporting clean TCP half-close (SHUT_WR)."""
    for s in (client_sock, remote_sock):
        try:
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
    active = [client_sock, remote_sock]
    try:
        while active:
            timeout = 120 if len(active) == 2 else 10
            readable, _, errored = select.select(active, (), active, timeout)
            if errored or not readable:
                break
            for src in readable:
                dst = remote_sock if src is client_sock else client_sock
                data = src.recv(32768)
                if not data:
                    active.remove(src)
                    try:
                        dst.shutdown(socket.SHUT_WR)
                    except OSError:
                        pass
                    continue
                dst.sendall(data)
    except OSError:
        pass


class _ProxyBridgeServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, spec: ProxySpec):
        self.spec = spec
        super().__init__(('127.0.0.1', 0), _BridgeHandler)


class _BridgeHandler(socketserver.BaseRequestHandler):
    def handle(self):
        client = self.request
        client.settimeout(20)
        remote = None
        spec = self.server.spec
        try:
            header_buf = bytearray()
            while b'\r\n\r\n' not in header_buf:
                chunk = client.recv(4096)
                if not chunk:
                    return
                header_buf.extend(chunk)
                if len(header_buf) > 65536:
                    return
            head_end = header_buf.index(b'\r\n\r\n') + 4
            head_bytes = bytes(header_buf[:head_end])
            extra_body = bytes(header_buf[head_end:])
            lines = head_bytes.decode('latin-1').split('\r\n')
            if not lines or len(lines[0].split(' ')) < 3:
                return
            method, target, version = lines[0].split(' ', 2)

            if method.upper() == 'CONNECT':
                host, port = _split_host_port(target)
                leftover = b''
                if spec.scheme == 'socks5':
                    remote = open_socks5_tunnel(spec, host, port, timeout=15)
                else:
                    remote, leftover = open_http_tunnel(spec, host, port, timeout=15)
                client.sendall(b'HTTP/1.1 200 Connection Established\r\n\r\n')
                if leftover:
                    client.sendall(leftover)
                if extra_body:
                    remote.sendall(extra_body)
            else:
                parsed = urllib.parse.urlparse(target)
                host = parsed.hostname
                port = parsed.port or (443 if parsed.scheme == 'https' else 80)
                if not host:
                    for hdr in lines[1:]:
                        if hdr.lower().startswith('host:'):
                            host_val = hdr.split(':', 1)[1].strip()
                            if ':' in host_val and not host_val.endswith(']'):
                                host, port = _split_host_port(host_val)
                            else:
                                host = host_val.strip('[]')
                            break
                if not host:
                    return
                path = parsed.path or '/'
                if parsed.query:
                    path += '?' + parsed.query
                if spec.scheme == 'socks5':
                    remote = open_socks5_tunnel(spec, host, port, timeout=15)
                    out_lines = [f'{method} {path} {version}']
                    for hdr in lines[1:]:
                        if not hdr:
                            continue
                        low = hdr.lower()
                        if low.startswith(('proxy-connection:', 'proxy-authorization:', 'connection:')):
                            continue
                        out_lines.append(hdr)
                    out_lines.append('Connection: close')
                else:
                    remote = _connect_tcp(spec.host, spec.port, timeout=15)
                    host_fmt = f'[{host}]' if ':' in host else host
                    abs_target = target if target.startswith(('http://', 'https://')) else f'http://{host_fmt}:{port}{path}'
                    out_lines = [f'{method} {abs_target} {version}']
                    for hdr in lines[1:]:
                        if not hdr:
                            continue
                        low = hdr.lower()
                        if low.startswith(('proxy-connection:', 'proxy-authorization:', 'connection:')):
                            continue
                        out_lines.append(hdr)
                    if spec.username:
                        token = base64.b64encode(f'{spec.username}:{spec.password}'.encode('utf-8')).decode('ascii')
                        out_lines.append(f'Proxy-Authorization: Basic {token}')
                    out_lines.append('Proxy-Connection: close')
                    out_lines.append('Connection: close')
                rebuilt = ('\r\n'.join(out_lines) + '\r\n\r\n').encode('latin-1')
                remote.sendall(rebuilt + extra_body)

            client.settimeout(None)
            remote.settimeout(None)
            _relay_bidirectional(client, remote)
        except Exception:
            try:
                client.sendall(b'HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n')
            except OSError:
                pass
        finally:
            if remote is not None:
                try:
                    remote.close()
                except OSError:
                    pass


class LocalProxyBridge:
    """Local unauthenticated HTTP proxy bridge forwarding to upstream HTTP or SOCKS5 proxy."""

    def __init__(self, spec: ProxySpec):
        self.spec = spec
        self.port = 0
        self._server = None
        self._thread = None

    def start(self) -> str:
        self._server = _ProxyBridgeServer(self.spec)
        self.port = int(self._server.server_address[1])
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return f'http://127.0.0.1:{self.port}'

    @property
    def guest_address(self) -> str:
        return f'10.0.2.2:{self.port}' if self.port else ''

    def stop(self):
        server = self._server
        self._server = None
        self.port = 0
        if server is not None:
            try:
                server.shutdown()
                server.server_close()
            except OSError:
                pass


# Backward-compatible alias
LocalSocksBridge = LocalProxyBridge


def _decode_chunked(buf: bytes) -> Optional[bytes]:
    """Decode HTTP/1.1 chunked body; return None if final 0-chunk has not arrived yet."""
    out = bytearray()
    pos = 0
    n = len(buf)
    while True:
        crlf = buf.find(b'\r\n', pos)
        if crlf == -1:
            return None
        size_token = buf[pos:crlf].split(b';', 1)[0].strip()
        if not size_token:
            return None
        try:
            size = int(size_token, 16)
        except ValueError:
            return None
        pos = crlf + 2
        if size == 0:
            # Expect trailing CRLF (or trailers + CRLF\r\n)
            if pos + 2 <= n and buf[pos:pos + 2] == b'\r\n':
                return bytes(out)
            if b'\r\n\r\n' in buf[pos:]:
                return bytes(out)
            return None
        if pos + size + 2 > n:
            return None
        out.extend(buf[pos:pos + size])
        pos += size + 2


def _read_http_response(sock) -> tuple:
    """Read a complete HTTP/1.1 response without hanging on Keep-Alive sockets."""
    buf = bytearray()
    while b'\r\n\r\n' not in buf:
        part = sock.recv(8192)
        if not part:
            break
        buf.extend(part)
        if len(buf) > 65536:
            raise RuntimeError('Phản hồi HTTP từ proxy quá lớn.')
    sep = buf.find(b'\r\n\r\n')
    if sep == -1:
        raise RuntimeError('Không nhận được phản hồi HTTP hợp lệ từ proxy.')

    head_raw = bytes(buf[:sep]).decode('latin-1', 'replace')
    lines = head_raw.split('\r\n')
    status_line = lines[0]
    headers = {}
    for ln in lines[1:]:
        if ':' in ln:
            k, v = ln.split(':', 1)
            headers[k.strip().lower()] = v.strip()

    body_buf = bytearray(buf[sep + 4:])
    is_chunked = 'chunked' in headers.get('transfer-encoding', '').lower()
    content_length = None
    if not is_chunked and headers.get('content-length', '').isdigit():
        content_length = int(headers['content-length'])

    while True:
        if is_chunked:
            decoded = _decode_chunked(bytes(body_buf))
            if decoded is not None:
                return status_line, decoded.decode('utf-8', 'replace').strip()
        elif content_length is not None:
            if len(body_buf) >= content_length:
                return status_line, bytes(body_buf[:content_length]).decode('utf-8', 'replace').strip()
        else:
            # Fallback if neither Content-Length nor chunked: stop once complete JSON object is present
            text_so_far = bytes(body_buf).decode('utf-8', 'replace').strip()
            if text_so_far.startswith('{') and text_so_far.endswith('}'):
                try:
                    json.loads(text_so_far)
                    return status_line, text_so_far
                except ValueError:
                    pass
        try:
            part = sock.recv(8192)
        except socket.timeout:
            if body_buf:
                return status_line, bytes(body_buf).decode('utf-8', 'replace').strip()
            raise
        if not part:
            break
        body_buf.extend(part)
        if len(body_buf) > 262144:
            break

    if is_chunked:
        decoded = _decode_chunked(bytes(body_buf))
        if decoded is not None:
            return status_line, decoded.decode('utf-8', 'replace').strip()
    return status_line, bytes(body_buf).decode('utf-8', 'replace').strip()


def _ssl_context():
    if certifi is not None:
        try:
            return ssl.create_default_context(cafile=certifi.where())
        except Exception:
            pass
    return ssl.create_default_context()


def _probe_endpoint(spec: ProxySpec, use_https: bool, host: str, path: str, timeout: float):
    port = 443 if use_https else 80
    raw_sock = None
    sock = None
    try:
        if use_https:
            if spec.scheme == 'socks5':
                raw_sock = open_socks5_tunnel(spec, host, port, timeout=timeout)
            else:
                raw_sock, _leftover = open_http_tunnel(spec, host, port, timeout=timeout)
            raw_sock.settimeout(timeout)
            sock = _ssl_context().wrap_socket(raw_sock, server_hostname=host)
            sock.settimeout(timeout)
            req = (
                f'GET {path} HTTP/1.1\r\n'
                f'Host: {host}\r\n'
                'User-Agent: VietDroid-ProxyCheck/1.0\r\n'
                'Accept: application/json\r\n'
                'Connection: close\r\n\r\n'
            ).encode('ascii')
        elif spec.scheme == 'socks5':
            sock = open_socks5_tunnel(spec, host, port, timeout=timeout)
            sock.settimeout(timeout)
            req = (
                f'GET {path} HTTP/1.1\r\n'
                f'Host: {host}\r\n'
                'User-Agent: VietDroid-ProxyCheck/1.0\r\n'
                'Accept: application/json\r\n'
                'Connection: close\r\n\r\n'
            ).encode('ascii')
        else:
            sock = _connect_tcp(spec.host, spec.port, timeout=timeout)
            sock.settimeout(timeout)
            auth_header = ''
            if spec.username:
                token = base64.b64encode(f'{spec.username}:{spec.password}'.encode('utf-8')).decode('ascii')
                auth_header = f'Proxy-Authorization: Basic {token}\r\n'
            req = (
                f'GET http://{host}{path} HTTP/1.1\r\n'
                f'Host: {host}\r\n'
                f'{auth_header}'
                'User-Agent: VietDroid-ProxyCheck/1.0\r\n'
                'Accept: application/json\r\n'
                'Proxy-Connection: close\r\n'
                'Connection: close\r\n\r\n'
            ).encode('ascii')

        sock.sendall(req)
        status_line, body = _read_http_response(sock)
        if ' 407 ' in status_line:
            raise RuntimeError('Proxy báo sai tài khoản hoặc mật khẩu (407).')
        if ' 200 ' not in status_line:
            raise RuntimeError(f'Máy chủ kiểm tra IP trả lỗi ({status_line}).')
        json_start = body.find('{')
        json_end = body.rfind('}')
        if json_start == -1 or json_end == -1:
            raise RuntimeError('Proxy đã kết nối nhưng không đọc được JSON IP đầu ra.')
        return json.loads(body[json_start:json_end + 1])
    finally:
        for s in (sock, raw_sock):
            if s is not None:
                try:
                    s.close()
                except OSError:
                    pass


def _normalize_geo(data: dict, latency_ms: int) -> dict:
    ip = str(data.get('ip') or data.get('query') or '').strip()
    country = str(data.get('country_code') or data.get('countryCode') or data.get('country') or '').strip()
    city = str(data.get('city') or '').strip()
    region = str(data.get('region') or data.get('regionName') or '').strip()

    isp = ''
    conn = data.get('connection')
    if isinstance(conn, dict):
        isp = str(conn.get('isp') or conn.get('org') or '').strip()
    if not isp:
        isp = str(data.get('isp') or data.get('org') or '').strip()

    raw_tz = ''
    tz_val = data.get('timezone')
    if isinstance(tz_val, dict):
        raw_tz = str(tz_val.get('id') or '').strip()
    elif isinstance(tz_val, str):
        raw_tz = tz_val.strip()
    tz = raw_tz if re.fullmatch(r'[A-Za-z0-9_/+.-]{3,64}', raw_tz) else ''

    lat = data.get('latitude') if data.get('latitude') is not None else data.get('lat')
    lon = data.get('longitude') if data.get('longitude') is not None else data.get('lon')
    if (lat is None or lon is None) and isinstance(data.get('loc'), str) and ',' in data['loc']:
        parts = data['loc'].split(',', 1)
        try:
            lat, lon = float(parts[0].strip()), float(parts[1].strip())
        except ValueError:
            lat, lon = None, None
    lat = float(lat) if isinstance(lat, (int, float)) and -90.0 <= float(lat) <= 90.0 else None
    lon = float(lon) if isinstance(lon, (int, float)) and -180.0 <= float(lon) <= 180.0 else None

    if not ip:
        raise RuntimeError('Không đọc được địa chỉ IP đầu ra từ proxy.')
    return {
        'ip': ip,
        'country': country,
        'city': city,
        'region': region,
        'lat': lat,
        'lon': lon,
        'timezone': tz,
        'isp': isp,
        'latency_ms': latency_ms,
    }


def test_proxy(spec: ProxySpec, timeout=12):
    """Test proxy via HTTPS CONNECT (works on proxies blocking port 80) with resilient fallbacks."""
    started = time.monotonic()
    endpoints = (
        (True, 'ipwho.is', '/'),
        (True, 'ipinfo.io', '/json'),
        (False, 'ip-api.com', '/json/?fields=status,query,countryCode,regionName,city,lat,lon,timezone,isp'),
    )
    last_error = None
    per_endpoint_timeout = max(4.0, min(float(timeout), 10.0))
    for use_https, host, path in endpoints:
        try:
            data = _probe_endpoint(spec, use_https, host, path, per_endpoint_timeout)
            latency_ms = max(1, int(round((time.monotonic() - started) * 1000)))
            return _normalize_geo(data, latency_ms)
        except RuntimeError as exc:
            msg = str(exc)
            # Auth errors or wrong protocol are definitive — fail fast with clear message
            if '407' in msg or 'Sai tài khoản' in msg or 'không phải SOCKS5' in msg or 'không phải HTTP' in msg:
                raise
            last_error = exc
        except socket.timeout as exc:
            last_error = exc
        except OSError as exc:
            last_error = exc

    if isinstance(last_error, socket.timeout) or 'timed out' in str(last_error).lower():
        other = 'SOCKS5' if spec.scheme == 'http' else 'HTTP'
        raise RuntimeError(
            f'Hết thời gian chờ (timeout) — kiểm tra proxy còn sống, đã Whitelist IP chưa, hoặc thử đổi sang {other}.'
        )
    raise RuntimeError(str(last_error) if last_error else 'Không kết nối được tới proxy.')
