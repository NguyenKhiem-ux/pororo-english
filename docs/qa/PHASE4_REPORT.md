# Phase 4 — Quản lý nhu cầu và xếp lớp

Ngày kiểm chứng: **09/12/2026**, múi giờ Việt Nam.

**Kết luận: PASS theo các tiêu chí bắt buộc Phase 4.** Có 20 test Phase 4, 20 test hồi quy đăng ký Phase 3 và 9 ca trình duyệt. Nhóm hồi quy liên quan toàn đợt có **97 PASS, 1 FAIL cũ, 155 subtest PASS**; không tuyên bố toàn bộ hồi quy đã xanh. Đã backup và nâng demo từ `b52e7a9c301d` lên **`c63f8b2a410e`**, giữ nguyên cả 2 nhu cầu chủ dự án tạo ở Phase 3. Dừng sau Phase 4, chưa triển khai Phase 5.

## Tổng kết triển khai

Mở rộng màn hình Ghi danh và API staff hiện có cho cả Admin/Consultant: tổng hợp nhu cầu chờ theo khóa/lịch/ca, chọn một hoặc nhiều học viên cùng nhóm, chọn/tạo lớp phù hợp rồi xác nhận ghi danh. Có điều chỉnh nguyện vọng sau trao đổi, hủy theo thỏa thuận và từ chối có lý do. Không thêm sidebar, module hay route Frontend riêng.

Tạo lớp và ghi danh là hai thao tác riêng. Lớp mới vẫn `pending`, 0 học viên cho đến khi xác nhận xếp lớp; không cần đủ sĩ số tối thiểu, giáo viên hoặc phòng để ghi danh. Student thấy lớp được xếp và **Chờ khai giảng** ngay, không cần xác nhận lại. Khai giảng, phân công, lập lịch và phân phòng tiếp tục dùng nghiệp vụ có sẵn.

## File thay đổi

| File | Nội dung |
|---|---|
| [registration_request.py](../../backend/app/models/registration_request.py) | Trạng thái cancelled, action lịch sử mới, bốn giá trị nguyện vọng trước/sau, CHECK và thông tin liên hệ |
| [registration.py](../../backend/app/schemas/registration.py) | Input xếp lớp/điều chỉnh/hủy, output tổng hợp, lịch sử và trạng thái lớp cho Student |
| [registration_common.py](../../backend/app/api/registration_common.py) | Dùng chung điều kiện một khóa học cho một hoặc nhiều Student; ghi history giá trị trước/sau |
| [registration_reviews.py](../../backend/app/api/registration_reviews.py) | Tổng hợp, bộ lọc, batch assignment, khóa/validation, điều chỉnh/hủy/từ chối nhu cầu |
| [student_registrations.py](../../backend/app/api/student_registrations.py) | Lọc lớp phù hợp, đọc cancelled/history/trạng thái lớp; không mở lại API ghi lớp cũ |
| [Migration c63f8b2a410e](../../backend/alembic/versions/c63f8b2a410e_demand_assignment_history.py) | Mở rộng CHECK và thêm bốn cột nullable trong history; không sửa migration cũ |
| [test_courses.py](../../backend/tests/test_courses.py) | Thêm revision mới vào fixture migration chung |
| [test_course_registration_phase3.py](../../backend/tests/test_course_registration_phase3.py) | Cập nhật đúng một kỳ vọng: từ chối nhu cầu mới thiếu lý do trả 422; duyệt lớp cũ vẫn 409 |
| [test_demand_management_phase4.py](../../backend/tests/test_demand_management_phase4.py) | 20 test mới, gồm đồng thời, rollback và tích hợp Phase 1–4 |
| [admin-enrollment-manager.tsx](../../frontend/src/features/registration/admin-enrollment-manager.tsx) | Hai tab giữ nguyên; đổi nhãn Nhu cầu đăng ký, cập nhật lớp sau tạo |
| [admin-registration-requests.tsx](../../frontend/src/features/registration/admin-registration-requests.tsx) | Tổng hợp, bốn nhóm theo khóa, bộ lọc, checkbox nhiều trang, bảng và các thao tác |
| [demand-assignment-dialog.tsx](../../frontend/src/features/registration/demand-assignment-dialog.tsx) | Xếp từng người/batch, sức chứa/dự kiến, bỏ chọn, tải lại lớp và dùng form tạo lớp hiện có |
| [demand-action-dialog.tsx](../../frontend/src/features/registration/demand-action-dialog.tsx) | Điều chỉnh/hủy/từ chối, lý do và xác nhận đã trao đổi |
| [registration-request-dialog.tsx](../../frontend/src/features/registration/registration-request-dialog.tsx) | Đọc history mới với giá trị trước/sau; tra cứu cả legacy |
| [registration-types.ts](../../frontend/src/features/registration/registration-types.ts) | Type thông tin liên hệ/lịch sử, nhãn cancelled |
| [class-ui.tsx](../../frontend/src/features/admin/class-ui.tsx) | Form Phase 2 nhận prefill khóa/lịch/ca và kế thừa sĩ số; giữ hành vi khi không có prefill |
| [action-menu.tsx](../../frontend/src/components/ui/action-menu.tsx) | Menu của bảng rộng chỉ đóng khi anchor thực sự di chuyển; bỏ qua sự kiện cuộn đến muộn sau khi nút đã ổn định |
| [student-registration.tsx](../../frontend/src/features/student/student-registration.tsx) | Hiển thị cancelled, lịch sử điều chỉnh và Chờ khai giảng sau ghi danh |
| [phase4_server.py](checks/phase4_server.py), [phase4.cjs](checks/phase4.cjs) | QA schema tạm trên PostgreSQL test và 9 ca UI có ảnh |
| [phase4_demo_migration.py](checks/phase4_demo_migration.py) | Gate kiểm thử, backup demo và đối chiếu trước/sau migration |

