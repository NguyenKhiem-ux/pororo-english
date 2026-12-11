# PORORO ENGLISH — PHASE 8A: SYSTEM STABILIZATION & FULL REGRESSION

Thực hiện 09–11/12/2026, múi giờ Asia/Ho_Chi_Minh. **Kết luận Phase 8A: PASS**. Sau khi chủ dự án chốt phương án 1 ngày 11/12, đã sửa tối thiểu seed cũ: **12/12 test seed riêng PASS**, rồi chạy full Backend **đúng một lần**, đạt **573/573 PASS, 401 subtest PASS, 0 FAIL/SKIP**. Các kết quả UI/build/migration đã PASS được tái sử dụng với source liên quan không đổi; chưa triển khai 8B/8C.

## 1. Baseline và phạm vi

Đã đối chiếu AGENTS.md, QA toàn hệ thống ban đầu, FIX01/FIX02, các báo cáo Phase 0–7, source và dependency đang cài. Phase 0 nằm trong thư mục backup ngoài repository; không yêu cầu tạo lại Business Impact Analysis. Ánh xạ FIX01–09 theo quyết định chủ dự án đã cung cấp.

Giữ FastAPI/PostgreSQL/SQLAlchemy/Next.js, xác thực hiện tại, UUID, lịch sử, đăng ký khóa học, điều kiện một khóa tại một thời điểm, khai giảng từ tuần sau, phân công giáo viên, lịch/phòng, bảo lưu và bỏ học. Không thêm schema/migration, dependency hoặc nghiệp vụ mới. Không commit/push/revert, reset/reseed demo hoặc sửa cấu hình kết nối demo.

| Môi trường | Kiểm chứng |
|---|---|
| PostgreSQL test | `127.0.0.1:5433/english_center_test`, user `english_test`, container `pororo_test_db`, PostgreSQL 17.11; schema riêng cho mỗi lượt/test, có guard từ chối kết nối khác |
| Demo chỉ đọc | `127.0.0.1:5434/english_center_demo`, user `english_demo`, container `pororo_demo_db`; revision `f96c1e5a742b` |
| Browser QA | API 8018; Next production 3018; gateway 3118 chuyển `/api` vào API test, kiểm tra `X-QA-Run` và danh tính từng phiên đăng nhập |
| Dependency | Python 3.14.4, FastAPI 0.162.4, SQLAlchemy 2.1.8, Alembic 1.20.1, Pydantic 2.14.3, psycopg 3.3.8, pytest 9.2.0; Next 16.4.6, React 19.3.0, TypeScript 5.9.3, ESLint 9.39.5 |

[Dependency thực tế](evidence/phase8a-dependencies.json), [hash source trước sửa](evidence/phase8a-source-before.json).

## 2. Full regression trước và sau

Baseline chạy toàn bộ Backend **trước khi sửa source/test**: **570 test, 221 PASS, 349 FAIL, 0 SKIP**, cùng **299 subtest PASS**, 441,55 giây. Không lấy kết quả Phase 7 thay cho baseline mới. [JUnit trước](evidence/phase8a-baseline.xml), [log trước](evidence/phase8a-baseline.log), [từng ca và traceback](evidence/phase8a-baseline-cases.json).

Toàn suite chạy với `STAFF_TEST_POSTGRES=1`: các ca tích hợp/lock/concurrency dùng PostgreSQL test 5433. Các unit test và migration roundtrip SQLite vốn có vẫn chạy theo môi trường riêng của chúng, không bị loại khỏi suite.

| Bộ kiểm tra | PASS | FAIL | SKIP | BLOCKED |
|---|---:|---:|---:|---:|
| Backend baseline, 570 test | 221 | 349 | 0 | 0 |
| Backend trước sửa seed, 573 test | 561 | 12 | 0 | 0 |
| Riêng SeedDemoDataTests sau sửa | 12 | 0 | 0 | 0 |
| Backend chốt sau sửa seed, 573 test | 573 | 0 | 0 | 0 |
| Browser Phase 1–7, chạy lại trong 8A | 53 | 0 | 0 | 0 |
| Browser FIX05–09 sau sửa | 5 | 0 | 0 | 0 |

