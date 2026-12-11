# PORORO ENGLISH — PHASE 6: COURSE RESERVATION

Ngày kiểm chứng: **09/12/2026, Asia/Ho_Chi_Minh**.

## 1. Tổng kết và kết luận

**Phase 6: PASS đối với 24 tiêu chí bắt buộc.** Đã triển khai vòng đời bảo lưu, tích hợp điều kiện một khóa tại một thời điểm, tái sử dụng xếp lớp Phase 4 và bảo toàn Enrollment/điểm danh/kết quả cũ. Có giới hạn hồi quy fixture cũ được ghi riêng, không tuyên bố toàn bộ suite đã PASS.

| Hạng mục | Kết quả thực tế |
|---|---|
| Bộ kiểm hiện tại Phase 3–6 | **88 PASS, 0 FAIL**, 23 subtest PASS |
| Riêng Phase 6 | **27/27 PASS**; 15 subtest trong bộ này |
| Hồi quy Phase 3, 4, 5 | **20 + 20 + 21 = 61 PASS** |
| Giao diện | **7/7 PASS**, phiên đăng nhập thật, desktop và modal 390 px |
| Typecheck / ESLint | `npx.cmd tsc --noEmit`, `npm.cmd run lint`: **exit 0** |
| Bộ test điểm danh/kết quả cũ chạy bổ sung | **21 FAIL tại setup** do fixture dùng contract tạo lớp trước Phase 2; không sửa fixture để làm xanh suite |
| Demo | `d74a9c3e520f` → **`e85b0d4f631a`**, backup trước migration, dữ liệu cũ giữ nguyên |

Không reset/seed demo, không xử lý riêng seed legacy, không sửa migration đã áp dụng, không commit/push/revert. Không tác động production hoặc database restore Phase 0. **Dừng ở Phase 6, chưa triển khai Phase 7.**

## 2. Vòng đời hồ sơ bảo lưu

| Trạng thái | Ý nghĩa và tác động |
|---|---|
| `pending` — Chờ xét duyệt bảo lưu | Student gửi đối với Enrollment active của mình. Ghi danh, sĩ số và quyền học tập giữ nguyên. |
| `active` — Đang bảo lưu | Staff duyệt; kết thúc Enrollment cũ bằng status cancelled và thời điểm/người duyệt. Hồ sơ giữ quyền tham gia khóa, chặn đăng ký khóa khác. |
| `rejected` — Đã từ chối bảo lưu | Staff ghi lý do/người/thời gian; không thay đổi Enrollment do thao tác từ chối. Có thể gửi lượt khác nếu còn đủ điều kiện. |
| `resumed` — Đã học trở lại | Staff xếp lớp thành công; liên kết Enrollment mới, giữ Enrollment cũ; kết thúc hiệu lực bảo lưu. |
| `closed` — Đã kết thúc bảo lưu | Chỉ Admin xác nhận kết thúc, lý do và thông tin xử lý hoàn tiền ngoài hệ thống; giải phóng đăng ký khi không còn tham gia khác hiệu lực. |

Điều kiện gửi: lớp pending, hoặc lớp ongoing đã hoàn thành tối đa hai buổi. Dùng đúng định nghĩa `session_progress.completed_sessions` hiện có: **ClassSession status completed và confirmed_at khác NULL**. Buổi legacy chưa xác nhận không được coi là buổi đã xác nhận thực tế. Không dùng số buổi học viên có mặt, lịch dự kiến, ngày hiện tại hoặc thời lượng khóa để thay thế số buổi này.

Lưu `completed_sessions_at_request` khi gửi, trong transaction có khóa lớp. Sau khi đã gửi hợp lệ, phê duyệt không đếm lại để từ chối vì đã sang buổi thứ ba. Vẫn kiểm tra hồ sơ còn pending, Enrollment còn active, đúng học viên/khóa/yêu cầu/lớp và không có tham gia khác gây mâu thuẫn.

Trong lúc active, RegistrationRequest giữ trạng thái approved và liên kết lớp cũ để tra cứu, không trở thành nhu cầu tuyển sinh pending. Không yêu cầu Student đăng ký lại. Kiểm tra một khóa tại một thời điểm dùng cả Enrollment, nhu cầu chờ và hồ sơ bảo lưu active ở Backend. Khóa inactive hoặc xóa mềm không tự đóng bảo lưu.

