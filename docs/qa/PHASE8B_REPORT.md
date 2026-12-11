# PORORO ENGLISH — PHASE 8B: CLEAN DATABASE & NEW DEMO SEED

Thực hiện **11/12/2026**, múi giờ Asia/Ho_Chi_Minh. **Kết luận: PASS**. Database demo cũ đã được xóa và tạo lại hoàn toàn; dữ liệu mới đáp ứng Phase 1–7, không kế thừa tài khoản hoặc bản ghi nghiệp vụ cũ.

## 1. Phạm vi và thay thế database

Đã đọc AGENTS.md, báo cáo Phase 8A, model/schema/API và dependency thực tế; áp dụng ponytail/KISS/YAGNI. Không sửa source nghiệp vụ, migration, dependency hoặc UI; không commit/push/revert. Không triển khai Phase 8C.

| Thành phần | Kết quả |
|---|---|
| Đích được phép | `127.0.0.1:5434/english_center_demo`, user/owner `english_demo`, container `pororo_demo_db` |
| Database cũ | OID **16384**, đã DROP; OID cũ không còn trong catalog |
| Database mới | OID **25525**, cùng tên và owner; xác minh public có **0 bảng trước migration** |
| Encoding / locale / quyền | UTF8, `en_US.utf8`, libc, connection limit -1, ACL mặc định; tương đương database cũ |
| Alembic head | **f96c1e5a742b**, không sửa migration đã áp dụng |
| Dữ liệu cũ | Giao tất cả bảng có khóa `id` trước/sau bằng **0**; không giữ database cũ dưới tên khác |
| Cấu hình | `.env`, `.env.demo` và compose demo giữ nguyên hash |
| PostgreSQL volume | Giữ nguyên; không xóa volume |
| Production / restore Phase 0 | Không truy cập hoặc tác động |

Trình tự thực tế: kiểm seed trên schema test → xác minh lại container/URL/database/owner → backup cuối và kiểm chứng → xác nhận ứng dụng chưa chạy → DROP riêng database được phép qua kết nối quản trị cùng container → CREATE cùng tên/owner/locale → Alembic head → seed mới → khởi động Backend/Frontend → kiểm đăng nhập và đọc dữ liệu.

Ngay trước DROP, script kiểm lại OID/owner, container mapping cổng 5434 và SHA-256 backup; không dùng lệnh xóa volume hoặc reset toàn PostgreSQL. Sau backup còn đối chiếu hash dữ liệu cũ không đổi. Không restore bất kỳ dữ liệu cũ nào vào database mới. [Bằng chứng thay thế](evidence/phase8b-demo-replacement.json), [danh tính trước](evidence/phase8b-demo-identity-before.json), [log migration/seed demo](evidence/phase8b-demo-create.log).

## 2. Backup cuối của demo cũ

- File ngoài repository: `C:\Users\admin\Documents\english-center-ai-backups\phase8b_20261211_011650\english_center_demo_final_old.dump`.
- Kích thước: **107.699 byte**.
- SHA-256: `bd0d50ebf511c307f6b4b2e2a9da20e2b76ed374250f76014c398eec5d860d47`.
- Đã kiểm `pg_restore --list` và đọc toàn bộ payload bằng `pg_restore --file=-`; không restore vào database nào.
- Cùng thư mục có inventory/UUID trước thay thế, TOC, SHA256SUMS và kết quả thay thế.
- Các backup hiện có giữ nguyên, không thuộc phạm vi xóa.

## 3. Schema và số dòng từng bảng

Schema mới gồm **18 bảng**, **144 constraint đã validate**, **53 FK**, **60 index valid/ready**. Không vô hiệu hóa constraint, FK, unique index hoặc validation để seed. Cơ chế UUID và các enum/constant lịch–ca của ứng dụng giữ nguyên.

| Bảng | Số dòng sau kiểm tra demo |
|---|---|
| `alembic_version` | 1 |
| `attendance` | 201 |
| `attendance_changes` | 1 |
| `auth_sessions` | 4 |
| `class_code_counters` | 7 |
| `class_session_room_changes` | 1 |
| `class_sessions` | 54 |
| `course_reservations` | 3 |
| `courses` | 5 |
| `english_classes` | 8 |
| `enrollments` | 36 |
| `learning_results` | 20 |
| `registration_request_history` | 86 |
| `registration_requests` | 39 |
| `room_allocations` | 0 |
| `rooms` | 4 |
| `teacher_assignments` | 7 |
| `users` | 47 |

