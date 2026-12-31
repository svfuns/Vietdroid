# VietDroid — Giả lập Android 14 & 16 gọn nhẹ (FREE FOREVER)

VietDroid là trình quản lý máy ảo **Android 14 (API 34) & Android 16 (API 36)** có sẵn **CH Play** dành cho **Windows 10/11 (64-bit)**, **macOS (Apple Silicon M1–M4 & Intel)** và **Linux (x86_64)** — **miễn phí trọn đời (FREE FOREVER)**, không quảng cáo, mã nguồn mở theo giấy phép **GNU GPL v3.0**.

- Trang chủ: https://vietdroid.com
- Trung tâm tải xuống: https://vietdroid.com/download/
- Trung tâm vá lỗi (Windows · macOS · Linux · Android): https://vietdroid.com/va-loi/
- Fanpage Facebook: https://www.facebook.com/vietdroidcom/
- Giấy phép: **GNU General Public License v3.0** (`LICENSE`)

---

## Giao diện Liquid Glass (v1.23.12.12.16.20)

![VietDroid Liquid Glass — Danh sách máy ảo & Cấu hình trực tiếp](docs/vietdroid-liquid-glass.png)

![VietDroid Liquid Glass — Tạo máy ảo mới (Android 14/16 · 100 Điện thoại, 12 Tablet, 6 Android TV, 4 Google TV)](docs/vietdroid-create-machine.png)

---

## Tính năng nổi bật (v1.23.12.12.16.20)

- **Tối ưu hiệu năng & chống lag toàn diện (Mới ở v20):** Loại bỏ bão gọi ADB/dumpsys nền (giảm >90 lệnh/phút khi không bật keymap), đồng bộ Clipboard 2 chiều nhẹ không khóa, nâng chế độ **Mượt** lên **60 Hz & 4 GB RAM** (trên PC ≥ 12 GB RAM), tự ưu tiên CPU cho cửa sổ máy ảo đang mở (`AboveNormal`), khởi động hàng loạt giãn cách theo RAM/Commit thực tế, cảnh báo khi GPU tự tụt về CPU SwiftShader và trì hoãn tác vụ nền sau khởi động.
- **Đa ngôn ngữ bản địa (10 ngôn ngữ):** Hỗ trợ đầy đủ **Tiếng Việt, English, Bahasa Indonesia, Português (BR), Español, ภาษาไทย, Русский, 简体中文, 日本語, 한국어** cho toàn bộ giao diện, tooltip khi rê chuột và thanh điều khiển nổi `VD`.
- **Toàn màn hình chuẩn rạp phim (Cinema Fullscreen · `Alt+Enter` / `F12`):** Tự phóng đúng tỷ lệ (tràn kín chiều ngang khi xoay ngang/chơi game/TV, căn giữa dọc với nền đen khi màn dọc), tự thích nghi khi xoay màn hình và có nút thoát nổi `✕ Thoát Full (F12)` ở góc phải trên.
- **Tích hợp sẵn Micro PC + Camera/OBS + Clipboard 2 chiều:** Tự động nhận Webcam PC / OBS Virtual Camera trên Emulator 36–37, tự bật thu âm Micro PC (`-allow-host-audio` + `hostmicon`) và đồng bộ copy/paste 2 chiều mượt mà không cần cấu hình rườm rà.
- **Xóa app & giải phóng dung lượng ngay trong giao diện + Đa tác vụ nâng cao:** Xem danh sách app đã cài, gỡ app + thu gọn đĩa ảo `.qcow2` hoàn toàn chạy ngầm; hiển thị đúng dung lượng bộ nhớ trong thực tế của đĩa ảo; tích hợp **Đồng bộ nhiều máy (Multi-Sync)**, **Ghi/Phát Macro** và **MCP Server** phân quyền bật/tắt riêng từng máy cho AI (Claude, Cursor, Antigravity, Codex).
- **Cập nhật 1 chạm chuẩn `.deb` trên Linux:** Tự động ưu tiên tải & cài gói `.deb` cho máy Ubuntu/Debian/Mint cài qua `.deb` thay vì tải `.tar.gz`.

