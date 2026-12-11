# Pororo English — Báo cáo QA toàn hệ thống trước triển khai LMS

**Ngày kiểm thử 08/12/2026, múi giờ Việt Nam. Khuyến nghị tạm hoãn phê duyệt triển khai LMS.** Luồng từ tạo lớp đến ghi danh, thời khóa biểu, điểm danh và nhập điểm chạy được với bốn tài khoản độc lập. Hai trở ngại lớn nhất là API kết thúc lớp trả HTTP 500 khi thiếu xác nhận điểm cuối kỳ và bộ hồi quy hiện có thất bại trước khi đến nhiều assertion nghiệp vụ. Chưa quan sát mất dữ liệu trong ca kết thúc lớp. Admin có thể kết thúc đúng quy trình sau khi kiểm tra và xác nhận danh sách thiếu điểm. [Ca lỗi KQ-03 và ca đối chứng KQ-05](evidence/edge.json)

## 1. Hệ thống, môi trường và bảo vệ dữ liệu

| Thành phần | Cấu hình và bằng chứng |
|---|---|
| Ứng dụng gốc | Windows, frontend Next dev trên 3000 và FastAPI trên 8000. Trang gốc và health đều HTTP 200 trước và sau QA. Kết nối chỉ đọc qua engine theo cấu hình demo xác nhận database `english_center_demo`, user `english_demo`, cổng host 5434. Kiểm chứng này dùng cấu hình ứng dụng, không lấy kết nối từ bên trong PID đang phục vụ 8000. |
| PostgreSQL QA | Khởi động lại container test có sẵn `pororo_test_db`, trước đó đã dừng. Cổng loopback 5433 ánh xạ sang 5432 trong container. Kết nối SQL thực xác nhận `english_center_test`, `english_test`, PostgreSQL 17.11. Trước kiểm thử có 0 bảng ngoài hệ thống. Database chính chạy ở 5432, demo ở 5434. |
| Cách ly ghi | Theo quyền đã cấp, tạo đúng một schema ngẫu nhiên. Kiểm tra database/user/schema trên connection của backend QA trước khi tạo bảng theo SQLAlchemy metadata. Backend QA tại 8018 dùng handler, validator, xác thực và transaction của ứng dụng. Gateway 3118 chuyển API tới 8018 và lấy tài nguyên frontend từ 3000. Phiên QA dùng khóa riêng và dữ liệu tổng hợp. |
| Fixture và thời gian | Tạo giáo viên, học viên và nhân viên riêng để kiểm tra chủ sở hữu, hai người cùng duyệt và phạm vi phân công. Fixture lịch sử gồm lớp đang học, buổi đã qua chưa chốt, buổi đã xác nhận thiếu bản ghi, ghi danh muộn, ghi danh bị hủy và lịch pending cũ. Thời gian của hệ điều hành giữ nguyên. |
| Thu hồi môi trường | Backend QA đã xóa đúng schema vừa tạo và tệp thông tin đăng nhập tạm. Truy vấn chỉ đọc sau dọn trả về **0 schema QA, 0 bảng ngoài hệ thống**. Gateway và backend QA đã dừng. Container test về `Exited (0)`, hai container chính và demo đều `healthy`. |
| Công cụ | Python 3.14.4, FastAPI 0.162.4, SQLAlchemy 2.1.8, psycopg 3.3.8, pytest 9.2.0. Node 24.16.0, Next 16.4.6, React 19.3.0, TypeScript 5.9.3, ESLint 9.39.5. Chrome 158.0.8127.108, Playwright 1.66.0-alpha-2026-11-18 từ bản đã cài, Docker CLI 29.9.2. |
| Phương pháp | Playwright với BrowserContext riêng và Chrome DevTools MCP. Đối chiếu Context7, Web Design Guidelines, Impeccable, Vercel React Best Practices và Ponytail. Không tìm thấy skill riêng tên Security Best Practices. Kiểm tra quyền dựa vào dependency FastAPI, phiên thật và dữ liệu đọc lại. Không cài dependency hoặc skill. |

Nguồn và hướng dẫn dự án đã đối chiếu gồm hai AGENTS, tài liệu bàn giao, demo, thiết kế UI, phiên đăng nhập, phòng/lịch và hai đặc tả thống kê. Những mô tả phase cũ ghi “chưa kiểm thử” được đối chiếu với kết quả chạy ngày 08/12. [Backend](../../backend/AGENTS.md) · [Frontend](../../frontend/AGENTS.md) · [Bàn giao](../PROJECT_HANDOFF_FOR_CLAUDE.md) · [Demo](../DEMO_GUIDE.md) · [UI](../UI_FOUNDATION.md) · [Phiên](../AUTH_SESSION.md) · [Phòng và khai giảng](../ROOM_ALLOCATION_BACKEND_DESIGN.md) · [Chuyên cần](../ATTENDANCE_STATISTICS_API.md) · [Kết quả](../LEARNING_RESULT_STATISTICS_API.md) · [Cơ chế cách ly thực tế](checks/isolated_server.py)

