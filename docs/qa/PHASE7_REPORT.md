# PORORO ENGLISH — PHASE 7: STUDENT DROPOUT

Ngày thực hiện: **09/12/2026**, Asia/Ho_Chi_Minh. Phạm vi: đánh dấu/hoàn tác bỏ học trên từng Enrollment, tích hợp các màn hình và nghiệp vụ hiện có.

## 1. Kết luận

**Phase 7: PASS đối với 18 tiêu chí bắt buộc.** Teacher phụ trách có thể đánh dấu từ buổi hoàn thành thứ ba và hoàn tác khi lớp ongoing, ghi danh active. Học viên bỏ học vẫn chiếm sĩ số, vẫn thuộc diện đánh giá; không bị hủy ghi danh hoặc tự giải phóng đăng ký. Lịch sử đánh dấu/hoàn tác gắn chính xác Enrollment được giữ lại.

| Hạng mục | Kết quả thực tế |
|---|---|
| PostgreSQL cách ly, hồi quy Phase 3–7 | **104 PASS, 40 subtest PASS**, không skip/error/failure |
| Bộ mới Phase 7 | **16/16 PASS**, gồm điểm danh, kết quả, completion, bảo lưu, migration, rollback và cạnh tranh |
| Giao diện bốn vai trò, đăng nhập FIX02 thật | **7/7 kịch bản PASS**, Chrome 158; desktop và viewport mobile |
| Typecheck / lint toàn Frontend | **PASS / PASS**, exit 0 |
| Demo | Nâng **e85b0d4f631a → f96c1e5a742b**, backup mới và đối chiếu đủ 18 bảng |
| Dữ liệu legacy demo | **Không đổi các cột cũ**, ngoại trừ revision; không tự đánh dấu học viên |
| Test debt cũ | Ghi riêng 21 lỗi setup Phase 6 và fixture lịch FIX03; không tính PASS |

Bằng chứng cuối: [Tổng hợp kiểm chứng](evidence/phase7-verification.json), [JUnit Backend](evidence/phase7-backend.xml), [Ledger UI](evidence/phase7-ui.json), [Static và source hash](evidence/phase7-static.json).

## 2. Đối chiếu mã nguồn và phạm vi

Đã đọc yêu cầu, AGENTS.md, model Enrollment/TeacherAssignment/Attendance/LearningResult/RegistrationRequest/CourseReservation, quyền giáo viên, cách đếm buổi Phase 6, khóa hàng Phase 5–6 và luồng FIX01. Giữ FastAPI, PostgreSQL, SQLAlchemy, Next.js và xác thực/session hiện tại. Không thêm dependency, module, trang hoặc sidebar bỏ học.

Trước migration, Backend demo thực sự kết nối **127.0.0.1:5434/english_center_demo**, user **english_demo**, container **pororo_demo_db**, PostgreSQL **17.11**, revision **e85b0d4f631a**. Alembic source chỉ có head mới **f96c1e5a742b**. Các migration đã áp dụng giữ nguyên hash so đầu Phase 7.

Kiểm thử chỉ dùng **127.0.0.1:5433/english_center_test**, user **english_test**, schema tạm do mỗi lượt tạo và dọn. Các phiên kiểm API/browser lấy qua đăng nhập thật, không tự ký token hoặc giả lập quyền. Không truy cập production hay database restore Phase 0; không reset/reseed demo.

## 3. Schema và migration

Migration mới: [f96c1e5a742b_enrollment_dropout.py](../../backend/alembic/versions/f96c1e5a742b_enrollment_dropout.py), nối tiếp **e85b0d4f631a**.

| Bảng | Bổ sung | Ý nghĩa |
|---|---|---|
| enrollments | `dropped_out_at timestamptz NULL` | Thời điểm Teacher đánh dấu lượt ghi danh này |
| enrollments | `dropped_out_by uuid NULL` | FK User thực hiện; RESTRICT |
| registration_request_history | `enrollment_id uuid NULL` | FK Enrollment; RESTRICT, phân biệt các lượt học lại |

