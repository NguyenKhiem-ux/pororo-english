# FIX01 — Kết thúc lớp và giải trình điểm cuối kỳ

**KQ-03, KQ-04 và KQ-05 đều PASS trên PostgreSQL 17.11.** Cả 15 trường hợp nghiệm thu của FIX01 đều PASS sau khi chạy lại ca giao diện Teacher. Admin chỉ kết thúc được lớp đã hoàn thành giảng dạy. Nếu còn học viên thuộc diện đánh giá thiếu điểm cuối kỳ, mỗi người phải có lý do do giáo viên phụ trách lưu và Admin phải xác nhận danh sách hiện tại. [Kết quả ba ca QA gốc](evidence/fix01-kq.json)

## 1. Nguyên nhân KQ-03

Đã tái hiện trực tiếp bằng phiên bản FastAPI 0.162.4 đang cài. Service cũ tạo `HTTPException(status_code=409)` với UUID của PostgreSQL nằm trong `detail.missing_final_students[].student_id`. Handler ngoại lệ đưa `exc.detail` thẳng vào `JSONResponse`. Quá trình dựng response phát sinh **TypeError: Object of type UUID is not JSON serializable**. Do đó GET preview qua response model vẫn thành công, còn PUT bị trả 500 khi đi vào nhánh từ chối. Bản sửa tạo chuỗi ID ngay khi lập danh sách dùng chung cho preview, mã xác nhận và lỗi. Đã kiểm tra nội dung JSON của PUT trên API thật, cả trước và sau khi giáo viên giải trình. [Hiện tượng trước FIX01](evidence/edge.json) · [Service sau sửa](../../backend/app/services/learning_result_statistics.py) · [Bằng chứng sau sửa](evidence/fix01.json)

## 2. Thay đổi nghiệp vụ và contract

| Thành phần | Hành vi sau FIX01 |
|---|---|
| Dữ liệu | Một cột nullable `learning_results.missing_final_reason VARCHAR(1000)`. Migration `c741e8d923af` nối sau `b8d2f6a91c30`, không đặt giá trị mặc định và không cập nhật dữ liệu cũ. |
| PATCH kết quả, riêng và batch | Cùng sử dụng kiểm quyền Teacher phụ trách, khóa lớp và kiểm ghi danh active. Bỏ qua field nếu muốn giữ giá trị cũ, gửi null để xóa, gửi chuỗi 1–1.000 ký tự sau trim để lưu. Chuỗi trắng trả 422. Có thể lưu điểm giữa kỳ hoặc nhận xét khi chưa có giải trình. Batch có một hàng sai sẽ rollback cả lượt. |
| Khi có điểm cuối kỳ | Ghi điểm, kể cả 0, xóa lý do cũ trong cùng transaction. Nếu gửi lý do có nội dung cho học viên đã có điểm hoặc gửi cùng một điểm khác null, API trả 409 để người gọi sửa yêu cầu. Nhận xét học tập độc lập. |
| GET completion-check | Trả danh sách học viên thiếu final cùng `missing_final_reason` và `unexplained_missing_final_count`. Khi chưa giải trình hết, `can_complete_class=false` và mã xác nhận null. Roster và công thức thống kê giữ nguyên. |
| PUT kết thúc | Dưới khóa lớp, Backend kiểm lại giảng dạy, diện đánh giá, danh sách thiếu và lý do. Thiếu giải trình trả 409 JSON với `MISSING_FINAL_REASONS_REQUIRED`. Nếu chưa xác nhận hoặc mã sai/cũ, trả 409 JSON với `MISSING_FINAL_SCORES_CONFIRMATION_REQUIRED`. Mã gắn lớp, roster và cặp ID học viên–lý do. Nếu đã đủ điểm, không cần gửi mã. |
| Lịch sử và phạm vi đọc | Khi kết thúc thành công, học viên có final null vẫn “Chưa đánh giá”. API kết quả cá nhân giữ nguyên các trường công khai. Lý do có trong roster quản lý, phản hồi PATCH và màn Admin. Lớp completed trước migration vẫn tra cứu theo dữ liệu cũ. |

Thay đổi chỉ thêm trường và siết điều kiện kết thúc theo FIX01. Các endpoint giữ nguyên đường dẫn và phương thức. [Đặc tả đã cập nhật](../LEARNING_RESULT_STATISTICS_API.md)