## 2. Danh mục chức năng, quyền và phụ thuộc

Kiểm kê router, dependency, model, service, màn điều hướng, component dùng chung và 22 file test Backend. OpenAPI có **95 đường dẫn, 113 cặp phương thức–đường dẫn**. Có log gọi trực tiếp cho **68/113** cặp, các request phát sinh từ UI được lưu riêng. Đường dẫn có trong danh mục thể hiện phạm vi phân tích source. Từng kết luận chạy được gắn với test case riêng. [Danh mục 113 API, quyền và handler](API_INVENTORY.md) · [Danh mục màn hình và assertion](checks/screens.cjs)

| Role | Màn hình đã mở bằng phiên của role | Hành động, quyền và điều kiện quan trọng |
|---|---|---|
| Admin, 15 | Tổng quan, khóa, lớp, phòng, phân bổ phòng, phân công, lịch, học viên, giáo viên, tư vấn viên, phê duyệt tài khoản, yêu cầu đăng ký, ghi danh, điểm danh, kết quả học tập | Quản trị danh mục và tài khoản, phê duyệt, kiểm tra sĩ số và phân công trước khai giảng, kết thúc sau đủ buổi và xử lý điểm thiếu. Admin xem kết quả, quyền ghi điểm thuộc giáo viên được giao. |
| Consultant, 6 | Tổng quan, danh sách lớp, lập lịch tuần, lịch học, yêu cầu đăng ký, danh sách ghi danh | Tra cứu lớp và tiến độ, duyệt/từ chối, hủy ghi danh khi hợp lệ, chọn phòng từng buổi, đổi/hủy/bù. Các thao tác quản lý tài khoản hoặc tạo khóa dành cho Admin. |
| Teacher, 7 | Tổng quan, lịch dạy, lớp phụ trách, điểm danh, nhập điểm, tiến độ học viên, kết quả học tập | Phạm vi theo phân công hoặc buổi phụ trách. Có thể thấy lớp được giao trước khi có lịch. Điểm danh theo roster tại thời điểm buổi học. Xác nhận sau giờ kết thúc khi đủ điểm danh. Điểm cuối kỳ phụ thuộc tiến độ giảng dạy. |
| Student, 6 | Tổng quan, lớp học của tôi, thời khóa biểu, chuyên cần, đăng ký học, kết quả của tôi | Chỉ xem lịch sử/điểm danh thuộc phạm vi cá nhân. Tìm lớp, gửi một yêu cầu mở, xem trạng thái xét duyệt và tiến độ ghi danh. Ba URL cũ mở đúng nội dung sau điều hướng. |

| Nhóm nghiệp vụ đối chiếu | Cách kiểm và giới hạn |
|---|---|
| KG01–KG08 | Đối chiếu đặc tả ngày 03/12 với preview và PUT thực, kiểm tra lớp thiếu điều kiện, phân công trước lịch, hai mẫu 246/357, lịch cũ và chỉ tiêu. Biên tuần, tháng nhuận và cuối năm kiểm riêng bằng hàm lịch production. KG-01…05, SC-01…03, SC-07, SC-09, KG-DATES. |
| DD01–DD06 | Đối chiếu phạm vi ghi danh tại đầu buổi, buổi đủ điều kiện tính mẫu số, lớp/học viên/lịch sử, vắng và thiếu bản ghi bằng DD-01…04, DD-AUDIT và GV-UI. Dữ liệu tổng lớp và cá nhân được đọc độc lập. |
| GV-DD01–GV-DD10 | Luồng giáo viên gồm điều hướng lớp, roster, lưu riêng và hàng loạt, rollback, giữ nháp, xác nhận, sửa sau xác nhận, lịch sử và khóa sửa khi kết thúc. DD-01…04, DD-AUDIT, UX-04…06, GV-UI, KQ-04. Chưa tìm thấy bảng đặc tả gắn từng số GV-DD với một điều kiện riêng trong bảy tài liệu ở docs. Phạm vi ở đây truy vết theo hành vi và source. |
| KQ01–KQ07 | Điểm 0/null, biên hợp lệ, khóa cuối kỳ, nhận xét, diện đánh giá, kết thúc có/thiếu xác nhận và phân loại sau kết thúc. KQ-01…05, GRADE-UI, SEC-WRITE. Chi tiết lịch sử không đủ timestamp/snapshot chưa có bộ đối chứng trên PostgreSQL ở đợt này. |
| Ghi danh, lịch/phòng, tài khoản | RG-01…06, REG-HISTORY, CONS-REVIEW kiểm yêu cầu → xét duyệt → ghi danh → sĩ số. SC-01…09, WS-UI, ROOM-UI kiểm phân công → khai giảng → buổi → phòng/hủy/bù. AC-01…03 và nhóm AUTH kiểm tài khoản → phê duyệt → phiên → quyền. |

