# Quy trình kiểm thử ứng dụng trên VietDroid

## Chạy công cụ tự động

Mở `Test-VietDroid.cmd`. Chọn toàn bộ máy theo thứ tự ngẫu nhiên, một máy ngẫu nhiên hoặc nhập mã máy. Sau đó chọn ứng dụng trong menu. Menu hiện có **SiteCare** và có thể bổ sung ứng dụng khi có bài test riêng. Công cụ giữ cùng ứng dụng trong suốt lượt kiểm tra và ghi từng lượt thử vào `test-results`.

- SiteCare được kiểm tra bốn menu và form địa chỉ website. Có thể chọn lưu một website mẫu `example.com`, `example.org` hoặc `example.net` với chu kỳ 60 phút. Chế độ mặc định thử form rồi đóng lại. Nếu đã có website mẫu hoặc gói đạt giới hạn, nhật ký ghi rõ kết quả.
- Công cụ quan sát khoảng 70–135 giây khi app chạy bình thường, thêm khoảng chờ ngắn giữa thao tác và tắt mở máy để thử lại một lần nếu gặp lỗi.
- Mỗi lần chỉ chạy một máy. Công cụ chuyển sang máy kế tiếp sau khi máy hiện tại tắt. Có thể bấm Ctrl+C để dừng.

Ví dụ chạy từ thư mục VietDroid

```powershell
.\Test-VietDroid.cmd --list-machines
.\Test-VietDroid.cmd --random-count 1 --app com.sitecare.app
.\Test-VietDroid.cmd --machines 4 5 --app com.sitecare.app --seconds 90
.\Test-VietDroid.cmd --app com.sitecare.app --add-website
```

## Khi nào dùng

Chạy quy trình khi người dùng yêu cầu đọc file này để test ứng dụng thực tế trên máy ảo. Lấy tên ứng dụng, máy cần test, chức năng ưu tiên và thời gian theo dõi từ yêu cầu mới nhất. Nếu người dùng chỉ nêu tên ứng dụng, tự khảo sát và test các chức năng có thể thao tác trong app. Nếu thiếu tên ứng dụng, hỏi tên trước khi chạy.

Ví dụ để bắt đầu lượt mới

> Đọc `D:\VietDroid\TEST-VIETDROID.md`. Mở máy 13, vào SiteCare và test tìm kiếm, bộ lọc, mở chi tiết và bàn phím. Theo dõi thêm 2 phút.

Ví dụ để tiếp tục một lượt đang dở

> Đọc `D:\VietDroid\TEST-VIETDROID.md` và tiếp tục từ mục **Tiến độ**.

## 1. Mở đúng máy và đúng app

1. Lấy mã máy từ `%LOCALAPPDATA%\VietDroid\machines.json`. Đối chiếu tên hiện tại với mã `index`. Nếu người dùng không chỉ định máy, dùng máy VietDroid đang mở hoặc máy đang được chọn. Hỏi khi có nhiều máy phù hợp mà chưa xác định được máy cần test.
2. Dùng một máy ảo mỗi lần. Nếu cần chuyển máy, dùng **Dừng** trong VietDroid và chờ máy hiện tại thoát. Nếu đúng máy đã mở, tiếp tục trong phiên hiện tại. Giữ nguyên tài khoản, ứng dụng đã cài và dữ liệu của máy.
3. Mở máy qua VietDroid hoặc dùng lệnh bên dưới với mã máy đã xác định. Lấy ADB theo đường dẫn SDK trong `sdk-path.txt` cùng thư mục cấu hình. Vị trí phổ biến là `%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe`.

   ```powershell
   $vmIndex = 13 # Thay bằng index của máy cần test
   Start-Process -FilePath 'D:\VietDroid\VietDroid.exe' -ArgumentList '--machine', "$vmIndex" -WorkingDirectory 'D:\VietDroid' -WindowStyle Hidden
   ```

4. Dùng `adb devices` để lấy serial đang hoạt động và `adb -s <serial> emu avd name` để đối chiếu `VietDroid_Android14_<index>`. Chờ máy có kết nối ADB, `getprop sys.boot_completed` trả về `1` và Android vào được màn hình chính. Có thể kiểm tra `am get-started-user-state 0` để xác nhận trạng thái `RUNNING_UNLOCKED`. Xác minh lại serial khi đổi máy hoặc mở lại.
5. Mở đúng app theo tên hoặc package và xác nhận app hiển thị được màn hình có thể thao tác. Nếu app cần người dùng đăng nhập hoặc xác minh, ghi lại điểm chờ rồi tiếp tục sau khi người dùng hoàn tất. Nếu ứng dụng chưa được cài, ghi rõ app còn thiếu và kiểm tra nguồn cài mà người dùng đã cung cấp.

