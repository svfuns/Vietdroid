# VietDroid — Giả lập Android 14 gọn nhẹ (FREE FOREVER)

VietDroid là trình quản lý máy ảo **Android 14** có sẵn **CH Play** dành cho **Windows 10/11 (64-bit)**, **macOS (Apple Silicon M1–M4 & Intel)** và **Linux (x86_64)** — **miễn phí trọn đời (FREE FOREVER)**, không quảng cáo, mã nguồn mở theo giấy phép **GNU GPL v3.0**.

- Trang chủ: https://vietdroid.com
- Trung tâm tải xuống: https://vietdroid.com/download/
- Fanpage Facebook: https://www.facebook.com/vietdroidcom/
- Giấy phép: **GNU General Public License v3.0** (`LICENSE`)

---

## Giao diện Liquid Glass (v1.23.12.12.16.17)

![VietDroid Liquid Glass — Danh sách máy ảo & Cấu hình trực tiếp](docs/vietdroid-liquid-glass.png)

![VietDroid Liquid Glass — Tạo máy ảo mới (100 Điện thoại, 12 Tablet, 6 Android TV, 4 Google TV)](docs/vietdroid-create-machine.png)

---

## Tính năng nổi bật (v1.23.12.12.16.17)

- **Giao diện Liquid Glass hiện đại:** Danh sách máy ảo toàn chiều rộng với nút **▶ / ■** khởi động nhanh ngay từng dòng, máy đang chạy sáng nổi bật, bấm vào dòng máy để xổ xuống cấu hình chi tiết & trượt mượt toàn màn hình khi tạo máy mới; căn giữa chuẩn trên cả hệ thống **2 màn hình khác DPI** *(hỗ trợ fallback Tkinter với cờ `--legacy-ui`)*.
- **Đầy đủ 4 nền tảng:** Windows 10/11 (64-bit, đóng gói `--onedir` mở nhanh & gọn nhẹ), macOS Apple Silicon (M1–M4 native ARM64), macOS Intel (x86_64) và Linux x64 (`.deb` / `.tar.gz`).
- **122 dòng thiết bị Android thật:** **100 Điện thoại** + **12 Tablet** (giao diện máy tính bảng ngang, 0 MB tải thêm) + **6 Android TV** + **4 Google TV** (hỗ trợ điều khiển D-Pad) với model, hãng, IMEI, serial & fingerprint tách biệt từng máy.
- **🎮 Cài phím chơi game trực tiếp trên màn hình (Windows · Không cần Root):** Bấm **`⌨ Cài phím`** (hoặc phím tắt **`F11`**) để kéo thả vòng di chuyển **WASD** và nút **Chạm / Vuốt** vào đúng vị trí skill; có sẵn mẫu nhanh **MOBA / FPS / RPG**, tự lưu & tự kích hoạt theo từng tên gói game (`F1` tạm dừng khi gõ chat, `F2` ẩn/hiện ký hiệu phím).
- **⚡ Chống lag treo game dài giờ:**
  - **Đồ họa `DirectX (ANGLE)` trên Windows** giúp hạn chế rò rỉ VRAM khi treo lâu trên Intel UHD / laptop.
  - **Hiển thị RAM thực tế (`RAM X.X GB`)** trên từng máy đang chạy + nút **`🧹 Dọn RAM`** xả cache nền không tắt game.
  - **Chế độ `🌙 Treo game (Eco)` 1 bấm:** tắt hiệu ứng chuyển cảnh, giảm sáng màn hình, xả cache nền và **tự động dọn RAM mỗi 30 phút** suốt thời gian treo *(kèm nút gạt riêng **Tự dọn RAM mỗi 30 phút**)*.
- **🌐 Proxy riêng từng máy chống rò rỉ toàn diện:** Hỗ trợ **HTTP / HTTPS** và **SOCKS5** (nhận cả `ip:port:user:pass`, `user:pass:ip:port`, `user:pass@ip:port`, mật khẩu có `@`) chạy qua cầu nối nội bộ `LocalProxyBridge` — tự động **bật Global Proxy chặn rò rỉ Chrome QUIC/UDP**, **tự động đồng bộ Múi giờ (`-timezone`) & tọa độ GPS (`geo fix`)** theo đúng quốc gia/thành phố của IP Proxy, kèm nút **Test IP** kiểm tra qua HTTPS 3 nguồn dự phòng.
- **📦 Sao lưu & Khôi phục máy ảo 1 bấm (`.vdbak`):** Xuất toàn bộ máy ảo (app, tài khoản, dữ liệu, Proxy & IMEI/Serial) thành 1 tệp `.vdbak` gọn nhẹ; bấm **`📥 Nhập máy`** để khôi phục nguyên vẹn sau khi cài lại Windows hoặc chuyển sang máy tính khác.
- **↓ Cài đặt ứng dụng đa định dạng:** Hỗ trợ cài trực tiếp **`.apk`**, **`.xapk`**, **`.apkm`**, **`.apks`** (Split APK + tự động chép dữ liệu `.obb`).
- **Ổ cứng máy ảo độc lập (`8 / 16 / 32 / 64 GB`) & Thu gọn dung lượng 1 chạm:** Tách riêng bộ nhớ trong khỏi RAM; bấm **🗜 Thu gọn dung lượng (`qemu-img`)** để trả dung lượng app đã gỡ về ổ cứng mà giữ nguyên 100% app còn lại & tài khoản.
- **4 chế độ hiệu năng & Bật Root riêng từng máy (`adb root / su`):** **Siêu nhẹ** (2C · 2 GB), **Mượt** (4C · 3 GB · 45 Hz), **Chơi game** (6C · 4 GB · 60 Hz), **Tối đa** (tối đa CPU/RAM khả dụng · 120 Hz); chạy nhiều máy song song.
- **Tự động tải Android 14 chính chủ** và **cập nhật tự động xác thực chữ ký số Ed25519**.