Lượt full trước sửa seed: **401 subtest PASS**, 577,88 giây, exit 1 do 12 lỗi seed. Giữ đủ **570 ID test ban đầu**, thêm **3** test, không có ID bị xóa. Khi đó đã xử lý 337 ca FAIL baseline; cả 221 ca PASS baseline vẫn PASS. Không gộp subtest vào số test chính hoặc đếm 12 ca seed thêm lần nữa dưới BLOCKED. [JUnit trước sửa seed](evidence/phase8a-pre-seed-full.xml), [log trước sửa seed](evidence/phase8a-pre-seed-full.log), [verification PARTIAL đã lưu](evidence/phase8a-pre-seed-verification.json).

Lượt chốt sau sửa seed: **573 PASS, 0 FAIL/ERROR/SKIP, 401 subtest PASS**, **860,26 giây**, exit 0. Đủ 570 test gốc và 3 test bổ sung, bao gồm **12/12 SeedDemoDataTests**; cả 349 ca FAIL baseline nay PASS. Chỉ một lượt full được thực hiện sau khi nhóm seed riêng đạt, không cộng 12 ca riêng thêm lần nữa vào 573. [JUnit cuối](evidence/phase8a-full-final.xml), [log cuối](evidence/phase8a-full-final.log), [verification cuối](evidence/phase8a-verification.json).

Không xóa/skip test để đạt xanh. Các kịch bản ngừng hiệu lực được cập nhật assertion theo contract hiện tại: API cũ đóng thì kiểm tra từ chối và dữ liệu không đổi; hành vi ghi hợp lệ được kiểm lại qua API tuần/xếp lớp hiện hành. Fixture lịch sử được ghi trực tiếp trong schema test khi API hiện tại không còn cho tạo loại dữ liệu legacy đó; đây không phải response thành công giả lập.

### Phân loại baseline

| Loại | Kết quả xác minh và xử lý |
|---|---|
| Fixture và contract lỗi thời | 336 ca bị chặn đầu tiên tại tạo lớp HTTP 422: fixture gửi tên/ngày/sĩ số tự chọn thay vì dùng khóa đã cấu hình và mã/sĩ số kế thừa. Sau khi sửa setup, tiếp tục cập nhật API phòng mặc định/auto-generate đã đóng, giới hạn lớp bất biến, quyền Admin/Consultant và luồng ghi danh mới. |
| FIX03 | Một ca `ClassTests.test_status_transitions_and_completed_immutable` lập buổi trước ngày khai giảng hợp lệ; chỉnh đồng hồ fixture, ngày khai giảng, ghi danh, xác nhận buổi và token kết thúc thật. |
| Script seed cũ | Ban đầu 12 ca `SeedDemoDataTests` bị chặn khi tạo buổi cho lớp pending. Sau chủ dự án duyệt phương án 1 đã sửa tối thiểu trình tự và slot của seed cũ; 12/12 ca riêng PASS, không xóa/skip/nới assertion hoặc validation. Chi tiết ở mục bổ sung seed dưới đây. |
| Lỗi ứng dụng thực tế | Browser baseline xác nhận FIX05, FIX06, FIX07, FIX08; đo FIX09 cho thấy N+1. Đã sửa tối thiểu, kiểm lại bằng browser và PostgreSQL. |
| Môi trường | Một lượt build bị chặn tải Google Fonts; build có quyền mạng sau đó đạt. Công cụ/môi trường bị khởi động lại giữa một lượt QA, đã dọn đúng hai schema đang dang dở và chạy lại; không dùng lượt bị ngắt làm bằng chứng hoàn tất. |
| Chưa xác minh | Nguyên nhân thay đổi riêng bảng phiên demo; dữ liệu nghiệp vụ đối chiếu không đổi. Không kiểm thực tế production hoặc database restore Phase 0. |

