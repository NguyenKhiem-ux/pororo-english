# PORORO ENGLISH — PHASE 2: CLASS MANAGEMENT

**09/12/2026 — PASS theo các tiêu chí bắt buộc Phase 2.** Nhóm kiểm thử liên quan có **57 PASS, 1 FAIL đã tồn tại từ FIX02**; không tuyên bố toàn bộ nhóm hồi quy đã xanh. Cả **17 test Phase 2 mới** và **7 ca giao diện** đều đạt. Không triển khai Phase 3.

## Tổng kết triển khai

Tái sử dụng `EnglishClass.name` làm mã lớp; không tạo thêm cột mã trùng chức năng. Backend tự sinh mã dạng `TOEIC-246-C1-12/26-01` khi lưu, dùng tháng/năm tạo theo `Asia/Ho_Chi_Minh`; UUID vẫn là định danh của mọi endpoint. Mã có dấu `/` chỉ dùng để hiển thị/tìm kiếm, không dùng làm path parameter.

Lớp mới nhận sĩ số mặc định từ khóa học trên Backend, trạng thái pending và có thể có 0 học viên. Khóa học cần active, chưa xóa và có đủ mã/sĩ số mặc định. Thiếu cấu hình trả 409 tiếng Việt, yêu cầu Admin bổ sung; không tự đặt cấu hình cho khóa legacy.

Admin và Consultant tạo được lớp. Consultant chỉ có thêm quyền tạo và đọc danh mục tối thiểu cần cho form; không được chỉnh sĩ số, phân công, sửa/xóa lớp hoặc khai giảng. Khóa học, tên/mã lớp, lịch và ca được cố định ngay từ lúc tạo, kể cả lớp pending và lớp legacy.

## File thay đổi

| File | Mục đích |
|---|---|
| [models/english_class.py](../../backend/app/models/english_class.py) | Unique index tên/mã; model bộ đếm theo khóa/lịch/ca/tháng |
| [models/__init__.py](../../backend/app/models/__init__.py) | Đăng ký model bộ đếm vào metadata hiện có |
| [schemas/english_class.py](../../backend/app/schemas/english_class.py) | Tách input tạo lớp khỏi input sửa; schema tối thiểu cho lựa chọn khóa học |
| [api/classes.py](../../backend/app/api/classes.py) | Sinh mã, kế thừa sĩ số dưới khóa dòng; cố định danh tính lớp; router tạo lớp cho nhân viên |
| [app/main.py](../../backend/app/main.py) | Gắn router `/staff/classes` |
| [Migration a91d6e3f720b](../../backend/alembic/versions/a91d6e3f720b_class_codes.py) | Unique index và bảng bộ đếm; giữ dữ liệu legacy |
| [test_class_management_phase2.py](../../backend/tests/test_class_management_phase2.py) | 17 test Phase 2, gồm đồng thời, rollback, migration và phân quyền |
| [test_classes.py](../../backend/tests/test_classes.py) | Cập nhật contract tạo lớp và kỳ vọng cố định mã/khóa/lịch/ca trong test quản lý lớp |
| [test_courses.py](../../backend/tests/test_courses.py) | Thêm revision vào chuỗi fixture; dọn bộ đếm trong schema test trước khi dọn khóa |
| [admin/class-ui.tsx](../../frontend/src/features/admin/class-ui.tsx) | Form chung, mã tự sinh, sĩ số kế thừa, khóa trường khi sửa và nút tạo dùng cho Consultant |
| [admin/class-manager.tsx](../../frontend/src/features/admin/class-manager.tsx) | Dùng input mới, hiển thị và tìm mã/tên lớp |
| [consultant/consultant-views.tsx](../../frontend/src/features/consultant/consultant-views.tsx) | Nút tạo và tải lại danh sách hiện có, dùng form chung |
| [phase2_server.py](checks/phase2_server.py), [phase2.cjs](checks/phase2.cjs) | Fixture tối thiểu qua migration thật và ca trình duyệt cách ly |
| Báo cáo này, `evidence/phase2-*` | Bằng chứng test, ảnh, đối chiếu phạm vi và dữ liệu |

Không đổi tên/xóa file có sẵn, không cài dependency, không commit/push hoặc revert thay đổi trước nhiệm vụ. [Đối chiếu phạm vi và file được bảo toàn](evidence/phase2-scope.json).

## Backend, API và phân quyền