## 3. Giao diện Teacher và Admin

**Teacher** mở bảng nhập điểm và mở mục **Lý do thiếu điểm cuối kỳ** trong hàng học viên. Teacher có thể lưu giải trình với điểm cuối kỳ trống và mở lại để xem hoặc sửa. Bảng hiện tại chỉnh theo hàng, nên dùng chung nút Lưu và cơ chế nháp của hàng. Khi đã nhập điểm cuối kỳ, trường giải trình ẩn. [Ảnh bảng điểm](evidence/fix01-teacher-reason.png)

**Admin** mở **Hoàn thành lớp**. Modal hiển thị số buổi đã xác nhận, số học viên thuộc diện đánh giá, danh sách thiếu điểm, lý do và nhãn “Đã giải trình” hoặc “Chưa giải trình”. Nếu còn người chưa giải trình, modal khóa xác nhận và hướng dẫn liên hệ Teacher. Khi điều kiện thay đổi sau lúc mở, PUT trả 409, modal lấy lại dữ liệu và Admin phải đánh dấu lại. [Còn thiếu lý do](evidence/fix01-admin-blocked.png) · [Xác nhận cũ](evidence/fix01-admin-stale.png) · [Đủ điều kiện](evidence/fix01-admin-ready.png)

## 4. Kết quả nghiệm thu

| # | Hành vi đã kiểm | Trạng thái | Kết quả quan sát |
|---:|---|---|---|
| 1 | Thiếu số buổi giảng dạy | PASS | PUT trả 409 JSON, lớp vẫn ongoing. |
| 2 | Đủ số buổi và đủ final | PASS | Bốn học viên có điểm, preview không yêu cầu mã, PUT trả 200 completed. |
| 3 | Thiếu điểm và thiếu lý do | PASS | Hai người chưa giải trình, dù đã có nhận xét thường. PUT trả 409 JSON đúng mã, đối chiếu toàn bộ roster trước/sau trùng nhau. |
| 4 | Lý do không hợp lệ và rollback batch | PASS | Toàn khoảng trắng và 1.001 ký tự trả 422. Batch có một người đã hủy ghi danh trả 409 và không ghi một phần. |
| 5 | Teacher phụ trách tạo và sửa lý do | PASS | Lưu riêng bằng giao diện, giữ nháp ở hàng khác. PATCH riêng cập nhật, PATCH batch lưu lý do người thứ hai. Sau reload thấy đúng nội dung đã lưu. |
| 6 | Teacher ngoài phân công sửa lý do | PASS | Teacher khác và Admin đều nhận 403 khi PATCH, dữ liệu không đổi. |
| 7 | Đủ lý do nhưng Admin chưa xác nhận | PASS | 409 JSON có danh sách, ID và lý do của cả hai học viên. Lớp vẫn ongoing. |
| 8 | Mã xác nhận không hợp lệ | PASS | Cả mã sai định dạng và mã đủ 64 ký tự nhưng sai giá trị đều nhận 409 JSON. |
| 9 | Teacher đổi lý do sau khi Admin xem | PASS | Mã thay đổi. Submit từ modal cũ nhận 409, modal tải lý do mới và bỏ dấu xác nhận trước. |
| 10 | Đủ điều kiện và xác nhận hợp lệ | PASS | Admin đọc hai lý do, đánh dấu và kết thúc qua UI. PUT trả 200, lớp completed. |
| 11 | Phân biệt 0 và null | PASS | Điểm 0 lưu thành công, tự xóa lý do cũ và loại học viên khỏi danh sách thiếu. |
| 12 | Thiếu final sau khi kết thúc | PASS | Bốn người thuộc diện gồm một đạt, một không đạt và hai chưa đánh giá. |
| 13 | Khóa ghi sau completed | PASS | Server từ chối thay lý do, sửa điểm, ghi điểm danh và lập lịch. Roster kết quả giữ nguyên. |
| 14 | Student xem lịch sử | PASS | Đọc được chi tiết lớp, chuyên cần và kết quả cá nhân null với trạng thái not_evaluated. |
| 15 | Lớp completed trước migration | PASS | Tạo bản ghi ở schema phiên bản trước, áp migration thật rồi đọc lại qua API. Điểm giữa kỳ 0, final null, nhận xét và trạng thái completed được bảo toàn. |

