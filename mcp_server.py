"""
VietDroid Built-in MCP (Model Context Protocol) Server — Zero external dependencies.
Supports BOTH:
  1. stdio transport (`VietDroid.exe --mcp`) for Claude Desktop, Cursor, Antigravity, Codex, Windsurf
  2. Local-only HTTP JSON-RPC (`http://127.0.0.1:<port>/mcp` with Bearer token, OFF by default)

Security boundary:
- Strictly controls Android virtual devices via explicit safe tool list.
- NEVER exposes host OS shell execution or arbitrary host filesystem access.
"""

import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import secrets
import sys
import threading
import xml.etree.ElementTree as ET


MCP_PROTOCOL_VERSION = '2024-11-05'

MCP_TOOLS = [
    {
        'name': 'list_machines',
        'description': 'List all VietDroid Android virtual devices with status, Android version, screen size, tags, and proxy.',
        'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False},
    },
    {
        'name': 'start_machine',
        'description': 'Start a VietDroid Android virtual device by machine name or index.',
        'inputSchema': {
            'type': 'object',
            'properties': {'machine': {'type': 'string', 'description': 'Machine name or numeric index'}},
            'required': ['machine'],
        },
    },
    {
        'name': 'stop_machine',
        'description': 'Stop a running VietDroid Android virtual device.',
        'inputSchema': {
            'type': 'object',
            'properties': {'machine': {'type': 'string', 'description': 'Machine name or numeric index'}},
            'required': ['machine'],
        },
    },
    {
        'name': 'restart_machine',
        'description': 'Restart an Android virtual device.',
        'inputSchema': {
            'type': 'object',
            'properties': {'machine': {'type': 'string', 'description': 'Machine name or numeric index'}},
            'required': ['machine'],
        },
    },
    {
        'name': 'screenshot',
        'description': 'Capture the current screen of a running Android virtual device and return it as a PNG image.',
        'inputSchema': {
            'type': 'object',
            'properties': {'machine': {'type': 'string', 'description': 'Machine name or numeric index'}},
            'required': ['machine'],
        },
    },
    {
        'name': 'get_ui_tree',
        'description': 'Dump the current Android UI accessibility hierarchy (compact clickable/text elements with exact center x, y coordinates).',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'machine': {'type': 'string', 'description': 'Machine name or numeric index'},
                'clickable_only': {'type': 'boolean', 'description': 'Only include clickable or labeled elements (default true)'},
            },
            'required': ['machine'],
        },
    },
    {
        'name': 'tap',
        'description': 'Tap at pixel coordinates (x, y) on a running Android virtual device.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'machine': {'type': 'string'},
                'x': {'type': 'integer'},
                'y': {'type': 'integer'},
            },
            'required': ['machine', 'x', 'y'],
        },
    },
    {
        'name': 'swipe',
        'description': 'Swipe from (x1, y1) to (x2, y2) over duration_ms milliseconds.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'machine': {'type': 'string'},
                'x1': {'type': 'integer'},
                'y1': {'type': 'integer'},
                'x2': {'type': 'integer'},
                'y2': {'type': 'integer'},
                'duration_ms': {'type': 'integer', 'default': 260},
            },
            'required': ['machine', 'x1', 'y1', 'x2', 'y2'],
        },
    },
    {
        'name': 'input_text',
        'description': 'Type text into the currently focused field on the Android virtual device.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'machine': {'type': 'string'},
                'text': {'type': 'string'},
            },
            'required': ['machine', 'text'],
        },
    },
    {
        'name': 'press_key',
        'description': 'Press an Android key: back, home, recents, enter, power, volume_up, volume_down, or numeric Android keycode.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'machine': {'type': 'string'},
                'key': {'type': 'string'},
            },
            'required': ['machine', 'key'],
        },
    },
    {
        'name': 'shake_device',
        'description': 'Start or stop continuous natural shake on a running Android virtual device.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'machine': {'type': 'string'},
                'enabled': {'type': 'boolean'},
            },
            'required': ['machine', 'enabled'],
        },
    },
    {
        'name': 'rotate_screen',
        'description': 'Rotate the Android virtual device screen by 90 degrees.',
        'inputSchema': {
            'type': 'object',
            'properties': {'machine': {'type': 'string'}},
            'required': ['machine'],
        },
    },
    {
        'name': 'list_apps',
        'description': 'List installed third-party Android app package names on the virtual device.',
        'inputSchema': {
            'type': 'object',
            'properties': {'machine': {'type': 'string'}},
            'required': ['machine'],
        },
    },
    {
        'name': 'launch_app',
        'description': 'Launch an installed Android app by package name (e.g. com.android.vending).',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'machine': {'type': 'string'},
                'package': {'type': 'string'},
            },
            'required': ['machine', 'package'],
        },
    },
    {
        'name': 'stop_app',
        'description': 'Force-stop an Android app by package name.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'machine': {'type': 'string'},
                'package': {'type': 'string'},
            },
            'required': ['machine', 'package'],
        },
    },
    {
        'name': 'open_url',
        'description': 'Open an http/https URL in the Android virtual device browser.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'machine': {'type': 'string'},
                'url': {'type': 'string'},
            },
            'required': ['machine', 'url'],
        },
    },
    {
        'name': 'install_apk',
        'description': 'Install a local .apk / .xapk / .apkm / .apks file onto the Android virtual device.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'machine': {'type': 'string'},
                'apk_path': {'type': 'string'},
            },
            'required': ['machine', 'apk_path'],
        },
    },
]