---

## 1. Cài đặt lần đầu

### Windows 10 / 11 (64-bit)
1. Tải bộ cài chính thức từ **https://vietdroid.com/download/** và chạy tệp `VietDroid-Setup-*.exe`.
2. Nếu Windows hiện bảng bảo vệ SmartScreen ở lần chạy đầu, bấm **More info** → **Run anyway**.
3. Sau khi cài xong, VietDroid tự mở và tải hệ điều hành Android 14 (~2 GB). Nếu mạng ngắt giữa chừng, bấm lại nút **▶** để tải tiếp.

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

- **Tạo máy mới:** Bấm **+ Tạo máy mới** → chọn trong 122 mẫu Điện thoại / Tablet / Android TV / Google TV → chọn hiệu năng, ổ cứng, đồ họa, nơi lưu → **✓ Tạo máy ngay**.
- **Khởi động & Cấu hình:** Bấm **▶** để chạy nhanh; bấm vào dòng máy (hoặc nút **`...`**) để mở đầy đủ thao tác (**CH Play**, **Cài APK/XAPK**, **Cài phím**, **Dọn RAM**, **Treo game Eco**, **Thu gọn dung lượng**, **Sao lưu**, **Đổi tên**, **Desktop**, **Root**, **Proxy**).
- **Điều khiển nhanh:** Khi máy đang chạy, mở dòng máy để dùng dải **Điều khiển nhanh**: **◁ Quay lại**, **○ Home**, **▢ Đa nhiệm**, **Âm lượng − / +**, **↺ Xoay**, **📷 Chụp** (lưu vào thư mục `Ảnh/VietDroid`) và **⏻ Nguồn** — không cần mở thanh công cụ của Emulator.
- **Cài phím chơi game (Windows):** Mở game → bấm **`⌨ Cài phím`** (hoặc `F11`) → kéo thả WASD / Skill → **✓ Lưu & Chơi**. Nhấn `F1` khi cần chat, `F2` để ẩn/hiện phím mờ.
- **Sao lưu & chuyển máy:** Dừng máy ảo → bấm **`📦 Sao lưu`** để xuất file `.vdbak`. Trên máy mới (hoặc sau khi cài lại Win), bấm **`📥 Nhập máy`** chọn file `.vdbak` để khôi phục nguyên vẹn.
- **Cập nhật & Gỡ cài đặt:** Dữ liệu máy ảo được lưu riêng biệt nên luôn được giữ nguyên 100% khi cập nhật hoặc gỡ ứng dụng.

---

## 3. Xử lý các lỗi thường gặp

- **Thiếu tăng tốc ảo hóa:**
  - *Windows:* Bật **Windows Hypervisor Platform** trong *Turn Windows features on or off* (và bật Intel VT-x / AMD-V trong BIOS) rồi khởi động lại.
  - *Linux:* Chạy `sudo usermod -aG kvm $USER` và đăng nhập lại.
- **Treo game lâu bị lag / Intel UHD:** Dừng máy → đổi **Đồ họa** sang **`DirectX (ANGLE)`** (Windows) và bật **`🌙 Treo game (Eco)`** khi treo.
- **CH Play tự thoát / Màn hình đen:** Dừng máy → đổi **Đồ họa** sang **`DirectX (ANGLE)`**, **`Tương thích (OpenGL)`** hoặc **`Kết xuất bằng CPU`** → Khởi động lại.
- **Dùng Proxy US mà Google nhớ vị trí cũ:** VietDroid tự chặn rò rỉ QUIC + đồng bộ Múi giờ & GPS theo IP Proxy; nếu Chrome từng mở Google trước đó, hãy xóa cookie `google.com` hoặc mở Tab ẩn danh.
- **Không đủ dung lượng:** Cần tối thiểu **6 GB** trống để tải Android 14 và tạo máy ảo.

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

## Bản quyền

Bản quyền © 2026 **Vietdroid.com**.  
Dự án được phát hành theo giấy phép **GNU General Public License v3.0 (GPL-3.0)** — xem chi tiết trong tệp [LICENSE](LICENSE).