| API | Vai trò | Contract/hành vi |
|---|---|---|
| `POST /admin/classes` | Admin | Giữ đường dẫn; input mới bên dưới; trả 201 |
| `POST /staff/classes` | Admin, Consultant | Dùng cùng handler, validation và transaction tạo lớp; trả 201 |
| `GET /staff/classes/course-options` | Admin, Consultant | Phân trang limit/offset; chỉ trả khóa active chưa xóa với id/name/code/default_min_students/default_max_students/status |
| `GET /admin/classes`, `GET /admin/classes/{UUID}` | Admin | Giữ response và tìm kiếm trên `name`; hiển thị mã mới hoặc tên legacy |
| `PUT /admin/classes/{UUID}` | Admin | Giữ input sửa hiện có; đổi khóa, name, lịch hoặc ca bị từ chối 409 ở mọi trạng thái có thể sửa |
| Các API quản trị khác | Quyền cũ | Không cấp thêm cho Consultant |

Input tạo mới chỉ có `course_id`, `study_pattern`, `shift_code`, cặp ngày dự kiến tùy chọn và `status=pending` nếu gửi. Không nhận `name`, `min_students`, `max_students` do client tự đặt; các trường thừa hoặc trạng thái khác pending trả 422. Admin điều chỉnh sĩ số bằng form/API sửa sau khi tạo, theo validation sức chứa và ghi danh hiện có.

Mỗi lượt tạo khóa dòng `courses` trước khi đọc cấu hình và cấp số, nên cập nhật cấu hình khóa và nhiều nhân viên tạo lớp cùng khóa được tuần tự hóa. Bộ đếm có khóa ghép `(course_id, study_pattern, shift_code, creation_month)` và giá trị tăng trong cùng transaction với lớp. Unique index là chốt cuối chống trùng. Lỗi commit rollback cả lớp và số vừa cấp; không lộ SQL nội bộ.

Bộ đếm được giữ khi xóa lớp, tránh dùng lại số đã cấp. Đổi mã khóa chỉ ảnh hưởng tiền tố của lớp tạo sau; nhóm cấp số vẫn dựa trên UUID khóa. Nếu mã dự kiến đã bị một tên legacy chiếm, Backend giữ nguyên tên đó và chọn số tiếp theo. Dãy dùng tối thiểu hai chữ số và không bị giới hạn ở 99. `name` hiện có dài 150 ký tự đáp ứng mã khóa 50 ký tự cùng phần lịch/ca/tháng/số thứ tự; đã kiểm mã khóa dài 50 và số 100.

Quy tắc khai giảng, bắt đầu tuần kế tiếp, ngày dự kiến, phân công và các kiểm tra phòng/ghi danh khi Admin chỉnh sĩ số giữ nguyên. Tạo lớp không tạo buổi học, phân công hoặc Enrollment.

## Frontend

Form tạo của Admin và Consultant dùng chung component hiện có. Bỏ nhập tên/mã thủ công; hiển thị hướng dẫn mã sẽ sinh lúc lưu. Khi chọn khóa, hai ô sĩ số điền từ cấu hình và read-only lúc tạo. Giữ hai lịch, hai ca, ngày dự kiến và trạng thái chờ mở. Không gọi API để lấy trước sequence.

Form sửa hiển thị mã read-only, khóa/lịch/ca disabled ngay cả khi pending; Admin vẫn sửa sĩ số và các ngày còn được phép. Danh sách Admin giữ thanh sĩ số, số buổi, trạng thái, bộ lọc, phân trang và menu hiện có; tìm mã chứa `/` bằng query string. Consultant dùng nút “Thêm lớp học” tại danh sách lớp sẵn có, thành công tải lại danh sách và thông báo mã đã tạo. Không thêm route/sidebar hoặc sao chép màn hình quản lý.

Ảnh thực từ PostgreSQL QA, đã quan sát ở 1440×900 và 390×844:

- [Danh sách Admin](evidence/phase2-admin-list.png), [form tạo Admin](evidence/phase2-admin-create.png), [form sửa khóa trường](evidence/phase2-admin-edit.png).
- [Danh sách Consultant](evidence/phase2-consultant-list.png), [form tạo Consultant](evidence/phase2-consultant-create.png), [form mobile](evidence/phase2-mobile-create.png).

Không thay thiết kế hệ thống, typography, màu sắc hoặc các luồng Student. Bộ lọc khóa Consultant còn backlog FIX05 được giữ nguyên; quyền đọc tối thiểu mới chỉ dùng cho form tạo.

