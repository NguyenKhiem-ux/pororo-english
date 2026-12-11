# Phase 3 — Học viên đăng ký khóa học

Ngày kiểm chứng: **09/12/2026**, múi giờ Việt Nam.

**Phase 3: PASS theo các tiêu chí bắt buộc.** Backend 20/20 và giao diện 8/8 PASS. Đã backup, đồng bộ migration vào demo local, bảo toàn dữ liệu nghiệp vụ và mở màn hình bằng phiên Student thật. Nhóm hồi quy liên quan có một lỗi fixture lịch đã tồn tại từ Phase 2, được trình bày riêng bên dưới; không tuyên bố toàn bộ hồi quy PASS.

## Triển khai

Student xem các khóa học `active`, chưa bị xóa mềm, tìm theo tên/mã/chương trình và gửi nhu cầu với một lịch `246` hoặc `357`, một ca `evening_1` hoặc `evening_2`. Danh mục không phụ thuộc lớp, giáo viên, ngày khai giảng, cấu hình sĩ số hoặc chỗ trống. Khóa legacy chưa có mã/sĩ số mặc định vẫn được hiển thị nếu đang hoạt động.

Yêu cầu mới lưu trong `RegistrationRequest`, trạng thái `pending` hiển thị **Chờ xếp lớp**, có khóa học, nguyện vọng và thời gian đăng ký; `requested_class_id` để trống. Ghi lịch sử `submit` với chính Student là người gửi. Không tạo lớp hoặc Enrollment.

Student chỉ được xem hồ sơ của mình, không có API/nút tự sửa hoặc hủy nhu cầu. Admin/Consultant đọc được yêu cầu chưa có lớp; các thao tác duyệt/từ chối của luồng lớp cũ được chặn với yêu cầu khóa học mới. Chưa xây dựng xử lý nhu cầu hoặc xếp lớp Phase 4.

## File thay đổi

| File | Thay đổi |
|---|---|
| [registration_request.py](../../backend/app/models/registration_request.py) | Tham chiếu khóa học/nguyện vọng nullable, lớp nullable, property đọc cả hồ sơ mới và legacy, CHECK phân biệt hai loại hồ sơ |
| [registration.py](../../backend/app/schemas/registration.py) | Input khóa học và enum lịch–ca; output danh mục khóa; phản hồi cho phép chưa có lớp |
| [registration_common.py](../../backend/app/api/registration_common.py) | Dùng chung điều kiện một khóa học tại một thời điểm |
| [student_registrations.py](../../backend/app/api/student_registrations.py) | Danh mục khóa, gửi nhu cầu, đọc tổng hợp/chi tiết kết hợp dữ liệu legacy |
| [registration_reviews.py](../../backend/app/api/registration_reviews.py) | Outer join hồ sơ chưa có lớp, đọc chi tiết an toàn, chặn duyệt nhầm, khóa Student khi duyệt legacy |
| [Migration b52e7a9c301d](../../backend/alembic/versions/b52e7a9c301d_course_registration_demands.py) | Migration tiếp theo, không sửa revision đã áp dụng |
| [student-registration.tsx](../../frontend/src/features/student/student-registration.tsx) | Thẻ khóa, modal chọn nguyện vọng, validation, gửi một lần, lịch sử/chờ xếp lớp, trạng thái khóa đăng ký |
| [registration-types.ts](../../frontend/src/features/registration/registration-types.ts) | Type phản hồi nullable và thông tin khóa/nguyện vọng |
| [registration-request-dialog.tsx](../../frontend/src/features/registration/registration-request-dialog.tsx) | Chi tiết chưa có lớp; yêu cầu khóa mới chỉ đọc |
| [admin-registration-requests.tsx](../../frontend/src/features/registration/admin-registration-requests.tsx) | Tương thích danh sách không có lớp; không mở xét duyệt lớp cho nhu cầu mới |
| [admin-enrollment-list.tsx](../../frontend/src/features/registration/admin-enrollment-list.tsx) | Guard metadata lớp nullable khi đọc hồ sơ |
| [test_courses.py](../../backend/tests/test_courses.py) | Thêm revision vào chuỗi migration fixture chung |
| [test_course_registration_phase3.py](../../backend/tests/test_course_registration_phase3.py) | 20 test nghiệp vụ, quyền, đồng thời, rollback và migration |
| [phase3_server.py](checks/phase3_server.py), [phase3.cjs](checks/phase3.cjs) | Fixture/schema PostgreSQL test cách ly và 8 ca UI |
| [phase3_demo_migration.py](checks/phase3_demo_migration.py) | Gate QA, backup, migrate đúng demo và fingerprint dữ liệu |
| [phase3_demo_login.ps1](checks/phase3_demo_login.ps1), [phase3_demo_read.cjs](checks/phase3_demo_read.cjs) | Nhập tài khoản qua hộp thoại Windows; credential chỉ trong bộ nhớ; đọc API/màn hình demo rồi đăng xuất |