`auth_sessions` gồm **4 phiên QA đã đăng xuất/revoke cả 4**. Ngay sau seed bảng này có 0 dòng; smoke test chỉ làm thay đổi bảng phiên. Hash của tất cả bảng còn lại không đổi sau browser QA. **201 dòng điểm danh** là roster xác định cho 47 buổi hoàn thành, không phải bản ghi ngẫu nhiên. `room_allocations=0` là chủ ý: seed mới dùng phòng trên từng ClassSession, không dựng cấu hình phòng legacy.

[Bộ dữ liệu sau browser](evidence/phase8b-demo-data.json), [inventory ban đầu và kiểm toàn vẹn](evidence/phase8b-demo-replacement.json).

## 4. Seed và file thay đổi

Entrypoint tiếp tục là [seed_demo.py](../../backend/scripts/seed_demo.py). Nội dung cũ được thay bằng dataset mới, giữ cơ chế kiểm URL/role/database, advisory lock, transaction, Alembic head và không fallback về database chính.

Contract: chỉ tạo trên database sạch; database có dữ liệu cũ/không thuộc seed hoặc partial seed bị từ chối, kể cả Admin có sẵn. Chạy lại `--apply` trên seed mới chỉ validate và **không ghi đè hoặc tái tạo bản ghi đã xóa**. Seed không di chuyển lịch theo ngày mới khi chạy lại.

Ngày dạy dựa trên thời điểm seed và tiện ích `next_teaching_start` / `planned_teaching_end` hiện có. Cohort lịch sử có ngày tạo, ghi danh, phân công, mở lớp, buổi học và audit theo thứ tự. Mã lớp/counter đúng Phase 2. Lớp pending có ngày dạy null và không có buổi; các slot mới chưa xác nhận nằm trong tương lai; học bù và hủy buổi có liên kết/audit đầy đủ.

File hiện có sửa:

- `backend/scripts/seed_demo.py`: dataset mới, trạng thái lịch sử nhất quán và validator seed.
- `backend/tests/test_seed_demo.py`: cập nhật contract/dataset, giữ **29 ID test** và mục tiêu bảo vệ dữ liệu/validation/room history/idempotency. Ca Admin cũ chuyển sang kiểm từ chối database không sạch mà không sửa Admin. Các fixture RoomAllocation legacy chỉ nằm trong test tương thích, không xuất hiện trong demo mới.
- `docs/DEMO_GUIDE.md`: thay hướng dẫn/tài khoản legacy bằng thông tin demo hiện tại.

File QA mới: `docs/qa/checks/phase8b_verify.py`, `phase8b_replace_demo.py`, `phase8b_document.py`, `phase8b_finalize.py`; báo cáo này và bằng chứng tiền tố `phase8b-`. Staging seed đã xóa.

Source `backend/app`, `backend/alembic`, `frontend/src`, dependency và cấu hình ứng dụng không đổi. Không thêm chức năng, trang, module nghiệp vụ hoặc migration. [Hash trước](evidence/phase8b-source-before.json), [kiểm chứng cuối](evidence/phase8b-verification.json).

## 5. Tài khoản và mật khẩu local

Tổng **47 tài khoản mới**: **1 Admin, 2 Consultant, 4 Teacher, 40 Student**. Có 46 tài khoản active và một Consultant pending để chủ dự án thực hiện phê duyệt. Tất cả thuộc namespace/email seed mới; Admin luôn tên **Quản trị viên**, email **admin@pororo.demo**.

Mật khẩu chung đúng giá trị chủ dự án cung cấp, được truyền qua cấu hình local và hash bằng cơ chế ứng dụng hiện có; không có plaintext trong database. Đã kiểm mật khẩu cho đủ 47 hash và đăng nhập thực cho bốn vai trò. Không ghi mật khẩu vào report/source/log trong repository.