## 3. Fixture/test debt và 21 test lỗi setup cũ

Các test vẫn dùng đăng nhập thực qua API, cookie/session riêng, xác minh quyền và ownership. Không thay auth thành token tự ký hoặc giả role. Đồng hồ được cố định trong các ca lịch để kiểm điều kiện khai giảng/giờ học; các thao tác lịch, điểm danh, xác nhận, nhập điểm và completion vẫn đi qua API thực.

| Nhóm | Cập nhật theo contract hiện hành |
|---|---|
| Helper `test_courses.py` | Tạo lớp kế thừa cấu hình khóa; chuẩn bị đủ học viên/giáo viên rồi khai giảng thật; tạo buổi qua `/scheduling/week`; Teacher cung cấp lý do thiếu điểm và Admin lấy token completion hiện tại; dữ liệu phân phòng cũ được dựng riêng như legacy. |
| Attendance, learning progress, learning results | Ngày ghi danh/khai giảng/buổi nhất quán; điểm cuối kỳ chỉ sau buổi được xác nhận; phân biệt điểm null/0; cột điểm trung bình đã ngừng tính vẫn null, đồng thời kiểm trực tiếp điểm thành phần; dữ liệu kết quả lịch sử dựng riêng cho ca đọc. |
| Class, capacity/date/teacher rules | Mã/lịch/ca/ngày khai giảng không còn sửa tự do; dùng fixture legacy rõ ràng cho lịch cũ, giữ kiểm tra trùng lịch, rollback và race. |
| Scheduling, foundation, session lifecycle | Chuyển khỏi phòng mặc định và API tạo buổi cũ; chỉ rõ phòng từng slot, kiểm chỉ tiêu/snapshot, hủy buổi với xác nhận chưa dạy khi cần, tạo lại slot bằng UUID mới, bảo toàn lịch sử. |
| Legacy/preferred-room suites | API cũ trả 410 và không thay bảng; lựa chọn phòng/đổi phòng/học bù/slot được kiểm qua API hiện hành, gồm cạnh tranh và khóa PostgreSQL. Không khôi phục API cũ để làm test xanh. |
| Registration | Đăng ký khóa và nguyện vọng, xếp lớp qua Phase 4; kiểm một khóa, sĩ số, lịch sử nhiều Enrollment, quyền, cùng yêu cầu/cùng học viên/ghế cuối đồng thời. |
| Room/session room/teacher assignment | Tách quyền khỏi điều kiện trạng thái, dùng các buổi riêng để kiểm ghi hợp lệ, giữ kiểm ownership, xác nhận buổi, lịch sử phòng/giáo viên, FK, unique, rollback và race. |
| Phase 7 và Phase 8A bổ sung | Token completion cũ bị từ chối sau Teacher đổi lý do; catalog lớp đã hoàn thành độc lập phân trang; số SQL không tăng theo số lớp. |

Kết quả hồi quy: **Attendance 9/9 PASS**, **LearningProgress 4/4 PASS**, **LearningResult 8/8 PASS** — đủ **21/21**, không skip. Ca FIX03 `ClassTests.test_status_transitions_and_completed_immutable` cũng **PASS**; setup đi qua khai giảng, buổi học, xác nhận và completion thực, không chỉ dừng ở tạo fixture. Phần QA-SEED sau bổ sung được kiểm riêng và kiểm lại trong full cuối. [JUnit cuối](evidence/phase8a-full-final.xml), [kiểm chứng tổng hợp](evidence/phase8a-verification.json).

Lượt full sau sửa đầu tiên đạt 560 PASS/13 FAIL, 401 subtest PASS: 12 lỗi seed và một fixture xung đột giáo viên có hai lớp hợp lệ cùng gây xung đột nhưng chỉ chấp nhận tên một lớp. Đã thu hẹp khoảng ngày fixture để chỉ xung đột lớp được kiểm, giữ nguyên assertion 409/tên lớp/không thêm phân công; sau đó chạy lại toàn suite. [Lượt full trung gian](evidence/phase8a-full-round1.xml).

