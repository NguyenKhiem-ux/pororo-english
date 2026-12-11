# Pororo English — Thiết kế Backend phân bổ phòng học

## KG01–KG08 — Khai giảng trước, lập lịch sau (03/12/2026)

**Source đã điều chỉnh; chưa kiểm thử nghiệp vụ, API hoặc database.** Mục này thay thế quy định cho phép tạo lịch khi lớp còn `pending` bên dưới. Không hồi tố ngày/lịch của lớp `ongoing` hoặc `completed` hiện có.

- Chỉ Admin khai giảng `pending → ongoing`, qua PUT lớp hiện có, kể cả request trực tiếp không có `action=start`. Kiểm tra số Enrollment `active` đủ tối thiểu, phân công khớp 246/357 và ca, Teacher active, xung đột phân công trên khoảng đào tạo mới và lịch cũ còn hiệu lực. Không yêu cầu có phòng/lịch trước, không tự tạo ClassSession.
- Mốc khai giảng lấy từ đồng hồ Backend theo `Asia/Ho_Chi_Minh`. Theo lựa chọn của người dùng, chưa lưu timestamp khai giảng riêng, không suy diễn từ `created_at`/`updated_at`. Lưu ổn định ngày bắt đầu giảng dạy vào `EnglishClass.start_date`: thứ Hai tuần kế tiếp cho 246, thứ Ba tuần kế tiếp cho 357; tuần thứ Hai–Chủ Nhật, không cộng cố định 7 ngày.
- Người dùng đã duyệt đổi cách tính `end_date`: tính ngày hết thời lượng theo tháng lịch, **có tính ngày bắt đầu** (cộng tháng, chặn ngày theo cuối tháng, trừ 1 ngày); lấy mốc muộn hơn giữa ngày này và ngày buổi chính khóa cuối theo chỉ tiêu, 3 buổi/tuần. Dùng `total_sessions_snapshot` nếu đã có, nếu chưa thì cấu hình Course hiện tại; thiếu chỉ tiêu không tự đặt số giả, chỉ dự báo theo thời lượng. `end_date` là dự kiến, không phải `completed_at`; học bù sau ngày kết thúc dự kiến và điều kiện hoàn thành vẫn theo quy tắc hiện có.
- Khai giảng ghi trạng thái/ngày trong một transaction, giữ khóa lớp → khóa khóa học → phân công/Teacher. Trùng lịch giáo viên được kiểm tra lại trên khoảng ngày mới. Ngày bắt đầu đã có của lớp ongoing không được chỉnh lùi/đổi để vượt chặn lập lịch; dữ liệu legacy thiếu ngày vẫn có thể bổ sung thủ công qua form hiện có.
- GET `/admin/classes/{id}/start-check` chỉ đọc, trả `opening_date`, `teaching_start_date`, `expected_end_date`, `active_students`, `min_students`, giáo viên hợp lệ, `can_start`, `blockers`. Preview là tham khảo tại thời điểm đọc; PUT tính lại và kiểm tra lại dưới khóa. Không có endpoint khai giảng ghi song song.
- POST `/scheduling/week`, POST `/scheduling/sessions/{id}/makeup`, GET `/scheduling/availability` và GET `/scheduling/room-options` với mục đích regular/makeup dùng cùng kiểm tra trạng thái/ngày bắt đầu. Lớp phải ongoing; ngày buổi phải từ start_date trở đi. Giữ luật thứ/ca chính khóa, sức chứa, phòng active, không trùng, không quá khứ, quota và transaction rollback. Snapshot quota vẫn theo cơ chế hiện có, không ghi lại chỉ tiêu khi khai giảng.
- GET `/scheduling/classes` vẫn trả cả pending/ongoing để tra cứu/tư vấn; bổ sung `can_schedule` làm gợi ý chọn lớp lập lịch (ongoing, giáo viên hợp lệ, đủ ngày, còn quota). Không giữ phòng chỉ vì lớp đủ điều kiện. API lưu luôn kiểm tra lại; không tin cờ này từ client.
- Lịch cũ của lớp pending vẫn đọc được và vẫn hủy theo quyền/quy tắc hiện hành. Khi khai giảng, mọi buổi chưa hủy trước start_date mới, hoặc chính khóa sau end_date mới, làm phát sinh 409 yêu cầu xử lý trước. Không tự xóa/hủy/dời lịch, không xóa attendance. Đổi phòng của lịch đã có giữ quy trình/expected_room_id/audit hiện hành; không tạo thêm buổi. API RoomAllocation và API tự tạo/sinh lịch cũ vẫn 410.
- Frontend: modal khai giảng Admin đọc start-check, hiển thị sĩ số/giáo viên/ngày dự kiến/lý do chặn; form pending phân biệt ngày dự kiến với ngày giảng dạy chưa xác định. WeeklyScheduling chung Admin/Consultant chỉ chọn lớp đủ điều kiện, chặn ngày trước start_date, có nút đến tuần bắt đầu. Tra cứu Consultant vẫn có pending/ongoing, hiển thị “Chuẩn bị giảng dạy” khi ongoing nhưng chưa đến start_date; đây chỉ là nhãn, không là enum mới. Học bù của pending bị chặn trên UI và Backend; hủy lịch cũ vẫn có thể dùng.
- Không đổi chính sách ghi danh sau khai giảng (luồng hiện tại chỉ nhận đăng ký mới ở pending), DD01–DD06, KQ01–KQ07, quyền Teacher/Student, JWT hoặc điều kiện hoàn thành lớp. Lịch Teacher/Student vẫn đọc ClassSession thực tế; đến start_date không tự ghi nhận đã dạy.

| Ngày khai giảng (giờ Việt Nam) | Bắt đầu 246 | Bắt đầu 357 |
| --- | --- | --- |
| 30/11, 03/12 hoặc 06/12/2026 | 07/12/2026 | 08/12/2026 |
| 07/12/2026 | 14/12/2026 | 15/12/2026 |

**Kiểm chứng:** chỉ kiểm tra tĩnh và các đầu vào thuần ngày/giờ, không truy cập DB/API. Test/seed cũ có giả định tạo lịch cho pending cần đối chiếu KG01–KG08 trước khi dùng lần sau; chưa chạy hoặc thay dữ liệu seed. Không migration hoặc thay model/schema database trong thay đổi này. Các kiểm tra đồng thời, 409/503, legacy, trình duyệt và phân quyền thực tế còn chờ người dùng nghiệm thu.

## Quy trình trước KG01–KG08 — 01/12/2026

**Quyết định mới đã duyệt, source đã cập nhật; chưa kiểm thử chức năng.** Mục này thay thế các quy định phòng ưu tiên và phân quyền/hủy cũ bên dưới. Các mục D-01…D-15 và kết quả test cũ được giữ làm lịch sử, không chứng minh quy trình mới đã hoạt động.

- Chỉ `ClassSession.room_id` giữ phòng thực tế theo ngày/ca. Chọn riêng từng buổi; lưu một phần tuần được, ngày bỏ trống không tạo bản ghi. `RoomAllocation` giữ nguyên để tra lịch sử và bảo vệ khóa ngoại, không còn là điều kiện/gợi ý khi xếp lịch, không tự chuyển thành buổi học và không tự hủy allocation khi lớp hoàn thành.
- Admin và Consultant dùng chung API lịch tuần, phòng khả dụng, hủy và học bù. Lớp `pending`/`ongoing` được lập lịch, không cần đạt sĩ số tối thiểu, nhưng phải có phân công giáo viên còn hiệu lực, Teacher active và khớp lịch lớp; buổi chính khóa cần đủ ngày đầu/cuối, đúng 246/357 và ca. Giữ chỉ tiêu, điều kiện phòng, chống trùng và cấm tạo buổi đã bắt đầu/lớp hoàn thành.
- `POST /scheduling/week` giữ một transaction cho cả đợt: khóa lớp → phân công → giáo viên → phòng theo thứ tự, kiểm tra quota cả đợt, flush từng buổi để xác định lỗi `Buổi n`, rollback toàn bộ khi có lỗi. Giữ unique index và `lock_timeout`, 409/503. Chưa chọn/lưu không giữ chỗ.
- Hủy chỉ cho lớp `pending`/`ongoing`, buổi chưa xác nhận và không có bất kỳ điểm danh nào: trước giờ bắt đầu Admin/Consultant; từ giờ bắt đầu đến trước giờ kết thúc Admin/Consultant; từ giờ kết thúc chỉ Admin. Hai khoảng sau bắt buộc `confirm_not_held: true`, một boolean strict, biểu thị người thao tác xác nhận thực tế buổi chưa diễn ra. Thiếu điểm danh không tự chứng minh chưa dạy.
- Audit hủy dùng `cancellation_reason`, `cancelled_by`, `cancelled_at` và cột sẵn có `cancellation_exception_reason` lưu loại ngoại lệ cùng lời xác nhận chưa diễn ra. Không xóa attendance, không tính buổi hủy vào hoàn thành, không tự tạo bù, chỉ giải phóng slot của buổi bị hủy. Bản ghi cũ `completed` nhưng không có `confirmed_at` không được suy là đã xác nhận; vẫn kiểm tra điều kiện/attestation khi Admin xử lý.
- Lớp Chờ mở hiển thị sĩ số thực và cảnh báo khai giảng, không tự hủy lịch/nhả phòng. Backend cấm điểm danh và xác nhận giảng dạy khi còn `pending`, kể cả đường ngoại lệ Admin. Các quy tắc khai giảng, hoàn thành lớp, điểm chuẩn và bảo vệ khoảng ngày giữ nguyên.
- Đổi phòng: Admin/Consultant trước giờ; sau giờ chỉ Admin theo điều kiện hiện có (`scheduled`, chưa xác nhận/chưa điểm danh), bắt buộc lý do và `expected_room_id`. Chỉ đổi phòng của buổi đó; giữ audit `ClassSessionRoomChange`. Modal chính thức dùng lại bản Preview đã duyệt.
- Teacher/Student giữ scope cũ; lịch trả phòng thực tế, trạng thái hủy/bù. Không mở quyền Student xem trước ghi danh.

### API bị ảnh hưởng

| API | Quy trình hiện hành |
| --- | --- |
| GET `/scheduling/classes` | Bỏ `default_room_*`; thêm `active_students`, `min_students`, `start_warning` |
| GET `/scheduling/room-options` | Bỏ `is_default`; không tự chọn từ allocation cũ; liệt kê phòng chưa xóa cùng lý do không khả dụng |
| GET `/scheduling/week`, GET `/class-sessions`, GET `/class-sessions/{id}` | Giữ scope Teacher/Student, cho Admin/Consultant đọc; thêm `class_status`, eligibility hủy/đổi phòng, yêu cầu xác nhận, lý do chặn và ID/ngày buổi thay thế (cả tuần khác) |
| POST `/scheduling/week`, POST `/scheduling/sessions/{id}/makeup` | Admin + Consultant; không tạo endpoint song song |
| POST `/class-sessions/{id}/cancel` | Admin + Consultant, `reason` và `confirm_not_held` cho hủy sau giờ bắt đầu |
| PATCH `/admin/class-sessions/{id}/status` | Nhánh hủy dùng cùng quy tắc và boolean; nhánh xác nhận cấm lớp Chờ mở |
| PATCH `/class-sessions/{id}/room`, PATCH `/admin/class-sessions/{id}/room`, GET `/class-sessions/{id}/room-changes` | Tái sử dụng kiểm tra/phân quyền/audit cũ, mở đường chung cho Admin; giao diện chính thức đã tích hợp |
| POST/PUT/cancel `/admin/room-allocations…` | HTTP **410**, ngừng ghi; GET danh sách lịch sử giữ nguyên |
| POST `/admin/class-sessions`, POST `/admin/class-sessions/generate` | HTTP **410**, ngừng chọn phòng ngầm/tự sinh; dùng `/scheduling/week` |

**Model/migration:** không thêm cột, bảng hoặc index; không cần migration cho thay đổi này. Không áp dụng migration, không truy cập/ghi database trong nhiệm vụ. QA-03 Auth Session không thay đổi; migration của QA-03 là việc riêng theo `AUTH_SESSION.md`.

### Kiểm chứng và test cần cập nhật

Chỉ kiểm tra TypeScript, ESLint và cú pháp Python; không chạy trình duyệt, API, Backend tests, tạo fixture/account hoặc ghi database. Thêm `backend/tests/test_session_policy.py` là kiểm tra thuần bộ nhớ cho biên thời gian/quyền/điểm danh/xác nhận, **chưa chạy**.

Các test cũ cần cập nhật trước lần kiểm thử tích hợp tiếp theo (không xóa để che lỗi):
- `test_preferred_room_rules.py`, `test_legacy_session_api.py`, `test_class_sessions.py`: bỏ kỳ vọng ghi allocation/tự sinh thành công; thay bằng 410 và bảo toàn lịch sử; dữ liệu lịch sử phải nạp trực tiếp qua fixture test cô lập đã có.
- `test_scheduling_rules.py`, `test_scheduling.py`, `test_scheduling_foundation.py`: bỏ kỳ vọng `default_room_*`/`is_default`, dùng đủ khoảng ngày cho buổi chính khóa; Admin cũng được xếp/bù.
- `test_session_lifecycle.py`, `test_attendance.py`, `test_learning_progress.py`, `test_class_capacity_teacher_rules.py`: trước khi điểm danh/xác nhận phải khai giảng hợp lệ; hủy sau giờ cần boolean, phân biệt trong giờ (staff) và sau giờ (Admin); giữ các assert bảo toàn dữ liệu/tiến độ/kết quả.
- `test_session_room_changes.py`: bố trí lịch sử allocation trực tiếp nếu cần; giữ test expected_room_id, xung đột, audit và quyền; bổ sung Admin trước giờ trong đường chung.
- Seed/test seed không chạy và không thay dữ liệu. Các test xác thực cũ còn phải theo hướng dẫn QA-03 riêng.

Các luồng cần người dùng kiểm thử: lưu tuần một phần/rollback toàn đợt và xung đột đồng thời, hủy tại các mốc thời gian, xác nhận chưa diễn ra, lớp Chờ mở, chuỗi bù khác tuần, đổi phòng/lịch sử Admin & Consultant, quyền Teacher/Student và giữ draft khi 409/503. Chưa có kết luận PASS chức năng.

---

## Thiết kế và kết quả kiểm thử trước 01/12/2026 (lịch sử)

**Trạng thái:** Backend đã được nghiệm thu tổng thể trên PostgreSQL test riêng. D-14 và D-15 đã hoàn thiện (mục 11.11). D-01 đến D-15 đã chốt. Migration mới chỉ chạy trên PostgreSQL test riêng, chưa áp dụng lên database chính.
**Cập nhật:** 18/11/2026. **Alembic head trong source:** `a7c3e5f19b24`. **Revision database chính khi kiểm tra chỉ đọc:** `c04e9a3b7d82`.

