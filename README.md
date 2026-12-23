# Hướng dẫn sử dụng VietDroid

VietDroid giúp bạn chạy hệ điều hành Android 14 có sẵn CH Play ngay trên máy tính Windows 64-bit — **miễn phí trọn đời (FREE FOREVER)**, không quảng cáo. Bạn có thể tạo nhiều máy ảo Android độc lập với ứng dụng, tài khoản và dữ liệu riêng.

---

## 1. Cài đặt lần đầu

1. Tải bộ cài chính thức từ **https://vietdroid.com** và chạy tệp `VietDroid-Setup.exe`.
2. Nếu Windows hiện bảng thông báo bảo vệ ở lần chạy đầu tiên, bấm **More info** → **Run anyway** để tiếp tục cài đặt.
3. Chọn chế độ cài cho **riêng tôi** (không cần quyền quản trị) hoặc **mọi người dùng**, rồi bấm **Tiếp tục** đến khi hoàn tất.
4. Khi cài xong, VietDroid tự mở và **tự động tải hệ điều hành Android 14 (~2 GB)** cho máy chưa có sẵn. Nếu mạng bị gián đoạn giữa chừng, chỉ cần bấm lại nút **Cài Android 14** để tải tiếp phần còn lại.
5. Nếu máy bạn đã cài sẵn bộ Android từ trước ở thư mục khác, bạn có thể bấm **Chọn Android SDK** để dùng ngay mà không cần tải lại.

---

## 2. Tạo máy, chọn chế độ và cài ứng dụng

1. Bấm **+ Tạo máy**, dùng ô **Tìm mẫu** để chọn trong **100 dòng điện thoại** (Samsung Galaxy, Google Pixel, Xiaomi, OPPO, vivo, OnePlus…), chọn thư mục lưu (mặc định ổ `D:\VietDroid-AVD` nếu có ổ D) rồi bấm **Tạo**.
2. Chọn chế độ hiệu năng phù hợp với máy tính của bạn:

| Chế độ | Phù hợp cho | Cấu hình cấp cho Android |
| --- | --- | --- |
| **Siêu nhẹ** | Laptop văn phòng, máy RAM ≤ 8 GB (tự chọn mặc định cho máy yếu) | 2 nhân · 2 GB RAM · Mở nhanh |
| **Mượt** | Dùng hằng ngày, lướt web, ứng dụng & game nhẹ | 4 nhân · 3 GB RAM · 45 Hz |
| **Chơi game** | Game 3D, hình ảnh sắc nét hơn (tự bật tăng tốc GPU của máy) | 6 nhân · 4 GB RAM · 720p · 60 Hz |

3. Bấm **Khởi động** và đợi màn hình chính Android xuất hiện.
4. Bấm **Mở CH Play**, đăng nhập tài khoản Google để tải ứng dụng, hoặc bấm **Cài APK** để cài tệp `.apk` có sẵn trên máy tính.
5. Bấm **Dừng** trước khi chuyển sang mở máy ảo khác.

### Tiện ích nhanh
- **Đổi tên máy:** Bấm biểu tượng cây bút bên cạnh tên máy hoặc nhấn phím **F2**.
- **Ghim ra màn hình nền:** Chọn máy rồi bấm **Thêm vào Desktop** để tạo lối tắt mở thẳng máy đó.
- **Xóa máy ảo:** Dừng máy cần xóa → bấm **Xóa máy** → nhập đúng mã xác nhận `xoamay_<tên máy>` → bấm **Xóa hẳn**.
- **Cập nhật phiên bản mới:** VietDroid tự kiểm tra khi mở ứng dụng, hoặc bạn bấm **Kiểm tra cập nhật** ở thanh bên trái. Dữ liệu máy ảo luôn được giữ nguyên khi nâng cấp.
- **Gỡ cài đặt:** Bấm nút **Gỡ cài đặt** ở thanh bên trái (hoặc gỡ trong *Cài đặt Windows → Ứng dụng*). Việc gỡ phần mềm **không làm mất dữ liệu máy ảo** bạn đã tạo.

---

## 3. Xử lý các lỗi thường gặp

### Báo thiếu tăng tốc ảo hóa khi bấm Khởi động
- Máy tính chưa bật tính năng ảo hóa trên Windows hoặc trong BIOS.
- Trên Windows: mở Start Menu → gõ **Turn Windows features on or off** → tích chọn **Windows Hypervisor Platform** → bấm **OK** → **khởi động lại Windows**.
- Nếu vẫn báo lỗi, khởi động vào BIOS của máy tính và bật **Intel VT-x** hoặc **AMD-V (SVM Mode)**.

### CH Play tự thoát ngay khi bấm Đăng nhập (Sign in)
1. Bấm **Dừng** máy ảo.
2. Ở mục **Đồ họa**, đổi sang **Tương thích (OpenGL)**.
3. Bấm **Khởi động** lại máy ảo rồi mở lại **CH Play**.

### Màn hình Android bị đứng hình hoặc đen màn hình
- Nếu bị đứng hình khi mở trình duyệt hoặc ứng dụng thường: dừng máy, đổi **Đồ họa** sang **Kết xuất bằng CPU** rồi khởi động lại.
- Nếu vào game 3D bị màn hình đen hoặc báo không tương thích đồ họa: dừng máy, chọn chế độ **Chơi game** (hoặc đổi **Đồ họa** sang **GPU của máy**) rồi khởi động lại.

### Android hiện thông báo chậm phản hồi lúc đang mở
- Khi máy mới khởi động lần đầu hoặc máy cấu hình thấp, Android có thể hiện hộp thoại chờ phản hồi — bạn chỉ cần bấm **Wait** để tiếp tục.

### Mở nhanh ở chế độ Siêu nhẹ bị lỗi hoặc không vào được màn hình chính
- Bấm **Dừng**, sau đó bấm **Khởi động từ đầu** (dữ liệu và ứng dụng trong máy ảo vẫn được giữ nguyên).

### Máy ảo tự đóng và báo "Đã đóng máy ảo gặp lỗi"
- VietDroid đã tự dọn tiến trình bị treo để giải phóng RAM cho Windows. Bạn chỉ cần bấm **Khởi động** lại để dùng tiếp dữ liệu cũ. Nếu lỗi lặp lại nhiều lần, hãy thử đổi mục **Đồ họa** sang **Tương thích (OpenGL)** hoặc **Kết xuất bằng CPU**.

### Không đủ dung lượng khi tải Android 14 hoặc tạo máy mới
- Quá trình tải và cài đặt Android 14 cần khoảng **6 GB dung lượng trống**. Hãy giải phóng bớt ổ đĩa hoặc chọn thư mục lưu máy ảo sang ổ đĩa khác (ví dụ ổ `D:`) khi tạo máy.

---

## Bản quyền

Bản quyền © 2026 Vietdroid.com. Mọi quyền được bảo lưu.
Trang chủ: https://vietdroid.com