Các bằng chứng và ảnh bổ sung nằm trong `docs/qa/evidence/phase3-*`. [Danh sách thay đổi và xác nhận source](evidence/phase3-source-changes.json) dựa trên fingerprint trước khi sửa; root/Backend không có Git, vì vậy không coi các file có sẵn là thay đổi của Phase 3. Không commit, revert hoặc push.

## Schema và migration

Alembic head trước: `a91d6e3f720b`; head mới: **`b52e7a9c301d`**.

| Bảng `registration_requests` | Sau migration |
|---|---|
| `course_id` | UUID nullable, FK `courses.id`, `ON DELETE RESTRICT` |
| `study_pattern` | VARCHAR(20) nullable; hồ sơ nhu cầu chỉ nhận `246`, `357` |
| `shift_code` | VARCHAR(20) nullable; hồ sơ nhu cầu chỉ nhận `evening_1`, `evening_2` |
| `requested_class_id` | UUID FK hiện có chuyển sang nullable |

CHECK `ck_registration_requests_course_demand` cho phép hồ sơ legacy có lớp và ba trường mới `NULL`, hoặc hồ sơ khóa học có đủ khóa/lịch/ca hợp lệ. Các trường mới không có default, không chạy UPDATE/backfill. Giữ nguyên index partial unique theo Student trên các trạng thái yêu cầu mở, các CHECK trạng thái/reviewer, UUID, FK ghi danh và history cũ.

Upgrade/downgrade đã kiểm trên PostgreSQL test: hồ sơ legacy và liên kết giữ nguyên; downgrade bị từ chối khi đã có nhu cầu khóa học để tránh mất dữ liệu. Không bổ sung `Course.schedule_options`, không đổi enum/constant lịch–ca hoặc rule khai giảng/lập lịch/phân phòng.

## API

| Endpoint | Hành vi Phase 3 |
|---|---|
| `GET /student/registration-courses` | Mới: khóa active/chưa xóa, tìm kiếm và phân trang; trả `registration_block_reason` nếu chưa được gửi nhu cầu mới |
| `GET /student/registration-classes` | Dừng luồng Student cũ, trả 410 và hướng dẫn đăng ký khóa học |
| `POST /student/registration-requests` | Input mới `{course_id, study_pattern, shift_code}`; extra field bị từ chối, trả 201 nếu hợp lệ; `class_id` cũ trả 422 |
| `GET /student/registration-requests`, `/summary`, `/{id}` | Giữ các route; đọc được cả hồ sơ khóa và lớp legacy, giới hạn theo chủ sở hữu |
| Student `confirm`, `reject-proposal` | Giữ 410, không sửa hồ sơ |
| `GET /staff/registration-requests`, `/{id}` | Giữ route; không mất hồ sơ chưa có lớp do inner join, chi tiết lớp/giáo viên có thể `null` |
| Staff `approve`, `reject` | Hồ sơ khóa mới trả 409; duyệt/từ chối hồ sơ lớp legacy hợp lệ vẫn được giữ |
| `GET /staff/registration-classes`, các route Enrollment | Giữ nghiệp vụ cũ; hủy Enrollment hợp lệ vẫn giải phóng điều kiện tham gia |