`is_dropped_out` là thuộc tính suy ra từ `dropped_out_at`, không thêm cột boolean trùng lặp. CHECK bắt buộc hai trường bỏ học cùng null hoặc cùng có giá trị. Enum Enrollment vẫn **active/cancelled**, các partial unique còn nguyên.

History hiện có thêm hai action **dropout_marked**, **dropout_reversed**. Với các action này, `enrollment_id` bắt buộc có giá trị; giữ actor, thời gian, lớp, trạng thái Request và ghi chú. Không xây hệ thống audit mới. Các sự kiện lịch sử cũ có `enrollment_id=NULL`, không suy diễn hoặc backfill.

Migration không sửa điểm danh, kết quả, Request, Enrollment legacy hay cấu hình lớp/khóa học. Đã chạy upgrade/downgrade/upgrade trên PostgreSQL cách ly và so dữ liệu cũ. Downgrade chủ động từ chối khi có trạng thái hoặc lịch sử bỏ học, kể cả đã hoàn tác, để tránh xóa dấu vết.

## 4. API, quyền và transaction

Endpoint mới:

```http
PATCH /teacher/classes/{class_id}/enrollments/{enrollment_id}/dropout
Content-Type: application/json

{"is_dropped_out": true}
```

Gửi `false` để hoàn tác. Chỉ nhận boolean thật; cấm trường thừa. Response **200 EnrollmentResponse**, bổ sung `is_dropped_out`, `dropped_out_at`, `dropped_out_by`. Dữ liệu roster Teacher bổ sung `enrollment_id`, trạng thái bỏ học; response danh sách có `class_status` và `completed_sessions` để hiển thị thao tác phù hợp.

| Điều kiện | Xử lý |
|---|---|
| Teacher có phân công hiện tại hợp lệ, ongoing, Enrollment active, ≥3 buổi xác nhận | Đánh dấu 200 |
| Cùng Teacher phụ trách, ongoing, Enrollment active đã bỏ học | Hoàn tác 200, cùng Enrollment |
| Chưa đăng nhập | 401 |
| Admin/Consultant/Student hoặc Teacher không phụ trách | 403 |
| Enrollment không thuộc class_id trong URL | 404 |
| Pending/cancelled/completed, Enrollment đã kết thúc, <3 buổi khi đánh dấu, thao tác lặp hoặc liên kết Request cũ không nhất quán | 409 khi còn quyền truy cập tài nguyên |
| Boolean sai kiểu hoặc trường thừa | 422 |

Sau completion thật, helper phân công hiện có có thể trả **403** vì không còn phân công hiệu lực; nếu vẫn qua bước quyền thì validation trạng thái trả **409**. Cả hai đều chặn đánh dấu/hoàn tác. Không thêm quyền xử lý thay Teacher.

Tái sử dụng `session_progress` Phase 6: chỉ đếm **ClassSession completed và confirmed_at khác null**. Không đếm số ngày đã qua, số buổi scheduled hoặc số lần vắng.

Tái sử dụng `database_write`, lock timeout và row locking. Thứ tự ghi: **Course → Student User → Class → phân công Teacher → RegistrationRequest → Enrollment**; đọc lại dữ liệu sau lock. Đổi trạng thái và thêm history trong cùng transaction; lỗi commit rollback cả hai. Thao tác lặp trả xung đột, không thêm audit trùng. Có kiểm thử hai request thật cạnh tranh qua các DB session độc lập.

Các API đọc ghi danh, roster điểm danh/kết quả, tiến độ và thống kê liên quan mang trạng thái theo Enrollment được chọn bởi quy tắc hiện có. Không thay đổi cách tính sĩ số, phạm vi thời gian học hoặc công thức điểm.

## 5. Đánh dấu, hoàn tác và dữ liệu học tập

Đánh dấu chỉ lưu thời gian/người thực hiện trên Enrollment và thêm event history; trường `updated_at` tiếp tục theo cơ chế ORM hiện có. Enrollment vẫn **active**, Request giữ nguyên toàn bộ dữ liệu. Không tạo nhu cầu xếp lớp, yêu cầu bảo lưu, bản ghi vắng hoặc điểm số. Điều kiện một khóa tại một thời điểm tiếp tục bị chặn khi lớp chưa kết thúc.

