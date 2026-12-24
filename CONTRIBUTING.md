# Đóng góp cho VietDroid (Contributing Guide)

Cảm ơn bạn đã quan tâm và đóng góp cho **VietDroid** — trình quản lý máy ảo Android 14 miễn phí trọn đời (FREE FOREVER) cho Windows, macOS và Linux!

---

## 1. Quy trình 3 nhánh (Branching Workflow)

Kho mã nguồn VietDroid sử dụng mô hình **3 nhánh chuẩn** để đảm bảo bản phát hành cho người dùng cuối luôn ổn định và an toàn:

| Nhánh | Vai trò | Quyền merge |
|---|---|---|
| `production` | **Bản phát hành chính thức** đang phục vụ tại `https://vietdroid.com` (đã ký số Ed25519). | Chỉ Maintainer (`@svfuns`) merge từ `main` sau khi kiểm thử đầy đủ. |
| `main` | **Nhánh tích hợp & kiểm thử tự động (CI/CD)** — chạy build macOS/Linux và kiểm thử KVM thực tế. | Chỉ Maintainer (`@svfuns`) merge từ `dev`. |
| `dev` | **Nhánh phát triển cộng đồng** — nơi tiếp nhận toàn bộ Pull Request (PR) sửa lỗi & tính năng mới. | Cộng đồng tạo PR vào `dev`, Maintainer review và merge. |

> **Lưu ý quan trọng:** Vui lòng **luôn mở Pull Request vào nhánh `dev`**, không mở trực tiếp vào `main` hoặc `production`.

---

## 2. Cách thiết lập môi trường phát triển

### Yêu cầu
- Python **3.11 – 3.14** (kèm `tkinter` / Tk 8.6+)
- Git

### Chạy từ mã nguồn
```bash
git clone https://github.com/svfuns/vietdroid.git
cd vietdroid
git checkout dev
python VietDroid.pyw
```

### Quy trình gửi Pull Request
1. **Fork** repository này về tài khoản GitHub của bạn.
2. Tạo nhánh mới từ `dev`:
   ```bash
   git checkout dev
   git checkout -b feat/ten-tinh-nang
   ```
   *(hoặc `fix/mo-ta-loi` nếu sửa lỗi)*
3. Viết code gọn gàng, kiểm thử trên nền tảng của bạn (Windows / macOS / Linux).
4. Không commit tệp nhị phân lớn (`.exe`, `.dmg`, `.deb`, `.tar.gz`), khóa bí mật (`*.pem`, `*.key`) hay thư mục build tạm.
5. Push nhánh lên fork và mở **Pull Request** nhắm tới nhánh **`dev`** của `svfuns/vietdroid`.

---

## 3. Tiêu chuẩn đóng góp

- Giữ giao diện nhẹ, mượt và tương thích đa nền tảng (**Windows**, **macOS**, **Linux**).
- Hạn chế tối đa thư viện ngoài không cần thiết (ưu tiên thư viện chuẩn Python).
- Không chèn mã quảng cáo, theo dõi trái phép hoặc tính năng thu phí.
- Mọi đóng góp được phát hành theo giấy phép **GNU GPL v3.0** (xem tệp `LICENSE`).