Tài liệu đầy đủ họ tên/email/vai trò/tình huống và mật khẩu ngoài repository: [PHASE8B_DEMO_ACCOUNTS.md](C:/Users/admin/AppData/Local/PororoEnglish/PHASE8B_DEMO_ACCOUNTS.md). Cấu hình local: `C:\Users\admin\AppData\Local\PororoEnglish\phase8b-demo.env`. Không đưa hai file này lên Git. Tên/email là giả lập; không gán thông tin liên hệ cá nhân thật.

| Họ tên giả lập | Email | Vai trò | Trạng thái |
|---|---|---|---|
| Quản trị viên | `admin@pororo.demo` | admin | active |
| Trần Ngọc Mai | `consultant01@pororo.demo` | consultant | active |
| Phạm Thảo Linh | `consultant02@pororo.demo` | consultant | pending |
| Nguyễn Hoàng Anh | `teacher01@pororo.demo` | teacher | active |
| Lê Thu Hà | `teacher02@pororo.demo` | teacher | active |
| Trần Minh Đức | `teacher03@pororo.demo` | teacher | active |
| Phạm Khánh Linh | `teacher04@pororo.demo` | teacher | active |
| Nguyễn Đức Anh | `student01@pororo.demo` | student | active |
| Trần Gia Hân | `student02@pororo.demo` | student | active |
| Lê Minh Khang | `student03@pororo.demo` | student | active |
| Phạm Ngọc Anh | `student04@pororo.demo` | student | active |
| Đỗ Phương Thảo | `student05@pororo.demo` | student | active |
| Bùi Tuấn Kiệt | `student06@pororo.demo` | student | active |
| Hoàng Minh Châu | `student07@pororo.demo` | student | active |
| Nguyễn Bảo Ngọc | `student08@pororo.demo` | student | active |
| Trần Quốc Huy | `student09@pororo.demo` | student | active |
| Vũ Hải Yến | `student10@pororo.demo` | student | active |
| Đặng Quang Minh | `student11@pororo.demo` | student | active |
| Phan Khánh Vy | `student12@pororo.demo` | student | active |
| Đoàn Anh Tuấn | `student13@pororo.demo` | student | active |
| Lý Mai Chi | `student14@pororo.demo` | student | active |
| Hồ Nhật Nam | `student15@pororo.demo` | student | active |
| Ngô Bảo Trâm | `student16@pororo.demo` | student | active |
| Mai Thanh Tùng | `student17@pororo.demo` | student | active |
| Đinh Hà My | `student18@pororo.demo` | student | active |
| Cao Minh Nhật | `student19@pororo.demo` | student | active |
| Tạ Phương Nhi | `student20@pororo.demo` | student | active |
| Lý Hải Đăng | `student21@pororo.demo` | student | active |
| Phùng Lan Anh | `student22@pororo.demo` | student | active |
| Võ Gia Bảo | `student23@pororo.demo` | student | active |
| Đào Thanh Vân | `student24@pororo.demo` | student | active |
| Trương Đức Long | `student25@pororo.demo` | student | active |
| Lâm Khánh Ngân | `student26@pororo.demo` | student | active |
| Huỳnh Quốc Bảo | `student27@pororo.demo` | student | active |
| Ninh Quỳnh Trang | `student28@pororo.demo` | student | active |
| Dương Minh Tú | `student29@pororo.demo` | student | active |
| Phùng Hải An | `student30@pororo.demo` | student | active |
| Nguyễn Thanh Hà | `student31@pororo.demo` | student | active |
| Trần Hoài Nam | `student32@pororo.demo` | student | active |
| Lê Khánh Ngọc | `student33@pororo.demo` | student | active |
| Phạm Tuấn Minh | `student34@pororo.demo` | student | active |
| Đỗ Thu Uyên | `student35@pororo.demo` | student | active |
| Bùi Hải Phong | `student36@pororo.demo` | student | active |
| Hoàng Ngọc Diệp | `student37@pororo.demo` | student | active |
| Vũ Đình Hưng | `student38@pororo.demo` | student | active |
| Đặng Bảo Châu | `student39@pororo.demo` | student | active |
| Phan Minh Tâm | `student40@pororo.demo` | student | active |