## 3. Tổng số test case và phạm vi đếm

Kế hoạch gồm 547 test case. Có 109 ca đánh giá hệ thống và 438 phương thức trong suite Backend của dự án. Mỗi ca có một kết luận cuối cùng dù được chạy nhiều lần.

## 4. Số PASS, FAIL, BLOCKED và NOT RUN

| Tập kiểm thử | Tổng | PASS | FAIL | BLOCKED | NOT RUN |
|---|---:|---:|---:|---:|---:|
| Sổ QA hệ thống, gồm trình duyệt, API thật, biên lịch và phần chưa kiểm được | 109 | 99 | 6 | 2 | 2 |
| Suite Backend hiện có, đếm từng phương thức | 438 | 48 | 342 | 48 | 0 |
| **Tổng** | **547** | **147** | **348** | **50** | **2** |

Đầu tiên kiểm kê quy tắc và quyền, sau đó xác minh DB, chạy suite có sẵn, chạy chuỗi dữ liệu bốn role, tách fixture theo thời gian, rồi kiểm bất thường, bàn phím, màn hình và truy vấn. Trong sổ QA, 34 ca mở màn hình chỉ xác nhận hiển thị đúng nội dung và điều hướng. Các ca ghi nghiệp vụ có assertion riêng. Kiểm TypeScript và ESLint đều kết thúc mã 0, ghi riêng ngoài tổng trên. [109 test case có bước, kỳ vọng, thực tế và bằng chứng](QA_CASES.md)

Suite có sẵn chạy trên SQLite trong RAM đã được cho phép. Pytest in `356 failed, 51 passed, 48 skipped, 92 warnings, 95 subtests passed in 27.63s`. Tổng 438 là số phương thức từ JUnit, gồm kết quả các subtest của từng phương thức. Một phương thức có subtest hỏng mang FAIL một lần. 48 phương thức yêu cầu cấu hình PostgreSQL riêng mang BLOCKED. Các fixture PostgreSQL của suite có vòng đời tạo schema riêng, vượt giới hạn một schema đã duyệt. Các test nghiệp vụ PostgreSQL tự chạy trong schema đã duyệt được tính ở dòng sổ QA. [438 kết quả theo file và phương thức gốc](SUITE_REGRESSION.md) · [Kết quả JUnit đã rút gọn](evidence/pytest-methods.json)

Trong 342 phương thức FAIL, 330 có sai lệch đầu tiên là HTTP 401, 11 gặp từ chối lịch fixture và một ca áp seed lần hai nhận 1 thay vì 0. Vì nhiều test chưa qua bước chuẩn bị, con số 342 không cho biết có bao nhiêu lỗi nghiệp vụ độc lập. Sáu FAIL của sổ QA tương ứng sáu sai lệch quan sát được. Kết quả chạy lại dùng cùng ID logic khi sửa điều kiện chờ, bộ chọn hoặc kỳ vọng trạng thái phiên của chính mã QA. Các log chạy trước vẫn được giữ. Trường hợp khóa inactive đã quan sát được HTTP 201 và mang BLOCKED ở bước kết luận do thiếu quy tắc phê duyệt.

## 5. Kết quả theo role

| Role | Kết quả đã xác minh | Sai lệch hoặc giới hạn |
|---|---|---|
| Admin | 15/15 màn mở đúng. Tạo khóa và lớp bằng form rồi đọc lại. Sửa/xóa khóa, lớp và phòng tổng hợp, giữ lớp có lịch sử. Phân công, xét duyệt nhân viên, cập nhật hồ sơ ba nhóm, khóa/mở lại, theo dõi ghi danh và hai nhóm thống kê. | API kết thúc lớp có nhánh lỗi 500. Các màn tổng quan và phần giao diện kết quả tạm hoãn chỉ được kiểm hồi quy truy cập. [Quản lý](evidence/management.json) · [Form Admin](evidence/planning-ui.json) · [Kết thúc lớp](evidence/edge.json) |
| Consultant | 6/6 màn mở đúng. Tìm lớp theo tên và mở tiến độ. Duyệt bằng modal, đọc lại ghi danh từ Student. Chọn ô lịch tuần, kiểm Teacher và Student thấy cùng phòng. Đổi phòng, đọc lý do, hủy và xếp buổi bù bằng menu thật. | Bộ lọc khóa học bị khóa. Bộ lọc ghi danh thiếu lớp đã kết thúc khi lớp đó vắng trên trang hiện tại. [Duyệt và điều hướng](evidence/interaction.json) · [Lập lịch](evidence/planning-ui.json) · [Đổi phòng đến học bù](evidence/room-ui.json) |
| Teacher | 7/7 màn mở đúng. Thấy lớp chưa có lịch, mở roster, batch và lưu riêng qua UI, giữ nháp khi đổi màn, xác nhận qua modal, đọc lịch sử từng người. Nhập 7,5 và nhận xét qua UI, khóa cuối kỳ đúng giai đoạn. Điểm cuối kỳ hợp lệ và kết quả sau hoàn thành được kiểm thêm qua API. | Chưa kiểm nháp khi access hết hạn ngay giữa thao tác. [Điểm danh, điều hướng](evidence/screens.json) · [Nhập điểm](evidence/followup.json) · [Xác nhận](evidence/interaction.json) |
| Student | 6/6 màn mở đúng. Tìm lớp, gửi yêu cầu, thấy lịch sử và trạng thái, mở modal lớp, xem tuần, lọc chuyên cần theo trạng thái, thấy empty state và dùng URL cũ. | Modal lớp mất vị trí focus khi đóng. Trường hợp khóa ngừng hoạt động cần quyết định tuyển sinh. [Đăng ký](evidence/lifecycle.json) · [Focus, URL cũ](evidence/followup.json) |