Khi học lại, chỉ nhận lớp pending cùng khóa active, đúng nguyện vọng đã xác nhận và còn chỗ. Dùng API xếp lớp chung, thêm `reservation_id`; không tạo module chuyển lớp hoặc ngoại lệ riêng để quay lại lớp cũ. Modal điều chỉnh nguyện vọng yêu cầu xác nhận học viên đồng ý. Nếu chưa có lớp phù hợp, hồ sơ vẫn active; tạo lớp không tự ghi danh.

Sau xếp lớp: Enrollment mới, Request cũ, ngày đăng ký ban đầu giữ nguyên, lớp mới chưa khai giảng. Không sao chép điểm/nhận xét cũ. Nếu lớp mới bị hủy, Phase 5 trả nhu cầu về pending; hồ sơ bảo lưu trước vẫn resumed. Được gửi hồ sơ mới theo Enrollment mới nếu đủ điều kiện, không giới hạn số lần hay thời hạn.

## 3. Schema và migration

Migration mới [e85b0d4f631a](../../backend/alembic/versions/e85b0d4f631a_course_reservations.py), down_revision **d74a9c3e520f**; đã kiểm head thực tế duy nhất.

Thêm đúng **một bảng `course_reservations`**, không thêm bảng history riêng:

- UUID hồ sơ; Student, Course, RegistrationRequest, Enrollment/lớp ban đầu và Enrollment mới nếu resumed.
- Trạng thái, lý do gửi, số buổi tại lúc gửi, created_at.
- Người/thời gian xét duyệt và review_note khi từ chối.
- Người/thời gian học lại.
- Người/thời gian/lý do kết thúc, `refund_required`, `refund_completed`.

Có **9 FK RESTRICT**, CHECK cho trạng thái, lý do/số buổi và metadata phù hợp từng giai đoạn. Unique partial index `uq_reservations_effective_student(student_id) WHERE status IN ('pending','active')` bảo đảm tối đa một hồ sơ còn hiệu lực/người. Có index phục vụ trạng thái–thời gian, Enrollment ban đầu và Request.

Giữ nguyên hai partial unique index của Enrollment từ Phase 5: tối đa một active/request và một active Student/class. Không sửa cột hoặc backfill dữ liệu trong bảng cũ. Bổ sung action history trên RegistrationRequest: `reservation_requested`, `reservation_approved`, `reservation_rejected`, `reservation_resumed`, `reservation_closed`.

Đã kiểm downgrade/upgrade khi bảng mới rỗng, so dữ liệu Enrollment không đổi. Downgrade **từ chối nếu có hồ sơ hoặc history bảo lưu**, tránh xóa lịch sử để quay lui schema. Không downgrade demo.

## 4. API, phân quyền và giao dịch

| API | Quyền / contract |
|---|---|
| `GET /student/course-reservations` | Student; chỉ hồ sơ của mình và danh sách ghi danh kèm số buổi/điều kiện gửi. GET không ghi dữ liệu. |
| `POST /student/course-reservations` | Student; `{enrollment_id, reason}`, thành công **201**; chặn ID ghi danh của người khác. |
| `GET /staff/course-reservations` | Admin/Consultant; tìm tên/email/điện thoại/khóa/mã lớp, lọc status, limit/offset và thứ tự ổn định. |
| `GET /staff/course-reservations/{id}` | Admin/Consultant; chi tiết hồ sơ/lý do/các mốc xử lý. |
| `POST /staff/course-reservations/{id}/approve` | Admin/Consultant; **200** ReservationResponse. |
| `POST /staff/course-reservations/{id}/reject` | Admin/Consultant; `{reason}` bắt buộc, **200**. |
| `POST /staff/course-reservations/{id}/close` | **Chỉ Admin**; `{reason, refund_required, refund_completed}`, **200**. Nếu có hoàn tiền mà chưa xác nhận hoàn tất thì **422**. |
| `POST /staff/registration-requests/assign` | Tái dùng Phase 4; khi học lại có thêm `reservation_id`, đúng một Request; **200** với Enrollment mới. |
| `PATCH /staff/registration-requests/{id}/preferences?reservation_id=…` | Tái dùng validator đồng ý của học viên và audit nguyện vọng; giữ hiệu lực bảo lưu. |