Browser Phase 3 đổi bước mở chi tiết sang menu hiện tại, vẫn kiểm duyệt theo lớp bị từ chối 409. Browser Phase 4 bổ sung lý do ngừng khóa và kiểm rằng mở khóa không hồi sinh yêu cầu đã hủy theo Phase 5; vẫn kiểm 409, không ghi Enrollment một phần, giữ lựa chọn và tải lại được. Không thay source nghiệp vụ để phù hợp test cũ.

### Bổ sung theo phương án 1: sửa tối thiểu seed cũ

Chỉ sửa `backend/scripts/seed_demo.py` và bổ sung assertion trong một test hiện có của `backend/tests/test_seed_demo.py`:

- Chuyển phân công giáo viên/phòng legacy xuống sau bước tạo ghi danh; kiểm đủ sĩ số và giáo viên trước chuyển trạng thái, rồi mới tạo buổi.
- Dùng `next_teaching_start` hiện có với thời điểm khai giảng lịch sử ở tuần trước ngày dạy, sau giờ ghi danh của fixture. Lịch 246 bắt đầu thứ Hai, 357 bắt đầu thứ Ba của tuần kế tiếp; không patch hoặc nới validation production.
- Lớp `b` vẫn pending vì chỉ có 2/3 học viên, không ép đủ sĩ số. Hai slot tương lai trước đây gán sai cho `b` chuyển sang lớp ongoing `c` cùng giáo viên, đúng 357/ca 2, trong chỉ tiêu hiện có. Không thêm học viên, ghi danh hoặc lớp để lách điều kiện.
- Giữ offset lịch seed theo mốc thứ Hai ban đầu để buổi 357 không bị lệch khi ngày bắt đầu đúng chuyển sang thứ Ba.
- Sau khi vượt blocker ban đầu, một ca phát hiện seed gắn lịch sử đổi phòng vào buổi cố định trong khi test kiểm buổi scheduled sớm nhất. Seed được sửa để gắn lịch sử vào buổi scheduled sớm nhất thực tế; giữ nguyên assertion phát hiện phòng hiện tại lệch lịch sử.
- Giữ toàn bộ assertion cũ: 8 lớp, 37 tài khoản seed khi có Admin sẵn, 29 buổi completed/scheduled, 2 buổi cancelled, 4 buổi trong tuần hiện tại, 7 phân phòng legacy active, 1 lịch sử đổi phòng, điểm/kết quả, bảo toàn Admin và chạy lại không ghi đè/xóa lại dữ liệu. Thêm kiểm pending không có buổi và ngày bắt đầu đúng tuần/lịch.

Riêng đúng 12 `SeedDemoDataTests`: lượt đầu 11 PASS/1 FAIL đã lộ lỗi chọn buổi đổi phòng; sau sửa **12/12 PASS trong 18,92 giây**, exit 0. Chỉ sau khi nhóm này đạt mới chạy full Backend **đúng một lần**, đạt **573/573 PASS**. Không chạy lại 58 ca UI, typecheck/lint/build hay migration rỗng riêng vì source liên quan không đổi; các migration test vốn nằm trong full suite vẫn giữ nguyên.

[12 test seed PASS](evidence/phase8a-seed-repair.xml), [log](evidence/phase8a-seed-repair.log), [lượt seed trung gian](evidence/phase8a-seed-repair-round1.xml), [hash trước sửa](evidence/phase8a-seed-before.json), [phạm vi/hash sau sửa](evidence/phase8a-seed-repair.json). Bằng chứng tái tạo hash file test trước sửa sau khi chỉ loại sáu dòng assertion mới xác nhận không xóa hoặc sửa yếu các assertion cũ. Chỉ chạy trên schema test PostgreSQL 5433; tuyệt đối không seed demo. Đây là sửa tương thích seed legacy, chưa thiết kế bộ seed mới Phase 8B.

