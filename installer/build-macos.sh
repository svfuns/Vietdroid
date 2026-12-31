#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
BUILD_DIR="${PROJECT_ROOT}/.macos-build"
DIST_DIR="${PROJECT_ROOT}/dist-macos"
PYTHON_BIN="${PYTHON_BIN:-python3}"

VERSION="${1:-}"
if [[ -z "${VERSION}" ]]; then
  VERSION="$("${PYTHON_BIN}" -c "import re, pathlib; m = re.search(r\"APP_VERSION\s*=\s*'([^']+)'\", pathlib.Path('${PROJECT_ROOT}/VietDroid.pyw').read_text(encoding='utf-8')); print(m.group(1))")"
fi

HOST_ARCH="$(uname -m)"
if [[ "${HOST_ARCH}" == "arm64" ]]; then
  ARCH_LABEL="AppleSilicon"
  PLATFORM_KEY="macos_arm64"
  EXPECTED_ABI="arm64-v8a"
  MIN_MACOS="12.0"
else
  ARCH_LABEL="Intel"
  PLATFORM_KEY="macos_x64"
  EXPECTED_ABI="x86_64"
  MIN_MACOS="11.0"
fi

export MACOSX_DEPLOYMENT_TARGET="${MIN_MACOS}"

echo "=== VietDroid macOS Build ==="
echo "Version      : ${VERSION}"
echo "Architecture : ${HOST_ARCH} (${ARCH_LABEL} / ${PLATFORM_KEY})"
echo "Min macOS    : ${MIN_MACOS}"

rm -rf "${BUILD_DIR}"
mkdir -p "${BUILD_DIR}" "${DIST_DIR}"

echo "=== 1. Tao bieu tuong VietDroid.icns ==="
"${PYTHON_BIN}" "${SCRIPT_DIR}/make_macos_icon.py" "${BUILD_DIR}"
ICNS_FILE="${BUILD_DIR}/VietDroid.icns"
ICON_PNG="${BUILD_DIR}/VietDroid-icon.png"

echo "=== 2. Dong goi VietDroid.app bang PyInstaller ==="
cd "${PROJECT_ROOT}"
"${PYTHON_BIN}" -m PyInstaller \
  --noconfirm \
  --clean \
  --onedir \
  --windowed \
  --target-arch "${HOST_ARCH}" \
  --collect-data certifi \
  --hidden-import liquid_glass_ui \
  --hidden-import keymapper \
  --hidden-import i18n \
  --hidden-import multi_sync \
  --hidden-import mcp_server \
  --hidden-import webview.platforms.cocoa \
  --collect-all webview \
  --name VietDroid \
  --icon "${ICNS_FILE}" \
  --osx-bundle-identifier com.vietdroid.app \
  --add-data "${PROJECT_ROOT}/VietDroid.ico:." \
  --add-data "${PROJECT_ROOT}/VietDroid.png:." \
  --add-data "${PROJECT_ROOT}/VietDroid-ui.png:." \
  --add-data "${PROJECT_ROOT}/VietDroid-glow.png:." \
  --add-data "${ICON_PNG}:." \
  --add-data "${PROJECT_ROOT}/README.md:." \
  --add-data "${PROJECT_ROOT}/LICENSE:." \
  --workpath "${BUILD_DIR}/work" \
  --specpath "${BUILD_DIR}" \
  --distpath "${BUILD_DIR}/dist" \
  "${PROJECT_ROOT}/VietDroid.pyw"

APP_BUNDLE="${BUILD_DIR}/dist/VietDroid.app"
PLIST="${APP_BUNDLE}/Contents/Info.plist"

echo "=== 3. Cap nhat Info.plist ==="
/usr/libexec/PlistBuddy -c "Delete :CFBundleShortVersionString" "${PLIST}" >/dev/null 2>&1 || true
/usr/libexec/PlistBuddy -c "Add :CFBundleShortVersionString string ${VERSION}" "${PLIST}"
/usr/libexec/PlistBuddy -c "Delete :CFBundleVersion" "${PLIST}" >/dev/null 2>&1 || true
/usr/libexec/PlistBuddy -c "Add :CFBundleVersion string ${VERSION}" "${PLIST}"
/usr/libexec/PlistBuddy -c "Delete :NSHumanReadableCopyright" "${PLIST}" >/dev/null 2>&1 || true
/usr/libexec/PlistBuddy -c "Add :NSHumanReadableCopyright string © 2026 Vietdroid.com" "${PLIST}"
/usr/libexec/PlistBuddy -c "Delete :LSMinimumSystemVersion" "${PLIST}" >/dev/null 2>&1 || true
/usr/libexec/PlistBuddy -c "Add :LSMinimumSystemVersion string ${MIN_MACOS}" "${PLIST}"
/usr/libexec/PlistBuddy -c "Delete :NSHighResolutionCapable" "${PLIST}" >/dev/null 2>&1 || true
/usr/libexec/PlistBuddy -c "Add :NSHighResolutionCapable bool true" "${PLIST}"