Đây là các thay đổi của Phase 4 đối chiếu với fingerprint source trước khi sửa, không quy các thay đổi có sẵn trong workspace vào đợt này. Root/Backend không có Git; Frontend có các thay đổi từ các phase trước. Không commit, push hoặc revert. [Danh sách source](evidence/phase4-source-changes.json).

## Database và migration

Migration mới **`c63f8b2a410e`**, kế tiếp `b52e7a9c301d`:

- Thêm `cancelled` vào CHECK trạng thái RegistrationRequest và `to_status` history, phân biệt với `rejected`.
- Thêm action `assign`, `adjust_preferences`, `cancel` vào history.
- Thêm bốn cột VARCHAR(20) nullable, không default: `old_study_pattern`, `new_study_pattern`, `old_shift_code`, `new_shift_code`.
- CHECK yêu cầu action điều chỉnh có đủ lịch/ca trước/sau hợp lệ; các action khác giữ bốn trường này `NULL`.
- Không UPDATE/backfill hồ sơ cũ. Downgrade từ chối nếu đã có trạng thái/history Phase 4 để tránh mất dữ liệu.

Giữ nguyên UUID, FK, lịch sử và mọi constraint Enrollment, gồm **`UNIQUE(request_id)`** và partial unique `(student_id, class_id)` cho Enrollment active. Mỗi yêu cầu chỉ được xếp lớp một lần trong Phase 4; phù hợp với constraint hiện tại. Khi triển khai quay lại chờ/xếp lớp lại, hủy lớp hoặc bảo lưu ở Phase 5–6, phải rà soát `UNIQUE(request_id)` vì mỗi lượt xếp phải tạo Enrollment mới; không sửa đè lịch sử để né constraint.

Không thêm `Course.schedule_options`, không đổi enum lịch–ca hoặc trạng thái lớp. Model lớp hiện chỉ có pending/ongoing/completed, không có trạng thái hủy hay xóa mềm; lớp đã xóa vật lý không tìm thấy, lớp khác pending không được chọn. Chưa triển khai hủy lớp Phase 5.

