# PORORO ENGLISH — PHASE 1: COURSE MANAGEMENT

> Báo cáo dưới đây ghi nhận lần triển khai đầu. Nghiệp vụ lịch–ca của khóa học đã được loại bỏ theo yêu cầu điều chỉnh; kết quả hiện tại xem [báo cáo điều chỉnh Phase 1](PHASE1_SCHEDULE_CORRECTION_REPORT.md).

Ngày thực hiện: **08/12/2026, giờ Việt Nam**. **Kết luận: PASS trên PostgreSQL test cách ly và giao diện QA.** Không triển khai lên demo. [Tổng hợp kiểm chứng](evidence/phase1-verification.json).

## A. Implementation Summary

Đã bổ sung mã khóa học, sĩ số tối thiểu/tối đa mặc định và các tổ hợp lịch–ca vào Backend và màn quản lý khóa học của Admin. UUID, trạng thái active/inactive, soft-delete và lịch sử liên quan được giữ nguyên.

Mã được bỏ toàn bộ khoảng trắng và chuyển thành chữ hoa, dài 1–50 ký tự, nhận A–Z, 0–9, dấu gạch ngang và gạch dưới. Mã phải duy nhất, kể cả với khóa đã soft-delete. Khóa tạo mới bắt buộc có mã và sĩ số mặc định hợp lệ.

Theo xác nhận của chủ dự án trong phiên làm việc, **được bỏ trống tổ hợp lịch–ca**. Khóa mới chưa chọn tổ hợp lưu `[]`; bỏ trường khi POST cũng nhận `[]`. Khóa legacy giữ `null` để phân biệt chưa có cấu hình. Không tự suy diễn mã, sĩ số hoặc lịch–ca cho dữ liệu cũ.

Không xử lý các xung đột seed từ Phase 0 theo quyết định mới của chủ dự án. Không phát triển chuyển đổi dữ liệu, seed mới hoặc Phase 2.

## B. Changed Files

| File | Thay đổi và mục đích |
|---|---|
| [backend/app/models/course.py](../../backend/app/models/course.py) | Bốn cột nullable, unique index cho mã và CHECK cho cấu hình |
| [backend/app/schemas/course.py](../../backend/app/schemas/course.py) | Schema tổ hợp, chuẩn hóa mã, validation tạo mới/cập nhật, response legacy nullable |
| [backend/app/schemas/english_class.py](../../backend/app/schemas/english_class.py) | Đặt tên alias `StudyPattern`/`ShiftCode` cho các Literal hiện có để schema khóa học tái sử dụng; giá trị và validation lớp không đổi |
| [backend/app/api/courses.py](../../backend/app/api/courses.py) | Tìm theo mã, xử lý mã trùng bằng transaction chung, giữ cấu hình khi PUT bỏ trường, kiểm sĩ số sau khi gộp với giá trị đang lưu |
| [migration e62a9c47d105](../../backend/alembic/versions/e62a9c47d105_course_configuration.py) | Bổ sung schema, không backfill; chặn downgrade làm mất cấu hình |
| [backend/tests/test_courses.py](../../backend/tests/test_courses.py) | Thêm migration và dữ liệu cấu hình vào fixture chung, mã fixture duy nhất; bổ sung 11 phương thức kiểm Phase 1 |
| [frontend/src/features/admin/course-ui.tsx](../../frontend/src/features/admin/course-ui.tsx) | Type, form, validation tiếng Việt, nhóm cấu hình, checkbox và chi tiết legacy/mới |
| [frontend/src/features/admin/course-manager.tsx](../../frontend/src/features/admin/course-manager.tsx) | Hiển thị mã trên danh sách; tìm theo mã, tên hoặc chương trình |
| [phase1_server.py](checks/phase1_server.py) | Fixture tối thiểu gồm 4 role và 1 khóa legacy; chạy migration thật bằng harness QA cách ly hiện có |
| [phase1.cjs](checks/phase1.cjs) | Chín ca trình duyệt cho form, legacy, validation, trạng thái và responsive |
| Báo cáo này và `evidence/phase1-*` | Log pytest/JUnit, sổ trình duyệt, ảnh, phạm vi diff và kết quả kiểm tra |

Đối chiếu manifest Phase 0 ghi nhận chỉ **7 file có sẵn** được sửa, đúng các file ứng dụng/test trong bảng trên; không xóa file có sẵn. Danh sách file mới và checksum các file sửa được ghi trong [phase1-scope.json](evidence/phase1-scope.json). Không revert thay đổi có sẵn, không commit/push và không cài dependency.

## C. Database Changes

