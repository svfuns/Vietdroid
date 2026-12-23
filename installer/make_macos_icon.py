#!/usr/bin/env python3
"""Generate macOS VietDroid.icns and VietDroid-icon.png from VietDroid icon assets."""
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    project_root = Path(__file__).resolve().parent.parent
    out_dir = Path(sys.argv[1]) if len(sys.argv) >= 2 else project_root / '.macos-build'
    out_dir.mkdir(parents=True, exist_ok=True)

    candidates = [
        project_root / 'website' / 'assets' / 'icon-512.png',
        project_root / 'website' / 'assets' / 'apple-touch-icon.png',
        project_root / 'VietDroid.ico',
    ]
    source = next((p for p in candidates if p.is_file()), None)
    if source is None:
        raise SystemExit('Khong tim thay tep bieu tuong goc (icon-512.png hoac VietDroid.ico).')

    base_png = out_dir / 'VietDroid-icon.png'
    iconset = out_dir / 'VietDroid.iconset'
    icns_path = out_dir / 'VietDroid.icns'

    if iconset.exists():
        shutil.rmtree(iconset)
    iconset.mkdir(parents=True, exist_ok=True)

    if sys.platform == 'darwin' and shutil.which('sips') and shutil.which('iconutil'):
        subprocess.run(['sips', '-s', 'format', 'png', '-z', '512', '512', str(source), '--out', str(base_png)],
                       check=True, stdout=subprocess.DEVNULL)
        sizes = (
            (16, 'icon_16x16.png'),
            (32, 'icon_16x16@2x.png'),
            (32, 'icon_32x32.png'),
            (64, 'icon_32x32@2x.png'),
            (128, 'icon_128x128.png'),
            (256, 'icon_128x128@2x.png'),
            (256, 'icon_256x256.png'),
            (512, 'icon_256x256@2x.png'),
            (512, 'icon_512x512.png'),
            (1024, 'icon_512x512@2x.png'),
        )
        for px, filename in sizes:
            subprocess.run(
                ['sips', '-s', 'format', 'png', '-z', str(px), str(px), str(base_png), '--out', str(iconset / filename)],
                check=True, stdout=subprocess.DEVNULL,
            )
        subprocess.run(['iconutil', '-c', 'icns', str(iconset), '-o', str(icns_path)], check=True)
        print(f'ICNS_CREATED={icns_path}')
        print(f'ICON_PNG={base_png}')
    else:
        shutil.copy2(source, base_png)
        print(f'ICON_PNG={base_png} (non-macOS: skipped iconutil)')


if __name__ == '__main__':
    main()
