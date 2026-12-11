# PORORO ENGLISH — PHASE 5: COURSE DEACTIVATION & CLASS CANCELLATION

Ngày kiểm chứng: **09/12/2026, Asia/Ho_Chi_Minh**.

## 1. Kết luận

**Phase 5: PASS trong phạm vi nghiệm thu bắt buộc, có giới hạn hồi quy ghi rõ bên dưới.** Đã triển khai ngừng khóa, hủy lớp pending, trả nhu cầu về chờ hoặc kết thúc yêu cầu, xếp lại bằng Phase 4 và giữ lịch sử Enrollment. Demo đã nâng từ `c63f8b2a410e` lên **`d74a9c3e520f`** sau backup và kiểm thử PostgreSQL cách ly.

- Backend liên quan: **118 PASS, 1 FAIL có từ trước**, 163 subtest PASS. Riêng Phase 5: **21/21 PASS**, gồm 8 subtest; Phase 3 và Phase 4: **20/20 PASS mỗi phase**.
- Giao diện: **6/6 PASS**, đăng nhập Admin, Consultant, Student thật theo FIX02; có kiểm tra màn hình 390 px.
- TypeScript `tsc --noEmit` và toàn bộ ESLint: exit **0**.
- Migration giữ nguyên fingerprint dữ liệu cột gốc của **17 bảng**, ngoại trừ revision. Demo còn **8 lớp, 40 RegistrationRequest, 34 Enrollment**.
- Không reset, seed lại, xóa lịch sử, sửa migration đã áp dụng, commit/push hoặc triển khai Phase 6. Không tác động production hoặc database restore Phase 0.

## 2. Hành vi triển khai

### Ngừng hoạt động khóa học

Giữ chức năng sửa trạng thái hiện có, chỉ Admin được thực hiện. Khi active → inactive, cùng transaction sẽ hủy mọi nhu cầu đang chờ của khóa, lưu lịch sử `course_deactivated`, lý do, người và thời gian xử lý. Bao gồm các trạng thái mở legacy có thể xác định khóa qua lớp yêu cầu ban đầu. Khóa inactive/deleted không nhận yêu cầu mới, không tạo lớp và không ghi danh thêm; kiểm tra cả API xếp lớp Phase 4 và phê duyệt legacy.

Không tự hủy pending/ongoing/completed. Lớp pending thuộc khóa inactive vẫn được khai giảng khi đủ điều kiện; lớp ongoing vẫn lập lịch được. Quy tắc bắt đầu giảng dạy từ thứ Hai tuần tiếp theo giữ nguyên. Reactivate không phục hồi nhu cầu đã hủy. API xóa mềm khóa cũng áp cùng xử lý nhu cầu, không trở thành đường bỏ qua nghiệp vụ.

UI yêu cầu lý do và xác nhận ảnh hưởng; thông báo số yêu cầu chờ và giải thích lớp hiện có được giữ nguyên. Backend bắt buộc lý do khi có yêu cầu chờ cần hủy; giữ tương thích thao tác inactive/xóa của client cũ khi không có yêu cầu nào bị ảnh hưởng. Không tạo hệ thống audit hoặc thông báo riêng cho khóa học.

### Hủy lớp và xếp lại

Chỉ Admin hủy lớp pending, kể cả đã đủ sĩ số. Bắt buộc lý do 1–500 ký tự. Lưu `cancelled_by`, `cancelled_at`, `cancellation_reason`; giữ UUID, mã lớp và bộ đếm cấp mã. API DELETE lớp trả 409 với hướng dẫn hủy; ID không tồn tại vẫn 404. PUT trực tiếp status=cancelled bị chặn. Lớp cancelled chỉ đọc, không sửa, khai giảng, nhận ghi danh, phân giáo viên hoặc tạo lịch mới.

Mọi Enrollment active của lớp chuyển cancelled cùng người/thời gian hủy. Các phân công giáo viên và phân phòng active chuyển cancelled, không xóa bản ghi. Enrollment đã hủy từ trước được giữ nguyên.