Consultant 02 bị **403 khi còn pending**, sau Admin phê duyệt đăng nhập **200**; việc này đã kiểm trên schema test. Demo giữ tài khoản đó pending để chủ dự án tự thao tác, không phải lỗi mật khẩu.

## 6. Khóa học và phòng

| Mã | Tên | Tháng | Học phí (VNĐ) | Số buổi | Sĩ số mặc định | Điểm đạt |
|---|---|---|---|---|---|---|
| A1 | Tiếng Anh giao tiếp cơ bản A1 | 2 | 2.800.000 | 18 | 4–12 | 6.00 |
| A2 | Tiếng Anh giao tiếp A2 | 3 | 3.800.000 | 24 | 4–12 | 6.50 |
| B1 | Tiếng Anh giao tiếp trung cấp B1 | 3 | 4.800.000 | 24 | 4–12 | 7.00 |
| TOEIC | TOEIC 450–650 | 2 | 4.200.000 | 18 | 4–16 | 6.50 |
| IELTS | IELTS Foundation | 3 | 6.800.000 | 24 | 4–12 | 6.50 |

Mỗi khóa có mô tả và các trường bắt buộc theo schema; không có cấu hình lịch–ca ở cấp khóa. Phòng: **P101 (12 chỗ), P102 (16), P201 (20), P202 (24)**, đều active. Hai lịch 246/357 và hai ca **18:00–19:45 / 20:00–21:45** giữ nguyên.

## 7. Lớp học

| Mục đích | Mã lớp | Khóa | Trạng thái | Sĩ số / min | Giáo viên | Đã xác nhận / chỉ tiêu | Bắt đầu dạy |
|---|---|---|---|---|---|---|---|
| Bảo lưu: hai buổi | `A1-246-C1-11/26-01` | A1 | ongoing | 6/12 · min 4 | Nguyễn Hoàng Anh | 2/18 | 2026-11-30 |
| Chờ đủ sĩ số | `A2-246-C2-11/26-01` | A2 | pending | 2/12 · min 4 | Lê Thu Hà | 0/24 | — |
| Bỏ học: ba buổi | `A2-357-C2-11/26-01` | A2 | ongoing | 6/12 · min 4 | Lê Thu Hà | 3/24 | 2026-12-01 |
| Chờ giáo viên | `B1-246-C2-11/26-02` | B1 | pending | 4/12 · min 4 | — | 0/24 | — |
| Đánh giá và kết thúc | `TOEIC-357-C1-10/26-01` | TOEIC | ongoing | 4/16 · min 4 | Trần Minh Đức | 18/18 | 2026-10-27 |
| Sẵn sàng khai giảng | `A1-357-C1-11/26-01` | A1 | pending | 4/12 · min 4 | Nguyễn Hoàng Anh | 0/18 | — |
| Đã hủy, trở lại chờ | `B1-246-C2-11/26-01` | B1 | cancelled | 0/12 · min 4 | Phạm Khánh Linh | 0/24 | — |
| Đã hoàn thành | `IELTS-246-C1-08/26-01` | IELTS | completed | 4/12 · min 4 | Phạm Khánh Linh | 24/24 | 2026-09-14 |

Giáo viên ở lớp completed/cancelled là thông tin lịch sử, assignment đã cancelled. Lớp B1 chưa giáo viên có thể phân công Teacher 04 vì các assignment lịch sử của giáo viên này đã kết thúc.

- Ba pending: sẵn sàng khai giảng (4/min4, có Teacher), thiếu sĩ số (2/min4), thiếu Teacher (4/min4).
- Ba ongoing: A1 **2/18** buổi; A2 **3/24**; TOEIC **18/18** buổi nhưng còn bước đánh giá/hoàn thành FIX01.
- IELTS completed: đủ 24 buổi, roster, điểm giữa kỳ/cuối kỳ và nhận xét; có điểm cuối kỳ 0 hợp lệ.
- B1 cancelled: không có buổi, 4 Enrollment lịch sử cancelled, yêu cầu về pending và giữ lý do/người/thời điểm hủy.
- Các lớp pending sẽ xác định ngày dạy khi chủ dự án khai giảng thực; vẫn từ **tuần kế tiếp**, không lập lịch trước khi mở lớp.

