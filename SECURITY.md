# Chính sách bảo mật (Security Policy)

## Xác thực bản phát hành chính thức

- Mọi bản cập nhật chính thức từ `https://vietdroid.com` đều được ký số bằng **Ed25519** (khóa bí mật được lưu hoàn toàn ngoại tuyến, không nằm trên máy chủ web hay GitHub).
- Khóa công khai dùng để kiểm tra chữ ký được nhúng công khai trong `updater.py`.

## Báo cáo lỗ hổng bảo mật

Nếu bạn phát hiện lỗ hổng bảo mật trong VietDroid (ví dụ: liên quan đến cơ chế cập nhật, proxy cục bộ, thực thi lệnh ADB/emulator hoặc an toàn tệp tin):

1. **Không** đăng công khai chi tiết khai thác trên GitHub Issues.
2. Vui lòng sử dụng tính năng **GitHub Security Advisories** ("Report a vulnerability" trong tab *Security* của repository) hoặc liên hệ trực tiếp với Maintainer `@svfuns`.
3. Chúng tôi sẽ xác nhận trong vòng 48 giờ và phối hợp vá lỗi trước khi công bố.