## 6. Luồng tích hợp bốn role

| Các bước trong yêu cầu | Dữ liệu, thao tác và kết quả |
|---|---|
| 1–3. Tạo khóa/lớp, giao giáo viên, kiểm trước khi có lịch | Admin tạo khóa và lớp pending, phân công Teacher. Teacher thấy đúng lớp với 0 buổi. Preview báo thiếu sĩ số, PUT sớm trả 409. KG-01…03, ADM-FORM. |
| 4–6. Yêu cầu, duyệt, ghi danh và sĩ số | Student gửi trên UI. Cùng lớp và lớp khác trong khi đang có yêu cầu mở đều 409. Hai context nhân viên duyệt cùng yêu cầu cho 200/409, đúng một ghi danh active. Bốn role đối chiếu được cùng lớp. Yêu cầu approved vẫn giữ lịch sử sau hủy ghi danh. RG-01…06, CONS-REVIEW. |
| 7–10. Khai giảng và lập lịch | Mở ngày 08/12 theo giờ Việt Nam. Lớp 246 bắt đầu 14/12/2026, dự kiến kết thúc 13/01/2027. Lớp 357 bắt đầu 15/12. Không tự sinh buổi. Consultant lập tuần, Teacher và Student thấy cùng ID buổi/phòng. KG-04, SC-01…03, SC-07, SC-09, WS-UI. |
| 11–12. Điều phối phòng và học bù | R1 → R2 cập nhật ở hai role, gọi lại với phòng kỳ vọng cũ trả 409, audit có lý do. Hủy rồi bù tạo đúng liên kết buổi gốc. Kiểm thêm trùng phòng, trùng giáo viên ở phòng khác, hết quota, gửi bù hai lần, phòng không hợp lệ. SC-04, SC-06…09, ROOM-UI. |
| 13–16. Điểm danh, xác nhận, chuyên cần | Dùng buổi lịch sử đã qua giờ. Batch chứa một học viên không đủ điều kiện trả 409, đọc lại 0 dòng. Batch hợp lệ ghi 3 dòng, sửa một người giữ nguyên hai người khác. Xác nhận thiếu/trùng bị chặn. Admin thấy 2/3 có mặt, Teacher và Admin cùng một lượt vắng, Student được đối chiếu thấy đúng một lượt vắng. Fixture thiếu bản ghi cho 3 missing và 0 absent. DD-01…04, DD-AUDIT, UX-04, GV-UI. |
| 17–19. Điểm, kết thúc và dữ liệu lịch sử | −1 và 11 trả 422, 0 phân biệt với null, nhập cuối kỳ sớm bị chặn. Thiếu buổi xác nhận không kết thúc được. Đủ buổi nhưng thiếu xác nhận danh sách điểm nhận 500. Xem lại rồi xác nhận đúng trả 200. Bốn học viên thuộc diện đánh giá gồm một đạt, một không đạt, hai chưa đánh giá. Sau kết thúc, ghi điểm/điểm danh/lịch bị chặn và vẫn tra được lịch sử. KQ-01…05. |

Phần lập lịch tương lai và phần hoàn thành lịch sử dùng các lớp độc lập vì ngày bắt đầu giảng dạy ở tuần kế tiếp. Các thao tác qua giao diện và các lệnh HTTP trực tiếp từ context đã đăng nhập đều dùng Backend thật. Không tạo kết quả PASS bằng response giả. [Luồng chính và ngoại lệ](evidence/lifecycle.json) · [Các ca đối chứng](evidence/edge.json) · [Lịch và xung đột giáo viên](evidence/management.json)

## 7. Phân quyền, bảo mật và tính toàn vẹn