Contract tạo đăng ký Student chủ ý thay đổi theo nghiệp vụ được giao. Client/script gọi API lớp cũ cần cập nhật; không giữ đường ghi cũ để bỏ qua nguyện vọng/điều kiện một khóa học. Không chỉnh hàng loạt fixture theo contract cũ ngoài phạm vi.

## Kiểm soát một khóa học và bảo toàn legacy

Trong transaction gửi đăng ký, Backend khóa dòng `User` của Student trước khi kiểm tra. Mọi yêu cầu mở (`pending`, `awaiting_student_confirmation`, `student_confirmed`) đều chặn yêu cầu mới. Enrollment `active` ở lớp `pending` hoặc `ongoing` cũng chặn, bất kể cùng hay khác khóa học. Luồng duyệt lớp legacy dùng cùng khóa Student và điều kiện tham gia, loại chính yêu cầu đang duyệt khỏi truy vấn yêu cầu mở.

Index partial unique hiện có là lớp bảo vệ bổ sung khi gửi đồng thời; request và lịch sử cùng commit/rollback. Không tin Student ID/status/class từ client; xác thực và phân quyền hiện có giữ nguyên.

Enrollment `active` ở lớp `completed` không chặn; có thể học lại cùng khóa hoặc đăng ký khóa khác. Yêu cầu `rejected` hoặc Enrollment đã được nhân viên hủy hợp lệ không chặn. Không đổi Enrollment/kết quả đã hoàn thành thành `cancelled`, không tự sửa nhóm seed nhiều ghi danh. Chưa có trạng thái/API hủy nhu cầu mới ở Phase 3; phần xử lý này thuộc Phase 4. Hồ sơ bảo lưu có hiệu lực sẽ được tích hợp ở Phase 6, chưa giả lập hoặc xây module bảo lưu.

FIX01/FIX02 và các migration cũ được đối chiếu source giữ nguyên. Đây là kiểm chứng source; không nhận kết quả QA cũ làm một lượt functional test FIX01/FIX02 mới. Đăng nhập thật qua helper FIX02 được dùng ở cả bộ Backend và trình duyệt Phase 3.

## Giao diện và ảnh

Giữ sidebar, màu sắc, typography, tab, thẻ, bảng và Modal có sẵn. Tab nội bộ `classes` giữ nguyên để tương thích điều hướng, nhãn hiển thị đổi sang **Tìm khóa học**. Thẻ dùng dữ liệu thật của khóa, không có giáo viên/ngày khai giảng/sĩ số/chỗ trống/lịch chính thức.

Modal có hai lịch và hai ca đúng giờ, chưa chọn sẵn nguyện vọng, tóm tắt lựa chọn và thông báo lịch mong muốn chưa phải lịch lớp. Có validation, focus trường thiếu, khóa thao tác trong khi gửi, xử lý lỗi và ref chặn gửi trùng. Hủy/Escape đóng modal đăng ký mới và trả focus về nút mở. Lịch sử hiển thị khóa/ngày/nguyện vọng/**Chờ xếp lớp**/**Chưa được xếp lớp**, hướng dẫn liên hệ tư vấn viên, không có nút sửa/hủy hồ sơ.

Khi bị giới hạn đăng ký, Student vẫn xem/tìm khóa; hệ thống nêu lý do và khóa nút gửi. Các màn hình học tập, Lớp của tôi, lịch học, điểm danh, kết quả học tập được giữ nguyên.

| Bằng chứng | Ảnh |
|---|---|
| Danh sách khóa học | [Desktop](evidence/phase3-course-catalog.png) |
| Modal và lịch–ca mong muốn | [Desktop](evidence/phase3-registration-modal.png) |
| Chờ xếp lớp | [Chi tiết yêu cầu](evidence/phase3-waiting-for-class.png) |
| Responsive | [Modal 390 px](evidence/phase3-mobile-modal.png) |

Ảnh trên dùng dữ liệu fixture trong schema test, không phải hồ sơ giả được seed vào demo. Đã xem trực tiếp ảnh để kiểm bố cục, nội dung và trạng thái.

## Kiểm thử thực tế