_KEY_MAP = {
    'back': 4,
    'home': 3,
    'recents': 187,
    'enter': 66,
    'power': 26,
    'volume_up': 24,
    'volume_down': 25,
    'tab': 61,
    'delete': 67,
}
_BOUNDS_RE = re.compile(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]')


def parse_ui_xml(xml_text, clickable_only=True, max_items=160):
    """Parse Android uiautomator XML into a compact list of UI nodes with center (cx, cy)."""
    start = xml_text.find('<?xml')
    if start < 0:
        start = xml_text.find('<hierarchy')
    if start < 0:
        return []
    end = xml_text.rfind('</hierarchy>')
    snippet = xml_text[start:end + len('</hierarchy>')] if end > start else xml_text[start:]
    try:
        root = ET.fromstring(snippet)
    except ET.ParseError:
        return []

    nodes = []
    for el in root.iter('node'):
        text = (el.attrib.get('text') or '').strip()
        desc = (el.attrib.get('content-desc') or '').strip()
        res_id = (el.attrib.get('resource-id') or '').strip()
        clickable = el.attrib.get('clickable') == 'true'
        editable = el.attrib.get('class', '').endswith('EditText')
        if clickable_only and not (clickable or editable or text or desc):
            continue
        m = _BOUNDS_RE.match(el.attrib.get('bounds') or '')
        if not m:
            continue
        x1, y1, x2, y2 = (int(v) for v in m.groups())
        if x2 <= x1 or y2 <= y1:
            continue
        item = {
            'cx': (x1 + x2) // 2,
            'cy': (y1 + y2) // 2,
            'bounds': [x1, y1, x2, y2],
        }
        if text:
            item['text'] = text[:120]
        if desc:
            item['desc'] = desc[:120]
        if res_id:
            item['id'] = res_id.split('/')[-1]
        if clickable:
            item['clickable'] = True
        if editable:
            item['editable'] = True
        nodes.append(item)
        if len(nodes) >= max_items:
            break
    return nodes