Hoàn tác xóa cặp thông tin trạng thái hiện tại, hiển thị lại **Đang học**; lịch sử đánh dấu trước đó và event hoàn tác vẫn còn actor/thời gian/Enrollment. Không tạo Enrollment mới hoặc sửa điểm danh/điểm đã lưu. Không hoàn tác một Enrollment đã kết thúc bởi bảo lưu.

Học viên bỏ học vẫn nằm trong roster điểm danh và nhóm cần đánh giá cuối khóa. Teacher có thể mở **Chỉnh sửa điểm danh** của buổi đã xác nhận và ghi nhận thực tế theo luồng cũ; thao tác bỏ học không tự nhập vắng.

Tái sử dụng FIX01: khi final_score còn null, Teacher chủ động nhập lý do **Học viên bỏ học**. Nút **Dùng lý do Học viên bỏ học** chỉ điền bản nháp; phải bấm **Lưu**. Kiểm thử đã xác nhận request PATCH chỉ gửi reason, không gửi lại điểm giữa/cuối kỳ. Admin vẫn phải xem và xác nhận danh sách thiếu điểm qua checkbox/token hiện có. Chưa giải trình hoặc chưa xác nhận thì không hoàn thành lớp được.

Điểm null giữ null, điểm **0** đã nhập giữ 0, điểm giữa kỳ và nhận xét cũ giữ nguyên. Không loại học viên khỏi diện đánh giá chỉ vì bỏ học. Sau completion thật, khóa sửa kết quả/hoàn tác và tự giải phóng đăng ký khóa mới theo Phase 3; Student không cần thao tác bổ sung.

## 6. Tương thích bảo lưu Phase 6

Đã kiểm luồng thật: gửi bảo lưu ở snapshot **2 buổi** → xác nhận buổi 3 → Teacher đánh dấu bỏ học → Consultant duyệt yêu cầu cũ **200**. Yêu cầu hợp lệ không bị từ chối do trạng thái bỏ học phát sinh sau đó.

Phê duyệt vẫn kết thúc Enrollment theo Phase 6 và giữ cặp thông tin/lịch sử bỏ học trên lượt cũ. Học lại tạo Enrollment mới với trạng thái bỏ học sạch; không sửa đè lượt cũ. Không thêm workflow ngoại lệ, không dùng bỏ học để bỏ qua điều kiện bảo lưu.

## 7. Kiểm thử thực tế

Bộ mới: [test_student_dropout_phase7.py](../../backend/tests/test_student_dropout_phase7.py). Fixtures dùng contract hiện tại và buổi lịch sử hợp lệ đã xác nhận, không nới API để làm xanh test.

| # | Tiêu chí bắt buộc | Kết quả và kiểm chứng |
|---|---|---|
| 1 | Teacher đánh dấu từ buổi hoàn thành thứ 3 | PASS: 200, đúng actor/thời gian/Enrollment; UI-01 |
| 2 | Chưa đủ 3 buổi | PASS: 409, không tạo state/history; UI-03 ẩn nút |
| 3 | Pending/cancelled/completed | PASS: kiểm từng trạng thái bị từ chối |
| 4 | Quyền Teacher và các role khác | PASS: 401/403, scope Teacher, Enrollment thuộc lớp khác404, input422; UI-04 |
| 5 | Enrollment active, sĩ số không đổi | PASS: so trạng thái và active_students; UI-01 vẫn 2 học viên |
| 6 | Request/dữ liệu lịch sử được bảo toàn | PASS: so toàn bộ cột Request trước/sau, audit gắn đúng Enrollment |
| 7 | Không tự tạo vắng/sửa điểm | PASS: so toàn bộ Attendance/LearningResult, sau đó ghi điểm danh thủ công200; UI-05 |
| 8 | Chưa completed không đăng ký khóa khác | PASS: đăng ký409 trước completion; UI-04 |
| 9 | Hoàn tác, giữ lịch sử | PASS: cùng Enrollment, không tạo lượt mới, đủ hai event actor/thời gian; UI-02 đánh dấu lại có ba event |
| 10 | Không hoàn tác sau completed | PASS: completion API thật rồi thử mark/undo bị chặn; UI-07 |
| 11 | Vẫn trong nhóm đánh giá cuối khóa | PASS: completion-check vẫn tính học viên bỏ học; UI-06 có 2 người cần đánh giá |
| 12 | FIX01 và lý do Học viên bỏ học | PASS: thiếu reason409, thiếu xác nhận409, có reason/token200; UI-06/07 |
| 13 | Giữ null/0 và điểm đã có | PASS: kiểm mark/undo và completion, không ghi đè; UI-06/07 |
| 14 | Completed tự giải phóng đăng ký | PASS: ngay sau completion, POST đăng ký khóa khác201; UI-07 |
| 15 | Bảo lưu hợp lệ | PASS: snapshot2, mark ở buổi3, approve200; lượt cũ giữ lịch sử, lượt mới không bỏ học |
| 16 | Rollback và đồng thời | PASS: commit lỗi503 rollback state/audit; mark/mark, undo/undo, mark/completion, mark/duyệt bảo lưu qua hai thread/session |
| 17 | UI Teacher/Admin/Consultant/Student | PASS: 7 kịch bản, badge/quyền/confirmation, desktop và mobile; đăng nhập thật |
| 18 | Hồi quy Phase 3–6 | PASS: 88 test của bốn bộ Phase 3–6, cộng 16 test mới =104 |