| Tình trạng khóa | Xử lý yêu cầu của học viên |
|---|---|
| Active, chưa xóa | Dùng lại RegistrationRequest, chuyển pending, gỡ `requested_class_id`, giữ ngày đăng ký/khóa/nguyện vọng, ghi `class_cancelled`. Học viên vẫn đang chờ của khóa này, chưa được đăng ký khóa khác. |
| Inactive hoặc đã xóa mềm | Chuyển yêu cầu cancelled, ghi lý do/lịch sử, cho đăng ký khóa khác nếu không còn nhu cầu hoặc ghi danh khác hiệu lực. |

Phase 4 cho phép chỉnh nguyện vọng, hủy, từ chối hoặc xếp lại yêu cầu pending dù đã có Enrollment cancelled. Mỗi lượt xếp lại tạo Enrollment mới. Chi tiết yêu cầu chọn Enrollment active trước, rồi lượt gần nhất; danh sách Enrollment vẫn tra cứu được toàn bộ lịch sử.

Đối với yêu cầu legacy chưa có `course_id`, chỉ khi **lớp yêu cầu gốc đúng bằng lớp đang hủy**, thao tác hủy tường minh mới giữ lại khóa/lịch/ca đã có trên chính lớp đó để gỡ liên kết lớp theo constraint hiện tại. Đây không phải backfill trong migration. Nếu lớp gốc khác lớp ghi danh, sai khóa/học viên, trùng nhu cầu hoặc còn tham gia khác gây xung đột, trả **409 và rollback**, không tự ghép hoặc sửa dữ liệu.

## 3. Schema, constraint và migration

[Migration d74a9c3e520f](../../backend/alembic/versions/d74a9c3e520f_class_cancellation.py), nối đúng head `c63f8b2a410e`:

1. Bỏ đúng UNIQUE trên `enrollments.request_id` được reflection từ database thực tế.
2. Thêm unique partial index `uq_enrollments_active_request(request_id) WHERE status='active'`. Giữ `uq_enrollments_active_student_class(student_id, class_id)` và mọi FK/status constraint cũ.
3. Bổ sung ba cột nullable trên `english_classes`: UUID người hủy có FK RESTRICT tới User, timestamp có timezone, lý do Text. Mở CHECK trạng thái cho cancelled; CHECK mới yêu cầu đủ metadata/lý do hợp lệ khi cancelled và NULL khi chưa cancelled.
4. Mở CHECK history cho `class_cancelled`, `course_deactivated`. Không thêm bảng, không cập nhật hoặc suy diễn dữ liệu cũ.

Đã kiểm upgrade/downgrade/upgrade trên PostgreSQL với lớp, yêu cầu và Enrollment có dữ liệu. Downgrade từ chối khi đã có lớp cancelled, lịch sử Phase 5 hoặc nhiều Enrollment cho một yêu cầu, tránh mất lịch sử để quay lui schema. Muốn phục hồi sau khi đã dùng nghiệp vụ cần đánh giá dữ liệu riêng; không tự downgrade demo.

## 4. Backend, API, phân quyền và đồng thời

| API | Hành vi |
|---|---|
| `GET /admin/courses/{id}/deactivation-check` | Đếm yêu cầu chờ, chỉ đọc, Admin. |
| `PUT /admin/courses/{id}` | Nhận thêm `deactivation_reason`; hủy nhu cầu khi ngừng khóa trong cùng transaction. |
| `DELETE /admin/courses/{id}` | Nhận body `{reason}` khi có nhu cầu chờ; xóa mềm và hủy nhu cầu nguyên tử. |
| `GET /admin/classes/{id}/cancellation-check` | Sĩ số, số yêu cầu ảnh hưởng, tình trạng khóa và các blocker; chỉ đọc, Admin. |
| `POST /admin/classes/{id}/cancel` | Body `{reason}`, thành công 200 trả ClassResponse có metadata hủy. |
| `PUT /admin/classes/{id}` / `DELETE /admin/classes/{id}` | Không được dùng để hủy thiếu lý do hoặc xóa vật lý. |

Quyền được kiểm tại Backend, không phụ thuộc menu UI. Sai role 403; input thiếu/trống/quá dài 422; trạng thái hoặc dữ liệu xung đột 409; lỗi commit/khóa theo cơ chế transaction hiện có trả 503, không ghi một phần.