## Database và đồng bộ demo

Head source và revision demo thực tế trước thay đổi: **`f3a8b6d204ce`**. Migration mới **`a91d6e3f720b`** nối trực tiếp từ revision đó. Mọi migration cũ giữ nguyên checksum.

Schema mới gồm unique index `uq_classes_name` trên `english_classes.name` và bảng `class_code_counters` có bốn khóa nhóm, `last_value BIGINT`, FK về Course cùng CHECK số dương/lịch/ca hợp lệ. Bảng này cần thiết vì lớp pending có thể bị xóa vật lý theo nghiệp vụ cũ nhưng sequence đã cấp phải được bảo toàn. Không thêm module sinh mã hoặc cột tên/mã thứ hai.

Migration kiểm tên legacy trùng dưới khóa bảng; nếu trùng thì dừng và báo lỗi, không tự sửa tên. Không có data backfill hoặc thay đổi UUID. Downgrade bị chặn khi đã có số được cấp, tránh mất trạng thái sequence.

Đã kiểm migration trên PostgreSQL test `127.0.0.1:5433/english_center_test` bằng schema mới, gồm kiểm giữ nguyên legacy, chặn dữ liệu tên trùng và chặn downgrade mất bộ đếm.

**Demo local đã đồng bộ thành công:** xác minh `127.0.0.1:5434/english_center_demo`, user `english_demo`, PostgreSQL 17.11; 0 nhóm tên legacy trùng. Dump mới trước migration nằm ngoài repository tại:

`C:\Users\admin\Documents\english-center-ai-backups\phase2_class_codes_20261209_161057_d1a092\english_center_demo_before_phase2.dump`

| Kiểm tra demo | Kết quả |
|---|---|
| Backup trước migration | 89.150 byte; TOC và toàn bộ payload đọc thành công |
| SHA-256 | `8167e4516dea9a107defd71b6a3d2d1b05a8c08b53495153925d0243c00b76d5` |
| Upgrade | Đích chính xác `a91d6e3f720b`, exit 0; revision sau trùng head mới |
| 8 lớp legacy | Tên, UUID, số dòng và toàn bộ dữ liệu giữ nguyên fingerprint |
| Các bảng nguồn ban đầu | Đối chiếu 16 bảng; chỉ `alembic_version` đổi ở lần kiểm sau upgrade |
| Bảng counter mới | 0 dòng; không suy diễn/bổ sung bộ đếm từ seed cũ |
| Unique index | Tồn tại, unique và valid |

`before.json`, `after.json`, `backup.json`, `verification.json` và `migration.log` trong cùng thư mục backup lưu bằng chứng. Không dùng database restore Phase 0 làm test hoặc đích migration, không tác động production, không reset/seed demo. Các khóa demo chưa có đủ mã/sĩ số vẫn cần Admin bổ sung trước khi tạo lớp; không tự backfill.

## Kết quả kiểm thử

PostgreSQL test được xác minh database/user/cổng và trống trước khi chạy. Test dùng schema ngẫu nhiên, đăng nhập thật qua helper FIX02. Giao diện QA dùng gateway tới Backend test, kiểm fingerprint schema trên các request. Không dùng response thành công giả cho ca nghiệp vụ.