Không có API Student tự hủy/kết thúc. Teacher không có quyền quản lý bảo lưu. Quyền được kiểm server: sai role **403**, sai ownership/ID **404**, lý do thiếu/trống/quá dài hoặc refund chưa xử lý **422**, trạng thái/điều kiện/xung đột **409**. Lỗi commit trả **503**, rollback toàn bộ các bảng liên quan; không trả raw exception hoặc token.

Thứ tự khóa kế thừa Phase 5: **Course → Student theo UUID → Class → Request → Enrollment → Reservation**, lấy các tài nguyên cần cho từng thao tác và làm mới object sau khi chờ khóa. Xác nhận giảng dạy vẫn khóa Class, nên việc gửi yêu cầu và xác nhận buổi thứ ba có thứ tự nhất quán.

Khi chính Enrollment hoặc lớp bị hủy trong lúc yêu cầu còn pending, yêu cầu bảo lưu đó được đánh dấu rejected trong cùng transaction, ghi lý do/người/thời gian tương ứng. Nhờ vậy không còn yêu cầu có thể được duyệt sau khi ghi danh đã kết thúc. Không áp dụng điều này với hồ sơ active/resumed; không tự đóng bảo lưu vì ngừng khóa.

## 5. Bảo toàn học tập và các phase trước

Phê duyệt chỉ kết thúc khoảng hiệu lực Enrollment cũ; giữ UUID, request_id, enrolled_at, lớp và mọi dòng Attendance/LearningResult. Lý do bảo lưu nằm trong hồ sơ riêng liên kết Enrollment và history Request, phân biệt với hủy lớp/hủy ghi danh thông thường.

Tái dùng điều kiện roster hiện có: ghi danh bắt đầu trước/đúng thời điểm buổi học, và chưa kết thúc tại thời điểm đó. Học viên vẫn có trong roster lịch sử trước bảo lưu, không có trong buổi bắt đầu sau thời điểm duyệt. Không sửa Attendance, không dịch thời điểm ghi danh để né điều kiện. Các truy vấn theo khoảng ghi danh vẫn hỗ trợ nhiều lượt Enrollment.

Thống kê kết quả hiện có dùng Enrollment còn hiệu lực cho lớp đang học và tại thời điểm completed cho lớp đã kết thúc. Vì Enrollment đã kết thúc trước khi hoàn thành lớp, người được duyệt bảo lưu không thuộc nhóm cần điểm cuối khóa. Đã kiểm completion-check có evaluation_students=0 rồi hoàn thành lớp **200** khi người bảo lưu chưa có final_score; điểm giữa kỳ/nhận xét cũ còn đọc được qua Student progress/results/history. Không thay đổi quy trình FIX01 về thiếu điểm đối với học viên vẫn thuộc diện đánh giá.

Không giảm sĩ số bằng biến đếm riêng, không tự hủy lớp khi xuống dưới tối thiểu. Pending vẫn kiểm sĩ số thực tế khi start; ongoing giữ nguyên. Không đổi quy tắc khai giảng tuần tiếp theo, phân giáo viên, lịch/ca hoặc phòng. Backend FIX02 tiếp tục dùng session thật, không giả header vai trò.

Lớp pending legacy đã có LearningResult của học viên bị chặn xếp vào bằng validator chung để không ghi đè kết quả cũ nhằm học lại từ đầu. Liên kết sai khóa/yêu cầu/học viên trả 409 và rollback, không tự sửa seed. Legacy Request chưa có course_id chỉ được giữ lại khóa/nguyện vọng đã xác định từ đúng lớp gốc khi **duyệt bảo lưu tường minh**; migration không chuyển đổi các hồ sơ này.

Trường hợp pending review nhưng lớp đã completed: không thêm blocker kết thúc lớp; approve trả 409, không sửa hồi tố Enrollment hoặc lịch sử completed. Staff có thể từ chối hồ sơ kèm lý do. Đã kiểm cả tình huống này, không xây workflow ngoại lệ riêng.

## 6. Kiểm thử thực tế

PostgreSQL cách ly **127.0.0.1:5433/english_center_test**, user english_test, schema ngẫu nhiên; guard từ chối đích khác. Fixture áp chuỗi migration thật. API và Chrome dùng đăng nhập/session thật theo FIX02. UI đi qua gateway 3118/API QA 8018, kiểm `X-QA-Run` để tránh chạm demo. Chỉ trì hoãn POST thật để kiểm double click; không giả kết quả nghiệp vụ thành công.