Các thao tác liên quan thống nhất thứ tự khóa **Course → các Student theo UUID → Class → Request theo UUID → Enrollment** khi cần những tài nguyên này. Khai giảng khóa Course trước Class. Dùng lại transaction/row lock và lock timeout hiện có; làm mới ORM object sau khi chờ khóa. Các ca race kiểm bằng hai client/transaction thật có barrier, không giả lập khóa PostgreSQL.

Đã rà truy vấn trạng thái: danh sách lớp phù hợp/lập lịch/phân giáo viên chỉ lấy pending/ongoing; kết quả của cancelled không cho ghi; thống kê nhận xét không tính cancelled như lớp đang học; Student còn đọc lịch sử lớp/ghi danh. Các schema/nhãn lịch sử giáo viên, lớp Student, lịch học nhận biết cancelled. Điểm danh và lịch mới tiếp tục chịu guard lớp ongoing hiện có. Luồng điểm, kết thúc lớp, xác nhận thiếu điểm FIX01 và phiên xác thực FIX02 được bảo toàn; không coi báo cáo QA cũ là lượt test mới.

## 5. Kiểm thử thực tế

PostgreSQL test duy nhất: **`127.0.0.1:5433/english_center_test`**, user `english_test`, schema ngẫu nhiên. Các fixture áp chuỗi migration thật. API dùng session đăng nhập thật; UI dùng Chrome 158, các BrowserContext riêng qua gateway 3118/API QA 8018 và kiểm fingerprint schema. Không mock phản hồi nghiệp vụ thành công. Double click UI chỉ trì hoãn mạng rồi gửi tới API thật.

| Tiêu chí bắt buộc | Kết quả và bằng chứng |
|---|---|
| 1. Inactive chặn đăng ký/tạo lớp/ghi danh | PASS; API từ chối, không tạo hồ sơ mới. |
| 2. Hủy nhu cầu chờ, đăng ký khóa khác | PASS; audit/lý do và yêu cầu mới 201. |
| 3. Ongoing tiếp tục hoạt động | PASS; inactive không đổi lớp/Enrollment; lịch tuần mới 201. |
| 4. Pending của khóa inactive khai giảng | PASS; đủ sĩ số/giáo viên, start 200, ngày đúng thứ Hai tuần sau. |
| 5. Admin hủy pending | PASS, cả lớp đủ 4/4; metadata đủ, không xóa. |
| 6. Consultant/Teacher/Student không hủy | PASS, 403. |
| 7. Không hủy ongoing/completed | PASS, 409. |
| 8. Active trả về chờ | PASS; cùng Request, gỡ liên kết lớp, học viên chưa được gửi khóa khác. |
| 9. Xếp lại Phase 4 | PASS API và UI Consultant, 200. |
| 10. Enrollment cũ/mới bảo toàn | PASS; UUID khác, cũ cancelled, mới active; Student thấy lớp cũ. |
| 11. Tối đa một active/request | PASS; constraint từ chối bản ghi trùng, hai lượt xếp đồng thời chỉ một thành công. |
| 12. Hủy lớp của khóa inactive giải phóng đăng ký | PASS API/UI; yêu cầu cancelled, khóa khác đăng ký được. |
| 13. Giữ ngày và nguyện vọng | PASS; đối chiếu ID, created_at, course_id, study_pattern, shift_code. |
| 14. Transaction/rollback/race | PASS; lỗi commit khi ngừng khóa/hủy lớp giữ nguyên dữ liệu; mismatch legacy rollback; sáu race bên dưới. |
| 15. Cancelled không ghi danh/start/lập lịch | PASS; 409, ẩn khỏi lớp phù hợp/lập lịch; phân giáo viên và sửa kết quả cũng bị chặn. |
| 16. UI ba vai trò | PASS 6/6, desktop và modal mobile. |
| 17. Hồi quy Phase 3–4 | PASS 40/40; không đổi cơ chế xác thực. |

Sáu race: xếp lớp/ngừng khóa; tạo lớp/ngừng khóa; hủy lớp/xếp lớp; hủy lớp/khai giảng; hủy lớp/ngừng khóa; hai lượt xếp cùng yêu cầu. Kết quả chỉ 200/201/409 theo thứ tự thắng khóa; không 500/deadlock; không active Enrollment trong lớp cancelled hoặc nhu cầu pending còn sót sau ngừng khóa.