Ca cạnh tranh kiểm cả HTTP và trạng thái cuối/history: không thể cả hai request lặp cùng thành công; trạng thái lớp khớp kết quả completion; Enrollment/số event khớp thao tác thực sự thành công; duyệt bảo lưu giữ Enrollment cancelled và hồ sơ active. Không coi một HTTP xung đột là thất bại nghiệp vụ nếu đối thủ đã thắng lock.

| Bộ Backend | PASS |
|---|---:|
| CourseRegistrationTests — Phase 3 | 20 |
| DemandManagementTests — Phase 4 | 20 |
| CourseClassLifecycleTests — Phase 5 | 21 |
| CourseReservationTests — Phase 6 | 27 |
| StudentDropoutTests — Phase 7 | 16 |
| **Tổng** | **104 + 40 subtest** |

Chạy qua pytest trên PostgreSQL5433, `STAFF_TEST_POSTGRES=1`, cacheprovider tắt. JUnit có 104 testcase; thuộc tính tổng144 gồm 40 subtest. Các ca cạnh tranh không skip. Có ba SADeprecationWarning `.tuples()` từ API đếm Phase 3, giữ nguyên ngoài phạm vi.

Frontend: `npx.cmd tsc --noEmit` và `npx.cmd eslint .` đều exit0. Source hash ràng buộc mã được kiểm thử; không thay đổi business code sau khi kiểm đạt. Trước migration đã có 104 PASS; lượt hồi quy cuối bổ sung assert về trạng thái/history sau cạnh tranh.

### Test debt ghi riêng

**Không chạy lại** ba suite fixture cũ trong Phase 7. [JUnit Phase 6](evidence/phase6-legacy-regression.xml) ghi **21 FAIL tại setup**: AttendanceTests9, LearningProgressTests4, LearningResultTests8; fixture POST `/admin/classes` còn gửi trường `name/min_students/max_students` theo contract cũ, bị422 trước phần thân test. Lượt lịch sử đó có83 PASS/21 FAIL, không phải kết quả mới của Phase7. Ba file fixture giữ nguyên hash. Các luồng bị ảnh hưởng đã được kiểm thực tế bằng bộ mới ở trên, không đánh dấu 21 ca cũ là PASS.

**FIX03:** `test_classes.ClassTests.test_status_transitions_and_completed_immutable` đã được [Phase 2](PHASE2_REPORT.md) và [Phase 5](PHASE5_REPORT.md) ghi lỗi tại `prepare_one_confirmed_session`: lập buổi lịch sử trước ngày giảng dạy đã chốt, nhận409 thay vì201. Không chạy lại ca này ở Phase7; `test_classes.py`/`test_scheduling.py` và quy tắc khai giảng giữ nguyên. Các assertion sau fixture chưa được kiểm chứng bởi ca cũ. Để Phase8 xử lý test debt, không tuyên bố toàn bộ repository đã PASS.