## 8. Chọn tài khoản để trình diễn

| Tình huống | Tài khoản / thao tác |
|---|---|
| Phê duyệt tài khoản | Admin duyệt `consultant02@pororo.demo` |
| Chưa đăng ký khóa | Student 35 hoặc 40; có thể tự gửi nhu cầu mới |
| Chờ xếp lớp và tạo lớp từ nhu cầu | Student 28–29 chờ TOEIC 357/C1; Consultant 01 tạo lớp theo nhóm |
| Nhu cầu đủ min, xếp lớp hàng loạt | Nhóm B1 246/C2: Student 34 và 36–39; 5 hồ sơ có thể xếp vào B1 đang chờ Teacher |
| Chờ khai giảng, đủ điều kiện | Student 01–03 và 04 tại A1 357/C1; Admin khai giảng, Teacher 01 sẵn có |
| Chưa đủ sĩ số | Student 05–06 tại A2 246/C2; cần thêm học viên trước khi mở |
| Chưa có Teacher | Student 07–10 tại B1 246/C2; Admin phân công Teacher 04 |
| Gửi bảo lưu trực tiếp | Student 11, A1 mới học 2 buổi; nút yêu cầu bảo lưu đang khả dụng |
| Duyệt bảo lưu đang chờ | Student 12; Consultant 01 hoặc Admin duyệt |
| Đang bảo lưu / học lại | Student 17; đổi nguyện vọng sang 357/C1 với đồng ý, xếp vào A1 pending |
| Đã học trở lại | Student 04, reservation resumed, hai Enrollment riêng; hiện chờ khai giảng |
| Bỏ học / hoàn tác | Teacher 02 đánh dấu Student 19 hoặc hoàn tác Student 18; Student 18 vẫn chiếm sĩ số |
| Đã hoàn thành và đăng ký khóa khác | Student 33 (hoặc 31/32) được gửi khóa mới; Student 30 đã có lịch sử IELTS và nhu cầu A1 mới |
| Quay lại do hủy lớp | Student 36–39, có Enrollment cancelled và lịch sử class_cancelled |
| FIX01 và điểm 0/null | Teacher 03 xử lý Student 27 còn thiếu lý do/điểm; Student 26 đã có lý do, Student 25 có điểm 0; Admin kiểm danh sách hiện tại rồi xác nhận kết thúc TOEIC |
| Điểm danh / lịch sử / nhận xét | Teacher 01/02, Student 11/18/33; có AttendanceChange và lịch sử buổi/phòng |

Các ca không chỉ ở trạng thái đã xử lý: còn người chưa đăng ký, chờ lớp, đủ điều kiện gửi bảo lưu, chờ duyệt, active reservation để học lại, dropout để hoàn tác, lớp đủ điều kiện khai giảng và lớp chờ FIX01.

## 9. Kiểm thử trước thay demo

| Nhóm | Kết quả |
|---|---|
| Test seed cập nhật trên PostgreSQL 5433 | **29 PASS, 32 subtest PASS**, 0 FAIL/SKIP |
| Seed CLI thực, password hash thực | 47 hash đúng; không lưu plaintext, không dùng hash giả trong kiểm chứng tích hợp |
| Idempotency | Hai lần `--apply`, hash từng bảng trước/sau trùng hoàn toàn |
| FK / constraint / index | 144 constraint, 53 FK, 60 index valid/ready; không tắt guard |
| Một khóa tại một thời điểm | Kiểm tập yêu cầu/Enrollment còn hiệu lực và bảo lưu active; API từ chối đăng ký khóa khác khi đang chờ/bảo lưu/ghi danh |
| Scenario API trong schema test | **40 lượt**, dùng phiên đăng nhập thật, không mock response thành công |
| Dọn test | Từng schema do lượt kiểm tạo đã DROP riêng; không reset toàn bộ database test |

Scenario API gồm: ready/thiếu sĩ số/thiếu Teacher, đăng ký mới, đăng ký sau completion, bulk assign 5 hồ sơ, phân công Teacher, khai giảng từ tuần sau rồi lập lịch, yêu cầu/duyệt bảo lưu, đổi nguyện vọng và resume bằng Enrollment mới, đánh dấu/hoàn tác dropout, Teacher lý do thiếu điểm → Admin token FIX01 → completion, bảo toàn null và 0, pending staff 403 → duyệt → login200.