**Giới hạn hồi quy:** `ClassTests.test_status_transitions_and_completed_immutable` vẫn FAIL tại fixture `prepare_one_confirmed_session`: tạo buổi trước ngày bắt đầu giảng dạy tuần kế tiếp nên API trả 409 thay vì 201. Cùng lỗi đã ghi trong Phase 2–4; không sửa fixture ngoài phạm vi hoặc nới quy tắc khai giảng. Có ba cảnh báo deprecation `.tuples()` trong truy vấn đếm Phase 3, chưa xử lý vì không liên quan.

[JUnit toàn bộ phần liên quan](evidence/phase5-backend.xml) · [JUnit kiểm bổ sung](evidence/phase5-lifecycle.xml) · [Ledger UI/API](evidence/phase5-ui.json) · [Static](evidence/phase5-static.json) · [Runtime demo](evidence/phase5-runtime.json).

## 6. Giao diện và ảnh kiểm chứng

Giữ component Modal, ConfirmDialog, FormField, Button, menu và design system hiện có. Không redesign trang.

| Bề mặt | Ảnh |
|---|---|
| Ngừng khóa, số yêu cầu/lý do/xác nhận | [Form khóa học](evidence/phase5-course-deactivation.png) |
| Hủy lớp, mã/sĩ số/lý do/ảnh hưởng | [Modal Admin](evidence/phase5-cancel-class.png) |
| Student trở lại chờ, có lý do | [Chi tiết yêu cầu](evidence/phase5-student-waiting.png) |
| Lớp cũ còn tra cứu | [Lớp của tôi](evidence/phase5-student-class-history.png) |
| Consultant xếp lại | [Modal Phase 4](evidence/phase5-reassignment.png) |
| Khóa ngừng, yêu cầu kết thúc | [Lịch sử Student](evidence/phase5-student-cancelled-request.png) |
| Hủy lớp khi khóa inactive, 390×844 | [Mobile](evidence/phase5-cancel-inactive-mobile.png) |
| Lớp cancelled chỉ xem chi tiết | [Metadata hủy](evidence/phase5-cancelled-class-detail.png) |

Đã mở và xem trực tiếp các ảnh sau lượt kiểm thử đạt. Các ảnh chỉ chứa dữ liệu QA tổng hợp; không chứa tài khoản demo thật.

## 7. Đồng bộ demo

Đích được kiểm cả cấu hình Backend, database/user thực tế và mapping container: **`127.0.0.1:5434/english_center_demo`**, user `english_demo`, container `pororo_demo_db`. Mọi thao tác migration/backup có guard từ chối đích khác. Gate yêu cầu Phase 3/4/5 và 6 ca UI đạt trước khi nâng.

Backup mới được bảo vệ quyền NTFS cho user local và SYSTEM:

`C:\Users\admin\Documents\english-center-ai-backups\phase5_demo_migration_20261209_214817_dd2f3a\english_center_demo_before_phase5.dump`

| Kiểm chứng | Kết quả |
|---|---|
| Backup | **95.187 byte**; TOC đủ bảng; đọc toàn payload bằng pg_restore, không restore vào database. |
| SHA-256 | `bd4269527f6ec099d9846151495e46cfe942b204fcb28e83bc7a28aca6ae2a53` |
| Alembic | `c63f8b2a410e` → `d74a9c3e520f`, exit 0; các file migration cũ giữ nguyên hash. |
| Fingerprint | So toàn bộ cột gốc của 17 bảng; chỉ `alembic_version` thay đổi. |
| Hồ sơ | **8 lớp / 40 yêu cầu / 34 ghi danh** giữ nguyên. User, lịch, điểm danh, kết quả và các bảng khác giữ nguyên hash. |
| Cột mới | Nullable, không default; toàn bộ bản ghi lớp cũ vẫn NULL. Không tự hủy lớp/yêu cầu cũ. |
| Index | Có unique active/request; giữ unique active Student/class. |
| Runtime | Backend health, Frontend và proxy health đều 200; OpenAPI live có ba route Phase 5 mới. |

[Bằng chứng migration demo](evidence/phase5-demo-migration.json). `before.json`, `after.json`, `backup.json`, `migration.log`, `commands.json`, `verification.json` nằm trong cùng thư mục backup bảo vệ. Thao tác nghiệp vụ được kiểm trên QA cách ly; không dùng tài khoản thật để hủy/xếp lại hồ sơ demo.