**Tổng nghiệm thu bắt buộc: 15 PASS, 0 FAIL, 0 NOT RUN.** Kiểm thêm UI Admin khi còn thiếu giải trình cho kết quả PASS. Lần chạy đầu của ca 5 dừng ở bộ chọn Playwright sau reload, sau khi các PATCH đã thành công. Đã bỏ thao tác chọn lại chính lớp có sẵn trong URL và chạy lại trọn ca trên fixture đang học khác. Giữ cả hai log để truy vết. Ba ID QA KQ-03/KQ-04/KQ-05 chạy lại bằng script hồi quy riêng, không cộng trùng vào 15 ca. [Lần chạy chính](evidence/fix01.json) · [Ca Teacher chạy lại](evidence/fix01-teacher.json) · [Ba ca QA gốc](evidence/fix01-kq.json)

**Điều kiện kiểm thử.** FastAPI dùng phiên đăng nhập thật và các quyền production. Chrome 158 / Playwright chạy các BrowserContext độc lập cho bốn role trên localhost, cùng PostgreSQL `english_center_test`, cổng host 5433. Fixture dựng schema theo chuỗi revision tới bản trước, tạo kết quả của lớp đã hoàn thành, sau đó chạy migration FIX01 trên cùng kết nối QA. Kết thúc đợt kiểm tra, database test còn 0 schema QA và 0 bảng ngoài hệ thống, container test đã dừng. TypeScript, ESLint các file thay đổi, cú pháp Python/JS và kiểm tra Alembic head đều thành công. Một test migration lịch sử của suite gốc chạy trên SQLite RAM cho 1 PASS, có hai cảnh báo reflection index biểu thức từ SQLAlchemy.

## 5. File thay đổi

| File | Mục đích |
|---|---|
| [learning_result.py — model](../../backend/app/models/learning_result.py), [migration](../../backend/alembic/versions/c741e8d923af_add_missing_final_reason.py) | Lưu lý do riêng, tương thích bản ghi hiện có. |
| [learning_result.py — schema](../../backend/app/schemas/learning_result.py), [learning_results.py — router](../../backend/app/api/learning_results.py) | Validation, PATCH riêng/batch, trường trả về cho Teacher/Admin, xóa lý do khi có điểm. |
| [learning_result_statistics.py — schema](../../backend/app/schemas/learning_result_statistics.py), [learning_result_statistics.py — service](../../backend/app/services/learning_result_statistics.py) | Bổ sung lý do và số người chưa giải trình, sửa JSON 409, ràng buộc mã với dữ liệu hiện tại. |
| [classes.py](../../backend/app/api/classes.py) | Đưa mã sai định dạng vào cùng quy trình từ chối nghiệp vụ 409 của PUT. |
| [teacher-views.tsx](../../frontend/src/features/teacher/teacher-views.tsx), [result-types.ts](../../frontend/src/features/learning-results/result-types.ts), [class-completion-modal.tsx](../../frontend/src/features/learning-results/class-completion-modal.tsx) | Bổ sung giải trình theo hàng và cập nhật modal xác nhận hiện có. |
| [test_courses.py](../../backend/tests/test_courses.py), [isolated_server.py](checks/isolated_server.py), [fix01_server.py](checks/fix01_server.py) | Thêm revision vào fixture dùng chung, tái sử dụng server QA với schema có dữ liệu trước migration. |
| [lifecycle.cjs](checks/lifecycle.cjs), [edge_cases.cjs](checks/edge_cases.cjs), [fix01.cjs](checks/fix01.cjs) | Cập nhật fixture thiếu điểm, kiểm KQ độc lập và chạy ca trình duyệt/API của FIX01. |
| [Đặc tả KQ](../LEARNING_RESULT_STATISTICS_API.md), báo cáo này và các ảnh/log liên kết ở trên | Ghi contract mới và bằng chứng thực thi. Báo cáo full-system trước FIX01 được giữ làm mốc đối chiếu. |

## 6. Điều kiện triển khai và giới hạn

**Áp dụng revision `c741e8d923af` cho database đích trước khi khởi động phiên bản Backend mới.** Đợt FIX01 chỉ áp migration trên PostgreSQL test. Database demo, phát triển và production chưa được nâng cấp. Chưa diễn tập nâng cấp dữ liệu có quy mô production, chạy lại toàn bộ suite hoặc nghiệm thu các lỗi QA khác.