## Backend, API và quyền

Các route xử lý dưới đây đều dùng session và `require_roles("admin", "consultant")` hiện có. Student/Teacher bị từ chối 403; không mở quyền chỉnh sĩ số, phân công giáo viên, khai giảng hoặc quản lý khóa học cho Consultant.

| Endpoint | Hành vi |
|---|---|
| `GET /staff/registration-requests/demand-summary` | Mới; tổng hợp pending theo khóa/lịch/ca, số lượng, thời gian sớm/muộn, mức đạt min, metadata khóa cho bộ chọn |
| `GET /staff/registration-requests` | Giữ route; thêm course_id/study_pattern/shift_code, tìm thêm điện thoại/mã khóa; giữ tìm kiếm, trạng thái, lớp, Student, sort và phân trang |
| `GET /staff/registration-classes` | Giữ route, thêm lọc khóa/lịch/ca; khi lọc khóa, chỉ trả lớp pending còn chỗ của khóa active/chưa xóa |
| `POST /staff/registration-requests/assign` | Mới; `{class_id, request_ids}` cho cả một người hoặc batch, tối đa 100 yêu cầu/lần, không trùng UUID |
| `PATCH /staff/registration-requests/{id}/preferences` | Mới; đủ lịch/ca hợp lệ, `student_agreed: true`, lý do 1–500 ký tự; extra field như course_id bị từ chối |
| `POST /staff/registration-requests/{id}/cancel` | Mới; lý do và xác nhận học viên đồng ý; chỉ nhu cầu đang chờ, chưa từng ghi danh |
| `POST /staff/registration-requests/{id}/reject` | Mở rộng nhu cầu khóa mới: pending/chưa ghi danh, lý do bắt buộc; giữ hành vi tra cứu/xử lý legacy hiện có |
| `GET /staff/registration-requests/{id}`, `/staff/enrollments` | Giữ route; đọc được hồ sơ khóa mới, lớp được xếp và history cũ/mới |
| `POST /staff/classes`, `/admin/classes` | API Phase 2 giữ nguyên để tạo lớp; không gộp vào thao tác ghi danh |
| Student list/summary/detail | Đọc được cancelled, nguyện vọng sau trao đổi, history và lớp được xếp; giữ ownership |

API Student không có đường tự sửa/hủy/chọn lớp. Input class_id cũ cho POST đăng ký bị từ chối 422; GET danh mục lớp Student cũ vẫn 410. API staff `approve` cũ vẫn từ chối hồ sơ `course_id != NULL`, kể cả nếu client cố đưa lớp khác; nhu cầu mới phải qua validator xếp lớp. Luồng đề xuất/xác nhận lớp thay thế cũ tiếp tục 410.

## Tổng hợp nhu cầu

Backend dùng `COUNT`, `MIN`, `MAX`, `GROUP BY` trực tiếp trên toàn bộ nhu cầu khóa học pending/chưa có lớp, lọc theo khóa và tìm kiếm. Tổng và số nhóm đạt min được tính từ tất cả nhóm phù hợp; không lấy số liệu từ trang danh sách hiện tại. Truy vấn đọc không tạo hoặc cập nhật dữ liệu.

Nhóm sắp theo số chờ giảm dần rồi thời gian đăng ký sớm nhất, có khóa phụ ổn định. Danh sách pending mặc định đăng ký trước hiển thị trước. Đây là ưu tiên hiển thị; nhân viên có thể chọn học viên bất kỳ đủ điều kiện.

Khi chọn một khóa, UI giữ thứ tự nhóm Backend trả về và bổ sung các tổ hợp trống phía sau, đủ bốn tổ hợp. So min mặc định nếu có; thiếu min hiển thị chưa cấu hình, không suy diễn. Khóa ngừng hoạt động/xóa vẫn có thể tra cứu nhu cầu lịch sử và nhu cầu còn chờ; không tự hủy khi khóa ngừng hoạt động. Xếp lớp bị chặn tại Backend.

