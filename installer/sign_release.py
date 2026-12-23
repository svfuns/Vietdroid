import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


DEFAULT_KEY_DIR = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'VietDroid-Signing'
DEFAULT_PRIVATE_KEY = DEFAULT_KEY_DIR / 'ed25519_private.pem'
DEFAULT_PUBLIC_KEY = DEFAULT_KEY_DIR / 'ed25519_public.hex'


def canonical_message(payload):
    version = str(payload['version']).strip()
    url = str(payload['url']).strip()
    sha256 = str(payload['sha256']).strip().lower()
    size_bytes = int(payload['size_bytes'])
    mandatory = 'true' if bool(payload.get('mandatory', False)) else 'false'
    return (
        f'vietdroid-release-v1\n'
        f'version={version}\n'
        f'url={url}\n'
        f'sha256={sha256}\n'
        f'size_bytes={size_bytes}\n'
        f'mandatory={mandatory}\n'
    ).encode('utf-8')


def lock_private_key_permissions(key_path):
    username = os.environ.get('USERNAME')
    if os.name == 'nt' and username:
        subprocess.run(
            ['icacls', str(key_path), '/inheritance:r', '/grant:r', f'{username}:(R,W)'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )


def init_keypair(private_path=DEFAULT_PRIVATE_KEY, public_path=DEFAULT_PUBLIC_KEY):
    private_path = Path(private_path)
    public_path = Path(public_path)
    if private_path.is_file():
        key = serialization.load_pem_private_key(private_path.read_bytes(), password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise ValueError('Tệp khóa hiện có không phải Ed25519.')
    else:
        private_path.parent.mkdir(parents=True, exist_ok=True)
        key = Ed25519PrivateKey.generate()
        pem = key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        private_path.write_bytes(pem)
        lock_private_key_permissions(private_path)

    pub_bytes = key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    pub_hex = pub_bytes.hex()
    public_path.parent.mkdir(parents=True, exist_ok=True)
    public_path.write_text(pub_hex + '\n', encoding='utf-8')
    return private_path, pub_hex


def sign_manifest(manifest_path, private_path=DEFAULT_PRIVATE_KEY):
    private_path = Path(private_path)
    if not private_path.is_file():
        raise FileNotFoundError(
            f'Không tìm thấy khóa bí mật Ed25519 tại {private_path}. '
            'Hãy chạy: python installer/sign_release.py init'
        )
    key = serialization.load_pem_private_key(private_path.read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError('Tệp khóa không phải Ed25519.')

    manifest_path = Path(manifest_path)
    payload = json.loads(manifest_path.read_text(encoding='utf-8'))
    sig_hex = key.sign(canonical_message(payload)).hex()
    payload['signature'] = sig_hex
    platforms = payload.get('platforms')
    if isinstance(platforms, dict):
        for entry in platforms.values():
            if isinstance(entry, dict) and all(k in entry for k in ('version', 'url', 'sha256', 'size_bytes')):
                entry['signature'] = key.sign(canonical_message(entry)).hex()
    manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=4) + '\n', encoding='utf-8')
    return sig_hex


def attach_platform_file(manifest_path, platform_key, file_path, download_url, version=None, mandatory=False,
                         private_path=DEFAULT_PRIVATE_KEY):
    manifest_path = Path(manifest_path)
    file_path = Path(file_path)
    if not file_path.is_file():
        raise FileNotFoundError(f'Không tìm thấy tệp phát hành: {file_path}')
    payload = json.loads(manifest_path.read_text(encoding='utf-8'))
    sha256 = hashlib.sha256(file_path.read_bytes()).hexdigest()
    size_bytes = file_path.stat().st_size
    entry_version = (version or payload.get('version', '')).strip()
    platforms = payload.setdefault('platforms', {})
    platforms[platform_key] = {
        'version': entry_version,
        'url': download_url,
        'sha256': sha256,
        'size_bytes': size_bytes,
        'mandatory': bool(mandatory),
    }
    manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=4) + '\n', encoding='utf-8')
    return sign_manifest(manifest_path, private_path=private_path)


def main():
    if len(sys.argv) < 2:
        print('Usage: sign_release.py init | sign <update.json> [private_key.pem] | '
              'attach <update.json> <platform_key> <file_path> <download_url> [version]')
        sys.exit(2)
    cmd = sys.argv[1]
    if cmd == 'init':
        key_path = Path(sys.argv[2]) if len(sys.argv) >= 3 else DEFAULT_PRIVATE_KEY
        priv, pub_hex = init_keypair(key_path, key_path.with_name('ed25519_public.hex'))
        print(f'PRIVATE_KEY={priv}')
        print(f'PUBLIC_KEY_HEX={pub_hex}')
    elif cmd == 'sign':
        if len(sys.argv) < 3:
            raise SystemExit('Thiếu đường dẫn tới update.json')
        manifest = Path(sys.argv[2])
        key_path = Path(sys.argv[3]) if len(sys.argv) >= 4 else DEFAULT_PRIVATE_KEY
        sig = sign_manifest(manifest, key_path)
        print(f'SIGNED_OK={sig}')
    elif cmd == 'attach':
        if len(sys.argv) < 6:
            raise SystemExit('Usage: sign_release.py attach <update.json> <platform_key> <file_path> <download_url> [version]')
        manifest = Path(sys.argv[2])
        platform_key = sys.argv[3]
        file_path = Path(sys.argv[4])
        download_url = sys.argv[5]
        version = sys.argv[6] if len(sys.argv) >= 7 else None
        sig = attach_platform_file(manifest, platform_key, file_path, download_url, version=version)
        print(f'ATTACHED_AND_SIGNED={platform_key} TOP_SIG={sig[:24]}...')
    else:
        raise SystemExit(f'Lệnh không hợp lệ: {cmd}')


if __name__ == '__main__':
    main()