## 8. Giao diện và ảnh

Tái dùng Modal/ConfirmDialog, Button, DataTable, Pagination và màu/chữ/badge hiện có. Teacher thao tác tại **Lớp phụ trách → Chi tiết → Danh sách học viên**; xác nhận nói rõ học viên vẫn thuộc lớp, không đổi sĩ số và có thể hoàn tác trước kết thúc. Chặn double click khi lưu, báo lỗi ngay trong modal nếu API từ chối. Các vai trò khác chỉ đọc.

| Bề mặt đã kiểm | Ảnh |
|---|---|
| Teacher xác nhận và ảnh hưởng | [Modal đánh dấu](evidence/phase7-teacher-confirm.png) |
| Teacher roster và hoàn tác | [Danh sách](evidence/phase7-teacher-roster.png) |
| Mobile390×844, bảng cuộn ngang theo component sẵn có | [Mobile](evidence/phase7-teacher-mobile.png) |
| Lớp2 buổi không có thao tác | [Chưa đủ điều kiện](evidence/phase7-teacher-two-sessions.png) |
| Admin ghi danh active + Bỏ học | [Admin](evidence/phase7-admin-enrollments.png) |
| Consultant ghi danh chỉ đọc | [Consultant](evidence/phase7-consultant-enrollments.png) |
| Student lớp tương ứng, chỉ đọc | [Student](evidence/phase7-student-class.png) |
| Teacher tự ghi nhận Vắng, giữ roster | [Điểm danh](evidence/phase7-teacher-attendance.png) |
| Lý do đã lưu, final null và0 | [Kết quả](evidence/phase7-teacher-results.png) |
| Admin xác nhận thiếu điểm FIX01 | [Kết thúc lớp](evidence/phase7-admin-completion.png) |

Đã mở và kiểm tra trực tiếp cả 10 ảnh cuối. Ảnh chỉ chứa dữ liệu fixture tổng hợp; không chứa mật khẩu/token. Không giả lập phản hồi thành công của business API. Các lần đầu sửa bộ chọn script để mở chế độ chỉnh sửa buổi đã xác nhận và đọc đúng `result`; không sửa business logic để vượt kiểm thử.

## 9. Backup và đồng bộ demo

Script [phase7_demo_migration.py](checks/phase7_demo_migration.py) kiểm gate tests/UI/static/hash, migration cũ và đúng danh tính demo trước khi ghi. Tạo snapshot nhất quán, pg_dump custom với kết nối chỉ đọc, kiểm TOC đủ bảng và đọc toàn bộ payload bằng `pg_restore --file=-`. Không restore vào database khác.

Backup mới, ACL chỉ user local và SYSTEM:

`C:\Users\admin\Documents\english-center-ai-backups\phase7_demo_migration_20261209_233152_8d85dc\english_center_demo_before_phase7.dump`

| Kiểm tra | Kết quả |
|---|---|
| Backup | **105.990 byte**, TOC và toàn bộ payload đọc được |
| SHA-256 | `322b25b536eeafb8bff1cbfc738bbcc9496d7e57e407a5c04ba2ae39ce49f8d1` |
| Upgrade | `alembic upgrade f96c1e5a742b`, exit0 |
| Revision trước/sau | **e85b0d4f631a → f96c1e5a742b** |
| Cột mới | Đủ **3 cột**, nullable; legacy đều null |
| CHECK/FK | Có CHECK cặp state, CHECK action/liên kết Enrollment và hai FK mới |
| Index Phase 5–6 | Giữ unique active Request/Student-Class và effective reservation |
| Đối chiếu dữ liệu | Fingerprint các cột gốc **18 bảng**; chỉ `alembic_version` thay đổi |
| Hồ sơ demo | **8 lớp, 40 Request, 34 Enrollment**, cùng dữ liệu User/lịch/điểm danh/kết quả/history cũ giữ nguyên |
| Bỏ học do migration | **0**, không suy diễn trạng thái từ chuyên cần/điểm |
| History mới do migration | **0**, không gán Enrollment cho event cũ |
| Runtime | Backend8000 / Frontend3000 / proxy health **200**, OpenAPI live có PATCH mới |