Không tự tạo lớp khi đạt min, không tạo đợt tuyển sinh hoặc giới hạn thời gian chờ. Metadata bộ chọn chỉ lấy các trường cần dùng; không tải toàn bộ hồ sơ nhu cầu vào bộ nhớ để đếm.

## Xếp lớp, sức chứa và đồng thời

Từng người và hàng loạt dùng cùng endpoint/transaction. Trình tự khóa: **Student theo UUID tăng dần → lớp → khóa học → yêu cầu theo UUID tăng dần**; phù hợp thứ tự lớp/khóa của nghiệp vụ khai giảng và khóa Student của Phase 3/duyệt legacy. Điều chỉnh/hủy/từ chối nhu cầu mới cũng khóa Student trước yêu cầu. Dùng lock timeout hiện có.

Backend kiểm tra lại toàn bộ batch trước ghi:

- Mọi yêu cầu tồn tại, pending, là nhu cầu khóa học, chưa gắn lớp và chưa có Enrollment nào.
- Mỗi Student chỉ xuất hiện một lần, tài khoản Student active; không có nhu cầu mở khác hoặc Enrollment active ở lớp pending/ongoing. Enrollment active của lớp completed không chặn.
- Cùng khóa/lịch/ca với lớp được chọn; lớp pending, khóa active/chưa bị xóa.
- Đếm Enrollment active thực tế dưới khóa lớp, đủ chỗ cho toàn bộ số đã chọn; không yêu cầu đạt sĩ số tối thiểu, giáo viên hoặc phòng.

Sau đó tạo Enrollment mới cho từng người, gắn `requested_class_id`, chuyển yêu cầu sang `approved`, lưu người/thời gian và event `assign`. Request, history và toàn bộ Enrollment cùng commit/rollback; sĩ số lấy từ cơ chế đếm Enrollment hiện có. Không có nhánh thành công một phần hoặc tự khai giảng.

Hai nhân viên xử lý cùng yêu cầu hoặc chỗ cuối được bảo vệ bằng row lock, trạng thái vừa đọc lại và constraint unique hiện có. Kiểm thử cho kết quả một 200/một 409; batch chồng lấp không ghi dở dang. Điều kiện thay đổi lúc modal mở cũng được kiểm lại, ví dụ khóa vừa inactive trả 409 và không thêm Enrollment.

## Điều chỉnh, hủy và lịch sử

Điều chỉnh chỉ áp dụng nhu cầu khóa mới đang chờ/chưa từng ghi danh. Giữ UUID, khóa và `created_at`; không tạo yêu cầu mới. Bắt buộc xác nhận nhân viên đã trao đổi và học viên đồng ý, có lý do; ghi bốn giá trị trước/sau cùng actor/thời gian/note. Xác nhận được kiểm tại API, event điều chỉnh/hủy thể hiện thao tác theo thỏa thuận; không tạo quy trình Student xác nhận lần hai.

Hủy nhu cầu dùng `cancelled`, từ chối dùng `rejected`, lưu reviewer/time/reason/history. Các trạng thái này ra khỏi tập yêu cầu mở, nên Student tự được đăng ký khóa khác. Không xóa vật lý hồ sơ. Yêu cầu đã ghi danh không được điều chỉnh/hủy/từ chối bằng các thao tác nhu cầu, không dùng cancel request để hủy Enrollment. Hồ sơ lớp legacy vẫn đọc/xử lý qua luồng cũ và không tự chuyển đổi.

## Giao diện và ảnh

Giữ hai tab **Nhu cầu đăng ký** và **Danh sách ghi danh**, design system Pororo English, màu, typography, bảng, badge, Modal và form lớp hiện có. Bảng nhu cầu có checkbox, STT, học viên/email/điện thoại, khóa, lịch–ca, ngày, trạng thái và thao tác.