Alembic head đã được kiểm tra từ source trước khi tạo migration: **`c741e8d923af`**. Head mới duy nhất: **`e62a9c47d105`**, nối trực tiếp sau head cũ; đã chạy `alembic heads` để xác nhận, không dùng lệnh upgrade mặc định trỏ vào demo.

| Cột mới trên `courses` | Kiểu | Legacy | Yêu cầu API tạo mới |
|---|---|---|---|
| `code` | VARCHAR(50) | SQL NULL | Bắt buộc; chuẩn hóa, đúng định dạng, không trùng |
| `default_min_students` | INTEGER | SQL NULL | Số nguyên dương, tối đa 2.147.483.647 |
| `default_max_students` | INTEGER | SQL NULL | Số nguyên dương, không nhỏ hơn tối thiểu |
| `schedule_options` | JSON | SQL NULL | Danh sách 0–4 tổ hợp; mặc định ở API là `[]` |

Migration không có server default và không cập nhật dòng cũ. Không thêm bảng hoặc thay khóa ngoại/UUID. Mỗi tổ hợp là một object, ví dụ `{"study_pattern":"246","shift_code":"evening_1"}`; không thêm trạng thái tuyển sinh, hạn mức nhu cầu hoặc module ca học.

`uq_courses_code` đảm bảo duy nhất và xử lý cả trường hợp ghi đồng thời. `ck_courses_code` kiểm định dạng chuẩn hóa; `ck_courses_default_capacity` yêu cầu hai sĩ số cùng null hoặc cùng hợp lệ; `ck_courses_schedule_options` trên PostgreSQL kiểm danh sách, các tổ hợp được phép, số lượng và không trùng. Cấu hình JSON được thay nguyên danh sách khi cập nhật.

Migration có nhánh tương thích fixture SQLite hiện có; CHECK JSON và định dạng đầy đủ được kiểm chứng trên PostgreSQL, không dùng SQLite để chứng nhận các constraint này. Downgrade từ chối khi bất kỳ cấu hình mới nào còn tồn tại để tránh bỏ mất dữ liệu.

**Đích kiểm thử duy nhất:** PostgreSQL **17.11**, `127.0.0.1:5433/english_center_test`, user `english_test`, container `pororo_test_db`. Đã xác minh ánh xạ cổng, database/user và 0 bảng người dùng trước khi chạy. Pytest tạo schema tên ngẫu nhiên; kiểm trình duyệt dùng schema `pororo_qa_*` riêng. Migration được thực thi bằng Alembic `Operations` trên connection của schema đã xác minh; fixture không thực thi `alembic/env.py` với engine demo. Không tuyên bố đã stamp revision trong database demo hoặc database test công khai.

Sau kiểm thử, schema và credential tạm được dọn; database test còn **0 bảng người dùng, 0 schema QA/test**. Gateway/server QA đã dừng, container test trở lại trạng thái dừng ban đầu.

## D. Backend Changes

Đường dẫn và HTTP method hiện có được giữ nguyên:

- `POST /admin/courses`: thêm các trường cấu hình; thiếu mã/sĩ số hoặc dữ liệu không hợp lệ trả 422, mã trùng trả 409 với thông báo tiếng Việt.
- `PUT /admin/courses/{id}`: nhận các trường mới; trường bị bỏ qua giữ nguyên giá trị hiện có. Không cho gửi `null` để xóa cấu hình; lịch–ca được xóa lựa chọn bằng `[]`. Khi chỉ đổi một sĩ số, Backend đối chiếu với sĩ số còn lại trong database dưới khóa dòng.
- `GET /admin/courses` và `GET /admin/courses/{id}`: thêm bốn trường nullable; khóa legacy vẫn trả 200. Danh sách mở rộng tìm kiếm sang mã, giữ lọc/sắp xếp/phân trang và xử lý wildcard như trước.
- `DELETE /admin/courses/{id}`: giữ soft-delete hiện có; mã của bản ghi lịch sử không được tái sử dụng.

Router vẫn yêu cầu Admin. Consultant, Teacher và Student không được tạo/sửa cấu hình. Tái sử dụng `database_write` cho commit/rollback và chuyển unique violation thành 409; không mở quyền hay sửa xác thực.

Đổi sĩ số mặc định chỉ cập nhật `courses`; không cập nhật `english_classes`. Các tổ hợp hợp lệ tiếp tục là `246`/`357` × `evening_1`/`evening_2`; không sửa giờ ca hay validation lập lịch hiện có.

## E. Frontend Changes

Giữ màn hình, route, layout, typography, màu sắc và các component `Modal`, `FormField`, `Input`, `Button`, bảng, menu và thông báo hiện có. Không thêm sidebar hoặc route.