## 8. Danh sách file thay đổi

Danh sách file nguồn, script và bằng chứng, đối chiếu với baseline đầu Phase 5: [phase5-files.json](evidence/phase5-files.json). Những thay đổi đã có trước Phase 5 trong working tree được giữ nguyên.

| Nhóm | File |
|---|---|
| API vòng đời | `backend/app/api/classes.py`, `courses.py`, `registration_common.py`, `registration_reviews.py`, `student_registrations.py` |
| API ảnh hưởng bởi trạng thái lớp | `backend/app/api/learning_progress.py`, `learning_results.py`, `scheduling.py`, `teacher_assignments.py` |
| Model | `backend/app/models/english_class.py`, `enrollment.py`, `registration_request.py` |
| Schema | `backend/app/schemas/course.py`, `english_class.py`, `student.py`, `teacher.py` |
| Service | `backend/app/services/learning_result_statistics.py`, `scheduling_rules.py` |
| Migration mới | `backend/alembic/versions/d74a9c3e520f_class_cancellation.py` |
| Test | `backend/tests/test_course_class_lifecycle_phase5.py` mới; cập nhật hợp đồng hủy/index/chuỗi migration trong `test_classes.py`, `test_class_management_phase2.py`, `test_courses.py`, `test_demand_management_phase4.py` |
| UI Admin | `frontend/src/features/admin/course-ui.tsx`, `course-manager.tsx`, `class-ui.tsx`, `class-manager.tsx`, `class-action-modals.tsx`, `account-ui.tsx`, `teacher-assignment-ui.tsx` |
| UI Student/Consultant | `frontend/src/features/student/student-classes.tsx`, `student-registration.tsx`; `frontend/src/features/registration/registration-request-dialog.tsx` |
| UI nhãn/trạng thái liên quan | `frontend/src/features/attendance/attendance-ui.tsx`, `scheduling/admin-session-ui.tsx`, `scheduling/schedule-utils.ts`, `teacher/teacher-classes.tsx` |
| QA | `docs/qa/checks/phase5_server.py`, `phase5.cjs`, `phase5_demo_migration.py`; báo cáo và evidence Phase 5 |

## 9. Giới hạn và điểm dừng

Lớp pending legacy có buổi học chưa cancelled bị chặn hủy bằng 409 để không để lại buổi học/điểm danh đang có hiệu lực. Các liên kết nhu cầu–ghi danh sai khóa, sai lớp/học viên hoặc mâu thuẫn điều kiện một khóa cũng bị chặn nguyên tử. Không xây dựng quy trình sửa seed; UI hiển thị blocker, dữ liệu cũ còn đọc được. Preflight hiển thị tác động để tham khảo, Backend luôn kiểm lại dữ liệu/khóa khi xác nhận; một số xung đột legacy chỉ xác định tại bước ghi.

Thống kê chỉ đọc cuối trên demo: **1 lớp pending có buổi học chưa cancelled**, **0 Enrollment active sai liên kết khóa/lớp gốc/học viên**, **0 yêu cầu mở đồng thời có Enrollment active**. Lớp có lịch legacy sẽ bị chặn hủy cho đến khi hồ sơ được xử lý an toàn theo quy trình riêng. Không sửa hoặc hủy hồ sơ này trong Phase 5; các phép thống kê này không thay thế một cuộc kiểm toán toàn bộ dữ liệu legacy.

Không chạy full regression, production build, load test quy mô lớn hoặc SQLite trong đợt này. FIX01 được đối chiếu luồng/source, không chạy lại toàn bộ chiến dịch QA FIX01. Chưa nghiệm thu thao tác hủy trên hồ sơ demo thật; chủ dự án có thể kiểm tra giao diện với schema đã đồng bộ.

Đã dọn server/gateway/schema và credential QA tạm; kết quả cleanup được ghi trong [tổng hợp kiểm chứng](evidence/phase5-verification.json). Không xử lý backlog QA ngoài phạm vi, không tạo seed sạch, không thêm bảo lưu, bỏ học, chat, thông báo, thanh toán hoặc hoàn tiền.

**Dừng sau Phase 5; chưa triển khai Phase 6.**