| Tình huống | Quan sát |
|---|---|
| URL và quyền server | Consultant mở URL Admin trở về màn phù hợp. Gọi API tạo khóa và đọc quản lý giáo viên từ Consultant trả 403. Đọc lại tổng số khóa giữ nguyên. |
| Chủ sở hữu bản ghi | Student ngoài phạm vi đọc yêu cầu thuộc người khác nhận 404. Lọc attendance bằng ID học viên khác nhận 403. Teacher thứ hai đọc lớp ngoài phân công nhận 403. |
| Ghi ngoài phạm vi | Hai thao tác Teacher ngoài lớp sửa điểm danh và Admin ghi điểm đều trả 403. Teacher được giao đọc trước/sau cho cùng tập bản ghi và dữ liệu không đổi. |
| Tài khoản và phiên | Teacher và Consultant mới phải được duyệt. Khóa tài khoản làm phiên cũ nhận 401 và login mới nhận 403. Mở khóa đăng nhập thành công. Reload và hai tab có cùng tài khoản, logout một tab đưa cả hai về login, access cũ nhận 401. |
| Hết hạn, refresh và ghi trùng | Tiến trình QA riêng đặt TTL access 1 phút, chờ hết hạn thật. Chuỗi `me 200 → me 401 access_expired → refresh 200 → me 200 → logout 204`. Duyệt đồng thời chỉ tạo một ghi danh. Sửa điểm danh trùng không nhân bản hàng, xác nhận trùng 409, đổi phòng với trạng thái cũ 409. |

Các kiểm tra đối chiếu tài nguyên thuộc những tài khoản fixture khác nhau trên các endpoint nêu trên. Bộ kiểm tra chưa bao phủ mọi tổ hợp ID, bộ lọc teacher_id, endpoint và role. Hạn tuyệt đối 12 giờ trên trình duyệt còn ở NOT RUN. [Phạm vi và từ chối](evidence/lifecycle.json) · [Đối chiếu trước/sau](evidence/followup.json) · [Nhiều tab](evidence/screens.json) · [Ca hết hạn thật](checks/expiry.py)

## 8. HCI và UX/UI theo Nielsen

| Nguyên tắc | Quan sát và nhận xét |
|---|---|
| 1. Hiển thị trạng thái | Chờ API tới khi danh sách hết trạng thái tải. Khi đưa riêng BrowserContext offline, lịch hiển thị lỗi. Sau kết nối lại, hai GET trả 200, cảnh báo biến mất, ô lịch dùng được. [Ảnh trạng thái lỗi](evidence/schedule-offline.png) · [Chạy phục hồi](evidence/retry.json) |
| 2. Phù hợp thực tế | Đối chiếu trên lịch thấy nhãn buổi chính khóa, học bù, lý do hủy/đổi phòng. QA A2-02 có thể xuất hiện trong cả danh mục và lịch sử, nhưng trạng thái open_request/enrolled phản ánh đúng bước và gửi lại bị chặn. Cần chốt riêng cách tuyển sinh khi khóa inactive. |
| 3. Kiểm soát và tự do | Modal lớp giữ focus trong mười lần Tab và Escape đóng được. Sau khi đóng, focus về BODY. Hộp xác nhận rời màn điểm danh giữ được bản nháp khi người dùng ở lại. [Ảnh focus sau Escape](evidence/student-focus-after-dialog.png) |
| 4. Nhất quán | Hệ thống dùng chung bảng, nút, badge trạng thái, modal và kiểu chữ giữa các role. Admin và Consultant có thể dùng chung giao diện ghi danh nhưng nguồn danh sách lớp khác nhau, gây chênh bộ lọc. |
| 5. Ngăn ngừa lỗi | UI giáo viên khóa điểm cuối kỳ khi chưa đủ điều kiện. Backend kiểm roster, sức chứa và lượt lưu trùng. Nhánh kết thúc lớp 500 làm mất thông báo nghiệp vụ có thể giúp Admin sửa thao tác. |
| 6. Nhận biết | Dropdown khóa bị vô hiệu hóa dù người dùng có nhiều khóa. Bộ lọc ghi danh Consultant còn phụ thuộc trang đang xem. [Ảnh bộ lọc khóa](evidence/consultant-course-filter.png) · [Ảnh lớp đã kết thúc](evidence/consultant-completed-class-filter.png) |
| 7. Linh hoạt, hiệu quả | Điểm danh hàng loạt rồi chỉnh một dòng, lọc lịch sử theo trạng thái, chuyển tuần và phân trang đều dùng được. Ở mobile, Tab đầu tiên có thể rơi vào “Đóng menu” bên ngoài viewport khi menu đóng. [Ảnh mobile](evidence/mobile-hidden-focus.png) |
| 8. Thẩm mỹ và tối giản | Bốn màn vận hành × ba viewport 390×844, 768×1024, 1440×900 có 0/12 mẫu tràn ngang toàn tài liệu. 7/12 mẫu dùng vùng cuộn ngang nội bộ. Một nút chính có tương phản chữ trắng trên RGB(8,127,144) là 4,72:1. Đây là phép đo cục bộ. |
| 9. Khắc phục lỗi | Retry khi mạng trở lại hoạt động. Thống kê phân biệt thiếu bản ghi với vắng. Riêng API kết thúc thiếu xác nhận trả nội dung ngoài JSON khiến client thiếu danh sách học viên cần xử lý. |
| 10. Trợ giúp và hướng dẫn | Form học bù giải thích điều kiện phòng, ca và chỉ tiêu. Modal lưu nháp/đổi phòng thể hiện hệ quả trước khi xác nhận. Nhận xét chuyên gia là cần đưa thông tin khắc phục vào đúng chỗ lỗi kết thúc lớp xuất hiện. |