## 4. FIX01–FIX09

| FIX | Kết quả và bằng chứng |
|---|---|
| FIX01 — KQ-03 | **PASS**. Hồi quy completion qua Teacher lý do → Admin danh sách/checkbox/token; token đổi khi lý do đổi, token cũ 409; null và 0 giữ riêng. Các ca Phase 6/7 kiểm tương thích bảo lưu/bỏ học, buổi/diện đánh giá và giới hạn hoàn tác sau completion. [UI Phase 7](evidence/phase8a-phase7-ui.json), `test_student_dropout_phase7.py`, `test_course_reservations_phase6.py`, `test_classes.py`. |
| FIX02 — QA-AUTH | **PASS**. Giữ nguyên cơ chế đã sửa; dùng login thật, browser context riêng Admin/Consultant/Teacher/Student, kiểm danh tính `auth/me`, CSRF, quyền/ownership và API bị cấm. [Ledger bảy phase](evidence/phase8a-browser-regression.json) và toàn bộ Backend cuối. |
| FIX03 — QA-SEED/fixture debt | **PASS**. Fixture setup, ca FIX03 và 21 test cũ PASS; sau duyệt phương án 1, **12/12 test seed riêng PASS**, đồng thời PASS trong full cuối **573/573**. Không còn lỗi seed bị hoãn trong phạm vi 8A. |
| FIX04 — OBS-01 | **PASS**. Kiểm inactive/deleted chặn đăng ký/tạo lớp/ghi danh mới, đóng nhu cầu đang chờ với lý do, mở lại không hồi sinh hồ sơ cũ; lớp ongoing và lịch sử vẫn giữ. Dùng các ca Phase 3–5 hiện có, không sửa lại nghiệp vụ. [UI Phase 5](evidence/phase8a-phase5-ui.json), `test_course_class_lifecycle_phase5.py`, `test_course_registration_phase3.py`, `test_classes.py`. |
| FIX05 — UX-01 | **PASS**. Baseline disabled; sau sửa chọn được khóa và lọc đúng các dòng. API danh sách lớp trả thêm course ID/tên, Frontend dùng dữ liệu đã được phân quyền. [Trước](evidence/phase8a-ui-before.json), [sau](evidence/phase8a-ui-after.json). |
| FIX06 — EN-CAT | **PASS**. Baseline thiếu lớp completed ngoài trang hiện tại; thêm GET `/staff/enrollment-classes` phân trang ổn định, chỉ Admin/Consultant; pending/ongoing hoặc lớp có lịch sử Enrollment. Frontend tải catalog độc lập trang ghi danh; Teacher/Student 403, chưa login 401. [UI sau](evidence/phase8a-ui-after.json), `test_system_stabilization_phase8a.py`. |
| FIX07 — UX-02 | **PASS**. Baseline đóng modal Student khiến focus về BODY; sửa trong Modal chung, lưu opener và trả focus sau unmount nếu opener còn tồn tại, tránh lấy focus khi effect được kiểm lại. Kiểm mở bằng Enter/đóng Escape và focus đúng nút. [UI sau](evidence/phase8a-ui-after.json), [ảnh](evidence/phase8a-after-modal-focus.png). |
| FIX08 — UX-07 | **PASS**. Baseline sidebar mobile ẩn bằng transform vẫn nhận focus; bổ sung visibility responsive, giữ sidebar desktop. Kiểm không focus trực tiếp được khi đóng, focus được khi mở và 12 bước Tab không vào sidebar sau đóng. [UI sau](evidence/phase8a-ui-after.json), [ảnh mobile](evidence/phase8a-after-mobile-focus.png). |
| FIX09 — PF-01 | **PASS**. Gộp đếm trạng thái buổi theo lớp bằng một SQL, giữ snapshot/quota/confirmed/unconfirmed. Tách tải catalog và tải tuần ở cả màn lập lịch và danh sách buổi. Số SQL không tăng theo số lớp; chuyển tuần chỉ lấy tuần mới. [Số đo trước](evidence/phase8a-perf-before.json), [sau](evidence/phase8a-perf-after.json). |