Chọn nhiều người cùng nhóm qua nhiều trang; đổi nhóm/bộ lọc tìm kiếm sẽ bỏ lựa chọn cũ. Modal cho bỏ chọn, hiển thị số chọn, lớp, sĩ số hiện tại/chỗ còn lại/dự kiến, tải lại lớp và tạo lớp. Form tạo lớp được điền/khóa đúng nhóm, mã/sĩ số do Backend quyết định. Sau tạo quay lại modal chọn lớp mới; phải xác nhận riêng mới ghi danh.

Có loading, empty, lỗi API/mạng, thành công, validation và ref chống gửi trùng. Khi chưa xác định kết quả do mất kết nối, hướng dẫn kiểm danh sách trước gửi lại. Table cuộn ngang trong vùng bảng; kiểm 390/768/1440 px không tràn toàn trang. Các dialog mới có label, lỗi trường, checkbox xác nhận, Escape và giữ focus theo thao tác; không sửa hàng loạt modal/học tập ngoài phạm vi.

Bảng tám cột làm lộ tình huống menu đóng ngay khi trình duyệt vừa cuộn để đưa nút vào vùng nhìn thấy. Sửa tối thiểu trong component menu dùng chung: chỉ đóng nếu vị trí anchor thực sự đổi. Đã kiểm mở/chọn thao tác nhu cầu và ghi danh, menu khóa học, Escape và đóng khi cuộn làm nút di chuyển; không vô hiệu hóa xử lý cuộn.

Ảnh dùng tài khoản/dữ liệu fixture trong PostgreSQL test, không phải seed thêm vào demo:

| Bằng chứng | Ảnh |
|---|---|
| Tổng hợp nhu cầu, bốn nhóm và chọn nhiều trang | [Tổng hợp](evidence/phase4-demand-summary.png) |
| Modal xếp lớp, sĩ số dự kiến | [Xếp lớp](evidence/phase4-assign-modal.png) |
| Form tạo lớp tự điền | [Tạo lớp](evidence/phase4-create-class.png) |
| Danh sách ghi danh sau batch | [Ghi danh](evidence/phase4-enrollment-list.png) |
| Lịch sử nguyện vọng trước/sau | [History](evidence/phase4-preference-history.png) |
| Responsive | [Modal 390 px](evidence/phase4-mobile-assignment.png) |
| Điều kiện thay đổi, HTTP 409 | [Lỗi xếp lớp](evidence/phase4-assignment-error.png) |

Đã xem trực tiếp ảnh để kiểm nội dung và bố cục. Không thêm biểu đồ hoặc dashboard ngoài phần tổng hợp được yêu cầu.

## Kiểm thử thực tế

PostgreSQL test riêng **`127.0.0.1:5433/english_center_test`**, user `english_test`, schema ngẫu nhiên. Guard từ chối demo/production. API fixture dùng đăng nhập thật theo FIX02; UI qua gateway 3118/API QA 8018, kiểm fingerprint schema. Không giả response thành công cho nghiệp vụ; chỉ trì hoãn/ngắt mạng có chủ đích để kiểm loading/error.