**Ghi chú 29/11/2026:** môi trường phát triển hiện tại là database demo `english_center_demo` tại `127.0.0.1:5434`, đã ở head `a7c3e5f19b24` (xem [DEMO_GUIDE.md](DEMO_GUIDE.md)). Database chính cổng 5432 không thuộc quy trình phát triển; các nhận xét về database chính bên dưới là trạng thái kiểm tra ngày 18/11. Nội dung thiết kế, quyết định D-01 đến D-15 và kết quả kiểm thử giữ nguyên.

**Giới hạn kiểm chứng:** bộ test đã chạy trên SQLite và PostgreSQL test riêng (mục 11.4 đến 11.11). Số liệu dữ liệu chính là kết quả chỉ đọc ngày 18/11/2026 (mục 10), không chạy lại từ Bước 0 đến Bước 6. Các tính năng **[ĐỀ XUẤT]** chưa được triển khai nên chưa có test cho chúng.

**Ký hiệu trạng thái**

| Nhãn | Ý nghĩa |
| --- | --- |
| **[ĐÃ CÓ]** | Source hiện đã thực hiện |
| **[THIẾU]** | Nghiệp vụ đã chốt nhưng source chưa đáp ứng |
| **[ĐỀ XUẤT]** | Thiết kế mới trong tài liệu này, chưa triển khai |

**Tóm tắt thiết kế**

1. `ClassSession` là nguồn duy nhất giữ chỗ phòng. `RoomAllocation` chỉ còn là phòng ưu tiên của lớp.
2. Không cần ràng buộc chống trùng mới: unique index theo phòng, ngày, ca đã có. Thiết kế giữ index này làm chốt chặn cuối và giữ khóa dòng `Room` để trả lỗi rõ ràng.
3. Migration chỉ thêm một bảng lịch sử đổi phòng, không sửa dữ liệu cũ.
4. Quy tắc mới chỉ áp dụng cho thao tác ghi mới. Dữ liệu lịch sử được giữ nguyên.
5. Cần thêm 4 API: xem phòng khả dụng, Consultant đổi phòng, Admin đổi phòng và xem lịch sử đổi phòng. Các API còn lại chỉ sửa quy tắc.
6. Database chính đã có đủ index chống trùng và không có bản ghi trùng. Có 1 buổi lệch lịch lớp được giữ nguyên cho đến khi xác minh thực tế (D-10).

---

## 1. Hiện trạng source

### 1.1. Mức đáp ứng theo từng nghiệp vụ