[Bằng chứng migration](evidence/phase7-demo-migration.json) · [Runtime](evidence/phase7-runtime.json). `before.json`, `after.json`, `final.json`, `backup.json`, `commands.json`, `migration.log`, `verification.json` nằm trong thư mục backup bảo vệ. Đã kiểm lại checksum và fingerprint trước chốt.

Không tạo/đánh dấu/hoàn tác hoặc hoàn thành các hồ sơ demo thật để QA. Những thao tác nghiệp vụ trên đã kiểm qua phiên thật của fixture PostgreSQL cách ly; demo được đồng bộ schema và kiểm runtime. Không reset, seed, backfill, sửa dữ liệu legacy hoặc truy cập production/restore Phase0.

## 10. File thay đổi

Danh sách so baseline đầu Phase7: [phase7-files.json](evidence/phase7-files.json). Giữ nguyên thay đổi đã có sẵn trong workspace; không commit/push/revert.

| Nhóm | File |
|---|---|
| Model | `backend/app/models/enrollment.py`, `registration_request.py` |
| Mutation/quyền/history | `backend/app/api/teacher_classes.py`, `registration_common.py` |
| Read model API | `backend/app/api/attendance.py`, `learning_results.py`, `learning_progress.py`, `student_registrations.py` |
| Thống kê | `backend/app/services/attendance_statistics.py`, `learning_result_statistics.py` |
| Schema | `backend/app/schemas/registration.py`, `teacher_class.py`, `attendance.py`, `attendance_statistics.py`, `learning_progress.py`, `learning_result.py`, `learning_result_statistics.py` |
| Migration mới | `backend/alembic/versions/f96c1e5a742b_enrollment_dropout.py` |
| Test | `backend/tests/test_student_dropout_phase7.py`; `test_courses.py` thêm migration và đổi thứ tự cleanup history trước Enrollment vì FK mới |
| Teacher UI | `frontend/src/features/teacher/teacher-classes.tsx`, `teacher-attendance-editor.tsx`, `teacher-views.tsx` |
| Badge/type/ghi danh | `frontend/src/features/learning-results/result-ui.tsx`; `registration/registration-types.ts`, `admin-enrollment-list.tsx`, `registration-request-dialog.tsx` |
| Student UI | `frontend/src/features/student/student-classes.tsx`, `student-registration.tsx` |
| QA | `docs/qa/checks/phase7_server.py`, `phase7.cjs`, `phase7_demo_migration.py`, `phase7_finalize.py` |
| Báo cáo/evidence | `docs/qa/PHASE7_REPORT.md`, JUnit, ledger, hash/verification JSON, static logs và10 ảnh Phase7 |

## 11. Giới hạn và điểm dừng

Liên kết legacy Request/Enrollment không nhất quán bị409, không tự sửa hồ sơ. Trạng thái được lưu riêng từng Enrollment; lịch sử học tập vẫn theo lớp và khoảng ghi danh như hệ thống hiện có, không thêm hệ thống phiên bản điểm riêng. Badge không thay thế trạng thái lớp hoặc Enrollment active/cancelled.

21 ca fixture cũ và lỗi FIX03 chưa được sửa hoặc chạy lại; chưa chạy full regression toàn repository, production build, SQLite hoặc load test quy mô lớn. Chưa thực hiện nghiệp vụ bỏ học trên tài khoản/hồ sơ demo thật. Phạm vi chức năng mới, hồi quy Phase3–6 và các luồng FIX01 liên quan đã được kiểm thực tế, không gán PASS mới cho toàn bộ QA lịch sử FIX01/FIX02.

Đã dọn API/gateway QA, schema tạm và file trao đổi credential; PostgreSQL test còn **0 schema QA/test và0 bảng public**, container test trở lại trạng thái dừng. [Kiểm chứng cuối](evidence/phase7-verification.json).

**Dừng sau Phase7. Không triển khai Phase8, reset/seed mới, sửa toàn bộ test debt, duyệt bỏ học, tự phát hiện bỏ học, hoàn tiền, chat hoặc thông báo mới.**