| Tiêu chí bắt buộc | Kết quả |
|---|---|
| 1–2. Tổng hợp theo khóa/lịch/ca, toàn bộ nhiều trang, ưu tiên | PASS; Backend 25 nhu cầu/3 nhóm, UI 16 nhu cầu và chọn 12 qua hai trang |
| 3–4. Admin/Consultant được xử lý; Student/Teacher không được | PASS, gồm API 403 và giới hạn màn hình |
| 5–6. Xếp từng người/batch | PASS; Enrollment, lớp gắn, status/history và ngày đăng ký đúng |
| 7–8. Sai khóa/lịch/ca, ongoing/completed/đầy/mất lớp | PASS; không thêm Enrollment |
| 9–10. Đồng thời/chống trùng | PASS; chỗ cuối, cùng yêu cầu ở hai lớp, batch chồng lấp; một 200/một 409 |
| 11. Rollback toàn batch | PASS; yêu cầu không hợp lệ, thiếu chỗ, commit lỗi 503; request/history/Enrollment không dở dang |
| 12. Tạo lớp Phase 2 từ nhu cầu | PASS; mã tự sinh, prefill đúng, sĩ số kế thừa, pending/0 học viên, chưa ghi danh |
| 13. Điều chỉnh và audit | PASS; bắt buộc đồng ý/lý do, giữ UUID/khóa/ngày, trước/sau/actor/time đúng |
| 14–15. Hủy/từ chối giải phóng; Student không tự sửa/hủy | PASS; không xóa hồ sơ hoặc hủy Enrollment |
| 16–18. Student thấy lớp, sĩ số cập nhật, không tự teacher/start/schedule | PASS; Chờ khai giảng/Lớp của tôi; không tạo assignment/phòng/buổi tự động |
| 19–20. Legacy đọc được, Consultant không tăng quyền | PASS; giữ fixture và các route học tập/quản trị hiện có |
| Bổ sung | PASS; khóa inactive/deleted chặn ghi danh, lớp phù hợp lọc đúng, migration bảo toàn/downgrade an toàn |

Kết quả thực thi:

- **20/20 test Phase 4 và 20/20 test Phase 3 PASS.** [JUnit bắt buộc](evidence/phase4-backend.xml).
- **9/9 ca UI PASS**, Chrome 158. [Sổ ca và API HTTP](evidence/phase4-ui.json).
- **Toàn nhóm liên quan: 97 PASS, 1 FAIL, 155 subtest PASS.** [JUnit hồi quy](evidence/phase4-related.xml).
- **Typecheck `tsc --noEmit` PASS; ESLint trên 9 file Frontend thay đổi PASS.** Python AST/compile, JS syntax và Alembic head PASS. Không thêm dependency.
- Ba warning SQLAlchemy deprecation của `Result.tuples()` ở summary Student hiện có; không đổi chức năng và không sửa ngoài phạm vi.

**Lỗi hồi quy cũ:** `test_classes.ClassTests.test_status_transitions_and_completed_immutable` dừng tại fixture `prepare_one_confirmed_session`, cố tạo buổi lịch sử trước ngày bắt đầu giảng dạy đã chốt (409 thay vì 201). Đúng ca đã ghi trong [Phase 2](PHASE2_REPORT.md) và [Phase 3](PHASE3_REPORT.md), thuộc fixture debt FIX03; các assertion sau bước chuẩn bị chưa chạy. Không sửa fixture/rule khai giảng để ép PASS.

### Luồng tích hợp Phase 1–4

Đã chạy bằng API thật trên PostgreSQL test: **Admin tạo khóa có mã/min/max → Student gửi nhu cầu → Consultant xem tổng hợp → tạo lớp qua staff API Phase 2 → xếp lớp → Admin phân công giáo viên → kiểm đủ điều kiện và khai giảng → Consultant lập lịch tuần và chọn phòng**.

Kiểm các điểm chưa đủ điều kiện: lớp mới 0 học viên, mới ghi danh một người dưới min, đủ min nhưng chưa giáo viên đều không khai giảng (409). Khi đủ min và có giáo viên active phù hợp, start-check cho phép; PUT khai giảng thành công và `start_date` khớp ngày giảng dạy tuần kế tiếp do rule hiện có tính. Không có ClassSession trước thao tác lập lịch. Consultant tạo lịch qua `POST /scheduling/week` với phòng đủ sức chứa trả 201. Không cấp quyền khai giảng/phân công cho Consultant.

Ca tích hợp được chạy lại với kiểm tổng hợp trước tạo lớp và đối chiếu chính xác thứ Hai tuần kế tiếp cho lịch 246: **PASS**. [JUnit tích hợp](evidence/phase4-integration.xml).

FIX01/FIX02, mã xác thực và nghiệp vụ điểm/khai giảng/lịch/phòng được đối chiếu source giữ nguyên; không lấy QA lịch sử làm lượt test mới. [Đối chiếu source](evidence/phase4-source-changes.json).