- **Hỗ trợ song song Android 14 (API 34) & Android 16 (API 36):** Chọn phiên bản Android ngay khi tạo máy mới; giả lập đầy đủ thông số thiết bị (`model`, `brand`, `manufacturer`, `fingerprint`, `serial`, IMEI) tách biệt từng máy ảo trên cả Android 14 và Android 16.
- **Giao diện Liquid Glass hiện đại (bố cục ngăn 1/4 – 3/4):** Danh sách máy ảo toàn chiều rộng với nút **▶ / ■** khởi động nhanh ngay từng dòng; bấm mở ngăn điều khiển với cột trái 1/4 chứa **Điều khiển nhanh** + **Thao tác máy ảo** và khung phải 3/4 hiển thị **Hộp trạng thái**, **Hiệu năng & Đồ họa** cùng **Tiện ích & Proxy riêng** rõ ràng, không bị che khuất; tự động chuyển giao diện dự phòng nếu Edge WebView2 gặp lỗi màn hình xanh đen *(hỗ trợ cờ `--legacy-ui`)*.
- **Thanh Điều khiển nhanh Dark Liquid Glass nổi bên trái máy ảo (Windows):** Khử răng cưa 4× siêu nét, căn đối xứng bên cạnh từng cửa sổ máy ảo Điện thoại/Tablet với đầy đủ nút thao tác 1 chạm:
  - **📳 Lắc điện thoại liên tục ngẫu nhiên:** Mô phỏng lực lắc 3 trục tự nhiên (gia tốc kế + con quay hồi chuyển) không gây xoay màn hình — bấm bật để lắc liên tục (hỗ trợ lắc xu Shopee / ứng dụng cảm biến), bấm lại để tắt và tự khôi phục cảm biến.
  - **📌 Ghim nổi On-Top:** Giữ cửa sổ máy ảo (kèm thanh công cụ) luôn nổi trên các ứng dụng khác.
  - **⌨ Cài phím, 🧹 Dọn RAM, 🌙 Treo Eco, 📷 Chụp ảnh, 📁 Thư mục ảnh, ↻ Xoay màn hình, ◁ Back, ○ Home, □ Đa nhiệm.**
- **Đầy đủ 4 nền tảng:** Windows 10/11 (64-bit, đóng gói `--onedir` mở nhanh), macOS Apple Silicon (M1–M4 native ARM64), macOS Intel (x86_64) và Linux x64 (`.deb` / `.tar.gz`).
- **122 dòng thiết bị Android thật:** **100 Điện thoại** + **12 Tablet** (giao diện máy tính bảng ngang, 0 MB tải thêm) + **6 Android TV** + **4 Google TV** (hỗ trợ điều khiển D-Pad).
- **5 chế độ Hiệu năng & 5 chế độ Đồ họa chuẩn hóa:**
  - **Hiệu năng:** **Siêu nhẹ** (2C · 2 GB), **Treo nhiều máy** (20 FPS · 3 GB RAM · giảm ~67% CPU khi cày nhiều acc), **Mượt** (4C · 3–4 GB · 60 Hz), **Chơi game** (6C · 4 GB · 60 Hz), **Tối đa** (tối ưu tới 8 vCPU · 120 Hz).
  - **Đồ họa:** **Tự động**, **GPU của máy (OpenGL ổn định)** (tự ưu tiên card rời NVIDIA/AMD trên laptop 2 GPU), **GPU hiệu năng cao (Vulkan đa luồng)**, **Tương thích (SwANGLE)** và **Kết xuất bằng CPU** (tự fallback khi driver GPU lỗi).