| Tiêu chí bắt buộc | Kết quả |
|---|---|
| 1. Gửi khi pending | PASS API/UI, 201, snapshot 0. |
| 2. Ongoing hoàn thành 0/1/2 buổi | PASS cả ba mức. |
| 3. Từ 3 buổi không gửi | PASS, 409 và UI hiện lý do/ẩn thao tác. |
| 4. Duyệt hồ sơ đã gửi trước buổi 3 | PASS, giữ snapshot 2, duyệt sau khi số buổi tăng vẫn 200. |
| 5. Không trùng hồ sơ | PASS API, insert trực tiếp bị unique index chặn, hai lượt gửi đồng thời chỉ một 201. |
| 6. Pending giữ Enrollment | PASS active và sĩ số giữ nguyên; UI báo vẫn học bình thường. |
| 7. Duyệt và giảm sĩ số | PASS, Enrollment cancelled, pending class còn nguyên/minimum không đổi. |
| 8. Từ chối giữ ghi danh | PASS API/UI, lý do/người/thời gian đầy đủ. |
| 9. Giữ Attendance/LearningResult | PASS so ID/nội dung trước–sau; Student progress, attendance history và results đều 200. |
| 10. Roster sau bảo lưu | PASS roster lịch sử có học viên, roster buổi sau không có; không sửa điểm khi ghi danh đã kết thúc. |
| 11. Không yêu cầu final của người bảo lưu | PASS evaluation_students=0, completion-check và hoàn thành lớp 200; dữ liệu điểm cũ giữ nguyên. |
| 12. Chặn khóa mới khi bảo lưu | PASS API 409 và nút đăng ký khóa khác disabled. |
| 13. Học lại cùng khóa | PASS API/UI, Request cũ, lớp đúng khóa/nguyện vọng. |
| 14. Không học lại vào ongoing/completed/full | PASS, thêm cả cancelled và khác khóa đều 409. |
| 15. Enrollment mới, giữ cũ | PASS hai UUID, old cancelled/new active, không có điểm bị sao chép vào lớp mới. |
| 16. Bảo lưu nhiều lần | PASS chu kỳ lần hai theo Enrollment mới trên API và UI. |
| 17. Không tự hết hạn | PASS đọc lại hồ sơ có ngày cũ vẫn active, không tự tạo Enrollment. |
| 18. Admin kết thúc và giải phóng đăng ký | PASS; xác nhận refund khi có; Student đăng ký khóa khác qua UI 201. |
| 19. Inactive không mất bảo lưu | PASS hồ sơ vẫn active, không resume được vào khóa inactive. |
| 20. Hủy lớp sau học lại dùng Phase 5 | PASS Request về pending, reservation trước vẫn resumed; xếp tiếp bằng Phase 4 được. |
| 21. Bốn role/ownership | PASS Admin/Consultant duyệt, chỉ Admin close, Teacher/Student quản lý bị 403, Student không đọc/gửi cho người khác. |
| 22. Đồng thời/rollback | PASS các race và lỗi commit bên dưới. |
| 23. UI ba vai trò | PASS 7 ca; tìm/lọc/phân trang, mobile, lý do và chống gửi trùng. |
| 24. Hồi quy Phase 3–5/học tập | PASS 61 test Phase 3–5; các API học tập bị ảnh hưởng có test hiện tại riêng; giới hạn suite cũ bên dưới. |

Race dùng hai client/transaction PostgreSQL có barrier: gửi/gửi, duyệt/từ chối, duyệt/hủy lớp, học lại/close, học lại/ngừng khóa, học lại/học lại, gửi/xác nhận buổi thứ ba. Kết quả hợp lệ 200/201/409 theo thao tác thắng khóa, không 500/deadlock. Hồ sơ active không đồng thời có Enrollment active, resumed liên kết đúng Enrollment mới. Lỗi commit khi approve/resume/close trả 503 và giữ nguyên hồ sơ/ghi danh/history sau rollback.

Bằng chứng: [JUnit 88 test hiện tại](evidence/phase6-backend.xml) · [Ledger UI/API](evidence/phase6-ui.json) · [Typecheck/lint và hash source](evidence/phase6-static.json) · [Tổng hợp kiểm chứng](evidence/phase6-verification.json).

### Giới hạn hồi quy fixture cũ

