# VietDroid — Giả lập Android 14 gọn nhẹ (FREE FOREVER)

VietDroid là trình quản lý máy ảo **Android 14** có sẵn **CH Play** dành cho **Windows 10/11 (64-bit)**, **macOS (Apple Silicon M1–M4 & Intel)** và **Linux (x86_64)** — **miễn phí trọn đời (FREE FOREVER)**, không quảng cáo, mã nguồn mở theo giấy phép **GNU GPL v3.0**.

- Trang chủ: https://vietdroid.com
- Trung tâm tải xuống: https://vietdroid.com/download/
- Giấy phép: **GNU General Public License v3.0** (`LICENSE`)

---

## Giao diện Liquid Glass (v1.23.12.12.16.08)

![VietDroid Liquid Glass — Danh sách máy ảo & Cấu hình trực tiếp](docs/vietdroid-liquid-glass.png)

![VietDroid Liquid Glass — Tạo máy ảo mới (100 Điện thoại, 12 Tablet, 6 Android TV, 4 Google TV)](docs/vietdroid-create-machine.png)

---

## Tính năng nổi bật (v1.23.12.12.16.08)

- **Giao diện Liquid Glass hoàn toàn mới:** Danh sách máy ảo toàn chiều rộng với nút **▶ / ■** khởi động nhanh ngay từng dòng, máy đang chạy sáng nổi bật, bấm vào dòng máy để xổ xuống cấu hình chi tiết & trượt mượt toàn màn hình khi tạo máy mới (hỗ trợ tự fallback sang Tkinter với cờ `--legacy-ui`).
- **Đầy đủ 4 nền tảng:** Windows 10/11 (64-bit), macOS Apple Silicon (M1–M4 native ARM64), macOS Intel (x86_64) và Linux x64 (`.deb` / `.tar.gz`).
- **122 dòng thiết bị Android thật:** **100 Điện thoại** + **12 Tablet** (giao diện máy tính bảng ngang, 0 MB tải thêm) + **6 Android TV** + **4 Google TV** (hỗ trợ điều khiển D-Pad) với model, hãng, serial & fingerprint tách biệt từng máy.
- **Ổ cứng máy ảo độc lập (`8 / 16 / 32 / 64 GB`) & Thu gọn dung lượng 1 chạm:** Tách riêng bộ nhớ trong khỏi RAM; bấm **Thu gọn dung lượng (`qemu-img`)** để trả dung lượng app đã gỡ về ổ cứng máy tính mà giữ nguyên 100% ứng dụng còn lại, tài khoản và thông số máy.
- **Chạy nhiều máy ảo song song** cùng lúc, kéo giãn & ghi nhớ kích thước cửa sổ tự do.
- **4 chế độ hiệu năng linh hoạt:**
  - **Siêu nhẹ:** 2 nhân CPU · 2 GB RAM · Mở nhanh (tự chọn mặc định cho máy cấu hình thấp ≤ 8 GB RAM).
  - **Mượt:** 4 nhân CPU · 3 GB RAM · 45 Hz cho sử dụng hằng ngày.
  - **Chơi game:** 6 nhân CPU · 4 GB RAM · 720p · 60 Hz · tăng tốc GPU.
  - **Tối đa:** Khai thác tối đa nhân CPU, RAM (tối đa 75% máy), độ phân giải gốc & GPU.
- **Bật Root riêng từng máy (`adb root / su`)** bằng ảnh Android 14 chính chủ từ Google.
- **Proxy riêng từng máy:** Hỗ trợ **HTTP / HTTPS** và **SOCKS5** (có xác thực user/pass, cầu nối nội bộ riêng từng máy) kèm nút **Test IP** kiểm tra trực tiếp.
- **Tự động tải Android 14 chính chủ** và **cập nhật tự động có xác thực chữ ký số Ed25519** (tự hiện thông báo khi mở lại app nếu có bản mới).

---

## 1. Cài đặt lần đầu

### Windows 10 / 11 (64-bit)
1. Tải bộ cài chính thức từ **https://vietdroid.com/download/** và chạy tệp `VietDroid-Setup-*.exe`.
2. Nếu Windows hiện bảng bảo vệ SmartScreen ở lần chạy đầu, bấm **More info** → **Run anyway**.
3. Sau khi cài xong, VietDroid tự mở và tải hệ điều hành Android 14 (~2 GB). Nếu mạng ngắt giữa chừng, bấm lại nút **Cài Android 14** để tải tiếp.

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

- **Tạo máy:** Bấm **+ Tạo máy** → tìm trong 100 mẫu điện thoại → chọn thư mục lưu → **Tạo**.
- **Đổi tên máy:** Bấm biểu tượng cây bút bên cạnh tên máy hoặc nhấn phím **F2**.
- **Ghim lối tắt Desktop:** Chọn máy → bấm **Thêm vào Desktop**.
- **Bật Root / Proxy:** Tích chọn **Bật Root (adb root / su)** hoặc cấu hình **Proxy riêng** (HTTP/SOCKS5) cho từng máy rồi bấm **Test** trước khi khởi động.
- **Cập nhật & Gỡ cài đặt:** Dữ liệu máy ảo được lưu riêng biệt nên luôn được giữ nguyên khi cập nhật hoặc gỡ ứng dụng.

---

## 3. Xử lý các lỗi thường gặp

- **Thiếu tăng tốc ảo hóa:**
  - *Windows:* Bật **Windows Hypervisor Platform** trong *Turn Windows features on or off* (và bật Intel VT-x / AMD-V trong BIOS) rồi khởi động lại.
  - *Linux:* Chạy `sudo usermod -aG kvm $USER` và đăng nhập lại.
- **CH Play tự thoát khi đăng nhập:** Dừng máy → đổi **Đồ họa** sang **Tương thích (OpenGL)** → Khởi động lại.
- **Màn hình đen / đứng hình:** Thử chuyển **Đồ họa** sang **Kết xuất bằng CPU** (ứng dụng thường) hoặc **GPU của máy** (game 3D).
- **Mở nhanh chế độ Siêu nhẹ bị lỗi:** Bấm **Dừng** → bấm **Khởi động lại** (không mất dữ liệu).
- **Không đủ dung lượng:** Cần tối thiểu **6 GB** trống để tải Android 14 và tạo máy ảo.

---

## 4. Phát triển & Đóng góp mã nguồn (Open Source)

### Chạy trực tiếp từ mã nguồn
```bash
git clone https://github.com/svfuns/vietdroid.git
cd vietdroid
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