- **🎮 Cài phím chơi game trực tiếp trên màn hình (Windows · Không cần Root):** Bấm **`⌨ Cài phím`** (hoặc phím tắt **`F11`**) để kéo thả vòng di chuyển **WASD** và nút **Chạm / Vuốt** vào đúng vị trí skill; có sẵn mẫu nhanh **MOBA / FPS / RPG**, tự lưu & tự kích hoạt theo từng tên gói game (`F1` tạm dừng khi gõ chat, `F2` ẩn/hiện ký hiệu phím, `Esc` hoặc `✕ Tắt phím` để đóng gọn).
- **⚡ Chống lag treo game dài giờ:** Hiển thị RAM thực tế (`RAM X.X GB`) trên từng máy đang chạy, nút **`🧹 Dọn RAM`** xả cache nền không tắt game và chế độ **`🌙 Treo game (Eco)`** giảm sáng + tự động dọn RAM mỗi 30 phút.
- **🌐 Proxy riêng từng máy chống rò rỉ toàn diện:** Hỗ trợ **HTTP / HTTPS** và **SOCKS5** (nhận `ip:port:user:pass`, `user:pass:ip:port`, `user:pass@ip:port`, mật khẩu có `@`) chạy qua cầu nối nội bộ `LocalProxyBridge` — tự bật Global Proxy chặn rò rỉ Chrome QUIC/UDP, tự động đồng bộ **Múi giờ (`-timezone`) & tọa độ GPS (`geo fix`)** đúng quốc gia/thành phố của IP Proxy, kèm nút **Test IP**.
- **📦 Sao lưu & Khôi phục máy ảo 1 bấm (`.vdbak`):** Xuất toàn bộ máy ảo (app, tài khoản, dữ liệu, Proxy, phiên bản Android & IMEI/Serial) thành 1 tệp `.vdbak`; bấm **`📥 Nhập máy`** để khôi phục nguyên vẹn sau khi cài lại máy hoặc chuyển máy tính khác.
- **↓ Cài đặt ứng dụng đa định dạng:** Hỗ trợ cài trực tiếp **`.apk`**, **`.xapk`**, **`.apkm`**, **`.apks`** (Split APK + tự động chép `.obb`).
- **Ổ cứng máy ảo độc lập (`8 / 16 / 32 / 64 GB`) & Thu gọn dung lượng 1 chạm:** Tách riêng bộ nhớ trong khỏi RAM; bấm **🗜 Thu gọn dung lượng (`qemu-img`)** để trả dung lượng app đã gỡ về ổ cứng mà giữ nguyên 100% dữ liệu còn lại; tự ưu tiên đặt SDK ở ổ D/E khi cài ngoài ổ C hoặc ổ C thiếu dung lượng.
- **⚡ Tự bật ảo hóa 1 chạm trên Windows:** Khi máy thiếu ảo hóa phần cứng, bấm **`⚡ Bật ảo hóa tự động`** để tự bật Windows Hypervisor Platform (DISM) và tự động dự phòng cài driver **Google AEHD v2.2** chính chủ cho máy Windows Ghost/Lite, kèm liên kết bấm thẳng tới [Trung tâm vá lỗi](https://vietdroid.com/va-loi/).
- **Tương thích song song giả lập khác & cập nhật an toàn Ed25519:** Tự nhảy cổng trống để chạy song song với MuMu / LDPlayer / BlueStacks; tự tải Android 14/16 chính chủ và tự cập nhật xác thực chữ ký số **Ed25519**.

---

## 1. Cài đặt lần đầu

### Windows 10 / 11 (64-bit)
1. Tải bộ cài chính thức từ **https://vietdroid.com/download/** và chạy tệp `VietDroid-Setup-*.exe`.
2. Nếu Windows hiện bảng bảo vệ SmartScreen ở lần chạy đầu, bấm **More info** → **Run anyway**.
3. Sau khi cài xong, VietDroid tự mở và tải hệ điều hành Android chính chủ (~2 GB). Nếu cài sang ổ D/E hoặc ổ C ít chỗ trống, VietDroid tự ưu tiên lưu SDK sang ổ trống lớn hơn.

### macOS (Apple Silicon M1–M4 & Intel)
1. Tải đúng bản cho máy tại **https://vietdroid.com/download/**:
   - **Chip M1 / M2 / M3 / M4:** `VietDroid-macOS-AppleSilicon-*.dmg` (macOS 12 trở lên, native ARM64)
   - **Chip Intel:** `VietDroid-macOS-Intel-*.dmg` (macOS 11 Big Sur trở lên, x86_64)
2. Mở tệp `.dmg` và kéo **VietDroid** vào thư mục **Applications**.
3. Lần đầu mở, nếu macOS cảnh báo chưa xác minh nhà phát triển, chạy 1 dòng trong Terminal:
   ```bash
   xattr -cr /Applications/VietDroid.app
   ```

### Linux (x86_64)
- **Ubuntu / Debian / Linux Mint:**
  ```bash
  sudo apt install ./VietDroid-Linux-x64-*.deb
  ```
- **Fedora / Arch / distro khác:** Giải nén tệp `VietDroid-Linux-x64-*.tar.gz` rồi chạy `./install.sh`.
- **Bật tăng tốc phần cứng KVM (chạy 1 lần rồi đăng nhập lại):**
  ```bash
  sudo usermod -aG kvm $USER
  ```

---

## 2. Sử dụng nhanh

- **Tạo máy mới:** Bấm **+ Tạo máy mới** → chọn trong **122 mẫu Điện thoại / Tablet / Android TV / Google TV** → chọn **Phiên bản Android (Android 14 hoặc Android 16)**, ổ cứng, hiệu năng, đồ họa, nơi lưu → **✓ Tạo máy ngay**.
- **Khởi động & Điều khiển nhanh:** Bấm **▶** để chạy; trên Windows, thanh **Điều khiển nhanh Dark Liquid Glass** tự hiện gọn bên trái cửa sổ máy ảo để bấm **Lắc liên tục**, **Ghim On-Top**, **Cài phím**, **Dọn RAM**, **Treo Eco**, **Chụp ảnh** hoặc điều hướng ngay lập tức.
- **Cài phím chơi game (Windows):** Mở game → bấm **`⌨ Cài phím`** (hoặc `F11`) → kéo thả WASD / Skill → **✓ Lưu & Chơi**. Nhấn `F1` khi cần chat, `F2` để ẩn/hiện phím mờ, `Esc` hoặc `✕ Tắt phím` để tắt.
- **Sao lưu & chuyển máy:** Dừng máy ảo → bấm **`📦 Sao lưu`** để xuất file `.vdbak`. Trên máy mới (hoặc sau khi cài lại Win), bấm **`📥 Nhập máy`** chọn file `.vdbak` để khôi phục nguyên vẹn.
- **Cập nhật & Gỡ cài đặt:** Dữ liệu máy ảo được lưu riêng biệt nên luôn được giữ nguyên 100% khi cập nhật hoặc gỡ ứng dụng.

---

## 3. Xử lý các lỗi thường gặp

Xem đầy đủ hướng dẫn sửa lỗi có ô tìm kiếm theo từng hệ điều hành tại **[Trung tâm vá lỗi VietDroid (vietdroid.com/va-loi/)](https://vietdroid.com/va-loi/)**:

- **Thiếu tăng tốc ảo hóa (Windows):** Bấm ngay nút **`⚡ Bật ảo hóa tự động`** trên thanh cảnh báo trong VietDroid (tự chạy DISM bật WHPX hoặc tự dự phòng cài driver **Google AEHD v2.2** cho Windows Ghost/Lite), bật Intel VT-x / AMD-V trong BIOS rồi khởi động lại máy.
- **Thiếu KVM (Linux):** Chạy `sudo usermod -aG kvm $USER` và đăng nhập lại.
- **Treo nhiều acc / chơi game lag:** Dùng chế độ **Treo nhiều máy (20 FPS · 3 GB)** kết hợp **`🌙 Treo game (Eco)`** khi cày nhiều máy; hoặc chuyển **Đồ họa** sang **GPU của máy (OpenGL ổn định)** / **GPU hiệu năng cao (Vulkan)** cho máy có card rời NVIDIA/AMD.
- **CH Play tự thoát / Màn hình đen:** Dừng máy → đổi **Đồ họa** sang **`Tương thích (SwANGLE)`** hoặc **`Kết xuất bằng CPU`** → Khởi động lại.
- **Dùng Proxy US mà Google nhớ vị trí cũ:** VietDroid tự chặn rò rỉ QUIC + đồng bộ Múi giờ & GPS theo IP Proxy; nếu Chrome từng mở Google trước đó, hãy xóa cookie `google.com` hoặc mở Tab ẩn danh.
- **Không đủ dung lượng:** Cần tối thiểu **6 GB** trống để tải hệ điều hành Android và tạo máy ảo.

---

## 4. Phát triển & Đóng góp mã nguồn (Open Source)

### Chạy trực tiếp từ mã nguồn
```bash
git clone https://github.com/svfuns/Vietdroid.git
cd Vietdroid
git checkout dev
python VietDroid.pyw
```

### Quy trình nhánh & Pull Request
- `production`: Bản phát hành chính thức đang chạy trên `https://vietdroid.com`.
- `main`: Nhánh tích hợp & chạy CI/CD (build đa nền tảng + kiểm thử Linux KVM).
- `dev`: Nhánh phát triển tiếp nhận đóng góp từ cộng đồng (**mọi Pull Request vui lòng gửi vào nhánh `dev`**).

Xem chi tiết tại [CONTRIBUTING.md](CONTRIBUTING.md) và chính sách bảo mật tại [SECURITY.md](SECURITY.md).

---

## Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

- **Policy & Privacy:** Xem đầy đủ tại [Code signing policy](https://vietdroid.com/code-signing-policy/) và [Privacy Policy](https://vietdroid.com/privacy/).
- **Team roles:** Authors/Committers, Reviewers & Approvers: `@svfuns` (MFA enabled on GitHub & SignPath; manual approval for every signed release built via GitHub Actions).
- **Release integrity:** Mọi bản cập nhật trên `https://vietdroid.com/update.json` đồng thời được xác thực bằng chữ ký số **Ed25519** và mã băm **SHA-256**.

---

## Bản quyền

Bản quyền © 2026 **Vietdroid.com**.  
Dự án được phát hành theo giấy phép **GNU General Public License v3.0 (GPL-3.0)** — xem chi tiết trong tệp [LICENSE](LICENSE).
