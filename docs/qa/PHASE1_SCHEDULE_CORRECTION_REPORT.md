# Phase 1 — Loại bỏ cấu hình lịch–ca khỏi khóa học

**PASS, 08/12/2026.** Khóa học giữ mã, sĩ số tối thiểu/tối đa mặc định và các chức năng hiện có. Đã bỏ `schedule_options` khỏi Course model, request/response/OpenAPI, payload Frontend, form thêm/sửa và chi tiết. Không tạo bảng hoặc abstraction thay thế.

## Phạm vi thay đổi

- [Course model](../../backend/app/models/course.py), [schema](../../backend/app/schemas/course.py), [API](../../backend/app/api/courses.py): bỏ trường và validation lịch–ca; giữ chuẩn hóa/unique mã, validation sĩ số, legacy nullable và quyền Admin. Request còn gửi `schedule_options` bị từ chối 422 theo cơ chế `extra="forbid"` hiện có.
- [Giao diện khóa học](../../frontend/src/features/admin/course-ui.tsx): bỏ checkbox, type/state/payload và dòng chi tiết lịch–ca; giữ layout, component và cấu hình mã/sĩ số.
- [Migration mới](../../backend/alembic/versions/f3a8b6d204ce_remove_course_schedule_options.py): nối `e62a9c47d105` → **`f3a8b6d204ce`**, bỏ CHECK và cột `courses.schedule_options`. Migration đã áp dụng trước đó không bị sửa.
- [Test khóa học](../../backend/tests/test_courses.py), [ca trình duyệt](checks/phase1.cjs): cập nhật contract, fixture và kiểm thử bị ảnh hưởng. Bằng chứng mới dùng tiền tố `phase1-no-schedule-*`; giữ kết quả lịch sử của lượt đầu.

Các enum, constant và tiện ích lịch–ca trong schema lớp, giao diện lớp và dịch vụ lập lịch được giữ nguyên. Đã đối chiếu checksum các file bảo vệ và migration cũ; xem [bằng chứng phạm vi](evidence/phase1-no-schedule-scope.json).

## Dữ liệu và migration demo

Đã xác minh đúng `127.0.0.1:5434/english_center_demo`, user `english_demo`, PostgreSQL 17.11; revision trước sửa là `e62a9c47d105`. **6 khóa, 6 giá trị SQL NULL, 0 danh sách rỗng, 0 cấu hình lịch–ca đã lưu.** Đã thông báo kết quả này trước khi bỏ cột.

Migration khóa bảng trong cùng transaction trước khi kiểm dữ liệu và dừng với lỗi rõ ràng nếu có danh sách tổ hợp không rỗng. Không tự xóa, chuyển đổi hoặc đặt null cấu hình có dữ liệu. Downgrade khôi phục cột nullable và CHECK của schema trước, không tự dựng lựa chọn lịch–ca.

Đã tạo backup mới ngoài repo trước khi áp dụng vào demo:

`C:\Users\admin\Documents\english-center-ai-backups\phase1_remove_schedule_20261208_215110_e8519e\english_center_demo_before_remove_schedule.dump`

- Dung lượng: **89.973 byte**; TOC và toàn bộ payload đọc thành công bằng `pg_restore`.
- SHA-256: `e00faad88e976375e12a03a18ee64e2cf1d160b68cbcae054bf9475b86c3ddb7`.
- Dump và baseline dùng chung snapshot. Sau upgrade, revision thực tế là `f3a8b6d204ce`, cột đã vắng; cả 6 khóa còn nguyên UUID và toàn bộ giá trị cột giữ lại, bao gồm mã/sĩ số. Các bảng nghiệp vụ khác cũng khớp fingerprint trước/sau.
- Checksum migration `e62a9c47d105` giữ nguyên: `cbc2325b67a79b2e3632e10cc514cbf4cb720b163a73b8a15d851d711f2e7185`.

Các tệp `before.json`, `before_retained_columns.json`, `after.json`, `verification.json`, `backup.json`, `migration.log` trong cùng thư mục backup giữ bằng chứng tổng hợp; không lưu thông tin cá nhân hoặc credential trong báo cáo. Không reset/seed demo, không tác động production hoặc database restore Phase 0.

## Kiểm thử thực tế

| Kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| Backend PostgreSQL test cách ly | **24 PASS, 102 subtest PASS** | [Log](evidence/phase1-no-schedule-backend.txt), [JUnit](evidence/phase1-no-schedule-backend.xml) |
| Contract đã bỏ lịch–ca | PASS | POST/PUT có trường cũ trả 422; GET/list/OpenAPI không có trường; tạo/sửa mã và sĩ số vẫn đạt |
| Migration giữ dữ liệu | PASS | Giữ UUID/mã/sĩ số của khóa mới và khóa legacy, giữ nguyên dòng lớp; bỏ được NULL và danh sách rỗng |
| Chốt chặn dữ liệu lịch–ca | PASS trên PostgreSQL test | Có tổ hợp đã lưu thì upgrade dừng, cột và dữ liệu giữ nguyên |
| Fixture SQLite liên quan | **21 PASS, 97 subtest PASS, 3 SKIP** | [Log](evidence/phase1-no-schedule-sqlite.txt), [JUnit](evidence/phase1-no-schedule-sqlite.xml); ba ca dành riêng PostgreSQL đã chạy đạt trên PostgreSQL |
| Trình duyệt Chrome trên QA | **9/9 PASS** | [Sổ ca](evidence/phase1-no-schedule.json): thêm/sửa/chi tiết, legacy, validation, mã trùng, loading/error/success và responsive |
| Typecheck / lint | PASS | `tsc --noEmit --incremental false`, `eslint src` |
| Cú pháp và revision | PASS | Python AST, `node --check`, `alembic heads` nhận head duy nhất `f3a8b6d204ce` |

Ảnh đã quan sát ở desktop 1440×900 và mobile 390×844: [form desktop](evidence/phase1-no-schedule-form-desktop.png), [form mobile](evidence/phase1-no-schedule-form-mobile.png), [chi tiết](evidence/phase1-no-schedule-details.png). Không còn lựa chọn lịch–ca; mã và sĩ số vẫn hiển thị, không tràn ngang, Tab trong form hoạt động.

Hai cảnh báo reflection index biểu thức của SQLite xuất hiện ở hai ca, tổng bốn warning; không có lỗi test. Không sửa test debt ngoài phạm vi. Phiên kiểm thử dùng đăng nhập thật từ FIX02 và Backend/PostgreSQL thật. Sau dọn, test DB còn 0 bảng người dùng/0 schema QA, credential tạm đã xóa và container test về trạng thái dừng ban đầu. [Tổng hợp](evidence/phase1-no-schedule-verification.json).

## Giới hạn và bàn giao

Chưa chạy full regression, production build hoặc kiểm lại HTTP bằng Admin trên demo trong lượt điều chỉnh này; kết quả API/UI mới được kiểm chứng trên PostgreSQL QA, còn migration và fingerprint dữ liệu được kiểm trên demo thực tế. Không sửa FIX01/FIX02, không tạo seed mới hoặc commit/push.

Lịch và ca mong muốn sẽ thuộc nhu cầu đăng ký của học viên; lịch chính thức thuộc lớp được tổ chức sau đó. **Chưa triển khai nghiệp vụ đăng ký, tổng hợp nhu cầu, tạo/xếp lớp của phase sau.** Dừng sau điều chỉnh Phase 1.