## Đồng bộ demo và bảo toàn dữ liệu

Xác minh đúng demo local **`127.0.0.1:5434/english_center_demo`**, user **`english_demo`**, PostgreSQL **17.11**; container `pororo_demo_db` chỉ map loopback 5434. Revision trước **`b52e7a9c301d`**.

Backup mới trước migration ngoài repository, NTFS chỉ cấp quyền Admin local và SYSTEM:

`C:\Users\admin\Documents\english-center-ai-backups\phase4_demands_assignment_20261209_174418_8c7eee\english_center_demo_before_phase4.dump`

| Kiểm chứng | Kết quả |
|---|---|
| Backup | **93.804 byte**, TOC và toàn bộ payload đọc được bằng pg_restore; không restore vào database |
| SHA-256 | `b80ae25431308934a9ce5faa4f7b0d2733c225c30085a533f5b64c95d040fb89` |
| Upgrade | Đúng đích **`c63f8b2a410e`**, exit 0, không sửa revision cũ |
| Fingerprint dữ liệu | So toàn bộ cột gốc của **17 bảng**, chỉ `alembic_version` thay đổi |
| Hồ sơ nghiệp vụ | **40 RegistrationRequest, 34 Enrollment**, các User/history/lớp và bảng còn lại giữ nguyên fingerprint |
| Nhu cầu chủ dự án thử Phase 3 | **2 hồ sơ giữ nguyên**, không tự xếp lớp/đổi lịch/hủy/từ chối |
| History mới | Bốn cột nullable, không default, tất cả dòng cũ `NULL` |
| Constraint Enrollment | `UNIQUE(request_id)` giữ nguyên |

[Bằng chứng demo](evidence/phase4-demo-migration.json). `before.json`, `after.json`, `backup.json`, `commands.json`, `migration.log`, `verification.json` nằm trong cùng thư mục backup bảo vệ. Không reset/seed, không tự xử lý xung đột hoặc thay dữ liệu cũ. Không tác động production hoặc database restore Phase 0.

Các thao tác xử lý nhu cầu/ghi danh được kiểm trên QA cách ly; không dùng tài khoản staff thật để xử lý hồ sơ demo trong đợt này. Demo đã sẵn schema cho chủ dự án kiểm tra và nghiệm thu giao diện/nghiệp vụ.

Kiểm cuối: revision vẫn `c63f8b2a410e`, demo còn 40 yêu cầu/34 ghi danh/2 nhu cầu khóa; checksum backup khớp. Backend health, proxy API và Frontend đều HTTP 200; live OpenAPI có route Phase 4. Đã dọn server/gateway/schema và credential QA; database test còn 0 schema QA/test, 0 bảng người dùng, container test trở lại trạng thái dừng ban đầu. [Runtime](evidence/phase4-runtime.json) · [Tổng hợp kiểm chứng](evidence/phase4-verification.json).

## Vấn đề còn lại và điểm dừng

Lỗi fixture lịch cũ còn tồn tại như trên; full regression, production build, load test quy mô lớn và SQLite chưa chạy trong đợt này. Bộ lọc lớp đã kết thúc của Consultant thuộc backlog EN-CAT chưa được mở rộng; vẫn có tra cứu lịch sử theo luồng hiện có. Không sửa backlog QA không liên quan.

Phase 5–6 cần xem xét hủy lớp/bảo lưu, trả về chờ/xếp lớp lại, tính hiệu lực một khóa khi bảo lưu và constraint request–Enrollment. Không triển khai trước các quyết định này. Không bổ sung tự tạo/phân lớp, bỏ học, chat, thông báo, thanh toán/hoàn tiền hoặc seed mới.

**Phase 4 PASS theo phạm vi kiểm thử bắt buộc, có giới hạn hồi quy đã nêu. Dừng để chủ dự án kiểm tra và nghiệm thu; chưa triển khai Phase 5.**