echo "=== 4. Ky Ad-hoc cho VietDroid.app (bat buoc tren Apple Silicon) ==="
codesign --force --deep --sign - "${APP_BUNDLE}"
codesign --verify --deep --strict "${APP_BUNDLE}"

echo "=== 5. Kiem thu chay thu (headless self-test) ==="
SELF_TEST_OUT="$("${APP_BUNDLE}/Contents/MacOS/VietDroid" --self-test)"
echo "SELF_TEST: ${SELF_TEST_OUT}"
"${PYTHON_BIN}" - "${SELF_TEST_OUT}" "${VERSION}" "${EXPECTED_ABI}" <<'PY'
import json, sys
data = json.loads(sys.argv[1])
assert data['version'] == sys.argv[2], f"Version mismatch: {data}"
assert data['abi'] == sys.argv[3], f"ABI mismatch: {data}"
assert data['model_count'] >= 100, f"Model count mismatch: {data}"
assert data['platform'] == 'darwin', f"Platform mismatch: {data}"
print("MACOS_SELF_TEST_PASSED:", data['abi'], data['model_count'], "models")
PY

echo "=== 6. Tao bo cai dat .dmg ==="
DMG_STAGING="${BUILD_DIR}/dmg-staging"
mkdir -p "${DMG_STAGING}"
cp -R "${APP_BUNDLE}" "${DMG_STAGING}/VietDroid.app"
ln -s /Applications "${DMG_STAGING}/Applications"

cat > "${DMG_STAGING}/Huong-dan-mo-lan-dau.txt" <<'TXT'
VIETDROID CHO MACOS - HUONG DAN CAI DAT NHANH
=============================================

1. Keo bieu tuong VietDroid vao thu muc Applications.
2. Lan dau mo app: neu macOS hien thong bao "khong the xac minh nha phat trien":
   - Cach A: Vao Cai dat he thong (System Settings) -> Quyen rieng tu & Bao mat (Privacy & Security) -> keo xuong bam "Van mo" (Open Anyway).
   - Cach B: Mo Terminal va chay 1 dong:
     xattr -cr /Applications/VietDroid.app
3. Sau khi mo VietDroid, ung dung se tu dong tai va cai dat Android 14 & 16 goc tu may chu Google.

Trang chu chinh thuc: https://vietdroid.com
Ban quyen: © 2026 Vietdroid.com
TXT

VERSIONED_DMG="${DIST_DIR}/VietDroid-macOS-${ARCH_LABEL}-${VERSION}.dmg"
LATEST_DMG="${DIST_DIR}/VietDroid-macOS-${ARCH_LABEL}.dmg"
rm -f "${VERSIONED_DMG}" "${LATEST_DMG}"

DMG_OK=0
for attempt in 1 2 3 4 5; do
  sync
  rm -f "${VERSIONED_DMG}"
  if hdiutil create \
    -volname "VietDroid ${ARCH_LABEL}" \
    -srcfolder "${DMG_STAGING}" \
    -fs HFS+ \
    -ov \
    -format UDZO \
    "${VERSIONED_DMG}"; then
    DMG_OK=1
    break
  fi
  echo "hdiutil busy (attempt ${attempt}/5), retrying in 5s..."
  sleep 5
done
if [[ "${DMG_OK}" != "1" ]]; then
  echo "hdiutil create failed after 5 attempts"
  exit 1
fi

cp "${VERSIONED_DMG}" "${LATEST_DMG}"

DMG_SHA256="$(shasum -a 256 "${VERSIONED_DMG}" | awk '{print $1}')"
DMG_SIZE="$(stat -f%z "${VERSIONED_DMG}")"

"${PYTHON_BIN}" - "${DIST_DIR}/release-${PLATFORM_KEY}.json" "${PLATFORM_KEY}" "${VERSION}" "$(basename "${VERSIONED_DMG}")" "${DMG_SHA256}" "${DMG_SIZE}" <<'PY'
import json, pathlib, sys
out_path, platform_key, version, filename, sha256, size_str = sys.argv[1:]
payload = {
    'platform': platform_key,
    'version': version,
    'filename': filename,
    'url': f'https://vietdroid.com/downloads/{filename}',
    'sha256': sha256,
    'size_bytes': int(size_str),
}
pathlib.Path(out_path).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print('METADATA_WRITTEN:', out_path)
PY

echo "=== HOAN TAT ==="
echo "DMG    : ${VERSIONED_DMG}"
echo "SIZE   : ${DMG_SIZE} bytes"
echo "SHA256 : ${DMG_SHA256}"