Đã chạy bổ sung `test_attendance.py` (9 test), `test_learning_progress.py` (4), `test_learning_results.py` (8). **21/21 FAIL ngay ở setup**, trước khi chạy nội dung test: fixture POST `/admin/classes` còn gửi `name`, `min_students`, `max_students` theo API cũ, hiện trả 422 extra_forbidden từ contract Phase 2. Các file này và schema tạo lớp giữ nguyên hash so baseline đầu Phase 6.

Lượt có các suite cũ cho kết quả **83 PASS, 21 FAIL**; giữ nguyên [JUnit lần chạy này](evidence/phase6-legacy-regression.xml). Không ghi 21 ca này là PASS, không sửa fixture ngoài phạm vi hoặc nới API. Các kiểm tra roster, kết quả, lịch sử, completion và quyền bị tác động đã được thực hiện trong `test_course_reservations_phase6.py` với contract hiện tại như bảng trên. Còn ba cảnh báo deprecation `.tuples()` từ Phase 3, không sửa ngoài phạm vi.

## 7. Giao diện và ảnh

Giữ Modal, ConfirmDialog/FormField, Button, DataTable, badge, Pagination, màu/chữ và sidebar hiện có. Thêm tab **Bảo lưu** trong Ghi danh của cả Admin/Consultant; thêm thao tác tại **Lớp học của tôi**. Tái dùng `DemandActionDialog`, `DemandAssignmentDialog`, `ClassFormModal`; không thêm dashboard, sidebar hoặc luồng thanh toán.

| Bề mặt | Ảnh kiểm chứng |
|---|---|
| Student gửi, lý do và số buổi | [Yêu cầu bảo lưu](evidence/phase6-student-request.png) |
| Staff tìm/lọc/phân trang | [Tab Bảo lưu](evidence/phase6-staff-list.png) |
| Duyệt có snapshot và ảnh hưởng | [Modal phê duyệt](evidence/phase6-approve.png) |
| Student đang bảo lưu | [Hướng dẫn liên hệ](evidence/phase6-student-active.png) |
| Không đủ điều kiện từ buổi 3 | [Lý do không gửi được](evidence/phase6-three-sessions-blocked.png) |
| Từ chối và giữ học tập | [Kết quả Student](evidence/phase6-student-rejected.png) |
| Tạo lớp/xếp học lại bằng modal cũ | [Xếp lớp học lại](evidence/phase6-resume-assignment.png) |
| Lớp mới chờ mở, còn lớp cũ | [Student học trở lại](evidence/phase6-student-returned.png) |
| Admin xác nhận kết thúc/hoàn tiền | [Mobile 390×844](evidence/phase6-close-mobile.png) |

Đã mở và kiểm tra trực tiếp toàn bộ ảnh cuối. Chỉ dùng dữ liệu QA tổng hợp, không lưu tài khoản/mật khẩu/token demo trong ảnh hoặc report.

## 8. Backup và đồng bộ demo

Đã xác minh cấu hình Backend, danh tính kết nối và mapping container: **127.0.0.1:5434/english_center_demo**, user **english_demo**, container **pororo_demo_db**, PostgreSQL 17.11. Revision trước đúng d74a9c3e520f, chưa có bảng bảo lưu. Script có gate 88 test, 7 ca UI, static/source hash và guard đích demo trước khi nâng.

Backup mới, ACL chỉ user local/SYSTEM:

`C:\Users\admin\Documents\english-center-ai-backups\phase6_demo_migration_20261209_225028_50d714\english_center_demo_before_phase6.dump`

| Kiểm chứng | Kết quả |
|---|---|
| Backup | **96.321 byte**, TOC đủ bảng và đọc toàn bộ payload bằng pg_restore; không restore vào database. |
| SHA-256 | `ac253c7a5ce29134a3f86b922937fec5f624db2a00018182eac5cc3ff2a477d4` |
| Upgrade | Đúng **e85b0d4f631a**, exit 0; migration cũ không sửa. |
| Dữ liệu cũ | Fingerprint toàn bộ cột gốc **17 bảng** không đổi, ngoại trừ `alembic_version`. |
| Hồ sơ demo | **8 lớp, 40 Request, 34 Enrollment** giữ nguyên, cùng User/Attendance/LearningResult/lịch/history cũ. |
| Bảng mới | CourseReservation **0 dòng**, 9 FK và partial unique đã được kiểm; không backfill hoặc tạo hồ sơ cho seed. |
| Enrollment | Hai partial unique Phase 5 giữ nguyên. |
| Runtime | Backend/Frontend/proxy health **200**; OpenAPI live có các route bảo lưu mới. |