[JUnit seed](evidence/phase8b-seed-tests.xml), [log seed](evidence/phase8b-seed-tests.log), [hash source đã test](evidence/phase8b-seed-tests-source.json), [toàn bộ ca API/idempotency/integrity](evidence/phase8b-isolated.json). Một lượt QA ban đầu dùng sai đường dẫn demand-summary đã được sửa trong script QA và chạy lại thành công; không sửa API nghiệp vụ để né lỗi.

Dữ liệu lịch sử được dựng trực tiếp trong seed khi cần, đồng thời dùng rule lập lịch/quota/xác nhận buổi hiện có và kiểm roster theo timestamp. Mỗi lần xếp lại có Enrollment mới; request/course/history/reservation tham chiếu nhất quán. Không dùng legacy class registration hay phòng mặc định trong dataset mới.

## 10. Kiểm demo sau thay thế

- Đăng nhập browser thật: **Admin, Consultant, Teacher, Student đều PASS**, Chrome 158.0.8127.109.
- Tám màn hình chính qua Next proxy đều HTTP 200: Admin courses/classes/rooms; Consultant demand/enrollments/weekly-scheduling; Teacher assigned-classes; Student my-classes.
- Admin hiển thị **Quản trị viên**; số liệu giao diện khớp 5 khóa, 8 lớp, 4 phòng, 36 Enrollment, 2 lớp của Teacher 02 và 1 lớp của Student 11.
- Backend **200**, Frontend **200**, proxy **200**; ứng dụng được để chạy tại http://localhost:3000 cho chủ dự án.
- Smoke test demo chỉ login/logout và GET, không tiêu thụ các tình huống nghiệp vụ; hash bảng nghiệp vụ sau browser không đổi. Bốn phiên QA đã revoke.
- Không còn xung đột legacy: database sạch trước migration, mọi ID cũ loại bỏ, tất cả tài khoản mới đúng namespace, RoomAllocation legacy bằng 0.

[Browser ledger](evidence/phase8b-browser.json), [runtime](evidence/phase8b-runtime.json), [ảnh Admin](evidence/phase8b-admin-screen.png), [ảnh Consultant](evidence/phase8b-consultant-screen.png), [ảnh Teacher](evidence/phase8b-teacher-screen.png), [ảnh Student](evidence/phase8b-student-screen.png).

## 11. Dọn QA và bảo vệ phạm vi

**0 schema test còn lại**, **0 bảng public test**; container `pororo_test_db` đã dừng. Browser QA đã đóng; cổng QA 8018/3018/3118 không hoạt động; staging seed đã xóa. Backend 8000, Frontend 3000 và container demo 5434 được giữ chạy theo yêu cầu khởi động lại ứng dụng.

Đã kiểm không có mật khẩu demo trong mã nguồn, test, tài liệu, log hoặc evidence của repository. Không xóa backup cũ, không xóa volume, không tác động production/restore Phase 0. [Kiểm chứng và cleanup](evidence/phase8b-verification.json).

## 12. Giới hạn và kết luận

**Phase 8B: PASS.** Không còn blocker của phạm vi database sạch và seed mới. Tài khoản Consultant 02 chờ duyệt và các lớp thiếu sĩ số/Teacher là các tình huống cố ý để thao tác demo.

Không chạy lại 573 Backend test, 58 ca UI hoặc production build vì source ứng dụng liên quan không đổi. Chỉ chạy nhóm seed và kiểm chứng nghiệp vụ trực tiếp liên quan; kết quả đó không thay cho full regression/QA UI của Phase 8C.

Ngày tháng được tính theo lúc seed; về sau buổi đã đặt sẽ qua giờ, cần tiếp tục xử lý điểm danh/xác nhận/lịch theo nghiệp vụ hiện có. `--apply` không reset hoặc dịch lịch tự động. Lịch sử là dữ liệu giả lập có kiểm toàn vẹn, không nhập lại từ backup cũ.

Dừng sau Phase 8B. **Chưa triển khai Phase 8C hoặc chỉnh sửa UI/UX.**