| Tiêu chí bắt buộc | Kết quả và bằng chứng |
|---|---|
| 1–3. Admin/Consultant tạo; Teacher/Student bị từ chối | PASS; test quyền và P2-UI-01/02 |
| 4–5. Định dạng và tăng số theo nhóm | PASS; nhóm khóa/lịch/ca/tháng độc lập, biên UTC→Việt Nam sang tháng/năm mới, số 100 |
| 6. Tạo đồng thời | PASS; 4 request Admin/Consultant thực trên PostgreSQL trả 201 với số 01–04 duy nhất |
| 7–8. Sĩ số từ Backend và 0 học viên | PASS; không nhận sĩ số client tự đặt; lớp pending có active_students=0 |
| 9. Chặn khai giảng thiếu điều kiện | PASS; 409 khi 0 học viên/chưa giáo viên; đủ điều kiện vẫn khai giảng theo tuần kế tiếp |
| 10. Cố định khóa/mã/lịch/ca | PASS; Backend 409 và các field read-only/disabled trên UI, kể cả lớp pending/legacy |
| 11. Admin chỉnh sĩ số | PASS; kiểm min/max, không thấp hơn số ghi danh active; P2-UI-03 |
| 12. Consultant không có quyền Admin | PASS; không sửa/xóa/khai giảng hoặc phân công/quản lý khóa; P2-UI-02 |
| 13. Khóa inactive/deleted/thiếu cấu hình | PASS; API chặn, form legacy báo cần Admin bổ sung; P2-UI-05 |
| 14. Đổi cấu hình khóa không đổi lớp cũ | PASS; giữ mã/sĩ số lớp; lớp sau lấy cấu hình mới, sequence vẫn tăng |
| 15. Legacy vẫn đọc/hiển thị | PASS; giữ tên, tìm kiếm được, không đổi mã; P2-UI-06 |
| 16. Form và quyền trên Admin/Consultant | PASS; 7/7 ca trình duyệt, có ảnh desktop/mobile và kiểm Tab/overflow |
| Commit lỗi/rollback | PASS; cả lớp và counter rollback; lần tạo sau vẫn nhận 01 |
| Migration bảo toàn và constraint | PASS; tên trùng bị chặn; duplicate code DB bị từ chối; counter có dữ liệu thì không downgrade |
| Typecheck/lint/cú pháp | PASS; `tsc --noEmit --incremental false`, `eslint src`, Python AST, JS syntax, Alembic head |

Số liệu thực thi:

- **PostgreSQL:** 17/17 test Phase 2 mới PASS. Toàn nhóm gồm test lớp hiện có, Phase 2 và khóa học có **57 PASS, 1 FAIL, 155 subtest PASS**. [Log](evidence/phase2-backend.txt) · [JUnit](evidence/phase2-backend.xml).
- **Trình duyệt:** **7 PASS** trên Chrome 158. [Sổ ca](evidence/phase2-ui.json).
- **SQLite liên quan:** **36 PASS, 5 SKIP, 117 subtest PASS**; năm ca dành riêng PostgreSQL đã chạy ở lượt PostgreSQL. Sáu warning reflection index biểu thức ở fixture SQLite; không có lỗi. [Log](evidence/phase2-sqlite.txt) · [JUnit](evidence/phase2-sqlite.xml).

**Ca hồi quy còn FAIL:** `test_classes.ClassTests.test_status_transitions_and_completed_immutable` dừng tại `prepare_one_confirmed_session`: fixture cố lập buổi lịch sử trước ngày bắt đầu giảng dạy đã chốt, nhận 409 thay vì 201. [Bằng chứng FIX02](evidence/fix02-suite.json) đã ghi chính phương thức này FAIL thuộc nhóm `START_DATE`, signal `409 != 201`. Không sửa fixture lịch hoặc rule giảng dạy để né lỗi; đây là test debt FIX03 đang tạm hoãn. Những assertion sau bước chuẩn bị lỗi chưa được thực thi.

Đã dọn server/gateway/schema/credential QA; database test còn 0 bảng người dùng và 0 schema QA/test; container test về trạng thái dừng ban đầu. Demo và container chính tiếp tục healthy. [Tổng hợp kiểm chứng](evidence/phase2-verification.json).

## Giới hạn và kết luận

**Phase 2 PASS trong phạm vi các tiêu chí bắt buộc, với một ca hồi quy cũ còn FAIL như đã nêu.** Không tuyên bố toàn bộ test suite PASS. Chưa chạy full regression, production build, tải đồng thời quy mô lớn hoặc thao tác tạo/sửa bằng tài khoản thật trên demo trong đợt này; chức năng được kiểm trên PostgreSQL QA, schema/dữ liệu được đối chiếu trên demo.

Contract POST tạo lớp thay đổi theo nghiệp vụ được giao; client/script cũ gửi tên hoặc sĩ số thủ công phải chuyển sang input mới. Không chỉnh hàng loạt fixture/script QA ngoài nhóm quản lý lớp chỉ để full regression xanh. API đọc và UUID của lớp legacy giữ nguyên.

Không phát triển đăng ký khóa học, nhu cầu tuyển sinh, xếp lớp, ghi danh, bảo lưu, hủy lớp hoặc seed mới. Không sửa backlog FIX03–FIX09, không thêm lại `Course.schedule_options`. FIX01, FIX02 và mã nghiệp vụ Phase 1 được bảo toàn theo đối chiếu source; không nhận kết quả QA lịch sử làm kiểm thử mới. Dừng tại Phase 2 để chủ dự án nghiệm thu.