Các số viewport, focus, tỷ lệ màu và mã HTTP đến từ automation. Nhận xét về độ rõ ràng, tính nhất quán và bố cục là đánh giá chuyên gia. Chưa có nghiên cứu với người dùng thật, kiểm toàn bộ độ tương phản, screen reader hoặc đo dư khoảng trắng cuối từng màn. [Mẫu responsive](evidence/interaction.json) · [Tương phản và focus](evidence/followup.json)

## 9. Hiệu năng và lỗi trình duyệt

| Phép đo | Kết quả | Điều kiện |
|---|---|---|
| Điều hướng 34 màn | Trung vị 398,5 ms, p95 mẫu 524 ms, khoảng 334–561 ms | Từ bắt đầu điều hướng đến heading đúng role xuất hiện. Gồm tải lại trang và khôi phục phiên, không đại diện thời điểm hoàn tất toàn bộ nội dung. |
| API trong phiên rà UI | 173 phản hồi, trung vị 31 ms, p95 mẫu 145 ms, khoảng 11–221 ms. 172 HTTP 200, một 204, 0 lỗi console/pageerror được ghi nhận ở lần quét này. | Chrome `responseStart` tính từ đầu request. Các ca bất thường cố ý và ca 500 thuộc đợt chạy riêng. [Log mạng](evidence/ui-network.json) |
| Form đăng nhập công khai | Một mẫu DevTools có DOMContentLoaded 319 ms, load 610 ms và 32 tài nguyên. Refresh chưa có cookie trả 401, sau đó form hiển thị. | Next dev trên localhost. Quan sát request tải chunk giao diện trong dev. Chưa đo bundle production hoặc cache CDN. |
| Tìm kiếm, trang và tuần | Với 50 lớp, tìm mất 452 ms tính cả debounce, trang kế 77 ms, chuyển tuần 92 ms. Hai trang có 10 lớp khác nhau. | Từ thao tác tới response, một mẫu mỗi tương tác. [PF-02](evidence/interaction.json) |
| Chi phí danh mục lịch | 9 lớp cần 23 câu SQL, 13 lớp cần 31. Tăng 2 câu SQL/lớp ở mẫu đo. Đọc source còn thấy danh mục lớp được nạp lại cùng dữ liệu tuần khi chuyển tuần. | Cùng tài khoản, cùng endpoint, thêm đúng bốn lớp qua API. Chỉ một request danh mục từ browser vẫn có thể gây nhiều round trip phía DB. [PF-01](evidence/edge.json) |

Máy dev Windows, Chrome headless, frontend Next dev đã được làm nóng, FastAPI và PostgreSQL trên cùng máy, không giới hạn băng thông/CPU. p95 lấy phần tử ở vị trí floor((n−1)×0,95) sau khi sắp xếp. Thử hai nhân viên duyệt đồng thời dùng để kiểm tính nhất quán. Chưa đo tải đồng thời lớn, p95 production, cold start hoặc dữ liệu quy mô trung tâm thực.

## 10. Danh sách lỗi và ảnh hưởng

Không ghi nhận P0 trong các ca đã chạy. Có **1 P1 và 5 P2** thuộc sản phẩm. Hai vấn đề chất lượng bộ kiểm thử được theo dõi riêng bên dưới. Các file liệt kê là vị trí cần điều tra.