[Bằng chứng migration](evidence/phase6-demo-migration.json) · [Runtime](evidence/phase6-runtime.json). `before.json`, `after.json`, `backup.json`, `migration.log`, `commands.json`, `verification.json` nằm trong thư mục backup bảo vệ. Kiểm checksum và fingerprint lại trước khi chốt.

Nghiệp vụ đã kiểm trên PostgreSQL QA bằng phiên thật; không dùng tài khoản thật để tạo/duyệt bảo lưu hoặc xếp lớp các hồ sơ demo. Chủ dự án có thể kiểm giao diện/nghiệp vụ trên schema đã đồng bộ.

## 9. File thay đổi

Danh sách đầy đủ so baseline đầu Phase 6: [phase6-files.json](evidence/phase6-files.json). Những thay đổi đã tồn tại trước đó trong working tree được giữ nguyên.

| Nhóm | File |
|---|---|
| Backend mới | `backend/app/models/course_reservation.py`, `schemas/course_reservation.py`, `api/course_reservations.py`, `services/course_reservations.py` |
| Kết nối model/router | `backend/app/models/__init__.py`, `backend/app/main.py` |
| Đăng ký/ghi danh/history | `backend/app/api/registration_common.py`, `registration_reviews.py`, `student_registrations.py`; `backend/app/models/registration_request.py`; `backend/app/schemas/registration.py` |
| Hủy lớp có yêu cầu pending | `backend/app/api/classes.py` |
| Migration | `backend/alembic/versions/e85b0d4f631a_course_reservations.py` |
| Kiểm thử | `backend/tests/test_course_reservations_phase6.py`; bổ sung migration/cleanup bảng mới trong `backend/tests/test_courses.py` |
| UI bảo lưu mới | `frontend/src/features/reservations/reservation-manager.tsx`, `reservation-types.ts`, `student-reservation.tsx` |
| Ghi danh và tái sử dụng modal | `frontend/src/features/registration/admin-enrollment-manager.tsx`, `demand-action-dialog.tsx`, `demand-assignment-dialog.tsx`, `registration-request-dialog.tsx` |
| Student | `frontend/src/features/student/student-classes.tsx`, `student-registration.tsx` |
| Route/tab trong dashboard hiện có | `frontend/src/features/admin/admin-menu.ts`, `admin-dashboard.tsx`; `frontend/src/features/consultant/consultant-menu.ts`, `consultant-dashboard.tsx`, `consultant-enrollment-manager.tsx` |
| QA/report | `docs/qa/checks/phase6_server.py`, `phase6.cjs`, `phase6_demo_migration.py`, báo cáo và evidence Phase 6 |

## 10. Giới hạn và điểm dừng

Không sửa seed hoặc suy diễn dữ liệu legacy thiếu/khác liên kết; trả 409 nguyên tử và giữ dữ liệu đọc được. Các xung đột sau khi lớp đã completed dùng validation tối thiểu như đã nêu, không sửa hồi tố. Lịch sử học tập vẫn theo lớp và khoảng Enrollment hiện có; không thêm hệ thống phiên bản điểm riêng. Các đợt học lại vào lớp pending đã có điểm cũ bị chặn để bảo toàn lịch sử.

21 test fixture cũ chưa thực thi được phần thân. Chưa chạy full regression, SQLite, production build hoặc load test quy mô lớn; chưa diễn tập bảo lưu trên tài khoản/hồ sơ demo thật. Không coi QA cũ của FIX01 là lượt chạy mới; các ca completion/điểm danh liên quan bảo lưu đã chạy thực tế ở bộ hiện tại.

Đã dọn server/gateway, schema và credential QA, kiểm database test còn 0 schema QA/test và 0 bảng public; container test trở lại trạng thái dừng. Xem [tổng hợp cuối](evidence/phase6-verification.json).

**Không triển khai bỏ học, chuyển lớp riêng, thời hạn/số lần bảo lưu, chat, thông báo mới, thanh toán/hoàn tiền trực tuyến hoặc seed mới. Dừng sau Phase 6, chưa chuyển Phase 7.**