### Số đo FIX09

| Số lớp pending/ongoing | SQL trước | SQL sau |
|---:|---:|---:|
| 9 | 23 | 6 |
| 13 | 31 | 6 |

Đếm statement thực cho request `/scheduling/classes`, gồm truy vấn auth trong request; cùng PostgreSQL 17.11 và fixture. Trước sửa tăng 8 SQL khi thêm 4 lớp; sau sửa bằng nhau. Ca Backend bổ sung kiểm 9→13 lớp và giới hạn tối đa 7 SQL.

Browser production sau sửa tại màn `weekly-scheduling`: tải catalog lần đầu **1** request, đổi tuần **0** request catalog bổ sung, tổng **2** request tuần (ban đầu + tuần kế). Baseline browser dev có 3 lần tải catalog cho chuỗi ban đầu/chuyển tuần; không dùng chênh lệch tổng dev/production để suy phần trăm cải thiện. Assertion sau sửa đo delta sau khi request ban đầu hoàn tất. Số đo network này không đại diện cho mọi màn hình hoặc dữ liệu production.

## 5. Tích hợp và Frontend

| Nhóm | Bằng chứng chạy lại trong Phase 8A |
|---|---|
| Tài khoản/phê duyệt/phiên/quyền | Toàn bộ auth/staff/user Backend, đăng nhập bốn role qua browser, API ownership/CSRF |
| Quản lý khóa học | Browser Phase 1 **9/9**, Backend course/validation/history |
| Tạo lớp, kế thừa mã/sĩ số, phân công, khai giảng | Browser Phase 2 **7/7**; Backend class management, start, teacher, capacity, scheduling rules |
| Nhu cầu đăng ký, một khóa tại một thời điểm | Browser Phase 3 **8/8**, Backend Phase 3 và Registration |
| Tổng hợp nhu cầu/xếp lớp/hồ sơ lịch sử | Browser Phase 4 **9/9**, Backend Phase 4, race/rollback/unique |
| Ngừng khóa/hủy lớp/xếp lại | Browser Phase 5 **6/6**, Backend Phase 5 và FIX04 |
| Bảo lưu/duyệt/từ chối/học lại/kết thúc | Browser Phase 6 **7/7**, Backend Phase 6 |
| Bỏ học/hoàn tác/điểm danh/kết quả/completion | Browser Phase 7 **7/7**, Backend Phase 7, Attendance, Results, Progress, SessionLifecycle |
| Lịch và phòng | Backend weekly scheduling, availability, room options, room changes/history, makeup/quota, FK, xung đột và concurrency PostgreSQL; browser FIX09 kiểm hai tuần thật |

[Tổng hợp UI](evidence/phase8a-browser-regression.json), các ledger `phase8a-phase1-no-schedule.json`, `phase8a-phase2-ui.json` đến `phase8a-phase7-ui.json`. Dùng Chrome thật, không mock response thành công. Trì hoãn/abort mạng có chủ đích chỉ dùng kiểm loading/error/double-submit, sau đó request thực đi vào API QA.

Frontend không có script unit test riêng trong package.json; đã chạy các browser QA phù hợp contract mới. Không chạy nguyên chuỗi QA gốc phụ thuộc ghi danh theo lớp/phòng mặc định đã ngừng; các mục tiêu còn hiệu lực được kiểm bằng bộ Phase 1–7, FIX và Backend tương ứng. Không tuyên bố mọi script QA lịch sử đều đã chạy lại.

## 6. Static, production build và migration