| ID | Mức | Tái hiện, kỳ vọng và thực tế | Ảnh hưởng, hướng xử lý và bằng chứng |
|---|---|---|---|
| KQ-03 | P1 | Admin mở lớp ongoing đã đủ số buổi xác nhận, còn 2 học viên thiếu final. GET completion-check ra 2. PUT completed khi chưa xác nhận phải trả 409 JSON cùng thông tin cần xử lý. Thực tế HTTP 500 ngoài JSON. GET lại lớp vẫn ongoing. | Client mất hướng dẫn xác nhận và không phân biệt lỗi nghiệp vụ với lỗi server. Kiểm tra cách serialize UUID trong detail của `require_missing_final_confirmation`. Thêm hồi quy cho thiếu, cũ và đúng xác nhận. Endpoint `GET /admin/classes/{id}/completion-check`, `PUT /admin/classes/{id}`. [Bằng chứng](evidence/edge.json) · [Service](../../backend/app/services/learning_result_statistics.py#L232) · [Handler](../../backend/app/api/classes.py#L332) |
| UX-01 | P2 | Consultant có nhiều khóa, mở Danh sách lớp và thử chọn Khóa học. Mong lọc được danh sách. Select thực tế disabled và thông báo chưa có dữ liệu khóa. | Tư vấn viên phải dò theo tên. Xác định nguồn khóa có quyền đọc cùng dữ liệu lọc, kiểm lựa chọn rồi trả đúng tập lớp. Endpoint liên quan `GET /scheduling/classes`. [Ảnh](evidence/consultant-course-filter.png) · [Component](../../frontend/src/features/consultant/consultant-views.tsx#L124) |
| EN-CAT | P2 | Tạo lịch sử ghi danh của một lớp completed. Mở danh sách ghi danh ở trang không chứa lớp đó và kiểm dropdown. Admin có thể chọn lớp, Consultant không tìm thấy mục tương ứng. | Mất lối tra cứu trực tiếp theo lớp lịch sử. Dùng danh mục lớp có ghi danh mà role được phép tra, độc lập với trang hiện tại. Endpoint `GET /scheduling/classes`, `GET /staff/enrollments`. [Ảnh](evidence/consultant-completed-class-filter.png) · [Nguồn tùy chọn](../../frontend/src/features/registration/admin-enrollment-manager.tsx#L41) · [Danh sách](../../frontend/src/features/registration/admin-enrollment-list.tsx) |
| UX-02 | P2 | Student dùng bàn phím mở chi tiết lớp rồi Escape. Mong quay về nút vừa mở. Sau hai khung render, phần tử đang focus là BODY. | Người dùng bàn phím phải tìm lại thẻ lớp. Kiểm vòng đời modal và việc khôi phục đúng trigger còn tồn tại. Giao diện `?view=my-classes`, không có API ghi. [Ảnh](evidence/student-focus-after-dialog.png) · [Modal](../../frontend/src/components/ui/modal.tsx) · [Màn lớp](../../frontend/src/features/student/student-classes.tsx) |
| UX-07 | P2 | Ở 390×844, menu đóng, nhấn Tab đầu tiên. Mong focus nằm trên điều khiển nhìn thấy. Thực tế focus vào “Đóng menu” ở ngoài viewport. | Người dùng bàn phím mất dấu vị trí thao tác. Kiểm trạng thái `inert` hoặc khả năng focus của cây sidebar khi ẩn, kiểm cả mở và đóng lại. Lỗi UI, không có API ghi. [Ảnh](evidence/mobile-hidden-focus.png) · [Sidebar](../../frontend/src/components/layout/admin-sidebar.tsx#L89) |
| PF-01 | P2 | Consultant GET danh mục, thêm bốn lớp rồi GET lại. Số SQL dự kiến ổn định theo trang. Thực tế tăng 23 → 31. | Lịch tuần sẽ đắt hơn khi tích lũy lớp. Điều tra truy vấn tiến độ trong vòng lặp, gom nhóm phép đếm và đo lại đường đọc danh mục khi chuyển tuần. Endpoint `GET /scheduling/classes`. [Phép đo](evidence/edge.json) · [Router](../../backend/app/api/scheduling.py#L54) · [Trang tuần](../../frontend/src/features/scheduling/admin-session-week.tsx#L99) |

| ID chất lượng suite | Mức | Tái hiện, ảnh hưởng và hướng xử lý |
|---|---|---|
| QA-AUTH | P1 | Chạy suite hiện có với fixture SQLite RAM. 330 phương thức có sai lệch đầu tiên là 401. Ví dụ helper test khóa học ký access trực tiếp, trong khi dependency hiện đọc sid và phiên DB còn hiệu lực. Nhiều assertion chức năng không được thực thi. Dùng fixture đăng nhập thật hoặc tạo phiên hợp lệ đúng contract và chạy lại trước khi phân loại lỗi còn lại. Liên quan các API có xác thực, gồm `/admin/courses`. [Helper](../../backend/tests/test_courses.py#L156) · [Dependency](../../backend/app/core/dependencies.py#L21) · [Danh sách thực tế](SUITE_REGRESSION.md) |
| QA-SEED | P2 | Trong suite RAM, 11 phương thức gặp SlotRejected 409 ở lịch của lớp còn pending. Ca áp seed lần hai có assertion riêng nhận 1 thay vì 0, nguyên nhân chi tiết còn mở. Fixture cũ khó dùng để nghiệm thu KG mới. Đối chiếu thứ tự khai giảng/lập lịch trong fixture, kiểm riêng tính lặp, rồi chạy trên bản sao cách ly. Không suy diễn trạng thái của database demo hiện tại từ lỗi fixture. [Suite seed](../../backend/tests/test_seed_demo.py#L196) · [Sổ kết quả](SUITE_REGRESSION.md) |

## 11. Những vấn đề nghiệp vụ cần quyết định

**Khóa ngừng hoạt động, lớp còn pending.** Đã vô hiệu hóa khóa trong fixture khi lớp cũ vẫn pending. Student vẫn thấy lớp và tạo yêu cầu mới HTTP 201. Quy tắc nguồn kiểm tình trạng lớp, ca và sức chứa. Chưa có quyết định rõ khóa ngừng hoạt động có phải ngừng tuyển sinh các lớp cũ hay chỉ ngăn mở lớp mới. Cần chốt cả đối tượng đã có yêu cầu trước ngày ngừng. OBS-01 mang BLOCKED về tiêu chí nghiệm thu. [Bằng chứng](evidence/lifecycle.json) · [Kiểm tra khả dụng](../../backend/app/api/registration_common.py#L22)

**A2-02 và lịch cũ.** Sau khi gửi, danh mục và lịch sử có thể cùng hiển thị QA A2-02. Danh mục báo open_request/enrolled, Backend không tạo yêu cầu trùng. Số liệu không cho thấy lỗi ghi danh trùng. Với lớp pending có buổi cũ 09/11, preview chỉ ra buổi không hợp lệ, khai giảng bị từ chối và buổi còn nguyên. Đây là cơ sở để bộ phận vận hành xử lý lịch cũ trước khi mở lớp. [RG-02, RG-04 và KG-05](evidence/lifecycle.json)

## 12. Thứ tự khắc phục và nghiệm thu lại

1. Sửa nhánh kết thúc lớp thiếu xác nhận và chạy lại KQ-03, KQ-05, KQ-04 trên PostgreSQL. Tiêu chí là phản hồi 409 đọc được, lớp còn ongoing khi yêu cầu bị từ chối, xác nhận đúng mới chuyển completed.
2. Khôi phục fixture xác thực và thứ tự chuẩn bị lịch trong suite. Phân loại lại các assertion còn đỏ sau khi vượt qua bước xác thực. Kiểm riêng ca áp seed lặp.
3. Thống nhất quy tắc khóa inactive, rồi hoàn thiện hai bộ lọc Consultant. Dùng chung fixture có lớp pending, ongoing, completed và lớp nằm ngoài trang đầu cho cả Admin và Consultant.
4. Sửa focus modal/sidebar và chạy lại bằng bàn phím tại hai đầu viewport. Gom truy vấn danh mục lịch, đo lại cùng fixture 9/13/50 lớp và trên quy mô vận hành mục tiêu.

## 13. Mức độ sẵn sàng trước khi triển khai LMS

Nghiệp vụ hằng ngày đã có bằng chứng chạy được qua bốn role trên PostgreSQL, gồm cả rollback, cập nhật liên vai trò và bảo toàn lịch sử. **Chưa đủ cơ sở phê duyệt triển khai LMS trên nền hiện tại** khi sai lệch P1 ở API còn tái hiện và suite hồi quy chưa đủ tin cậy để phát hiện lỗi mới sau tích hợp. Các trang Dashboard và giao diện Kết quả học tập tạm hoãn chỉ được tính hồi quy truy cập. LMS và AI chưa triển khai nằm ngoài đợt nghiệm thu.

## 14. Những phần chưa thể kiểm thử và lý do

| Phần còn mở | Trạng thái hoặc lý do |
|---|---|
| Quy tắc tuyển sinh khóa inactive, nâng cấp DB lịch sử | 2 BLOCKED trong sổ hệ thống, lần lượt do thiếu quyết định và thiếu bản sao lịch sử được cấp quyền nâng cấp. QA dùng metadata sạch. Chưa xác nhận khả năng nâng cấp Alembic trên dữ liệu triển khai. |
| 48 phương thức PostgreSQL của suite cũ | BLOCKED theo điều kiện fixture/schema của suite. Ca khóa đồng thời ở luồng duyệt đã được chạy độc lập trên PostgreSQL. Chưa bao phủ toàn bộ trường hợp tranh chấp trong suite. |
| Tuổi phiên trọn 12 giờ và giữ nháp khi refresh tự động giữa thao tác | 2 NOT RUN. Đã kiểm riêng access hết hạn thật, refresh, logout nhiều tab, giữ nháp khi đổi màn và theo dõi dữ liệu sau khi lưu. |
| Phạm vi khác | Chưa có kiểm chứng đầy đủ mọi endpoint × role × ID, mọi dữ liệu legacy, Safari/Firefox, thiết bị vật lý, screen reader, usability với người thật, nhiều nghìn bản ghi hoặc tải production. Các mục này không được cộng vào PASS. |

Mã mới, ảnh và kết quả thuộc thư mục QA. Đợt này dùng thư viện Playwright đã cài cùng MCP, không dùng runner Playwright Test. Bằng chứng giao diện là ảnh, phản hồi HTTP đã rút gọn và assertion theo ca. Các sự kiện môi trường, DevTools và đầu ra các kiểm tra độc lập được ghi trong [sổ đo runtime](evidence/runtime.md). Không sửa mã nghiệp vụ, UI, API contract hoặc test cũ. Không commit, push hay thay đổi dữ liệu gốc/demo.