PostgreSQL test riêng: `127.0.0.1:5433/english_center_test`, user `english_test`, schema ngẫu nhiên. Guard từ chối demo/production. Trình duyệt gọi gateway 3118 tới API QA 8018 và kiểm fingerprint schema. Không giả lập response thành công cho nghiệp vụ; chỉ trì hoãn/ngắt mạng có chủ đích để kiểm loading/error.

| Tiêu chí bắt buộc Backend | Kết quả |
|---|---|
| 1–3. Danh mục active; chặn inactive/deleted; đăng ký khi chưa có lớp | PASS |
| 4–6. Cả bốn tổ hợp; thiếu/sai lịch–ca bị từ chối | PASS |
| 7. Không tự tạo lớp/Enrollment | PASS; kiểm số dòng bằng 0 |
| 8–10. Chặn cùng/khác khóa khi có yêu cầu mở hoặc Enrollment lớp pending/ongoing | PASS; gồm các trạng thái mở legacy |
| 11–13. Completed/rejected/hủy Enrollment hợp lệ giải phóng; được học lại | PASS; Enrollment completed vẫn `active`, dữ liệu cũ giữ nguyên |
| 14. Hai request đồng thời | PASS; một 201, một 409, đúng một request/history |
| 15–16. Student không sửa/hủy, không dùng API lớp cũ để bỏ qua nghiệp vụ | PASS |
| 17–18. Bảo toàn legacy; API Student/staff không 500 với yêu cầu chưa có lớp | PASS; gồm migration, summary, list, detail, ownership và guard duyệt cũ |
| 19. Không mở rộng quyền quản trị Student | PASS |
| Bổ sung | PASS: commit lỗi rollback, CHECK dữ liệu, downgrade không làm mất nhu cầu |

Kết quả:

- **Backend Phase 3: 20/20 PASS.** [JUnit](evidence/phase3-backend.xml).
- **UI: 8/8 PASS**, Chrome 158, viewport 390/768/1440 px, gồm validation, lỗi GET/POST, thử lại, loading, double click, chặn nhu cầu mới, completed/rejected và tương thích màn hình Consultant. [Sổ ca](evidence/phase3-ui.json).
- **Hồi quy quản lý khóa/lớp: 57 PASS, 1 FAIL, 155 subtest PASS.** [JUnit](evidence/phase3-related.xml).
- **Typecheck:** `tsc --noEmit` PASS. **Lint:** ESLint trên cả năm file Frontend thay đổi PASS. Python AST/compile, JS syntax và PowerShell parser PASS. Không thêm dependency.

Đã dọn server, gateway, schema và credential QA; test còn 0 schema QA/test và 0 bảng người dùng, container test trở về trạng thái dừng ban đầu. Backend/Frontend/demo của người dùng tiếp tục chạy. [Tổng hợp kiểm chứng](evidence/phase3-verification.json).

Ca hồi quy còn FAIL là `test_classes.ClassTests.test_status_transitions_and_completed_immutable`: fixture lập buổi lịch sử trước ngày bắt đầu giảng dạy, nhận 409 thay vì 201. Đây là đúng ca đã ghi trong [Phase 2](PHASE2_REPORT.md) và FIX02, thuộc fixture debt FIX03. Không sửa fixture/rule ngoài phạm vi; các assertion sau lỗi chuẩn bị chưa được thực thi. Không tuyên bố toàn bộ hồi quy PASS.

## Đồng bộ demo

Đã xác minh Backend chỉ cho phép cấu hình demo `127.0.0.1:5434/english_center_demo`, user `english_demo`, PostgreSQL 17.11. Backend live có route `/student/registration-courses` và input Phase 3 đúng ba field. Alembic nâng từ `a91d6e3f720b` lên **`b52e7a9c301d`** thành công.

Backup mới nằm ngoài repository, NTFS chỉ cấp quyền Admin local và SYSTEM:

`C:\Users\admin\Documents\english-center-ai-backups\phase3_course_registration_20261209_165250_347d55\english_center_demo_before_phase3.dump`