- TypeScript `tsc --noEmit`: **exit 0**.
- ESLint toàn Frontend `npm run lint`: **exit 0**.
- Next production build: **exit 0**, thư mục riêng `.next-phase8a-build`, telemetry tắt. Browser sau sửa dùng chính bản build này qua gateway test. Không kết nối production; không thay font/dependency để né lỗi mạng lần đầu.
- Tự động phát sinh include trong tsconfig do build QA đã được gỡ chính xác về hash trước 8A; không thay cấu hình demo. [Static/hash](evidence/phase8a-static.json), [typecheck](evidence/phase8a-typecheck-final.log), [lint](evidence/phase8a-lint-final.log), [build](evidence/phase8a-build-final.log).
- Sau dọn build QA và trả các import tự sinh trong `next-env.d.ts` về `.next`, chạy lại TypeScript bằng CLI Node hiện có đạt **exit 0**. [Typecheck sau dọn](evidence/phase8a-typecheck-cleanup.log). Không đổi execution policy Windows để chạy kiểm tra.
- Alembic thực `upgrade head` từ schema rỗng trên PostgreSQL test đạt **f96c1e5a742b**: **18 bảng**, **0 dòng nghiệp vụ**, **144 constraint đã validate**, **53 FK**, **60 index**. Kiểm partial unique active Enrollment/request/student-class và bảo lưu hiệu lực; FK/constraint bỏ học và chín FK bảo lưu còn đủ. Schema migration tạm đã dọn.
- Không sửa migration đã áp dụng, không thêm migration hoặc thay schema demo. [Migration rỗng](evidence/phase8a-empty-migration.json), [log Alembic](evidence/phase8a-empty-migration.log).

Suite có cảnh báo `Result.tuples()` bị deprecate trong SQLAlchemy 2.1 và hai cảnh báo SQLite không phản chiếu được expression index. Đây không phải test SKIP; kiểm chứng index/unique và migration PostgreSQL vẫn chạy thực. Không mở thêm refactor để xử lý cảnh báo ngoài các lỗi bắt buộc.

## 7. Bảo vệ dữ liệu và dọn QA

Đối chiếu đủ **18 bảng** demo trong transaction `REPEATABLE READ READ ONLY`, dùng cùng danh sách cột và hash dòng sắp xếp trước/sau. Revision vẫn **f96c1e5a742b**, cột và các bảng nghiệp vụ không đổi. Riêng `auth_sessions` tăng **24→25** dòng và đổi hash; nguyên nhân chưa xác minh, không gán cho thao tác người dùng khi chưa có bằng chứng. Không xóa hoặc sửa các phiên này để làm đối chiếu bằng nhau.

[Inventory trước](evidence/phase8a-demo-before.json), [sau](evidence/phase8a-demo-after.json), [đối chiếu dữ liệu](evidence/phase8a-data-protection.json). Không truy cập production/database restore Phase 0; chỉ đọc tài liệu backup Phase 0 đã có. Không có migration/reset/seed hoặc bản ghi nghiệp vụ mới trên demo trong Phase 8A.

Lượt QA bị ngắt không có JUnit hoàn chỉnh được loại khỏi bằng chứng cuối; đã dọn đúng hai schema thuộc lượt đó. [Ghi nhận dọn lượt bị ngắt](evidence/phase8a-interrupted-cleanup.json). Lượt trước đã dọn schema/public test/handoff và dừng các cổng **8018/3018/3118**, xóa build/browser scratch; [cleanup trước sửa seed](evidence/phase8a-pre-seed-cleanup.json). Chỉ khởi động lại container test 5433 để bổ sung seed, không khởi động lại UI/API QA.

Sau lượt full chốt: **0 schema QA còn lại**, **0 bảng public test**, không còn handoff/stop flag; cổng **8018/3018/3118** đều dừng, build/browser scratch không còn, container **pororo_test_db đã dừng**. Không chạy seed hoặc truy cập demo trong phần bổ sung này; không tác động production/restore Phase 0. Đối chiếu demo 18 bảng ở trên là bằng chứng của lượt trước, không trình bày thành phép đo lại sau sửa seed. [Cleanup cuối](evidence/phase8a-cleanup.json).