## 2. Thử các chức năng trong ứng dụng

- Lướt qua menu, tab và màn hình chính để lập danh sách ngắn các chức năng. Kiểm tra chức năng người dùng nêu trước, sau đó làm các chức năng khả dụng còn lại trong phạm vi đã giao.
- Với mỗi chức năng, thực hiện thao tác đến kết quả cuối và so với kết quả mong đợi. Ví dụ mở danh sách rồi vào chi tiết, tìm một mục có kết quả và một mục không có kết quả, bật bộ lọc rồi bỏ lọc, mở lại màn hình để kiểm tra trạng thái. Dùng chức năng thực sự có trong app.
- Với ô nhập liệu được phép thử, kiểm tra bàn phím bật và tắt, điền dữ liệu mẫu khi phù hợp, kiểm tra phản hồi và nút quay lại. Theo dõi màn hình đen, đứng hình, thông báo không phản hồi hoặc app tự thoát.
- Dùng dữ liệu thử do người dùng cung cấp hoặc mẫu vô hại. Khi bước cuối sẽ xóa dữ liệu thật, gửi nội dung ra ngoài, thực hiện thanh toán hoặc thay đổi tài khoản, kiểm tra phần có thể làm trước bước đó và chỉ thực hiện bước cuối khi có quyền phù hợp.
- Ghi từng chức năng là **Đạt**, **Lỗi** hoặc **Chưa kiểm tra**, kèm kết quả quan sát. Với lỗi, lưu các bước tái hiện, thời điểm, mã máy và phần log liên quan. Chỉ ghi thông tin cần thiết và loại bỏ email, mật khẩu, mã xác minh hoặc token khỏi bằng chứng.

## 3. Chờ, lưu tiến độ và kết thúc

- Khi Android đang khởi động hoặc app đang xử lý, dùng kiểm tra theo nhịp có thời hạn và chờ giữa các lần kiểm tra. Thường kiểm tra khởi động mỗi 5–10 giây và xem log nếu sau khoảng 3 phút máy chưa sẵn sàng. Nếu vẫn có tiến triển, tiếp tục theo dõi trong thời gian phù hợp với lượt test.
- Với lỗi chập chờn, dùng thời lượng người dùng yêu cầu. Nếu chưa có thời lượng, theo dõi khoảng 1 phút sau thao tác cần kiểm tra và ghi rõ đã quan sát bao lâu.
- Đọc phần mới của `logcat` và `%LOCALAPPDATA%\VietDroid\logs\May-<index>.log` theo mốc thời gian của lượt test. Trong lúc chờ, chỉ cập nhật khi có phát hiện, có lỗi hoặc cần thao tác của người dùng. Chỉ trích phần log phục vụ kết luận để giữ ngữ cảnh gọn.
- Cập nhật **Tiến độ** sau mỗi nhóm chức năng, khi chuyển máy và trước lúc chờ lâu hoặc tạm dừng. Nếu tiếp tục lượt cũ, đối chiếu lại máy đang mở và bắt đầu từ chức năng chưa xong. Nếu là lượt mới, ghi lại phạm vi mới rồi chạy tiếp.
- Kết thúc khi đã thử đủ phạm vi có thể thực hiện hoặc đã ghi rõ bước còn bị chặn. Báo tóm tắt theo máy và chức năng. Giữ máy cuối cùng mở để người dùng xem kết quả nếu họ không yêu cầu dừng.

## Tiến độ

- Đã hoàn tất lượt kiểm thử SiteCare ngày 08/12/2026. Cả 12 máy (1, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13, 15) vào được Tổng quan, Website, Cảnh báo và Tài khoản. Chạy từng máy một, thử đủ menu trong 73–117 giây mỗi máy và thay đổi khoảng chờ giữa các thao tác.
- Máy 3 từng rời màn hình SiteCare, máy 8 chưa vào được màn hình chính, máy 4 và 12 từng không mở được SiteCare. Cả bốn máy đều đã tắt, mở lại và thử thành công.
- Đã nhập một trong ba địa chỉ `example.com`, `example.org`, `example.net` và bấm **Bắt đầu theo dõi** với chu kỳ 60 phút trên từng máy. Cả 12 máy đều hiện thông báo gói Free chỉ cho theo dõi một website. Không có website mới được lưu.
- Nhật ký từng lượt nằm trong `.qemu-recovery-build/sitecare-submission-results.jsonl`. Ảnh phản hồi lúc bấm thêm trên máy 6 nằm trong `.qemu-recovery-build/sitecare-add-observation.png`. Máy 5 đang mở SiteCare.