class McpRequestRouter:
    """Routes MCP JSON-RPC 2.0 requests to a VietDroid backend adapter."""

    def __init__(self, backend, server_version='1.23.12.12.16.20'):
        self.backend = backend
        self.server_version = server_version

    def handle(self, req):
        if not isinstance(req, dict):
            return {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': 'Invalid Request'}}
        req_id = req.get('id')
        method = req.get('method', '')
        params = req.get('params') or {}

        if method == 'notifications/initialized':
            return None
        if method == 'ping':
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {}}
        if method == 'initialize':
            return {
                'jsonrpc': '2.0',
                'id': req_id,
                'result': {
                    'protocolVersion': MCP_PROTOCOL_VERSION,
                    'capabilities': {'tools': {'listChanged': False}},
                    'serverInfo': {'name': 'vietdroid-mcp', 'version': self.server_version},
                },
            }
        if method == 'tools/list':
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {'tools': MCP_TOOLS}}
        if method == 'tools/call':
            name = params.get('name', '')
            args = params.get('arguments') or {}
            try:
                content = self._call_tool(name, args)
                return {'jsonrpc': '2.0', 'id': req_id, 'result': {'content': content, 'isError': False}}
            except Exception as exc:
                return {
                    'jsonrpc': '2.0',
                    'id': req_id,
                    'result': {'content': [{'type': 'text', 'text': f'Error: {exc}'}], 'isError': True},
                }
        return {'jsonrpc': '2.0', 'id': req_id, 'error': {'code': -32601, 'message': f'Method not found: {method}'}}

    def _call_tool(self, name, args):
        b = self.backend
        if name == 'list_machines':
            return [{'type': 'text', 'text': json.dumps(b.mcp_list_machines(), ensure_ascii=False, indent=2)}]
        mref = str(args.get('machine', '')).strip()
        if not mref:
            raise ValueError('Missing required parameter: machine')

        if name == 'start_machine':
            return [{'type': 'text', 'text': b.mcp_start_machine(mref)}]
        if name == 'stop_machine':
            return [{'type': 'text', 'text': b.mcp_stop_machine(mref)}]
        if name == 'restart_machine':
            return [{'type': 'text', 'text': b.mcp_restart_machine(mref)}]
        if name == 'screenshot':
            png_bytes = b.mcp_screenshot_bytes(mref)
            b64 = base64.b64encode(png_bytes).decode('ascii')
            return [
                {'type': 'image', 'data': b64, 'mimeType': 'image/png'},
                {'type': 'text', 'text': f'Captured screenshot ({len(png_bytes)} bytes)'},
            ]
        if name == 'get_ui_tree':
            xml_txt = b.mcp_dump_ui_xml(mref)
            clickable_only = bool(args.get('clickable_only', True))
            nodes = parse_ui_xml(xml_txt, clickable_only=clickable_only)
            return [{'type': 'text', 'text': json.dumps(nodes, ensure_ascii=False)}]
        if name == 'tap':
            return [{'type': 'text', 'text': b.mcp_tap(mref, int(args['x']), int(args['y']))}]
        if name == 'swipe':
            return [{
                'type': 'text',
                'text': b.mcp_swipe(
                    mref, int(args['x1']), int(args['y1']), int(args['x2']), int(args['y2']),
                    int(args.get('duration_ms', 260)),
                ),
            }]
        if name == 'input_text':
            return [{'type': 'text', 'text': b.mcp_input_text(mref, str(args.get('text', '')))}]
        if name == 'press_key':
            raw = str(args.get('key', '')).strip().lower()
            kc = _KEY_MAP.get(raw)
            if kc is None:
                kc = int(raw)
            return [{'type': 'text', 'text': b.mcp_press_key(mref, kc)}]
        if name == 'shake_device':
            return [{'type': 'text', 'text': b.mcp_shake_device(mref, bool(args.get('enabled', True)))}]
        if name == 'rotate_screen':
            return [{'type': 'text', 'text': b.mcp_rotate_screen(mref)}]
        if name == 'list_apps':
            return [{'type': 'text', 'text': json.dumps(b.mcp_list_apps(mref), ensure_ascii=False)}]
        if name == 'launch_app':
            pkg = str(args.get('package', '')).strip()
            if not re.match(r'^[A-Za-z0-9_.-]+$', pkg):
                raise ValueError('Invalid Android package name')
            return [{'type': 'text', 'text': b.mcp_launch_app(mref, pkg)}]
        if name == 'stop_app':
            pkg = str(args.get('package', '')).strip()
            if not re.match(r'^[A-Za-z0-9_.-]+$', pkg):
                raise ValueError('Invalid Android package name')
            return [{'type': 'text', 'text': b.mcp_stop_app(mref, pkg)}]
        if name == 'open_url':
            url = str(args.get('url', '')).strip()
            if not (url.startswith('http://') or url.startswith('https://')):
                raise ValueError('URL must start with http:// or https://')
            return [{'type': 'text', 'text': b.mcp_open_url(mref, url)}]
        if name == 'install_apk':
            return [{'type': 'text', 'text': b.mcp_install_apk(mref, str(args.get('apk_path', '')))}]
        raise ValueError(f'Unknown tool: {name}')