## 8. File thay đổi

Source ứng dụng, tổng cộng **10 file**:

- Backend: `backend/app/api/registration_reviews.py`, `backend/app/api/scheduling.py`, `backend/app/services/session_lifecycle.py`.
- Frontend: `frontend/src/features/consultant/consultant-views.tsx`, `frontend/src/features/registration/admin-enrollment-manager.tsx`, `frontend/src/features/scheduling/admin-session-week.tsx`, `frontend/src/features/scheduling/schedule-utils.ts`, `frontend/src/features/scheduling/weekly-scheduling.tsx`, `frontend/src/components/layout/admin-sidebar.tsx`, `frontend/src/components/ui/modal.tsx`.

Test hiện có cập nhật, tổng cộng **19 file** trong `backend/tests/`:

- `test_courses.py`, `test_classes.py`, `test_attendance.py`, `test_learning_progress.py`, `test_learning_results.py`.
- `test_class_capacity_teacher_rules.py`, `test_class_sessions.py`, `test_scheduling.py`, `test_scheduling_foundation.py`, `test_scheduling_rules.py`, `test_session_lifecycle.py`.
- `test_legacy_session_api.py`, `test_preferred_room_rules.py`, `test_registrations.py`, `test_rooms.py`, `test_session_room_changes.py`, `test_teacher_assignments.py`, `test_student_dropout_phase7.py`.
- `test_seed_demo.py`: chỉ thêm assertion trong test hiện có, không sửa yếu/xóa assertion cũ.

Script cũ sửa bổ sung: `backend/scripts/seed_demo.py`. Không thêm script seed mới.

Thêm `backend/tests/test_system_stabilization_phase8a.py` (hai test); thêm một test token cũ vào file Phase 7. QA hiện có sửa `browser.cjs`, `gateway.cjs`, `phase3.cjs`, `phase4.cjs` trong `docs/qa/checks/`. Thêm các helper cùng thư mục: `phase8a_backend.py`, `phase8a_server.py`, `phase8a_before.cjs`, `phase8a_after.cjs`, `phase8a_browser.py`, `phase8a_migration.py`, `phase8a_finalize.py`; báo cáo này và bằng chứng tiền tố `phase8a-`.

Danh sách chính xác và hash kiểm chứng nằm trong [verification](evidence/phase8a-verification.json). Không có file cũ bị xóa. Dependency, migration cũ, enum/constant lịch–ca và cấu hình kết nối giữ nguyên. Manifest ban đầu không bao gồm thư mục scripts; thay đổi seed được đối chiếu bổ sung với hash trước sửa seed ngày 11/12.

## 9. Vấn đề còn tồn tại và kết luận

**PASS**: cả **573 test Backend và 401 subtest PASS**, không còn FAIL/ERROR/SKIP/BLOCKED; FIX01–FIX09 đã xử lý hoặc xác minh. **12/12 test seed** PASS riêng và trong full. Giữ đầy đủ test/assertion cũ, không nới validation khai giảng/lập lịch và không seed demo.

Không còn blocker kỹ thuật trong phạm vi 8A đã kiểm chứng. **58 ca browser và static/build/migration rỗng PASS từ lượt trước được tái sử dụng**, có hash source tương ứng không đổi; không chạy lại các nhóm này theo yêu cầu tiết kiệm thời gian. Vẫn chưa xác minh nguyên nhân tăng một phiên đăng nhập demo ở lượt trước; không xóa/sửa phiên đó, phần bổ sung seed chỉ dùng PostgreSQL test. Các cảnh báo dependency/SQLite nêu trên không làm test thất bại. Đây là sửa seed legacy cho 8A, chưa xây bộ seed mới hoặc chuẩn hóa dữ liệu demo theo Phase 8B.

Dừng tại Phase 8A. Chưa triển khai database sạch/seed mới Phase 8B, QA thực tế/UI/UX Phase 8C hoặc deployment production.