Form thêm/sửa chia thành “Thông tin khóa học” và “Cấu hình đào tạo”. Phần cấu hình có mã, hai sĩ số và bốn checkbox, dùng lại `patternLabels`, `shiftLabels`, `StudyPattern`, `ShiftCode` từ giao diện lớp. Được bỏ trống toàn bộ checkbox. Validation hiển thị tiếng Việt và chuyển focus tới trường lỗi; khi lưu, field/nút bị khóa để tránh gửi trùng, khi lỗi giữ bản nháp.

Khóa legacy hiển thị “Chưa cấu hình mã” trong danh sách và “Chưa cấu hình” trong chi tiết. Khi sửa legacy, có thể để trống toàn bộ phần cấu hình để chỉ sửa thông tin chung; không tự đặt mã hoặc sĩ số. Nếu bắt đầu nhập cấu hình mới qua form, mã và cả hai sĩ số phải hợp lệ. Khóa đã có cấu hình được điền sẵn khi sửa.

Đã quan sát render ở **1440×900** và **390×844**. Modal cuộn bên trong, footer giữ nút thao tác; không tràn ngang, nhãn checkbox có vùng chạm ít nhất 44 px và Tab trong nhóm checkbox hoạt động. [Form desktop](evidence/phase1-form-desktop.png) · [Form mobile](evidence/phase1-form-mobile.png) · [Chi tiết](evidence/phase1-details.png) · [Danh sách](evidence/phase1-list.png).

## F. Test Results

**Kết quả mới của Phase 1:** 24 phương thức pytest PASS, 110 subtest PASS, 0 FAIL; 9 ca trình duyệt PASS. Trong 24 phương thức có 13 ca quản lý khóa học hiện có và 11 ca cấu hình mới. Không cộng kết quả lịch sử FIX01/FIX02 vào các con số này. [Log pytest](evidence/phase1-backend.txt) · [JUnit](evidence/phase1-backend.xml) · [Sổ trình duyệt](evidence/phase1-ui.json).

| Test case | Kết quả | Bằng chứng |
|---|---|---|
| 1. Admin tạo khóa hợp lệ, chuẩn hóa mã, đủ bốn tổ hợp | PASS | `test_admin_creates_normalized_code_and_all_four_schedule_options`; P1-UI-04 |
| 2. Chặn mã trùng khi tạo/sửa, kể cả sau soft-delete | PASS | `test_duplicate_codes_conflict_on_create_update_and_after_soft_delete`; P1-UI-06, 409 thật từ Backend test |
| 3. Thiếu mã hoặc sĩ số khi tạo mới | PASS | `test_create_requires_code_and_positive_integer_capacity`; P1-UI-02 |
| 4. Sĩ số 0/âm, boolean, số lẻ, chuỗi số, vượt int32 | PASS | Các subtest trong ca validation Backend; UI chặn 0/âm |
| 5. Min lớn hơn max, kể cả PUT một sĩ số | PASS | Ca validation và `test_old_update_preserves_configuration_and_partial_capacity_uses_current_value` |
| 6. Tổ hợp sai/trùng/thừa trường/quá bốn | PASS | `test_invalid_duplicate_and_extra_schedule_options_are_rejected`; constraint PostgreSQL được kiểm bằng ghi SQL/ORM trực tiếp |
| 6b. Bỏ trống hoặc không gửi danh sách tổ hợp | PASS | `test_empty_or_omitted_schedule_options_are_allowed`; P1-UI-03 lưu `[]` |
| 7. Admin cập nhật và form điền sẵn | PASS | `test_update_configuration_preserves_existing_class`; P1-UI-05 |
| 8. Đổi sĩ số khóa không đổi lớp hiện có | PASS | So toàn bộ dòng lớp trước/sau trong test cập nhật |
| 9. Consultant/Teacher/Student không được ghi | PASS | `test_only_admin_can_create_or_update_configuration`; sáu yêu cầu POST/PUT trả 403 bằng phiên đăng nhập thật |
| 10. Khóa legacy vẫn đọc/sửa thông tin chung được | PASS | `test_legacy_configuration_remains_null_and_old_updates_still_work`; P1-UI-01 giữ cả bốn trường null |
| 11. Migration PostgreSQL giữ dữ liệu legacy và chặn downgrade mất cấu hình | PASS | `test_postgres_migration_preserves_legacy_and_prevents_lossy_downgrade`; kiểm nullable/default/UUID và nội dung dòng |
| Constraint database độc lập validation API | PASS | `test_postgres_constraints_reject_invalid_direct_writes` |
| Lỗi validation và focus | PASS | P1-UI-02, 0 POST khi form sai, lỗi tiếng Việt |
| Loading/error/success và giữ nháp | PASS | P1-UI-03, 06, 07, 08; GET/PUT thật được giữ phản hồi để quan sát loading; chỉ lỗi mạng được giả lập chủ động |
| Responsive và bàn phím trong modal | PASS | P1-UI-09; kiểm geometry và focus, có ảnh mobile |
| Typecheck | PASS | `tsc --noEmit --incremental false`, exit 0 |
| Lint | PASS | `eslint src`, exit 0 |
| Cú pháp Python/JS, diff whitespace và Alembic head | PASS | AST 7 file Python; `node --check`; `git diff --check`; `alembic heads` |
| Full regression, production build, API trên demo, nâng cấp demo/restore Phase 0 | NOT RUN | Ngoài phạm vi hoặc bị giới hạn rõ trong yêu cầu |