- Dung lượng **91.833 byte**; kiểm TOC và toàn bộ payload bằng `pg_restore --list`/`--file=-` thành công.
- SHA-256: `7b8853d44b335c374d740a4e40fc8d3df178bfae0e861c0e75b5794dccbdbe95`.
- Backup Phase 0 được kiểm lại checksum, ZIP CRC và payload dump; không truy cập database restore Phase 0.
- Đối chiếu fingerprint toàn bộ cột cũ của **17 bảng**: chỉ `alembic_version` thay đổi. **38 RegistrationRequest, 34 Enrollment** giữ nguyên dữ liệu/UUID/liên kết/history; các bảng nghiệp vụ khác cũng trùng fingerprint.
- Ba cột mới đều `NULL` ở toàn bộ hồ sơ legacy; lớp nullable, FK và CHECK mới tồn tại. Không backfill, reset hoặc seed demo. Không tác động production.

[Bằng chứng migration demo](evidence/phase3-demo-migration.json). `before.json`, `after.json`, `backup.json`, `commands.json`, `migration.log`, `verification.json` nằm cùng thư mục backup bảo vệ.

Kiểm tra UI/API bằng phiên Student demo thật: **PASS**. Đăng nhập và `/auth/me` trả 200 với Student active; danh mục trả 200/6 khóa, danh sách yêu cầu và summary trả 200. Mở được màn hình Đăng ký học, thẻ khóa và tab Yêu cầu của tôi; đăng xuất trả 204. Tài khoản kiểm tra có 0 yêu cầu, vì vậy lượt demo này chưa đọc chi tiết một hồ sơ legacy cụ thể; khả năng đọc legacy đã được xác minh ở PostgreSQL QA. Một lượt trình duyệt đầu timeout ở đăng nhập, lượt nhập lại đã đạt. [Kết quả đọc demo](evidence/phase3-demo-read.json). Báo cáo dùng ảnh QA ở trên, không lưu ảnh chứa thông tin tài khoản demo thật.

Công cụ kiểm tra chỉ đọc, không gửi POST nhu cầu trên demo. Sau migration, chủ dự án xác nhận đã tự tạo tài khoản và gửi đăng ký để thử giao diện lúc 16:53: thêm **1 User, 1 RegistrationRequest, 1 history**. Hiện có **39 yêu cầu, 45 tài khoản, 34 ghi danh**; yêu cầu mới của chủ dự án được giữ nguyên.

Vì có sử dụng demo đồng thời, lần đối chiếu cuối tách chính xác các UUID cũ từ dump trong bộ nhớ rồi so sánh toàn bộ cột gốc. **44 User, 38 RegistrationRequest và 73 history legacy trùng fingerprint backup; 34 Enrollment và các bảng nghiệp vụ còn lại cũng giữ nguyên.** Các cột nhu cầu của 38 hồ sơ legacy đều `NULL`; 1 nhu cầu mới do chủ dự án thử không bị xóa/sửa. Thay đổi tổng bảng gồm dữ liệu thử được xác nhận, phiên xác thực và revision. Sáu khóa active trên database khớp API; checksum backup được kiểm lại thành công. Không restore database để thực hiện phép so sánh này. [Đối chiếu cuối](evidence/phase3-demo-final.json).

## Giới hạn và kết luận

Chưa chạy full regression, production build, load test quy mô lớn hoặc triển khai production. Bộ test đăng ký theo contract lớp cũ chưa được chuyển đổi hàng loạt; các ca theo nghiệp vụ mới và tương thích legacy nằm trong bộ Phase 3. Không sửa FIX03–FIX09. Không triển khai Phase 4, bảo lưu, hủy lớp, đánh dấu bỏ học, chat, thông báo hoặc thanh toán.

Phase 4 còn phải thực hiện tổng hợp/điều chỉnh/hủy nhu cầu và xếp lớp/ghi danh. **Phase 3 và Phase 4 phải được nghiệm thu đồng bộ trước khi sử dụng tuyển sinh thực tế; demo hiện chỉ dành phát triển/kiểm tra.**

**Kết luận: Phase 3 PASS trong phạm vi bắt buộc, với lỗi fixture hồi quy cũ đã nêu. Dừng tại Phase 3, chưa triển khai Phase 4.**