def run_stdio_server(backend, server_version='1.23.12.12.16.20'):
    """Run MCP server over stdin/stdout (newline-delimited JSON-RPC 2.0)."""
    if sys.stdin is None or sys.stdout is None:
        return
    try:
        sys.stdin.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    router = McpRequestRouter(backend, server_version=server_version)
    while True:
        raw_line = sys.stdin.readline()
        if not raw_line:
            break
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            resp = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error'}}
        else:
            resp = router.handle(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + '\n')
            sys.stdout.flush()


class LocalMcpHttpServer:
    """Localhost-only (127.0.0.1) HTTP JSON-RPC MCP server protected by Bearer token."""

    def __init__(self, backend, server_version='1.23.12.12.16.20', port=47890, token=None):
        self.router = McpRequestRouter(backend, server_version=server_version)
        self.port = int(port)
        self.token = token or secrets.token_urlsafe(24)
        self._httpd = None
        self._thread = None
        self.running = False

    def start(self):
        if self.running:
            return self.status()
        router = self.router
        expected_auth = f'Bearer {self.token}'

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def _write_json(self, code, payload):
                raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')
                self.send_response(code)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                if self.path == '/health':
                    self._write_json(200, {'ok': True, 'service': 'vietdroid-mcp'})
                    return
                self._write_json(404, {'error': 'Not found'})

            def do_POST(self):
                if self.path not in ('/mcp', '/'):
                    self._write_json(404, {'error': 'Not found'})
                    return
                auth = self.headers.get('Authorization', '')
                if auth != expected_auth:
                    self._write_json(401, {'error': 'Unauthorized — missing or invalid Bearer token'})
                    return
                try:
                    length = int(self.headers.get('Content-Length', '0'))
                except ValueError:
                    length = 0
                if length <= 0 or length > 4 * 1024 * 1024:
                    self._write_json(400, {'error': 'Invalid Content-Length'})
                    return
                body = self.rfile.read(length)
                try:
                    req = json.loads(body.decode('utf-8'))
                except Exception:
                    self._write_json(400, {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error'}})
                    return
                resp = router.handle(req)
                if resp is None:
                    self.send_response(204)
                    self.end_headers()
                    return
                self._write_json(200, resp)

        self._httpd = ThreadingHTTPServer(('127.0.0.1', self.port), _Handler)
        self.port = int(self._httpd.server_address[1])
        self.running = True
        self._thread = threading.Thread(target=self._httpd.serve_forever, name='vd-mcp-http', daemon=True)
        self._thread.start()
        return self.status()

    def stop(self):
        self.running = False
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None
        return self.status()

    def status(self):
        return {
            'running': self.running,
            'url': f'http://127.0.0.1:{self.port}/mcp',
            'port': self.port,
            'token': self.token,
        }