| Mã | Nghiệp vụ | [ĐÃ CÓ] | [THIẾU] |
| --- | --- | --- | --- |
| A | Lập lịch đúng 246/357 và ca | `POST /scheduling/week` lưu cả đợt theo giao dịch, kiểm tra thứ, ca, khoảng ngày, chỉ tiêu và lớp đã kết thúc (Bước 2) | Không còn |
| B | Phòng trống theo ngày, ca | `GET /scheduling/availability` và `GET /scheduling/room-options` dùng cùng quy tắc với API ghi (Bước 2) | Không còn |
| C | Sức chứa, trạng thái phòng | Kiểm tra ở lịch tuần, học bù và API cũ, dùng giá trị mới nhất sau khi khóa (Bước 1), áp dụng cả khi đổi phòng (Bước 3) | Không còn |
| D | Đổi phòng không hủy buổi | API đổi phòng cho Consultant và Admin, có lịch sử thay đổi (Bước 3) | Không còn |
| E | Chống đặt trùng đồng thời | Khóa dòng, unique index ([class_session.py:85](../backend/app/models/class_session.py#L85)), `lock_timeout`, thông báo trùng cụ thể (Bước 1) và chống ghi đè khi đổi phòng (Bước 3) | Không còn |
| F | Trùng giáo viên và lớp | Cấp buổi chặn bằng kiểm tra và unique index. Cấp phân công chặn hai lớp trùng lịch, ca và khoảng ngày (Bước 4) | Không còn |
| G | Tăng sĩ số khi phòng không đủ | Kiểm tra phòng thực tế của mọi buổi `scheduled`, kể cả buổi quá giờ chưa xử lý (Bước 4). `RoomAllocation` không còn chặn đổi sĩ số (Bước 5) | Không còn |
| H | Phân quyền, ngoại lệ | Consultant lập lịch, Admin xử lý ngoại lệ hủy, xác nhận và đổi phòng (Bước 3) | Không còn |
| I | Bảo toàn lịch sử | Chuỗi hủy/bù, xác nhận, điểm danh và audit điểm danh | Cần giữ nguyên khi thêm đổi phòng |
| J | Chặn lịch quá khứ, khoảng ngày | Lịch tuần và học bù chặn thời điểm đã qua, kiểm tra khoảng ngày (Bước 2). API cũ dùng chung các quy tắc này (Bước 6) | Không còn |

### 1.2. Phát hiện kỹ thuật ảnh hưởng đến thiết kế

| Mã | Phát hiện | Hệ quả |
| --- | --- | --- |
| S1 | Production có `autoflush=False` ([database.py:34](../backend/app/database.py#L34)), còn API trong test từng chạy với `autoflush=True` | **Đã xử lý ở Bước 0:** API trong test dùng chung `SessionLocal` của production, chỉ khác database |
| S2 | `POST /admin/class-sessions/generate` gọi kiểm tra chỉ tiêu trong vòng lặp nhưng không flush ([class_sessions.py:233](../backend/app/api/class_sessions.py#L233)) | **Đã sửa ở Bước 1:** API kiểm tra chỉ tiêu cho cả đợt trước khi tạo buổi. Dữ liệu chính chưa có lớp nào vượt (Q12) |
| S3 | Học bù và API cũ từng khóa `Room` hoặc `User` mà không dùng `populate_existing` | **Đã sửa ở Bước 1:** mọi đường ghi lịch khóa qua `lock_room` và `lock_teacher` trong [scheduling_rules.py](../backend/app/services/scheduling_rules.py) |
| S4 | **Đã xác nhận trên database chính:** `lock_timeout = 0` và `statement_timeout = 0` | **Đã xử lý ở Bước 1:** 7 API ghi `class_sessions` đặt `SET LOCAL lock_timeout = '5s'`. Các API ghi khác giữ nguyên |
| S5 | `database_write` từng đổi mọi `IntegrityError` thành một thông báo chung | **Đã sửa ở Bước 1:** trùng phòng, giáo viên, lớp có thông báo riêng; lỗi khác giữ thông báo an toàn cũ |
| S6 | Frontend chỉ hiển thị `detail` khi là chuỗi ([admin-api.ts:10](../frontend/src/lib/api/admin-api.ts#L10)) | Lỗi nghiệp vụ mới phải giữ `detail` dạng chuỗi |
| S7 | `PUT /admin/rooms/{id}` từng kiểm tra sức chứa ngay cả khi không giảm sức chứa | **Đã sửa ở Bước 5:** chỉ kiểm tra khi sức chứa giảm hoặc phòng chuyển từ active sang inactive, nên đổi tên không bị dữ liệu cũ chặn |
| S8 | `PUT /admin/classes/{id}` từng chặn đổi ngày bắt đầu/kết thúc khi còn buổi `scheduled` | **Đã sửa ở Bước 4:** được đổi khoảng ngày nếu buổi chính khóa `scheduled` không bị đẩy ra ngoài khoảng mới |
| S9 | Kiểm tra phòng tính cả buổi `scheduled` đã quá giờ ([rooms.py:76](../backend/app/api/rooms.py#L76)) | **Giữ nguyên theo D-01:** buổi chưa được xử lý vẫn bảo vệ phòng của nó |
| S10 | `POST /admin/class-sessions` và `/generate` không có màn hình gọi, chỉ được test sử dụng | **Đã đóng băng ở Bước 6:** giữ route, đánh dấu `deprecated` trong OpenAPI. `seed_demo.py` không còn gọi các hàm nội bộ của đường này |
| S11 | Khi bật `STAFF_TEST_POSTGRES=1`, `test_admin_staff.py` từng kết nối thẳng vào database chính | **Đã xử lý ở Bước 0:** mọi test PostgreSQL phải qua [postgres_guard.py](../backend/tests/postgres_guard.py), từ chối mọi database trên server chính |

---

## 2. Nghiệp vụ đã chốt

| Mã | Quy tắc | Trạng thái Backend |
| --- | --- | --- |
| BR-01 | Lớp có lịch cố định `246` (thứ 2, 4, 6) hoặc `357` (thứ 3, 5, 7) | **[ĐÃ CÓ]** |
| BR-02 | Ca 1 18:00–19:45, ca 2 20:00–21:45 | **[ĐÃ CÓ]** |
| BR-03 | Buổi chính khóa phải đúng thứ và ca của lớp | **[ĐÃ CÓ]** từ Bước 2 |
| BR-04 | Phòng được chọn riêng cho từng buổi, có thể khác nhau trong cùng lớp | **[ĐÃ CÓ]** |
| BR-05 | Hai lớp không được dùng một phòng cùng ngày và ca | **[ĐÃ CÓ]**, đã kiểm chứng đồng thời trên PostgreSQL test |
| BR-06 | Phòng được chọn phải hoạt động và đủ sức chứa | **[ĐÃ CÓ]** |
| BR-07 | Phòng được dùng lại ở ngày hoặc ca khác khi không trùng | **[ĐÃ CÓ]** |
| BR-08 | Đổi phòng trước giờ học mà không cần hủy buổi | **[ĐÃ CÓ]** từ Bước 3 |
| BR-09 | Chống đặt trùng khi nhiều Consultant thao tác đồng thời | **[ĐÃ CÓ]**, đã kiểm chứng trên PostgreSQL test |
| BR-10 | `ClassSession.room_id` là phòng chính thức của buổi | **[ĐÃ CÓ]** |
| BR-11 | `RoomAllocation` chỉ là phòng ưu tiên, không giữ chỗ, không tự sửa buổi đã xếp | **[ĐÃ CÓ]** từ Bước 5, xem mục 3 |
| BR-12 | Học bù được ngoại lệ thứ và ca, phải liên kết với buổi bị hủy | **[ĐÃ CÓ]** |
| BR-13 | Không tạo lịch mới trong quá khứ | **[ĐÃ CÓ]** ở lịch tuần và học bù từ Bước 2, ở API cũ từ Bước 6 |

**Ngoài phạm vi:** quy trình thỏa thuận và xác nhận học bù, các nghiệp vụ học viên tự hủy, chuyển lớp, chuyển khóa, học phí, và mọi thay đổi Frontend.

### Các quyết định đã chốt

| Mã | Quyết định | Áp dụng trong thiết kế |
| --- | --- | --- |
| D-01 | `RoomAllocation` chỉ là phòng ưu tiên, `ClassSession` là nguồn giữ chỗ duy nhất, giữ quy tắc bảo vệ buổi đã xếp và lịch sử | Mục 3 |
| D-02 | Admin được đổi phòng sau giờ bắt đầu như ngoại lệ có kiểm soát, không được đổi buổi đã xác nhận, đã hủy hoặc đã hoàn thành | Mục 5.1 |
| D-03 | Lớp chưa có khoảng ngày vẫn được xếp lịch nếu thỏa các quy tắc khác | Mục 4.3 |
| D-04 | Chặn phân công giáo viên trùng lịch theo mẫu học, ca và khoảng ngày; thiếu ngày thì xử lý theo hướng an toàn | Mục 6.7 |
| D-05 | Buổi bù được nằm ngoài khoảng ngày của lớp | Mục 4.2 |
| D-06 | Đóng băng API tạo buổi kiểu cũ, chưa xóa | Mục 3.2 |
| D-07 | Sức chứa tính theo `max_students` | Mục 4.2 |
| D-08 | Đổi phòng bắt buộc nhập lý do và lưu lịch sử | Mục 5 và 9 |
| D-09 | Admin không được đổi phòng của buổi đã có điểm danh. Ngoại lệ sau giờ bắt đầu chỉ dành cho buổi `scheduled`, chưa có bản ghi điểm danh và chưa xác nhận, bắt buộc có lý do và lịch sử | Mục 5.1 |
| D-10 | Buổi sai thứ, sai ca và quá giờ ở Q3/Q10 được giữ nguyên cho đến khi xác minh thực tế. Không tự động hủy, xác nhận hoặc sửa dữ liệu | Mục 10.2 |
| D-11 | Dùng PostgreSQL test riêng ở cổng host 5433, với container, volume và database độc lập với production | Mục 11.1 |
| D-12 | Buổi chính khóa `scheduled` vốn đã nằm ngoài khoảng ngày của lớp trước khi chỉnh sửa được giữ nguyên làm ngoại lệ. Không được làm buổi đang hợp lệ trở thành sai phạm vi, không tự hủy, sửa, xác nhận hoặc hợp thức hóa dữ liệu cũ, không tạo mới buổi chính khóa ngoài khoảng ngày | Mục 4.3 |
| D-13 | Lớp đang có ít nhất một buổi `scheduled` thì không được xóa `start_date` hoặc `end_date` đã thiết lập. Lớp chưa từng có ngày vẫn được xếp lịch theo D-03 và không bị tự động gán ngày | Mục 4.3 |
| D-14 | `POST /admin/class-sessions/generate` bỏ qua ngày đã bắt đầu và tạo các buổi còn lại. Kết quả phải cho biết số ngày tạo và bỏ qua; nếu không tạo được buổi nào thì không báo thành công | Mục 8.8 |
| D-15 | Buổi demo đã xác nhận được mang ngày trong quá khứ, nhưng chỉ trên database demo hoặc test. `seed_demo.py --apply` phải có database đích được chỉ định tường minh và từ chối database chính hoặc đích không xác minh được | Mục 8.8 |

---

## 3. Vai trò của RoomAllocation và ClassSession

### 3.1. Nguyên tắc

| | `ClassSession` | `RoomAllocation` |
| --- | --- | --- |
| Ý nghĩa | Phòng thực tế của một buổi | Phòng ưu tiên của lớp |
| Giữ chỗ | **Có**, là nguồn duy nhất | **Không** |
| Dùng để xác định phòng bận | Có | Không bao giờ |
| Khi thay đổi | Chỉ đổi đúng buổi đó, có lịch sử | Không tác động đến buổi nào |
| Bắt buộc phải có | Có `room_id` | Không |

### 3.2. Các ràng buộc cũ đang phụ thuộc RoomAllocation

| # | Vị trí | Hành vi hiện tại | Đề xuất | Giai đoạn |
| --- | --- | --- | --- | --- |
| 1 | [rooms.py](../backend/app/api/rooms.py) giảm sức chứa | Từng chặn theo cả phân bổ active | **Đã làm ở Bước 5:** chỉ chặn theo buổi `scheduled`, chỉ kiểm tra khi sức chứa thực sự giảm | 2 |
| 2 | [rooms.py](../backend/app/api/rooms.py) ngừng hoạt động phòng | Từng chặn theo cả phân bổ active | **Đã làm ở Bước 5:** chỉ chặn khi còn buổi `scheduled`, kể cả buổi quá giờ chưa xử lý, và thông báo số buổi cần xử lý | 2 |
| 3 | [rooms.py:95](../backend/app/api/rooms.py#L95) xóa phòng | Chặn nếu từng có phân bổ hoặc buổi học | **Giữ nguyên** và kiểm tra thêm bảng lịch sử đổi phòng | 1 |
| 4 | [classes.py:182](../backend/app/api/classes.py#L182) đổi thứ, ca | Chặn nếu còn phân bổ active | **Giữ nguyên**, vì phân bổ lưu bản sao thứ và ca | — |
| 5 | [classes.py](../backend/app/api/classes.py) đổi sĩ số | Từng chặn mọi thay đổi nếu còn phân bổ active | **Đã làm ở Bước 5:** giảm sĩ số không phụ thuộc phân bổ, tăng sĩ số kiểm tra theo mục 6.6 | 2 |
| 6 | [classes.py:221](../backend/app/api/classes.py#L221) hoàn thành lớp | Tự hủy phân bổ active | **Giữ nguyên** | — |
| 7 | [classes.py:242](../backend/app/api/classes.py#L242) xóa lớp | Chặn nếu có lịch sử phân bổ | **Giữ nguyên** | — |
| 8 | [room_allocations.py](../backend/app/api/room_allocations.py) đổi phân bổ | Từng chặn nếu còn buổi `scheduled` liên kết | **Đã làm ở Bước 5:** tạo phân bổ mới, giữ bản ghi cũ làm lịch sử, không sửa buổi đã xếp | 2 |
| 9 | [room_allocations.py](../backend/app/api/room_allocations.py) hủy phân bổ | Từng chặn nếu còn buổi `scheduled` liên kết | **Đã làm ở Bước 5:** không sửa buổi đã xếp | 2 |
| 10 | [room_allocations.py](../backend/app/api/room_allocations.py) thông báo lỗi | Từng nói "trùng lịch phòng" dù không kiểm tra trùng phòng | **Đã làm ở Bước 5:** "Lớp đã có phòng ưu tiên đang hiệu lực" | 2 |
| 11 | [class_sessions.py](../backend/app/api/class_sessions.py) tạo buổi kiểu cũ | Request không có `room_id` nên đề xuất phòng ưu tiên của lớp | **Đã làm ở Bước 6:** đóng băng, kiểm tra từng buổi bằng đúng quy tắc của lịch tuần, chặn quá khứ, không thêm nơi gọi mới | 3 |
| 12 | [seed_demo.py](../backend/scripts/seed_demo.py) dữ liệu demo | Từng bắt buộc buổi khớp phân bổ | **Đã làm ở Bước 6:** mỗi buổi có phòng thực tế riêng, tạo qua quy tắc lịch chính thức, Admin đổi phòng ưu tiên không làm dữ liệu demo sai | 3 |

Khi phòng ưu tiên không còn dùng được (ngừng hoạt động hoặc thiếu chỗ), hệ thống **không tự hủy** phân bổ. API trả `default_room_usable = false` để Frontend không gợi ý phòng đó.

### 3.3. So sánh phương án chuyển đổi

| Phương án | Ưu điểm | Nhược điểm | Kết luận |
| --- | --- | --- | --- |
| Giữ bảng, đổi ý nghĩa thành phòng ưu tiên | Không cần sửa schema, giữ lịch sử và khóa ngoại | Tên bảng không phản ánh đúng ý nghĩa mới | **Chọn** |
| Xóa bảng và cột `room_allocation_id` | Mô hình gọn | Mất lịch sử, phải sửa nhiều test và seed, rủi ro cao | Không chọn |
| Biến phân bổ thành giữ chỗ cứng | Dễ hiểu với mô hình lớp cố định phòng | Trái quyết định phòng linh hoạt, tạo hai nguồn giữ chỗ | Không chọn |

**Các giai đoạn**

- **Giai đoạn 1, chỉ bổ sung:** thêm quy tắc lịch và đổi phòng, chưa nới ràng buộc cũ.
- **Giai đoạn 2, nới ràng buộc (đã làm ở Bước 5):** thực hiện các dòng 1, 2, 5, 8, 9, 10 theo D-01, đồng thời cập nhật phần chữ của đặc tả Phòng học và Lớp học đã duyệt (nay gộp vào [UI_FOUNDATION.md](UI_FOUNDATION.md) mục 7.2 và 7.3).
- **Giai đoạn 3, đóng băng API cũ (đã làm ở Bước 6):** xử lý các dòng 11, 12.

### 3.4. Cột `class_sessions.room_allocation_id`

Giữ nguyên, chỉ coi là dấu vết nguồn gốc của buổi tạo bằng API cũ. Không dùng để suy ra phòng hiện tại. Đổi phòng không ghi đè cột này. Không backfill cho buổi đang `NULL`. Lịch tuần, học bù và `seed_demo.py` để trống cột này.

---

## 4. Quy trình phân phòng từng buổi

### 4.1. Luồng đề xuất

1. Consultant chọn lớp. `GET /scheduling/classes` trả thêm thứ, ca, khoảng ngày và phòng ưu tiên.
2. Consultant chọn ngày trong lịch lớp. `GET /scheduling/room-options` trả danh sách phòng và lý do không khả dụng.
3. Consultant chọn phòng và gửi `POST /scheduling/week`.
4. Backend khóa dữ liệu và **kiểm tra lại toàn bộ**. Kết quả xem phòng trống trước đó chỉ mang tính gợi ý.
5. Nếu một buổi trong đợt không hợp lệ, cả đợt được hoàn tác và lỗi nêu rõ số thứ tự buổi.

### 4.2. Quy tắc theo loại thao tác

| Quy tắc | Chính khóa | Học bù | Đổi phòng | API cũ của Admin |
| --- | --- | --- | --- | --- |
| Đúng thứ 246/357 | Bắt buộc [ĐÃ CÓ] | Miễn | Không kiểm tra lại | [ĐÃ CÓ] |
| Đúng ca của lớp | Bắt buộc [ĐÃ CÓ] | Miễn | Không kiểm tra lại | [ĐÃ CÓ] |
| Trong khoảng ngày của lớp, nếu lớp có ngày | Bắt buộc [ĐÃ CÓ] | Miễn | Không kiểm tra lại | [ĐÃ CÓ] |
| Chưa đến giờ bắt đầu | Bắt buộc [ĐÃ CÓ] | Bắt buộc [ĐÃ CÓ] | Bắt buộc, trừ ngoại lệ Admin | Bắt buộc [ĐÃ CÓ từ Bước 6] |
| Phòng hoạt động, chưa xóa | [ĐÃ CÓ] | [ĐÃ CÓ] | [ĐÃ CÓ] | [ĐÃ CÓ] |
| Sức chứa ≥ `max_students` | [ĐÃ CÓ] | [ĐÃ CÓ] | [ĐÃ CÓ] | [ĐÃ CÓ] |
| Phòng trống đúng ngày và ca | [ĐÃ CÓ] | [ĐÃ CÓ] | [ĐÃ CÓ] | [ĐÃ CÓ] |
| Giáo viên và lớp không trùng | [ĐÃ CÓ] | [ĐÃ CÓ] | Không đổi nên không kiểm tra | [ĐÃ CÓ] |
| Chỉ tiêu buổi | [ĐÃ CÓ] | [ĐÃ CÓ] | Không ảnh hưởng | [ĐÃ CÓ] |
| Liên kết buổi đã hủy | Không áp dụng | [ĐÃ CÓ] | Không ảnh hưởng | Không áp dụng |

Một buổi là **chính khóa** khi `makeup_for_session_id IS NULL`. Buổi thay thế xếp qua lịch tuần cũng là chính khóa, nên phải đúng lịch lớp.

### 4.3. Quy tắc thời gian **[ĐÃ CÓ từ Bước 2, dòng cuối từ Bước 4]**

- Múi giờ nghiệp vụ là `Asia/Ho_Chi_Minh`, dùng lại `LOCAL_TIMEZONE`.
- Buổi được coi là đã bắt đầu khi `thời điểm hiện tại ≥ session_date + start_time`.
- Vẫn được xếp ca 2 của hôm nay nếu chưa đến 20:00.
- Khoảng ngày: nếu lớp có `start_date` và `end_date`, buổi chính khóa phải nằm trong khoảng này, kể cả hai đầu mút.
- Lớp chưa có ngày thì không kiểm tra khoảng ngày (D-03).
- Được kéo dài hoặc đổi khoảng ngày khi còn buổi `scheduled`, miễn thay đổi không đẩy buổi chính khóa `scheduled` nào ra ngoài khoảng mới. Buổi học bù được phép nằm ngoài (D-05). Buổi cũ vốn đã nằm ngoài khoảng trước đó không chặn thao tác và được giữ nguyên (D-12). Hệ thống không tự sửa ngày, ca hoặc phòng của buổi.
- Lớp đang có buổi `scheduled`, kể cả buổi quá giờ chưa xử lý và buổi học bù, không được xóa ngày đã thiết lập. API trả 409 (D-13).
- Trong `PUT /admin/classes/{id}`, trường ngày không gửi lên giữ nguyên giá trị đã lưu, còn trường gửi `null` là yêu cầu xóa ngày đó.
- Khi lớp không còn buổi `scheduled`, Admin chỉ được xóa cả hai ngày cùng lúc. Kết quả chỉ còn một ngày thì API trả 422. Việc xóa ngày vẫn phải qua quy tắc giáo viên ở mục 6.7.

---

## 5. Quy trình đổi phòng

Toàn bộ quy trình là **[ĐÃ CÓ từ Bước 3]**.

### 5.1. Điều kiện

| Điều kiện | Consultant | Admin |
| --- | --- | --- |
| Buổi ở trạng thái `scheduled` | Bắt buộc | Bắt buộc |
| Chưa đến giờ bắt đầu | Bắt buộc | Được ngoại lệ, ghi `is_exception = true` |
| Buổi chưa có điểm danh | Luôn đúng vì chưa đến giờ học | Bắt buộc (D-09) |
| `expected_room_id` khớp phòng hiện tại | Bắt buộc | Bắt buộc |
| Phòng mới khác phòng hiện tại | Bắt buộc | Bắt buộc |
| Phòng mới hoạt động và đủ chỗ | Bắt buộc | Bắt buộc |
| Phòng mới trống đúng ngày và ca | Bắt buộc | Bắt buộc |
| Lý do 5–500 ký tự | Bắt buộc | Bắt buộc |

**Xử lý theo trạng thái buổi (D-02)**

| Trạng thái buổi | Consultant | Admin |
| --- | --- | --- |
| `scheduled`, chưa đến giờ bắt đầu | Được đổi | Được đổi, `is_exception = false` |
| `scheduled`, đã đến giờ, chưa có điểm danh | 409 | Được đổi, `is_exception = true` |
| `scheduled`, đã có điểm danh | 409 | **409** (D-09) |
| `completed` hoặc đã xác nhận | 409 | 409 |
| `cancelled` | 409 | 409 |

Ngoại lệ của Admin chỉ bỏ qua điều kiện thời gian, không bỏ qua kiểm tra phòng. Điểm danh chứng minh buổi học đã diễn ra ở một phòng thực tế, nên D-09 không cho ghi đè. Thao tác điểm danh và đổi phòng cùng khóa dòng lớp trước, nên việc kiểm tra điểm danh trong giao dịch là đáng tin cậy.

`expected_room_id` chống ghi đè lẫn nhau: nếu hai người cùng mở một buổi, người lưu sau nhận 409 và phải tải lại.

### 5.2. Các bước trong một giao dịch

1. Đọc buổi không khóa để lấy `class_id`.
2. Khóa `EnglishClass` bằng `FOR UPDATE`.
3. Khóa `ClassSession` và nạp lại dữ liệu mới nhất.
4. Kiểm tra trạng thái, thời gian, điểm danh và `expected_room_id`.
5. Khóa **cả phòng hiện tại và phòng đích** bằng `FOR UPDATE`, theo `id` tăng dần, với `populate_existing`. Bảng lịch sử có khóa ngoại tới cả hai phòng, nên nếu chỉ khóa phòng đích, hai request đổi phòng ngược chiều có thể deadlock.
6. Kiểm tra phòng hoạt động, sức chứa và trùng lịch, loại trừ chính buổi này.
7. Cập nhật `room_id` và thêm một dòng lịch sử.
8. Commit. Nếu unique index báo trùng, hoàn tác và trả 409.

### 5.3. Dữ liệu không thay đổi

Đổi phòng chỉ ghi `class_sessions.room_id`, `class_sessions.updated_at` và một dòng lịch sử. Không thay đổi trạng thái buổi, ngày, ca, giáo viên, `room_allocation_id`, liên kết học bù, chỉ tiêu, xác nhận, điểm danh và kết quả học tập.

---

## 6. Quy tắc kiểm tra xung đột

### 6.1. Các lớp bảo vệ

| Xung đột | Kiểm tra ở ứng dụng | Chốt chặn database | Khóa tuần tự hóa |
| --- | --- | --- | --- |
| Trùng phòng | `check_slot` **[ĐÃ CÓ]** | `uq_class_sessions_live_room_slot` **[ĐÃ CÓ]** | `Room FOR UPDATE` **[ĐÃ CÓ]** |
| Trùng giáo viên | `check_slot` **[ĐÃ CÓ]** | `uq_class_sessions_live_teacher_slot` **[ĐÃ CÓ]** | `User FOR UPDATE` **[ĐÃ CÓ]** |
| Trùng lớp | `check_slot` **[ĐÃ CÓ]** | `uq_class_sessions_live_class_slot` **[ĐÃ CÓ]** | `EnglishClass FOR UPDATE` **[ĐÃ CÓ]** |
| Trùng trong cùng một đợt | Tập `seen_*` **[ĐÃ CÓ]** | Ba index trên | Trong một giao dịch |
| Hai buổi bù cho một buổi hủy | Kiểm tra **[ĐÃ CÓ]** | `uq_class_sessions_makeup_parent` **[ĐÃ CÓ]** | `EnglishClass FOR UPDATE` |

Ba index slot chỉ tính buổi `status <> 'cancelled'`, nên buổi đã hủy trả lại phòng ngay và buổi đã hoàn thành vẫn giữ lịch sử chiếm phòng.

**Đã xác minh trên database chính:** cả bốn index của `class_sessions` đều tồn tại, unique, hợp lệ và có đúng điều kiện. Không có slot nào bị trùng (Q1, Q5).

### 6.2. So sánh cơ chế chống trùng

| Cơ chế | Đánh giá | Kết luận |
| --- | --- | --- |
| Chỉ kiểm tra ở giao diện | Không chống được request đồng thời | Không dùng |
| `SELECT` rồi `INSERT` không khóa | Hai request cùng thấy phòng trống | Không dùng riêng |
| **Partial unique index** | Database bảo đảm kể cả khi code có lỗi | **Chốt chặn cuối, đã có** |
| **Khóa dòng `Room FOR UPDATE`** | Request sau chờ rồi nhận lỗi rõ ràng, đồng thời giữ ổn định sức chứa và trạng thái | **Giữ, đã có** |
| Advisory lock theo phòng, ngày, ca | Trùng chức năng với hai cơ chế trên | Không cần |
| Isolation `SERIALIZABLE` | Phải xây cơ chế thử lại toàn hệ thống | Không cần |
| `EXCLUDE USING gist` | Chỉ cần khi giờ học tùy ý và có thể chồng lấn | Không cần |

Equality là đủ vì ca học là khung giờ rời rạc: `ck_class_sessions_shift_times` gắn mỗi `shift_code` với đúng một giờ bắt đầu và kết thúc, hai ca không chồng lấn.

### 6.3. Diễn biến khi hai Consultant đặt cùng phòng

| Bước | Consultant A (lớp A1) | Consultant B (lớp A2) |
| --- | --- | --- |
| 1 | Khóa lớp A1 | Khóa lớp A2 |
| 2 | Khóa phòng P101 | Chờ khóa P101 |
| 3 | Thấy phòng trống, thêm buổi, commit | Vẫn chờ |
| 4 | | Nhận khóa, đọc lại và thấy buổi của A1 |
| 5 | | Nhận 409: "Phòng P101 đã được lớp A1 sử dụng" |

Nếu bước kiểm tra bị bỏ sót, unique index vẫn từ chối bản ghi thứ hai.

### 6.4. Thứ tự khóa thống nhất

Mọi thao tác ghi lịch phải khóa theo thứ tự sau để tránh deadlock:

1. `EnglishClass`, theo `id` tăng dần
2. `ClassSession`
3. `TeacherAssignment` và `RoomAllocation`
4. `User` của giáo viên, theo `id` tăng dần
5. `Room`, theo `id` tăng dần

**Kết quả rà soát các đường ghi hiện có** (đọc source, chưa chạy thử đồng thời):

| Thao tác | Thứ tự khóa | Đánh giá |
| --- | --- | --- |
| Lập lịch tuần | Lớp, phân công, giáo viên, phòng; mỗi nhóm sắp theo `id` | Đúng |
| Học bù | Lớp, buổi, phân công, giáo viên, phòng | Đúng |
| Tạo buổi kiểu cũ | Lớp, phân công, phân bổ, giáo viên, phòng | Đúng |
| Hủy và xác nhận buổi | Lớp, buổi, phân công | Đúng |
| Điểm danh, kết quả học tập | Lớp, buổi hoặc phân công, bản ghi con | Đúng |
| Phân bổ phòng | Lớp, phân bổ, phòng | Đúng |
| Phân công giáo viên | Lớp, phân công, giáo viên | Đúng |
| Sửa lớp | Lớp, khóa học, phân công và giáo viên, phòng | Đúng |
| Đăng ký, ghi danh | Lớp, yêu cầu hoặc ghi danh | Đúng |
| Sửa, xóa phòng | Chỉ khóa phòng | Đúng |

Không phát hiện đảo thứ tự khóa trong source hiện tại. 21 test đồng thời hiện có đã đạt 5 lần liên tiếp trên PostgreSQL test (mục 11.4).

Đổi phòng đã tuân theo thứ tự này từ Bước 3, tăng sĩ số và đổi khoảng ngày từ Bước 4. Khóa ngoại cũng tạo khóa ngầm trên dòng được tham chiếu, nên mọi phòng được ghi vào lịch sử đổi phòng phải được khóa trước (mục 5.2).

### 6.5. Xử lý lỗi giao dịch **[ĐÃ CÓ từ Bước 1]**

- Đặt `SET LOCAL lock_timeout = '5s'` cho các giao dịch ghi lịch trên PostgreSQL.
- Hết thời gian chờ khóa hoặc deadlock trả 503 với thông báo thử lại, qua nhánh `OperationalError` đã có. **Đã xác nhận trên PostgreSQL test.**
- `IntegrityError` được phân loại theo tên constraint để trả thông báo trùng phòng, giáo viên hoặc lớp. Tên constraint đọc được từ lỗi PostgreSQL (**đã xác nhận**). Không đưa nội dung lỗi database ra response.
- Mọi lần khóa `Room` phải dùng `populate_existing`, xử lý S3.

### 6.6. Tăng sĩ số tối đa **[ĐÃ CÓ từ Bước 4]**

Khi `max_students` tăng trong `PUT /admin/classes/{id}`:

1. Lớp đã được khóa từ đầu request.
2. Khóa phòng thực tế (`ClassSession.room_id`) của mọi buổi `scheduled`, **kể cả buổi đã quá giờ nhưng chưa được xử lý**, theo `id` tăng dần, dùng `populate_existing`.
3. Nếu có phòng thiếu chỗ, trả 409 và không lưu thay đổi nào.

Ví dụ thông báo: "Không thể tăng sĩ số lên 25: phòng P101 (20 chỗ) của các buổi đã xếp không đủ chỗ. Hãy đổi phòng các buổi này trước."

Hệ thống không tự đổi phòng. Buổi `cancelled` và `completed` không được tính. Giảm sĩ số không bị chặn vì sức chứa phòng. Khóa phòng ngăn việc giảm sức chứa xảy ra đồng thời, vì `PUT /admin/rooms/{id}` cũng khóa cùng dòng đó. Đổi phòng và xếp lịch khóa lớp trước nên được tuần tự hóa với thao tác tăng sĩ số.

Từ Bước 5, `RoomAllocation` không còn chặn đổi sĩ số. Nếu sĩ số mới vượt sức chứa của phòng ưu tiên, phân bổ vẫn được giữ và được báo là không sử dụng được. Lớp có phân bổ đang hiệu lực vẫn chưa được đổi thứ hoặc ca, vì phân bổ lưu bản sao hai giá trị này.

### 6.7. Trùng lịch giáo viên ở cấp phân công **[ĐÃ CÓ từ Bước 4]**

Từ chối phân công khi giáo viên đã có phân công active ở lớp khác thỏa đồng thời:

- Lớp đó chưa kết thúc.
- Cùng `study_pattern` và `shift_code`.
- Khoảng ngày giao nhau. **Nếu một trong hai lớp thiếu ngày, hệ thống coi là có giao nhau và từ chối (D-04).** Thông báo yêu cầu Admin nhập khoảng ngày cho lớp trước khi phân công.

Mọi thao tác có thể tạo trùng lịch (tạo phân công, đổi giáo viên, đổi hoặc xóa khoảng ngày của lớp đang có giáo viên) đều khóa dòng giáo viên trước khi kiểm tra, nên các request đồng thời được tuần tự hóa. Khoảng ngày tính cả hai đầu mút. Không kiểm tra lại khi giáo viên và khoảng ngày không đổi, để dữ liệu cũ vẫn sửa được các thông tin khác. Đổi ngày mà vẫn còn trùng với lớp khác thì bị từ chối.

Không dùng unique index cho quy tắc này, vì index cũ đã bị bỏ tại [e8a4f1c2b903](../backend/alembic/versions/e8a4f1c2b903_flexible_weekly_scheduling.py#L26) và không biểu diễn được điều kiện khoảng ngày. Database chính có 0 cặp phân công trùng tại lần kiểm tra chỉ đọc ngày 18/11/2026 (Q8).

---

## 7. Phân quyền Admin và Consultant

| Thao tác | Admin | Consultant | Trạng thái |
| --- | --- | --- | --- |
| Lập lịch tuần | Không | Có | [ĐÃ CÓ] |
| Xếp học bù | Không | Có | [ĐÃ CÓ] |
| Hủy buổi trước giờ học | Không | Có | [ĐÃ CÓ] |
| Hủy hoặc xác nhận ngoại lệ, có lý do | Có | Không | [ĐÃ CÓ] |
| Xem lịch tuần | Có | Có | [ĐÃ CÓ] |
| Xem phòng khả dụng theo ngày và ca | Có | Có | [ĐÃ CÓ] |
| Đổi phòng trước giờ học | Có | Có | [ĐÃ CÓ] |
| Đổi phòng sau giờ bắt đầu, buổi chưa xác nhận và chưa có điểm danh | Có, ghi ngoại lệ | Không | [ĐÃ CÓ] |
| Xem lịch sử đổi phòng | Có | Có | [ĐÃ CÓ] |
| Quản lý phòng ưu tiên | Có | Không | [ĐÃ CÓ] |
| Xem phòng ưu tiên khi lập lịch | Có | Có | [ĐÃ CÓ] |
| Quản lý phòng, lớp, phân công giáo viên | Có | Không | [ĐÃ CÓ] |
| Tạo buổi bằng API cũ | Có | Không | [ĐÃ CÓ], đã đóng băng từ Bước 6 |

Không vai trò nào được bỏ qua kiểm tra trùng phòng, trùng giáo viên, trùng lớp, trạng thái phòng và sức chứa.

---

## 8. API cần bổ sung hoặc sửa

### 8.1. Tổng hợp

| API | Trạng thái | Thay đổi |
| --- | --- | --- |
| `POST /scheduling/week` | **Đã sửa ở Bước 2** | Thêm quy tắc chính khóa và chặn quá khứ |
| `GET /scheduling/availability` | **Đã sửa ở Bước 2** | Áp dụng cùng quy tắc, trả thêm `reason_code` |
| `GET /scheduling/classes` | **Đã sửa ở Bước 2** | Trả thêm thông tin lịch và phòng ưu tiên |
| `POST /scheduling/sessions/{id}/makeup` | **Đã sửa ở Bước 2** | Chặn quá khứ |
| `GET /scheduling/room-options` | **Đã thêm ở Bước 2, sửa ở Bước 5** | Danh sách phòng theo ngày và ca; phòng ưu tiên đang ngừng hoạt động vẫn được liệt kê với `ROOM_UNAVAILABLE` |
| `PATCH /class-sessions/{id}/room` | **Đã thêm ở Bước 3** | Consultant đổi phòng |
| `PATCH /admin/class-sessions/{id}/room` | **Đã thêm ở Bước 3** | Admin đổi phòng, có ngoại lệ |
| `GET /class-sessions/{id}/room-changes` | **Đã thêm ở Bước 3** | Xem lịch sử đổi phòng |
| `PUT /admin/classes/{id}` | **Đã sửa ở Bước 4** | Kiểm tra tăng sĩ số, cho đổi khoảng ngày có điều kiện, chặn xóa ngày khi còn buổi `scheduled` (D-13), trả 503 khi chờ khóa quá lâu |
| `PUT /admin/rooms/{id}` | **Đã sửa ở Bước 5** | Bỏ phụ thuộc phân bổ, giữ bảo vệ buổi `scheduled`, sửa S7, trả 503 khi chờ khóa quá lâu |
| `DELETE /admin/rooms/{id}` | **Đã sửa ở Bước 3** | Kiểm tra thêm lịch sử đổi phòng |
| `POST`, `PUT`, `POST cancel` tại `/admin/room-allocations` | **Đã sửa ở Bước 5** | Không còn bị chặn bởi buổi đã xếp, trả 503 khi chờ khóa quá lâu |
| `GET /admin/room-allocations` | **Đã sửa ở Bước 5** | Trả thêm `room_usable`: phòng ưu tiên đang hiệu lực còn hoạt động và đủ sức chứa hay không. Trường này không xác nhận phòng trống ở một ngày, ca cụ thể |
| `POST`, `PUT` tại `/admin/teacher-assignments` | **Đã sửa ở Bước 4** | Chặn trùng lịch theo mục 6.7, trả 503 khi chờ khóa quá lâu |
| `POST /admin/class-sessions`, `/generate` | **Đã đóng băng ở Bước 6** | Dùng chung quy tắc của lịch tuần, chặn giờ đã qua, đánh dấu `deprecated`, chưa xóa (mục 8.8) |
| `GET /scheduling/week` | Giữ nguyên | Đã đủ dữ liệu để dựng lịch sử dụng phòng theo tuần |

### 8.2. `GET /scheduling/room-options` — đã có từ Bước 2

**Quyền:** Admin, Consultant. API chỉ đọc, kết quả mang tính gợi ý.

| Tham số | Bắt buộc | Mô tả |
| --- | --- | --- |
| `class_id` | Có | Lớp cần xếp |
| `session_date` | Có | Ngày học |
| `shift_code` | Có | `evening_1` hoặc `evening_2` |
| `purpose` | Không | `regular` (mặc định), `makeup`, `room_change` |
| `session_id` | Khi `purpose=room_change` | Buổi đang đổi phòng, được loại khỏi kiểm tra trùng |

```json
{
  "slot_valid": true,
  "slot_detail": null,
  "slot_reason_code": null,
  "items": [
    { "room_id": "uuid", "room_name": "P101", "capacity": 20, "available": false,
      "reason_code": "ROOM_OCCUPIED", "detail": "Đang được lớp A1 sử dụng", "is_default": true },
    { "room_id": "uuid", "room_name": "P102", "capacity": 25, "available": true,
      "reason_code": "AVAILABLE", "detail": null, "is_default": false }
  ]
}
```

- `reason_code` của phòng: `AVAILABLE`, `ROOM_OCCUPIED`, `ROOM_TOO_SMALL`, `ROOM_UNAVAILABLE`, `CURRENT_ROOM`, `SLOT_INVALID`.
- `slot_reason_code` của ngày và ca: `CLASS_COMPLETED`, `WRONG_WEEKDAY`, `WRONG_SHIFT`, `OUTSIDE_CLASS_DATES`, `SLOT_STARTED`, `TEACHER_UNAVAILABLE`, `CLASS_BUSY`, `TEACHER_BUSY`, `TARGET_REACHED`, `SESSION_NOT_SCHEDULED`, `SESSION_HAS_ATTENDANCE`.
- Khi `slot_valid = false`, không phòng nào có `available = true`.
- `makeup` chỉ miễn thứ, ca và khoảng ngày. `room_change` không kiểm tra lại lịch chính khóa của buổi đang đổi.
- Phòng đã xóa không xuất hiện trong danh sách. Phòng ngừng hoạt động cũng không xuất hiện, trừ phòng ưu tiên hiện hành của lớp: phòng này được liệt kê với `available = false`, `reason_code = ROOM_UNAVAILABLE` và `is_default = true`.
- Lỗi: 401, 403, 404 (lớp hoặc buổi không tồn tại), 422 (tham số sai hoặc buổi không khớp lớp, ngày, ca).

### 8.3. `PATCH /class-sessions/{id}/room` — đã có từ Bước 3

**Quyền:** Consultant. API Admin `PATCH /admin/class-sessions/{id}/room` dùng cùng request và response.

```json
{ "room_id": "uuid-phong-moi", "expected_room_id": "uuid-phong-hien-tai", "reason": "Phòng P101 hỏng máy chiếu" }
```

**Response 200:** `SessionResponse` hiện có, với `room_id` và `room_name` mới.

| HTTP | Trường hợp |
| --- | --- |
| 401, 403 | Chưa đăng nhập hoặc sai vai trò |
| 404 | Không tìm thấy buổi |
| 409 | Buổi không ở trạng thái `scheduled` |
| 409 | Đã qua giờ bắt đầu (Consultant) |
| 409 | Buổi đã có điểm danh (D-09) |
| 409 | Phòng của buổi vừa được người khác đổi |
| 409 | Phòng không tồn tại, ngừng hoạt động, thiếu chỗ hoặc đã có lớp khác |
| 422 | Sai định dạng, lý do không hợp lệ, phòng mới trùng phòng hiện tại |
| 503 | Database bận hoặc hết thời gian chờ khóa |

### 8.4. `GET /class-sessions/{id}/room-changes` — đã có từ Bước 3

**Quyền:** Admin, Consultant.

```json
{
  "items": [{
    "id": "uuid", "session_id": "uuid",
    "old_room_id": "uuid", "old_room_name": "P101",
    "new_room_id": "uuid", "new_room_name": "P102",
    "changed_by": "uuid", "changed_by_name": "Tên nhân viên",
    "changed_at": "2026-11-18T10:00:00Z",
    "reason": "Phòng P101 hỏng máy chiếu", "is_exception": false
  }],
  "total": 1
}
```

Sắp xếp mới nhất trước. Không có API sửa hoặc xóa lịch sử.

### 8.5. `POST /scheduling/week` — đã sửa ở Bước 2

`GET /scheduling/availability` dùng cùng quy tắc, giữ `available` và `detail`, trả thêm `reason_code`.

Request và response giữ nguyên. Bổ sung lỗi 409, vẫn có tiền tố `Buổi n:`:

| Trường hợp | Ví dụ `detail` |
| --- | --- |
| Sai thứ | `Buổi 2: Lớp A1 học thứ 2, 4, 6; ngày 19/11/2026 là thứ 5` |
| Sai ca | `Buổi 2: Lớp A1 học ca 1 (18:00–19:45)` |
| Ngoài khoảng ngày | `Buổi 2: Ngày học nằm ngoài thời gian của lớp` |
| Đã qua giờ | `Buổi 2: Không thể xếp lịch đã qua giờ bắt đầu` |

### 8.6. `GET /scheduling/classes` — đã sửa ở Bước 2

Giữ các trường cũ và thêm: `study_pattern`, `shift_code`, `start_date`, `end_date`, `max_students`, `default_room_id`, `default_room_name`, `default_room_usable`.

### 8.7. Tổ chức mã nguồn **[ĐÃ CÓ từ Bước 1]**

[scheduling_rules.py](../backend/app/services/scheduling_rules.py) chứa quy tắc dùng chung, vì `scheduling.py` đang import từ `class_sessions.py`, nên đặt logic đổi phòng trong một trong hai file sẽ gây import vòng. Service có hàm `current_time()` để test có thể cố định thời gian. Các bước sau bổ sung quy tắc lịch vào file này.

### 8.8. API tạo buổi kiểu cũ — đã đóng băng ở Bước 6

| Nội dung | Quy tắc |
| --- | --- |
| Phạm vi | `POST /admin/class-sessions` và `POST /admin/class-sessions/generate`. Quyền vẫn là Admin, request và response giữ nguyên |
| Đóng băng | Route vẫn hoạt động và được đánh dấu `deprecated` trong OpenAPI. Tính năng lập lịch mới chỉ thêm vào `/scheduling` |
| Nơi gọi | Frontend không gọi hai route này. Chỉ bộ test Backend còn sử dụng |
| Phòng của buổi | Request không có `room_id` nên hệ thống đề xuất phòng ưu tiên hiện hành. Phòng đó chỉ được dùng khi hợp lệ tại đúng ngày và ca |
| Lớp chưa có phòng ưu tiên | Trả 409 và hướng dẫn chọn phòng cho từng buổi tại màn hình lập lịch tuần |
| Quy tắc | Dùng chung `check_candidate` với lịch tuần: lớp chưa kết thúc, đúng thứ, ca và khoảng ngày, chưa đến giờ bắt đầu, giáo viên hợp lệ, phòng hoạt động, đủ sức chứa, không trùng lớp, giáo viên hoặc phòng |
| Thời gian | `POST` trả 409 nếu ca đã bắt đầu. `/generate` bỏ qua các ngày đã bắt đầu và chỉ tạo các ngày còn lại (D-14) |
| Kết quả `/generate` | Giữ `items`, `created` và thêm `skipped`, `skipped_dates`. Ngày đã có buổi không tính là ngày bị bỏ qua. Nếu không tạo được buổi nào, API trả 409 và nêu số ngày đã qua giờ, số ngày đã có lịch |
| Chỉ tiêu và kiểm tra | Mọi ngày còn lại được kiểm tra chỉ tiêu và quy tắc xếp lịch trước khi lưu. Một ngày không hợp lệ thì cả đợt không được lưu |
| `seed_demo.py` | Tạo buổi qua `check_candidate`. Chỉ buổi demo đã xác nhận mới được mang ngày trong quá khứ, các quy tắc còn lại vẫn áp dụng (D-15) |
| `seed_demo.py --apply` | Bắt buộc có `DEMO_SEED_DATABASE_URL`, không dùng URL mặc định của ứng dụng. Đích phải ở máy local, có cổng rõ ràng, không có tùy chọn đổi hướng kết nối, tên database kết thúc bằng `_demo` hoặc `_test`, và không nằm trên server PostgreSQL của ứng dụng. Các điều kiện này được kiểm tra trước khi kết nối; trước khi ghi, seed đối chiếu lại tên database thực tế |
| `--dry-run`, `--validate` | Giữ nguyên, không ghi dữ liệu |

---

## 9. Thay đổi database

### 9.1. Bảng mới `class_session_room_changes` **[ĐÃ CÓ từ Bước 3]**

| Cột | Kiểu | Ràng buộc |
| --- | --- | --- |
| `id` | UUID | Khóa chính |
| `session_id` | UUID | NOT NULL, FK `class_sessions.id`, `ON DELETE RESTRICT` |
| `old_room_id` | UUID | NOT NULL, FK `rooms.id`, `ON DELETE RESTRICT` |
| `new_room_id` | UUID | NOT NULL, FK `rooms.id`, `ON DELETE RESTRICT` |
| `changed_by` | UUID | NOT NULL, FK `users.id`, `ON DELETE RESTRICT` |
| `changed_at` | TIMESTAMPTZ | NOT NULL, mặc định `now()` |
| `reason` | TEXT | NOT NULL, độ dài sau khi trim từ 5 đến 500 |
| `is_exception` | BOOLEAN | NOT NULL, mặc định `false` |

- CHECK `old_room_id <> new_room_id`.
- Index `ix_room_changes_session_changed_at (session_id, changed_at)`.

### 9.2. Migration

- Revision [a7c3e5f19b24](../backend/alembic/versions/a7c3e5f19b24_class_session_room_changes.py), `down_revision = "c04e9a3b7d82"`.
- [env.py](../backend/alembic/env.py) luôn dùng engine của database chính, nên lệnh `alembic upgrade` không được dùng để kiểm thử.
- Chỉ tạo bảng mới, không khóa lâu các bảng đang dùng, không sửa dữ liệu cũ.
- `downgrade` từ chối chạy nếu bảng đã có dữ liệu, theo mẫu [b93d8f4c2a61](../backend/alembic/versions/b93d8f4c2a61_attendance_changes.py#L37).
- Chỉ chạy trên database chính khi có phê duyệt riêng, sau khi sao lưu và kiểm tra revision.

### 9.3. Những thay đổi không thực hiện

| Không làm | Lý do |
| --- | --- |
| Thêm unique index phòng, ngày, ca | Đã có |
| Thêm CHECK đúng thứ 246/357 trên `class_sessions` | Cần dữ liệu từ bảng lớp và sẽ xung đột với dữ liệu lịch sử |
| Xóa hoặc đổi tên `room_allocations` | Giữ lịch sử, giảm rủi ro |
| Xóa `room_allocation_id` | Giữ dấu vết nguồn gốc |
| Khôi phục index trùng phòng hoặc giáo viên theo thứ và ca | Trái quyết định phòng linh hoạt, không xét khoảng ngày |

---

## 10. Ảnh hưởng dữ liệu cũ

### 10.1. Nguyên tắc

1. Không sửa, xóa hoặc backfill dữ liệu lịch sử.
2. Quy tắc mới chỉ kiểm tra khi có thao tác ghi mới.
3. Buổi cũ sai lịch vẫn hợp lệ để xem, điểm danh, xác nhận và đổi phòng.
4. Đổi phòng không kiểm tra lại thứ và ca của buổi cũ.
5. Các trường hợp bất thường được báo cáo cho người phụ trách quyết định, không tự xử lý.

### 10.2. Kết quả kiểm tra thực tế

**Thời điểm:** 18/11/2026. **Đích đã xác minh:** database `english_center`, role `english_app`, kết nối qua `127.0.0.1:5432` tới container PostgreSQL 17.11 theo `docker-compose.yml`, revision trùng head trong source. Mọi truy vấn chạy trong transaction READ ONLY, có `statement_timeout`, `lock_timeout` và được rollback. Không có thao tác ghi.

**Quy mô dữ liệu rất nhỏ:** 4 lớp (3 lớp mang tên demo), 3 phòng, 3 phân bổ, 3 phân công, 10 buổi học. Kết quả bằng 0 chỉ phản ánh dữ liệu hiện tại, không chứng minh code an toàn.

| Mã | Nội dung | Kết quả | Đánh giá |
| --- | --- | --- | --- |
| Q1 | Revision, index, constraint ca học | `c04e9a3b7d82`; 6 index cần có đều unique và hợp lệ; 2 index cũ đã bỏ không còn; constraint đã validate | **Đạt** |
| Q2 | Tổng quan buổi học | 3 `completed`, 7 `scheduled`; 9 buổi từ API cũ, 1 buổi từ lịch tuần, 0 buổi bù | Thông tin |
| Q3 | Buổi chính khóa lệch lịch lớp | **1 buổi `scheduled` đã quá giờ, sai cả thứ và ca.** 9 buổi còn lại đúng | **Giữ nguyên theo D-10** |
| Q4 | Phòng của buổi `scheduled` | 0 thiếu chỗ, 0 phòng không dùng được | **Đạt** |
| Q5 | Trùng phòng, giáo viên, lớp | 0, 0, 0 | **Đạt** |
| Q6 | Phân bổ đang hiệu lực | 3 phân bổ, không có phòng lỗi, không lệch lịch, không dùng chung phòng | **Đạt** |
| Q7 | Buổi liên kết phân bổ | 9 buổi, phòng đều khớp; 6 buổi `scheduled` từng chặn việc đổi hoặc hủy phân bổ | Đã bỏ chặn ở Bước 5 |
| Q8 | Phân công giáo viên trùng lịch | 0 cặp | **Đạt** |
| Q9 | Lớp thiếu khoảng ngày | 1 lớp `pending` thiếu ngày; 3 lớp `ongoing` đủ ngày; 0 lớp thiếu một đầu | Hợp lệ theo D-03 |
| Q10 | Buổi quá giờ chưa xác nhận | 1 buổi, thuộc lớp `ongoing`, chưa có điểm danh, chưa quá 7 ngày | **Giữ nguyên theo D-10** |
| Q11 | Chuỗi học bù | 0 buổi bù, không có bất thường | **Đạt** |
| Q12 | Chỉ tiêu buổi | 3 lớp có chỉ tiêu, 0 lớp vượt; 0 lớp có buổi mà chưa có chỉ tiêu | **Đạt** |
| X1 | Điểm danh theo trạng thái buổi | Chỉ 3 buổi `completed` có điểm danh; 0 buổi `scheduled` có điểm danh | Chưa phát sinh tình huống D-09 |
| X2 | Buổi đang diễn ra lúc kiểm tra | 0 | Thông tin |
| X3 | Bộ đếm deadlock | 0 | Chưa đủ làm bằng chứng vì chưa có tải đồng thời |

Buổi ở Q3 và Q10 là cùng một buổi: chỉ có 1 buổi `scheduled` đã quá giờ. Rất có thể đây là buổi duy nhất được tạo từ lịch tuần, vì API cũ luôn kiểm tra thứ và ca, nhưng truy vấn tổng hợp không xác định từng bản ghi. Theo D-10, buổi này được giữ nguyên cho đến khi xác minh thực tế; hệ thống không tự hủy, xác nhận hoặc sửa.

### 10.3. Truy vấn đã chạy

So với bản đầu, các truy vấn được chỉnh như sau:

- Q1 lọc theo schema, đọc trạng thái hợp lệ của index và kiểm tra thêm constraint ca học.
- Q3, Q8, Q9 xử lý `NULL` cho cả ngày bắt đầu và ngày kết thúc. Q8 tách cặp thiếu ngày khỏi cặp giao nhau rõ ràng.
- Q4 tách buổi sắp tới và buổi đã quá giờ.
- Q6 không tính lớp đã kết thúc khi đếm phòng dùng chung.
- Q10 tách theo trạng thái lớp và tình trạng điểm danh.
- Q12 dùng `LEFT JOIN`, kiểm tra cả số buổi đã xác nhận và lớp chưa có chỉ tiêu.
- X1 đến X3 là truy vấn bổ sung để đánh giá D-02 và rủi ro deadlock.

```sql
BEGIN TRANSACTION READ ONLY;
SET LOCAL statement_timeout = '15s';
SET LOCAL lock_timeout = '2s';
SET LOCAL idle_in_transaction_session_timeout = '30s';

-- B0. Quy mô dữ liệu
SELECT (SELECT count(*) FROM english_classes) AS classes,
       (SELECT count(*) FROM english_classes WHERE name LIKE 'Demo Pororo %') AS demo_named_classes,
       (SELECT count(*) FROM rooms WHERE deleted_at IS NULL) AS rooms,
       (SELECT count(*) FROM rooms WHERE deleted_at IS NULL AND status = 'active') AS active_rooms,
       (SELECT count(*) FROM room_allocations) AS allocations,
       (SELECT count(*) FROM teacher_assignments) AS assignments,
       (SELECT count(*) FROM class_sessions) AS sessions;

-- Q1. Revision, index và constraint
SELECT version_num FROM alembic_version;
SELECT c.relname AS index_name, t.relname AS table_name, i.indisunique AS is_unique,
       i.indisvalid AS is_valid, i.indisready AS is_ready,
       pg_get_indexdef(i.indexrelid) AS definition, pg_get_expr(i.indpred, i.indrelid) AS predicate
FROM pg_index i
JOIN pg_class c ON c.oid = i.indexrelid
JOIN pg_class t ON t.oid = i.indrelid
JOIN pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname = current_schema()
  AND c.relname IN ('uq_class_sessions_live_room_slot', 'uq_class_sessions_live_teacher_slot',
                    'uq_class_sessions_live_class_slot', 'uq_class_sessions_makeup_parent',
                    'uq_allocations_active_class', 'uq_assignments_active_class',
                    'uq_allocations_active_room_slot', 'uq_assignments_active_teacher_slot')
ORDER BY c.relname;
SELECT conname AS constraint_name, convalidated AS is_validated
FROM pg_constraint WHERE conname = 'ck_class_sessions_shift_times';

-- Q2. Tổng quan buổi học
SELECT status, room_allocation_id IS NOT NULL AS from_allocation,
       makeup_for_session_id IS NOT NULL AS is_makeup, count(*) AS total
FROM class_sessions GROUP BY 1, 2, 3 ORDER BY 1, 2, 3;

-- Q3. Buổi chính khóa lệch lịch lớp
SELECT s.status,
       CASE WHEN s.session_date + s.start_time > (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')
            THEN 'upcoming' ELSE 'started_or_past' END AS timing,
       count(*) AS total,
       count(*) FILTER (WHERE NOT (
         (c.study_pattern = '246' AND EXTRACT(ISODOW FROM s.session_date) IN (1, 3, 5)) OR
         (c.study_pattern = '357' AND EXTRACT(ISODOW FROM s.session_date) IN (2, 4, 6))
       )) AS wrong_weekday,
       count(*) FILTER (WHERE s.shift_code <> c.shift_code) AS wrong_shift,
       count(*) FILTER (WHERE c.start_date IS NOT NULL AND c.end_date IS NOT NULL
                          AND (s.session_date < c.start_date OR s.session_date > c.end_date)) AS outside_range,
       count(*) FILTER (WHERE c.start_date IS NULL OR c.end_date IS NULL) AS class_without_range
FROM class_sessions s JOIN english_classes c ON c.id = s.class_id
WHERE s.makeup_for_session_id IS NULL AND s.status <> 'cancelled'
GROUP BY 1, 2 ORDER BY 1, 2;

-- Q4. Phòng của các buổi đã xếp
SELECT CASE WHEN s.session_date + s.start_time > (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')
            THEN 'upcoming' ELSE 'started_or_past' END AS timing,
       count(*) AS total,
       count(*) FILTER (WHERE r.capacity < c.max_students) AS room_too_small,
       count(*) FILTER (WHERE r.status <> 'active' OR r.deleted_at IS NOT NULL) AS room_unusable
FROM class_sessions s
JOIN english_classes c ON c.id = s.class_id
JOIN rooms r ON r.id = s.room_id
WHERE s.status = 'scheduled'
GROUP BY 1 ORDER BY 1;

-- Q5. Trùng slot, kỳ vọng cả ba bằng 0
SELECT 'room' AS kind, count(*) AS duplicated_slots FROM (
  SELECT 1 FROM class_sessions WHERE status <> 'cancelled'
  GROUP BY room_id, session_date, shift_code HAVING count(*) > 1) x
UNION ALL
SELECT 'teacher', count(*) FROM (
  SELECT 1 FROM class_sessions WHERE status <> 'cancelled'
  GROUP BY teacher_id, session_date, shift_code HAVING count(*) > 1) x
UNION ALL
SELECT 'class', count(*) FROM (
  SELECT 1 FROM class_sessions WHERE status <> 'cancelled'
  GROUP BY class_id, session_date, shift_code HAVING count(*) > 1) x;

-- Q6. Phân bổ đang hiệu lực
SELECT count(*) AS active_total,
       count(*) FILTER (WHERE r.status <> 'active' OR r.deleted_at IS NOT NULL) AS room_unusable,
       count(*) FILTER (WHERE r.capacity < c.max_students) AS room_too_small,
       count(*) FILTER (WHERE a.study_pattern <> c.study_pattern OR a.shift_code <> c.shift_code) AS schedule_mismatch,
       count(*) FILTER (WHERE c.status = 'completed') AS on_completed_class
FROM room_allocations a
JOIN rooms r ON r.id = a.room_id
JOIN english_classes c ON c.id = a.class_id
WHERE a.status = 'active';
SELECT count(*) AS shared_room_groups FROM (
  SELECT 1 FROM room_allocations a JOIN english_classes c ON c.id = a.class_id
  WHERE a.status = 'active' AND c.status <> 'completed'
  GROUP BY a.room_id, a.study_pattern, a.shift_code HAVING count(*) > 1) x;

-- Q7. Buổi liên kết phân bổ
SELECT count(*) AS total,
       count(*) FILTER (WHERE s.room_id <> a.room_id) AS room_differs,
       count(*) FILTER (WHERE s.status = 'scheduled' AND a.status = 'cancelled') AS scheduled_on_cancelled,
       count(*) FILTER (WHERE s.status = 'scheduled' AND a.status = 'active') AS scheduled_on_active
FROM class_sessions s JOIN room_allocations a ON a.id = s.room_allocation_id;

-- Q8. Cặp phân công giáo viên trùng lịch
SELECT count(*) AS conflicting_pairs,
       count(*) FILTER (WHERE ca.start_date IS NOT NULL AND ca.end_date IS NOT NULL
                          AND cb.start_date IS NOT NULL AND cb.end_date IS NOT NULL) AS known_date_overlap_pairs,
       count(*) FILTER (WHERE ca.start_date IS NULL OR ca.end_date IS NULL
                           OR cb.start_date IS NULL OR cb.end_date IS NULL) AS missing_date_pairs,
       count(DISTINCT a.teacher_id) AS teachers_affected
FROM teacher_assignments a
JOIN teacher_assignments b ON a.teacher_id = b.teacher_id AND a.id < b.id AND a.class_id <> b.class_id
  AND a.study_pattern = b.study_pattern AND a.shift_code = b.shift_code
JOIN english_classes ca ON ca.id = a.class_id
JOIN english_classes cb ON cb.id = b.class_id
WHERE a.status = 'active' AND b.status = 'active'
  AND ca.status <> 'completed' AND cb.status <> 'completed'
  AND (ca.start_date IS NULL OR ca.end_date IS NULL OR cb.start_date IS NULL OR cb.end_date IS NULL
       OR (ca.start_date <= cb.end_date AND cb.start_date <= ca.end_date));

-- Q9. Khoảng ngày của lớp
SELECT status, count(*) AS total,
       count(*) FILTER (WHERE start_date IS NULL AND end_date IS NULL) AS without_dates,
       count(*) FILTER (WHERE (start_date IS NULL) <> (end_date IS NULL)) AS partial_dates
FROM english_classes GROUP BY status ORDER BY status;

-- Q10. Buổi đã qua giờ kết thúc nhưng chưa xác nhận
SELECT c.status AS class_status,
       CASE WHEN EXISTS (SELECT 1 FROM attendance a WHERE a.session_id = s.id)
            THEN 'has_attendance' ELSE 'no_attendance' END AS attendance_state,
       count(*) AS total,
       count(*) FILTER (WHERE CAST((now() AT TIME ZONE 'Asia/Ho_Chi_Minh') AS date) - s.session_date > 7) AS older_than_7_days
FROM class_sessions s JOIN english_classes c ON c.id = s.class_id
WHERE s.status = 'scheduled'
  AND s.session_date + s.end_time <= (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')
GROUP BY 1, 2 ORDER BY 1, 2;

-- Q11. Chuỗi học bù
SELECT count(*) AS total,
       count(*) FILTER (WHERE p.status <> 'cancelled') AS parent_not_cancelled,
       count(*) FILTER (WHERE p.class_id <> m.class_id) AS different_class
FROM class_sessions m JOIN class_sessions p ON p.id = m.makeup_for_session_id;

-- Q12. Chỉ tiêu buổi
SELECT count(*) AS classes_with_target,
       count(*) FILTER (WHERE live > target) AS live_over_target,
       count(*) FILTER (WHERE confirmed > target) AS confirmed_over_target
FROM (
  SELECT c.id, c.total_sessions_snapshot AS target,
         count(s.id) FILTER (WHERE s.status <> 'cancelled') AS live,
         count(s.id) FILTER (WHERE s.status = 'completed' AND s.confirmed_at IS NOT NULL) AS confirmed
  FROM english_classes c LEFT JOIN class_sessions s ON s.class_id = c.id
  WHERE c.total_sessions_snapshot IS NOT NULL
  GROUP BY c.id, c.total_sessions_snapshot) x;
SELECT count(DISTINCT c.id) AS classes_with_live_sessions_no_target
FROM english_classes c JOIN class_sessions s ON s.class_id = c.id AND s.status <> 'cancelled'
WHERE c.total_sessions_snapshot IS NULL;

-- X1. Điểm danh theo trạng thái buổi
SELECT s.status,
       CASE WHEN s.session_date + s.start_time > (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')
            THEN 'upcoming' ELSE 'started_or_past' END AS timing,
       count(DISTINCT s.id) AS sessions_with_attendance
FROM class_sessions s JOIN attendance a ON a.session_id = s.id
GROUP BY 1, 2 ORDER BY 1, 2;

-- X2. Buổi đang diễn ra
SELECT count(*) AS in_progress_now FROM class_sessions
WHERE status = 'scheduled'
  AND session_date + start_time <= (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')
  AND session_date + end_time > (now() AT TIME ZONE 'Asia/Ho_Chi_Minh');

-- X3. Bộ đếm deadlock
SELECT deadlocks FROM pg_stat_database WHERE datname = current_database();

ROLLBACK;
```

Cần chạy lại bộ truy vấn này ngay trước khi áp dụng migration lên database chính.

---

## 11. Kế hoạch kiểm thử

### 11.1. Môi trường

- Chỉ chạy kiểm thử ghi dữ liệu trên PostgreSQL test riêng theo [docker-compose.test.yml](../docker-compose.test.yml): container `pororo_test_db`, volume `pororo_test_pgdata`, database `english_center_test`, cổng `127.0.0.1:5433`.
- [postgres_guard.py](../backend/tests/postgres_guard.py) từ chối mọi database trên server chính và mọi database không có chữ `test` trong tên.
- Khi chạy test PostgreSQL, đặt `DB_PASSWORD` thành giá trị không hợp lệ để tiến trình test không có mật khẩu database chính.
- Không dùng SQLite làm bằng chứng cho khóa dòng và tính đồng thời.
- API trong test dùng `SessionLocal(bind=...)`, cùng cấu hình `autoflush=False, expire_on_commit=False` với production.
- Cố định thời gian bằng `scheduling_rules.current_time()` khi test cần tạo lịch ở ngày cũ.

```powershell
docker compose -f docker-compose.test.yml up -d --wait
cd backend
$env:STAFF_TEST_POSTGRES = "1"
# Set TEST_DATABASE_URL from private local configuration (test PostgreSQL 5433 only).
# Set DB_PASSWORD privately if required by the local test configuration.
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py"
```

### 11.2. Danh sách test đề xuất

| Mã | Nhóm | Tình huống | Kỳ vọng |
| --- | --- | --- | --- |
| T-01 | Đồng thời (PG) | Hai Consultant đặt cùng phòng, ngày, ca cho hai lớp | Một 201, một 409, database có 1 buổi |
| T-02 | Đồng thời (PG) | Hai request đổi hai buổi vào cùng một phòng trống | Một 200, một 409, có đúng 1 dòng lịch sử |
| T-03 | Đồng thời (PG) | Một request đặt mới và một request đổi phòng vào cùng phòng | Một thành công, một 409 |
| T-04 | Đồng thời (PG) | Hai người đổi phòng của cùng một buổi | Người sau nhận 409 do `expected_room_id` |
| T-05 | Đồng thời (PG) | Đổi phòng và hủy cùng một buổi | Kết quả nhất quán, không có lịch sử mồ côi |
| T-06 | Đồng thời (PG) | Tăng sĩ số và giảm sức chứa phòng | Không thể có phòng thiếu chỗ sau khi cả hai kết thúc |
| T-07 | Đồng thời (PG) | Hai đợt đặt phòng theo thứ tự ngược nhau | Không treo, kết quả 201/409 hoặc 503 có thể thử lại |
| T-08 | Đồng thời (PG) | Chèn trực tiếp hai bản ghi trùng slot | Lỗi `23505` |
| T-09 | Lịch | Hai lớp cùng ngày, ca, khác phòng và khác giáo viên | Cả hai 201 |
| T-10 | Lịch | Một phòng dùng cho ca 1 và ca 2 cùng ngày | Cả hai 201 |
| T-11 | Lịch | Lớp 246 xếp thứ 3; lớp 357 xếp thứ 2; xếp Chủ nhật | 409 |
| T-12 | Lịch | Lớp ca 1 xếp vào ca 2 | 409 |
| T-13 | Lịch | Ngày trước `start_date`, sau `end_date`, đúng hai đầu mút | 409, 409, 201 |
| T-14 | Lịch | Lớp không có khoảng ngày | 201 nếu đúng thứ và ca |
| T-15 | Lịch | Xếp ngày đã qua, ca đã bắt đầu hôm nay, ca sau hôm nay | 409, 409, 201 |
| T-16 | Lịch | Một buổi sai trong đợt nhiều buổi | 409, không buổi nào được lưu |
| T-17 | Học bù | Bù khác thứ, khác ca, ngoài khoảng ngày | 201, có liên kết với buổi hủy |
| T-18 | Học bù | Bù cho buổi chưa hủy, bù lần hai, bù vào quá khứ | 409 |
| T-19 | Phòng | Phòng inactive, đã xóa, thiếu chỗ, đủ đúng sức chứa | 409, 409, 409, 201 |
| T-20 | Đổi phòng | Đổi hợp lệ trước giờ học | 200, chỉ đổi phòng, có 1 dòng lịch sử |
| T-21 | Đổi phòng | Đổi sang phòng đã có lớp khác | 409, dữ liệu giữ nguyên |
| T-22 | Đổi phòng | Đổi sang chính phòng hiện tại, lý do quá ngắn | 422 |
| T-23 | Đổi phòng | Consultant đổi sau giờ bắt đầu | 409 |
| T-24 | Đổi phòng | Admin đổi sau giờ bắt đầu, buổi chưa có điểm danh | 200, `is_exception = true` |
| T-25 | Đổi phòng | Đổi buổi `completed` hoặc `cancelled`, kể cả Admin | 409 |
| T-26 | Đổi phòng | Buổi cũ sai thứ vẫn đổi được phòng | 200 |
| T-27 | Sĩ số | Tăng sĩ số khi phòng sắp tới thiếu chỗ | 409, lớp giữ nguyên |
| T-28 | Sĩ số | Tăng sĩ số khi đủ chỗ; giảm sĩ số; chỉ buổi đã hủy hoặc đã hoàn thành thiếu chỗ. Buổi `scheduled` quá giờ chưa xử lý vẫn được tính | 200; riêng buổi quá giờ thiếu chỗ trả 409 |
| T-29 | Giáo viên | Phân công hai lớp cùng lịch, ca, khoảng ngày giao nhau | 409 |
| T-30 | Giáo viên | Khác ca, khác lịch, hoặc khoảng ngày rời nhau | 201 |
| T-31 | Giáo viên | Hai request phân công đồng thời (PG) | Một 201, một 409 |
| T-32 | Giáo viên | Đổi ngày lớp làm phát sinh trùng lịch giáo viên | 409 |
| T-33 | Phân bổ | Đổi hoặc hủy phòng ưu tiên khi còn buổi đã xếp | 200, các buổi giữ nguyên phòng |
| T-34 | Phân bổ | Phòng ưu tiên không giữ chỗ: lớp khác vẫn đặt được | 201 |
| T-35 | Phân bổ | Ngừng hoạt động phòng chỉ có phân bổ, không có buổi `scheduled` | 200, `default_room_usable = false` |
| T-36 | Phòng | Ngừng hoạt động hoặc giảm sức chứa khi còn buổi `scheduled`, kể cả buổi quá giờ chưa xử lý | 409 |
| T-37 | Phòng | Xóa phòng chỉ còn xuất hiện trong lịch sử đổi phòng | 409 |
| T-38 | Bảo toàn | So sánh trước và sau đổi phòng: tiến độ, điểm danh, chuỗi bù, xác nhận | Không thay đổi |
| T-39 | Bảo toàn | Hoàn thành lớp có buổi đã đổi phòng và buổi bù | Đếm đúng, không đếm trùng |
| T-40 | Phân quyền | Mọi API mới với từng vai trò và không có token | Đúng ma trận mục 7 |
| T-41 | API cũ | `generate` với số ngày vượt chỉ tiêu, trong cấu hình `autoflush=False` | 409, không tạo buổi nào |
| T-42 | Migration | Upgrade, downgrade khi rỗng, downgrade khi có dữ liệu | Thành công, thành công, bị từ chối |
| T-43 | Đồng thời (PG) | Admin đổi phòng và Teacher điểm danh cùng lúc trên một buổi đã bắt đầu | Điểm danh trước thì đổi phòng 409; đổi phòng trước thì cả hai thành công |
| T-44 | Đồng thời (PG) | Hai request đổi phòng ngược chiều: P101 sang P102 và P102 sang P101, ở hai slot khác nhau | Cả hai 200, không deadlock |
| T-45 | Đổi phòng | Admin đổi phòng của buổi đã có điểm danh | 409, phòng và điểm danh giữ nguyên |
| T-46 | Giáo viên | Phân công khi một trong hai lớp cùng lịch và ca thiếu khoảng ngày | 409, thông báo yêu cầu nhập ngày |
| T-47 | Khoảng ngày | Buổi chính khóa sai phạm vi từ trước khi đổi ngày, khi xếp buổi mới ngoài khoảng và khi đổi ngày gây trùng giáo viên (D-12) | Buổi cũ giữ nguyên; xếp mới và trùng giáo viên trả 409 |
| T-48 | Khoảng ngày | Xóa ngày bắt đầu, ngày kết thúc hoặc cả hai khi còn buổi `scheduled` (D-13) | 409, ngày và buổi học giữ nguyên |
| T-49 | Khoảng ngày | Không gửi trường ngày, gửi `null` một ngày, lớp chưa có ngày, lớp không còn buổi `scheduled` (D-03, D-13) | Giữ giá trị đã lưu; 422 khi chỉ còn một ngày; 200 khi xóa cả hai ngày hợp lệ |
| T-50 | Đồng thời (PG) | Xóa ngày trong lúc một buổi mới đang được lưu (D-13) | Request xóa chờ khóa, thấy buổi mới và trả 409 |
| T-51 | Phân bổ | Hai lớp cùng lịch dùng chung một phòng ưu tiên; `room-options` báo đúng phòng ưu tiên đang bận, thiếu chỗ hoặc ngừng hoạt động | 201; `is_default = true`, `available = false` và đúng `reason_code` |
| T-52 | Đồng thời (PG) | Giảm sức chứa hoặc ngừng hoạt động phòng khi đang đặt phòng; tăng sĩ số khi thay phòng ưu tiên; hai Admin thay cùng một phòng ưu tiên; hai Consultant đặt cùng phòng ưu tiên; thay hoặc hủy phòng ưu tiên khi buổi vẫn liên kết | Dữ liệu nhất quán, không deadlock, không mất lịch sử |
| T-53 | API cũ | Tạo buổi hoặc `generate` khi ca đã bắt đầu | `POST` trả 409; `generate` chỉ tạo các ngày chưa bắt đầu |
| T-54 | API cũ | Phòng ưu tiên ngừng hoạt động, thiếu chỗ hoặc đang bận; giáo viên bận; vượt chỉ tiêu; lớp chưa có phòng ưu tiên | 409, không tạo buổi nào |
| T-55 | Đồng thời (PG) | API cũ tranh phòng với lịch tuần; API cũ tạo buổi khi Admin ngừng hoạt động phòng | Chỉ một bên thành công |
| T-56 | Seed | Chạy thử, tạo dữ liệu, kiểm tra, chạy lại, gặp dữ liệu trùng tên và nhắm vào đích không an toàn | Không ghi đè dữ liệu có sẵn, đích không an toàn bị từ chối |
| T-57 | API cũ | `generate` có ngày đã bắt đầu, ngày đã có buổi, vượt chỉ tiêu, một ngày không hợp lệ, không còn ngày nào để tạo (D-14) | Báo đúng số ngày tạo và bỏ qua; vượt chỉ tiêu, ngày không hợp lệ hoặc không tạo được buổi nào trả 409 |
| T-58 | Seed | `--apply` không chỉ định đích, nhắm server chính hoặc đích không xác minh được (D-15) | Bị từ chối trước khi kết nối |

### 11.3. Test hiện có sẽ phải cập nhật

| File | Lý do |
| --- | --- |
| [test_scheduling.py](../backend/tests/test_scheduling.py) | Dùng thứ 5, thứ 7, Chủ nhật cho lớp 246; ngày cố định sẽ thành quá khứ; một giáo viên nhận hai lớp cùng lịch |
| [test_session_lifecycle.py](../backend/tests/test_session_lifecycle.py) | Xếp lịch ở quá khứ và sai thứ |
| [test_courses.py](../backend/tests/test_courses.py), [test_learning_results.py](../backend/tests/test_learning_results.py) | Tạo buổi ở ngày quá khứ tính từ hôm nay, nên có thể sai thứ tùy ngày chạy |
| [test_class_sessions.py](../backend/tests/test_class_sessions.py), [test_attendance.py](../backend/tests/test_attendance.py), [test_learning_progress.py](../backend/tests/test_learning_progress.py) | API cũ tạo buổi ở ngày cố định đã qua; đổi phân bổ không còn bị chặn |
| [test_rooms.py](../backend/tests/test_rooms.py) | Ràng buộc phân bổ được nới ở giai đoạn 2 |
| [test_teacher_assignments.py](../backend/tests/test_teacher_assignments.py) | Đang kỳ vọng cho phép giáo viên trùng lịch |

Chỉ cập nhật test khi kỳ vọng cũ mâu thuẫn với quyết định đã duyệt.

### 11.4. Kết quả Bước 0

**Bộ test của dự án**

| Lần chạy | Tổng | Đạt | Lỗi | Bỏ qua |
| --- | --- | --- | --- | --- |
| SQLite, trước khi sửa | 128 | 106 | 1 | 21 |
| SQLite, sau khi sửa | 133 | 112 | 0 | 21 |
| PostgreSQL test riêng, sau khi sửa | 133 | 133 | 0 | 0 |
| 21 test đồng thời, lặp 5 lần trên PostgreSQL test | 105 | 105 | 0 | 0 |

5 test tăng thêm là test của bộ bảo vệ database. 21 test bị bỏ qua trên SQLite là các test chỉ chạy trên PostgreSQL. Test khai giảng được sửa bằng cách ghi danh đủ sĩ số tối thiểu trong fixture, Backend không thay đổi.

**Kiểm chứng bổ sung trên PostgreSQL test** (script tạm, không thuộc bộ test của dự án)

| Nội dung | Kết quả |
| --- | --- |
| 6 index trên database test có định nghĩa trùng với database chính ở Q1 | Đạt |
| Trùng phòng, giáo viên, lớp đều bị từ chối với lỗi `23505` và đúng tên index | Đạt |
| Buổi đã hủy trả lại phòng; cùng phòng dùng được ở ca khác | Đạt |
| Request sau chờ khóa phòng, rồi thấy buổi vừa được request trước lưu | Đạt |
| Hết thời gian chờ khóa trả `55P03`, qua `database_write` thành 503 | Đạt |
| Hai giao dịch khóa ngược chiều: một thành công, một nhận 503 | Đạt |
| Khóa ngoại tới phòng cũ chưa khóa gây deadlock; khóa cả hai phòng theo `id` thì hết | Đạt, mô phỏng bằng khóa ngoại của `room_allocations` |
| S2: `generate` tạo 6 buổi cho lớp có chỉ tiêu 2 khi dùng cấu hình production | **Lỗi được tái hiện** |
| S2 bị che khi dùng cấu hình test cũ (API trả 409) | Đã xác nhận |
| S3: khóa dòng không có `populate_existing` vẫn giữ giá trị cũ | **Lỗi được tái hiện ở mức ORM** |

**Bản sao lưu trước khi sửa:** `C:\Users\admin\Documents\english-center-ai-backups\step0-20261118-175923`, kèm file băm `BACKUP_SHA256.txt`. Bản sao không chứa `.env`, `.venv`, `node_modules` và thư mục build.

### 11.5. Kết quả Bước 1

| Lần chạy | Tổng | Đạt | Lỗi | Bỏ qua |
| --- | --- | --- | --- | --- |
| SQLite | 156 | 126 | 0 | 30 |
| PostgreSQL test riêng | 156 | 156 | 0 | 0 |
| 30 test đồng thời, lặp 10 lần trên PostgreSQL test | 300 | 300 | 0 | 0 |

- 23 test mới nằm trong [test_scheduling_foundation.py](../backend/tests/test_scheduling_foundation.py), gồm T-41. 9 test trong số đó chỉ chạy trên PostgreSQL.
- Không có test cũ nào bị sửa ở Bước 1.
- 8 lỗi được cố ý tạo trên bản sao tạm đều bị test mới phát hiện.
- Rà soát lại thứ tự khóa không phát hiện đường ghi sai thứ tự, nên không đổi thứ tự khóa.

**7 API được giới hạn thời gian chờ khóa:** `POST /scheduling/week`, `POST /scheduling/sessions/{id}/makeup`, `POST /admin/class-sessions`, `POST /admin/class-sessions/generate`, `PATCH /admin/class-sessions/{id}/status`, `POST /class-sessions/{id}/cancel`, `POST /class-sessions/{id}/confirm`.

**Chưa bổ sung:** các test còn lại trong mục 11.2 phụ thuộc quy tắc và API của các bước sau.

**Bản sao lưu trước khi sửa:** `C:\Users\admin\Documents\english-center-ai-backups\step1-20261118-182123`.

### 11.6. Kết quả Bước 2

| Lần chạy | Tổng | Đạt | Lỗi | Bỏ qua |
| --- | --- | --- | --- | --- |
| SQLite | 201 | 167 | 0 | 34 |
| PostgreSQL test riêng | 201 | 201 | 0 | 0 |
| 34 test đồng thời, lặp 10 lần trên PostgreSQL test | 340 | 340 | 0 | 0 |

- 45 test mới nằm trong [test_scheduling_rules.py](../backend/tests/test_scheduling_rules.py), gồm T-01, T-08 đến T-19. T-07 đã có từ Bước 1.
- 30 lỗi được cố ý tạo trên bản sao tạm: 29 bị test phát hiện. Lỗi còn lại không đổi kết quả API, vì phòng của chính buổi đang đổi luôn được gắn `CURRENT_ROOM` trước.
- Test cũ được cập nhật để dùng ngày đúng lịch và đồng hồ cố định: [test_scheduling.py](../backend/tests/test_scheduling.py), [test_session_lifecycle.py](../backend/tests/test_session_lifecycle.py), [test_courses.py](../backend/tests/test_courses.py), [test_learning_results.py](../backend/tests/test_learning_results.py).

**Bản sao lưu trước khi sửa:** `C:\Users\admin\Documents\english-center-ai-backups\step2-20261118-184713`.

### 11.7. Kết quả Bước 3

| Lần chạy | Tổng | Đạt | Lỗi | Bỏ qua |
| --- | --- | --- | --- | --- |
| SQLite | 247 | 203 | 0 | 44 |
| PostgreSQL test riêng | 247 | 247 | 0 | 0 |
| 44 test đồng thời, lặp 10 lần trên PostgreSQL test | 440 | 440 | 0 | 0 |

- 46 test mới nằm trong [test_session_room_changes.py](../backend/tests/test_session_room_changes.py), gồm T-02 đến T-05, T-20 đến T-26, T-37, T-38, T-42 đến T-45. 10 test trong số đó chỉ chạy trên PostgreSQL.
- 22 lỗi được cố ý tạo trên bản sao tạm đều bị test phát hiện. Lần chạy đầu phát hiện 21; lỗi còn lại đã được bổ sung test và chạy lại.
- Chuỗi Alembic thật đã chạy trên schema tạm của database test: nâng lên head, từ chối hạ cấp khi có lịch sử, hạ cấp khi bảng rỗng và nâng lại đều đạt. Không có sai lệch giữa model và bảng.
- Database chính không được kết nối trong bước này.

**Bản sao lưu trước khi sửa:** `C:\Users\admin\Documents\english-center-ai-backups\step3-20261118-191845`.

### 11.8. Kết quả Bước 4

| Lần chạy | Tổng | Đạt | Lỗi | Bỏ qua |
| --- | --- | --- | --- | --- |
| SQLite | 315 | 260 | 0 | 55 |
| PostgreSQL test riêng | 315 | 315 | 0 | 0 |
| 55 test đồng thời, lặp 10 lần trên PostgreSQL test | 550 | 550 | 0 | 0 |

Số liệu trên là kết quả cuối, sau khi hoàn thiện D-12 và D-13.

- 68 test mới nằm trong [test_class_capacity_teacher_rules.py](../backend/tests/test_class_capacity_teacher_rules.py), gồm T-06, T-27 đến T-32, T-46 đến T-50. 11 test trong số đó chỉ chạy trên PostgreSQL.
- 46 lỗi được cố ý tạo trên bản sao tạm đều bị test phát hiện.
- **D-12:** code đã đáp ứng, không phải sửa quy tắc. Đã bổ sung test để khóa hành vi này.
- **D-13:** kiểm tra nằm ở `requested_class_dates` trong [classes.py](../backend/app/api/classes.py). Lần rà soát cũng phát hiện và sửa lỗi: gửi `null` cho một ngày và không gửi ngày còn lại từng xóa cả hai ngày.
- Test `test_range_can_be_removed` của Bước 4 mâu thuẫn với D-13 nên được thay bằng các test xóa ngày mới.
- Test cũ được cập nhật theo D-04: [test_teacher_assignments.py](../backend/tests/test_teacher_assignments.py) đổi 3 kỳ vọng từng cho phép một giáo viên nhận hai lớp trùng lịch. [test_scheduling.py](../backend/tests/test_scheduling.py) tạo phân công trực tiếp để mô phỏng dữ liệu cũ, nhờ đó vẫn kiểm tra được chống trùng giáo viên ở cấp buổi.
- `PUT /admin/classes/{id}`, `POST` và `PUT /admin/teacher-assignments` được giới hạn thời gian chờ khóa 5 giây và trả 503 khi hết thời gian.
- Không thêm API, không đổi schema database và không thêm migration. Alembic head vẫn là `a7c3e5f19b24`.
- Database chính không được kết nối trong bước này.

**Bản sao lưu trước khi sửa:** `C:\Users\admin\Documents\english-center-ai-backups\step4-20261118-201348`. **Bản sao lưu trước khi hoàn thiện D-12 và D-13:** `C:\Users\admin\Documents\english-center-ai-backups\step4-accepted-20261118-210943`.

### 11.9. Kết quả Bước 5

| Lần chạy | Tổng | Đạt | Lỗi | Bỏ qua |
| --- | --- | --- | --- | --- |
| SQLite | 367 | 300 | 0 | 67 |
| PostgreSQL test riêng | 367 | 367 | 0 | 0 |
| 67 test đồng thời, lặp 10 lần trên PostgreSQL test | 670 | 670 | 0 | 0 |

- 52 test mới nằm trong [test_preferred_room_rules.py](../backend/tests/test_preferred_room_rules.py), gồm T-33 đến T-36, T-51 và T-52. 12 test trong số đó chỉ chạy trên PostgreSQL.
- 35 lỗi được cố ý tạo trên bản sao tạm đều bị test phát hiện. Lần chạy đầu phát hiện 33; 2 lỗi còn lại là bỏ giới hạn chờ khóa, đã được siết test bằng cách kiểm tra thời gian phản hồi rồi chạy lại toàn bộ.
- Test cũ được cập nhật theo D-01: 3 test trong [test_rooms.py](../backend/tests/test_rooms.py), 1 test trong [test_class_sessions.py](../backend/tests/test_class_sessions.py) và 1 test trong [test_class_capacity_teacher_rules.py](../backend/tests/test_class_capacity_teacher_rules.py).
- Không cần migration mới. Database đã bỏ unique index theo phòng và ca từ revision `e8a4f1c2b903`, chỉ còn `uq_allocations_active_class` bảo đảm mỗi lớp có tối đa một phòng ưu tiên hiện hành. Alembic head vẫn là `a7c3e5f19b24`.
- Database chính không được kết nối trong bước này. Frontend không thay đổi.

**Bản sao lưu trước khi sửa:** `C:\Users\admin\Documents\english-center-ai-backups\step5-20261118-215544`.

### 11.10. Kết quả Bước 6 và đợt kiểm thử tích hợp

| Lần chạy | Tổng | Đạt | Lỗi | Bỏ qua |
| --- | --- | --- | --- | --- |
| SQLite | 401 | 332 | 0 | 69 |
| PostgreSQL test riêng | 401 | 401 | 0 | 0 |
| 69 test đồng thời, lặp 3 lần trên PostgreSQL test | 207 | 207 | 0 | 0 |

- 33 test mới nằm trong [test_legacy_session_api.py](../backend/tests/test_legacy_session_api.py) (19 test, gồm T-53 đến T-55) và [test_seed_demo.py](../backend/tests/test_seed_demo.py) (14 test, gồm một phần T-56). 2 test chỉ chạy trên PostgreSQL.
- T-39 được bổ sung trong [test_session_lifecycle.py](../backend/tests/test_session_lifecycle.py). T-40 đã được phủ bởi các test phân quyền của `room-options`, `/scheduling/classes`, đổi phòng, lịch sử đổi phòng và phòng ưu tiên.
- 11 lỗi được cố ý tạo trên bản sao tạm cho các điều kiện mới đều bị test phát hiện. Đây là kiểm tra tập trung trên SQLite, không phải mutation toàn bộ.
- Chuỗi Alembic thật đạt trên schema tạm của database test. Không có migration mới, Alembic head vẫn là `a7c3e5f19b24`.
- `seed_demo.py` được chạy trên database dùng một lần trong container test: chạy thử không ghi dữ liệu, gặp dữ liệu trùng tên thì dừng, tạo dữ liệu, kiểm tra, chạy lại không thay đổi gì, sai mật khẩu bị từ chối, đổi phòng ưu tiên vẫn hợp lệ. Database này đã được xóa sau khi kiểm tra.
- Test cũ được cập nhật: [test_attendance.py](../backend/tests/test_attendance.py), [test_class_sessions.py](../backend/tests/test_class_sessions.py) và [test_learning_progress.py](../backend/tests/test_learning_progress.py) đặt đồng hồ trước ngày học vì API cũ nay chặn giờ đã qua; [test_scheduling_foundation.py](../backend/tests/test_scheduling_foundation.py) đổi vị trí giả lập `check_slot` sau khi quy tắc chuyển vào service dùng chung.
- Database chính không được kết nối trong bước này. Frontend không thay đổi.

**Bản sao lưu trước khi sửa:** `C:\Users\admin\Documents\english-center-ai-backups\step6-20261118-232945`.

### 11.11. Kết quả hoàn thiện D-14 và D-15

| Lần chạy | Tổng | Đạt | Lỗi | Bỏ qua |
| --- | --- | --- | --- | --- |
| Nhóm test trọng tâm trên SQLite | 76 | 64 | 0 | 12 |
| Nhóm test trọng tâm trên PostgreSQL test riêng | 76 | 76 | 0 | 0 |

- Nhóm trọng tâm gồm [test_legacy_session_api.py](../backend/tests/test_legacy_session_api.py), [test_seed_demo.py](../backend/tests/test_seed_demo.py), [test_class_sessions.py](../backend/tests/test_class_sessions.py) và [test_scheduling_foundation.py](../backend/tests/test_scheduling_foundation.py), gồm T-57 và T-58.
- **Không chạy lại toàn bộ suite** vì thay đổi chỉ ảnh hưởng `/generate` và `seed_demo.py`. Lần chạy toàn suite gần nhất là mục 11.10.
- Lần chạy đầu trên PostgreSQL có 1 test lỗi vì còn coi `generate` không tạo buổi nào là thành công. Kỳ vọng đã được sửa theo D-14 và nhóm test được chạy lại.
- 14 lỗi được cố ý tạo trên bản sao tạm cho các điều kiện của D-14 và D-15 đều bị test phát hiện.
- `seed_demo.py` đạt trên database dùng một lần trong container test, gồm từ chối database không mang hậu tố `_demo` hoặc `_test` và đích không có cổng rõ ràng.
- Database chính không được kết nối. Frontend không thay đổi, không có migration mới.

**Bản sao lưu trước khi sửa:** `C:\Users\admin\Documents\english-center-ai-backups\backend-final-20261119-001219`.

---

## 12. Rủi ro và các điểm cần quyết định thêm

### 12.1. Rủi ro

| Mã | Rủi ro | Mức | Giảm thiểu |
| --- | --- | --- | --- |
| R-01 | Database chính chưa có bảng `class_session_room_changes`. Nếu chạy code mới trên database này, 3 API đổi phòng và lịch sử cùng `DELETE /admin/rooms/{id}` sẽ lỗi | Cao | Sao lưu, chạy lại mục 10.3 và áp dụng migration khi có phê duyệt riêng |
| R-12 | Lệnh `alembic upgrade` luôn nhắm vào database chính vì [env.py](../backend/alembic/env.py) dùng engine của ứng dụng | Cao | Chỉ chạy lệnh này khi đã được phê duyệt áp dụng migration lên database chính |
| R-02 | Thư mục gốc không có Git nên khó hoàn tác | Cao | Sao lưu source trước mỗi giai đoạn |
| R-03 | Các API ghi khác, như điểm danh, vẫn có thể chờ khóa vô thời hạn vì `lock_timeout = 0`. Sửa lớp và phân công giáo viên có giới hạn chờ từ Bước 4, sửa, xóa phòng và phòng ưu tiên từ Bước 5 | Trung bình | Xem xét ở nhiệm vụ riêng nếu cần |
| R-06 | 1 buổi lệch lịch chưa được xác minh sẽ chặn hoàn thành lớp và ngừng hoạt động phòng của nó | Trung bình | Người phụ trách xác minh thực tế theo D-10 |
| R-07 | Màn hình lịch tuần vẫn cho chọn mọi ngày và ca, chưa hiện lịch của lớp, nên Consultant chỉ biết sai sau khi kiểm tra | Trung bình | Thông báo từ chối vẫn hiển thị rõ; dùng `room-options` và `/scheduling/classes` ở giai đoạn giao diện |
| R-08 | Nhiều test phải sửa cùng lúc, dễ che lỗi thật | Trung bình | Sửa theo từng giai đoạn, đối chiếu với mục 11.3 |
| R-09 | Đổi phòng chưa có thông báo cho giáo viên và học viên | Trung bình | Lịch hiển thị phòng mới; thông báo là nhiệm vụ riêng |
| R-10 | Dữ liệu hiện tại quá nhỏ nên kết quả kiểm tra chưa đại diện cho vận hành thật | Thấp | Chạy lại mục 10.3 trước khi áp dụng migration |
| R-14 | API tạo buổi kiểu cũ vẫn lấy phòng từ phòng ưu tiên vì request không có `room_id` | Thấp | Đã đóng băng và kiểm tra theo quy tắc lịch tuần; chỉ gỡ route khi có quyết định riêng |
| R-16 | Giao diện chưa hiển thị trạng thái phòng ưu tiên không sử dụng được và còn chữ mô tả phân bổ là giữ phòng | Trung bình | Xử lý ở giai đoạn thiết kế UI theo mục 12.3 |

### 12.2. Điểm còn chờ quyết định

Không còn quyết định thiết kế nào chờ chốt. Việc còn mở là xác minh thực tế buổi học ở Q3/Q10 theo D-10.

### 12.3. Ảnh hưởng giao diện cần xử lý ở giai đoạn thiết kế UI

Bước 5 không sửa Frontend. Các điểm sau được ghi nhận để xử lý sau:

| Vị trí | Nội dung cần xử lý |
| --- | --- |
| [room-allocation-manager.tsx](../frontend/src/features/admin/room-allocation-manager.tsx) | Đổi cách gọi "phân bổ phòng" thành "phòng ưu tiên", bỏ câu "Lớp kết thúc sẽ tự giải phóng phòng", hiển thị `room_usable` |
| Preview Quản lý phòng học (`room-ui-preview.tsx`) | **Đã đóng 29/11/2026:** Preview đã gỡ khỏi source; màn chính thức [room-ui.tsx](../frontend/src/features/admin/room-ui.tsx) dùng thông báo xóa mềm mới và hiển thị lý do từ API |
| Màn hình lập lịch | Dùng `default_room_usable` làm gợi ý, dùng `room-options` để biết phòng trống theo ngày và ca, hiển thị lý do `ROOM_UNAVAILABLE` |
| Form sửa lớp và sửa phòng | Hiển thị đúng thông báo 409 mới về buổi đã xếp lịch và sức chứa phòng thực tế |

---

## 13. Thứ tự triển khai Backend đề xuất

Mỗi bước phải có test đạt trước khi sang bước tiếp theo. Việc triển khai chỉ bắt đầu khi có yêu cầu riêng.

| Bước | Nội dung | Điều kiện hoàn thành |
| --- | --- | --- |
| **0. Chuẩn bị (đã hoàn thành)** | Sao lưu source, dựng PostgreSQL test riêng theo D-11, đồng bộ cấu hình session test, xử lý test khai giảng đang lỗi | **Đạt:** bộ test hiện tại đạt trên SQLite và PostgreSQL test, kể cả 21 test trước đây bị bỏ qua (mục 11.4) |
| **1. Nền tảng (đã nghiệm thu)** | Tạo `scheduling_rules.py`, `current_time()`, `lock_timeout`, phân loại lỗi constraint, sửa S2 và S3 | **Đạt:** T-41 đạt, các quy tắc nghiệp vụ khác chưa đổi (mục 11.5) |
| **2. Quy tắc lịch (đã nghiệm thu)** | Áp dụng mục A, B, C, J cho lịch tuần, availability, học bù; thêm `room-options`; mở rộng `/scheduling/classes` | **Đạt:** T-01, T-07 đến T-19 đạt (mục 11.6) |
| **3. Đổi phòng (đã nghiệm thu)** | Thêm model, migration, API đổi phòng, API lịch sử; cập nhật `DELETE /admin/rooms/{id}` | **Đạt:** T-02 đến T-05, T-20 đến T-26, T-37, T-38, T-42 đến T-45 đạt (mục 11.7) |
| **4. Sĩ số và giáo viên (đã nghiệm thu)** | Kiểm tra tăng sĩ số, đổi khoảng ngày có điều kiện, chặn giáo viên trùng lịch, chặn xóa ngày khi còn buổi `scheduled` | **Đạt:** T-06, T-27 đến T-32, T-46 đến T-50 đạt (mục 11.8) |
| **5. Chuyển vai trò RoomAllocation (đã nghiệm thu)** | Nới ràng buộc theo mục 3.2, cập nhật đặc tả Phòng học đã duyệt | **Đạt:** T-33 đến T-36, T-51, T-52 đạt (mục 11.9) |
| **6. Đóng băng API cũ (đã nghiệm thu)** | Chặn quá khứ, đánh dấu ngừng phát triển, chưa xóa | **Đạt:** T-53 đến T-58 đạt, seed demo hợp lệ trên database test (mục 11.10, 11.11) |
| **7. Nghiệm thu Backend (đã nghiệm thu trên môi trường test)** | Chạy toàn bộ test trên SQLite và PostgreSQL test, T-39, T-40, cập nhật tài liệu bàn giao | **Đạt** (mục 11.10, 11.11). Việc áp dụng lên database chính cần phê duyệt riêng |

Migration chỉ được áp dụng lên database chính khi có phê duyệt riêng, sau khi sao lưu và chạy lại mục 10.3.

Sau bước 7 mới đề xuất đặc tả và Preview cho màn hình Quản lý phân bổ phòng theo UI Foundation.
