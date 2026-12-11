# Pororo English — Hướng dẫn demo local

Cập nhật **11/12/2026**, sau Phase 8B. Database demo cũ đã được thay hoàn toàn bằng bộ dữ liệu mới; không sử dụng tài khoản hoặc dữ liệu legacy cũ.

## Môi trường

- Giao diện: http://localhost:3000.
- Backend: http://127.0.0.1:8000; proxy: http://localhost:3000/api/health.
- PostgreSQL demo: `127.0.0.1:5434/english_center_demo`, user `english_demo`, container `pororo_demo_db`.
- Alembic head: `f96c1e5a742b`.
- Giữ nguyên `.env`, `.env.demo`, quyền kết nối và PostgreSQL volume hiện có.

Có **47 tài khoản**: 1 Admin, 2 Consultant, 4 Teacher, 40 Student; 5 khóa, 4 phòng và 8 lớp. Consultant 02 đang chờ phê duyệt; những tài khoản còn lại active.

## Thông tin đăng nhập

Danh sách đầy đủ họ tên, email, vai trò, trạng thái, tình huống và mật khẩu chung nằm trong tài liệu local ngoài repository:

[PHASE8B_DEMO_ACCOUNTS.md](C:/Users/admin/AppData/Local/PororoEnglish/PHASE8B_DEMO_ACCOUNTS.md)

Cấu hình mật khẩu seed local: `C:\Users\admin\AppData\Local\PororoEnglish\phase8b-demo.env`. Không đưa nội dung file này hoặc mật khẩu vào Git/report trong repository.

| Tài khoản | Mục đích |
|---|---|
| `admin@pororo.demo` — Quản trị viên | Duyệt nhân viên, quản lý lớp/khóa/phòng và hoàn thành lớp |
| `consultant01@pororo.demo` — Trần Ngọc Mai | Tổng hợp nhu cầu, xếp lớp, bảo lưu và học lại |
| `consultant02@pororo.demo` — Phạm Thảo Linh | Chờ Admin phê duyệt; trước đó đăng nhập bị từ chối theo nghiệp vụ |
| `teacher01@pororo.demo` — Nguyễn Hoàng Anh | A1: bảo lưu và lớp sẵn sàng khai giảng |
| `teacher02@pororo.demo` — Lê Thu Hà | A2: bỏ học và hoàn tác |
| `teacher03@pororo.demo` — Trần Minh Đức | TOEIC: điểm cuối kỳ và FIX01 |
| `teacher04@pororo.demo` — Phạm Khánh Linh | Lịch sử IELTS; rảnh để phân công lớp B1 |
| `student11@pororo.demo` | Đang học A1, có thể gửi bảo lưu |
| `student40@pororo.demo` | Chưa đăng ký khóa học, có thể đăng ký lần đầu |

Email Student theo mẫu `student01@pororo.demo` đến `student40@pororo.demo`. Họ tên là dữ liệu giả lập tự nhiên; không có liên hệ cá nhân thật. Mật khẩu được hash bằng cơ chế hiện có và chỉ dùng cho demo local.

## Khởi động hằng ngày

1. Mở Docker Desktop. Nếu demo đã dừng, chạy `docker start pororo_demo_db`.
2. Chạy Backend:

```powershell
cd C:\Users\admin\Documents\english-center-ai\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

3. Chạy Frontend ở terminal khác:

```powershell
cd C:\Users\admin\Documents\english-center-ai\frontend
npm.cmd run dev -- --hostname 127.0.0.1 --port 3000
```

4. Mở http://localhost:3000. Nếu các tiến trình đang chạy thì dùng ngay, không mở bản thứ hai.

Backend tự đọc `.env.demo`, xác minh đúng database 5434 và không fallback sang 5432. Không đổi execution policy Windows để chạy npm. Dừng ứng dụng bằng Ctrl+C ở các terminal tương ứng; có thể giữ container demo chạy.

## Các thao tác nên thử

1. Admin duyệt Consultant 02; xem đầy đủ khóa, lớp và phòng.
2. Consultant 01 chọn nhóm B1 246/C2 gồm Student 34 và 36–39, xếp hàng loạt vào lớp B1 đang chờ giáo viên.
3. Admin phân công Teacher 04 cho lớp B1 đó, khai giảng rồi lập lịch/phòng từ tuần kế tiếp. Lớp A1 357/C1 cũng đang đủ sĩ số và giáo viên để khai giảng ngay.
4. Student 11 gửi yêu cầu bảo lưu; Consultant 01 duyệt Student 12 đang chờ hoặc xử lý học lại cho Student 17. Học lại vào lớp A1 357/C1 cần đổi nguyện vọng với sự đồng ý của học viên.
5. Teacher 02 đánh dấu Student 19 bỏ học hoặc hoàn tác Student 18; ghi danh và sĩ số vẫn được giữ.
6. Teacher 03 xử lý điểm/lý do còn thiếu của Student 27; Admin xem danh sách hiện tại và xác nhận FIX01 để kết thúc TOEIC. Student 25 có điểm 0, Student 26 chưa có điểm nhưng đã có lý do.
7. Student 33 đã hoàn thành IELTS có thể đăng ký khóa mới; Student 40 có thể đăng ký lần đầu. Student 30 giữ lịch sử hoàn thành IELTS và một nhu cầu A1 mới.

Tên lớp dùng mã Phase 2 và tháng tạo thực tế. Bảng mã lớp cùng tài khoản chi tiết nằm trong tài liệu local và [báo cáo Phase 8B](qa/PHASE8B_REPORT.md). Lịch sử bảo lưu, học lại và hủy lớp giữ các Enrollment riêng.

## Seed và backup

Entrypoint vẫn là `backend/scripts/seed_demo.py`, với các chế độ `--dry-run`, `--apply`, `--validate` và cấu hình `DEMO_SEED_ENV`, `DEMO_SEED_DATABASE_URL`, `DEMO_SEED_PASSWORD`.

Seed chỉ tạo trên database sạch. Chạy `--apply` lặp lại trên seed mới chỉ kiểm tra và không ghi đè tên, mật khẩu, chỉnh sửa hoặc tái tạo bản ghi đã xóa. Database có dữ liệu cũ/không thuộc seed bị từ chối; không kế thừa Admin cũ.

Không chạy lại seed để dịch ngày, reset hoặc xóa volume. Sau vài tuần, tiếp tục tạo lớp/lịch qua UI/API hiện có. Full regression và hoàn thiện UI/UX dành cho Phase 8C.

Backup cuối của demo cũ nằm ngoài repository; đường dẫn và SHA-256 được ghi trong [báo cáo Phase 8B](qa/PHASE8B_REPORT.md). Các backup trước đây được giữ nguyên. Không tự restore backup cũ vào demo mới.

## Xử lý lỗi nhanh

- Backend không khởi động: kiểm Docker Desktop, `pororo_demo_db` và `.env.demo`; không đổi sang database 5432.
- API/proxy lỗi: mở `http://127.0.0.1:8000/health` và `http://localhost:3000/api/health`, xem log Backend.
- Cổng 3000/8000 đang dùng: kiểm đúng tiến trình của dự án trước khi dừng; không chạy Next dev thứ hai.
- Đăng nhập 401: đối chiếu email và tài liệu local; không tự đặt lại mật khẩu.
- Consultant 02 bị 403: đây là tài khoản chờ phê duyệt, Admin cần duyệt trước.