Backend dùng nguyên `SessionAuthFixture` của FIX02 để đăng nhập thật; không tự ký access token thay phiên. Trình duyệt cũng đăng nhập thật vào Backend QA. Các phản hồi ghi/đọc được kiểm fingerprint schema QA. Thành công nghiệp vụ dùng Backend và PostgreSQL thật, không tạo response thành công giả.

## G. Regression and Safety

- Không kết nối ghi hoặc chạy migration vào demo, production hay database restore Phase 0. Các guard pytest/QA chỉ chấp nhận PostgreSQL test ở 5433; không thay cấu hình ứng dụng sang đích khác.
- Không reset/seed/chỉnh sửa dữ liệu demo, không xử lý xung đột seed cũ, không tạo bộ seed mới. Fixture tổng hợp tối thiểu chỉ tồn tại trong schema test rồi được dọn.
- Không đổi UUID hoặc dữ liệu lịch sử. Test migration so dữ liệu trước/sau, giữ null của cấu hình chưa có; test cập nhật so nguyên dòng lớp.
- Các file xác thực và FIX01/FIX02 được đối chiếu checksum với manifest Phase 0 và giữ nguyên. Không sửa báo cáo/evidence lịch sử hoặc `backend/tests/auth_fixture.py`. [Bằng chứng phạm vi](evidence/phase1-scope.json).
- Fixture khóa học chung chỉ được cập nhật cho contract Phase 1 và migration mới; không sửa thứ tự khai giảng, API phòng cũ hoặc FIX03 để làm toàn bộ suite PASS. Các script QA lịch sử khác chưa được chạy lại hay chuyển đổi hàng loạt sang form/contract mới.
- Không thay đổi quyền tạo lớp, đăng ký lớp, ghi danh, bảo lưu, hủy lớp, phân công, khai giảng, lịch/phòng, điểm danh, kết quả và hoàn thành lớp. Alias lịch–ca giữ nguyên Literal cũ.
- Không triển khai Phase 2, không sinh mã lớp, không sửa FIX03–FIX09, không cài dependency, không commit/push.

## H. Issues and Limitations

**Điều kiện triển khai:** demo chưa được áp dụng revision `e62a9c47d105` theo đúng yêu cầu. Mã Backend mới cần schema mới trước khi dùng với demo; không xem kết quả QA là xác nhận ứng dụng mới hoạt động trên schema demo cũ. Việc nâng cấp demo cần một yêu cầu triển khai riêng; Phase 1 không tự thực hiện.

Chưa chạy full regression, production build hoặc nghiệm thu lại trọn bộ FIX01/FIX02. Việc bảo toàn FIX được xác nhận bằng phạm vi source và các luồng đăng nhập thật đã chạy trong Phase 1, không gán lại PASS mới cho toàn bộ QA cũ. Các script QA cũ dùng payload tạo khóa học thiếu cấu hình mới hoặc form cũ sẽ cần điều chỉnh khi được chọn chạy lại; không mở rộng đợt này sang FIX03/test debt.

Chưa kiểm trình duyệt khác Chrome, thiết bị vật lý hoặc screen reader. Kiểm responsive và bàn phím chỉ bao phủ modal khóa học, không bao gồm backlog focus/sidebar cũ. Không có blocker trong phạm vi PostgreSQL test và các ca đã thực thi.

## I. Phase 1 Acceptance

**PASS trong môi trường test cách ly.** Đã hoàn thành cấu hình khóa học ở Backend/Frontend, migration tương thích legacy và các kiểm thử bắt buộc; phương án cho phép không chọn lịch–ca đã được thực hiện theo xác nhận của chủ dự án.

Đã dọn môi trường QA, bảo toàn demo và bản restore Phase 0. Bàn giao tại đây để chủ dự án kiểm tra và nghiệm thu; không tự nâng cấp demo hoặc chuyển sang Phase 2.
