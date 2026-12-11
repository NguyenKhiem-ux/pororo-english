# Backend kết quả học tập — KQ01–KQ07

Bàn giao: 03/12/2026. Chỉ kiểm tra tĩnh, chưa chạy nghiệp vụ, API hoặc database. Ví dụ bên dưới minh họa hợp đồng, không phải dữ liệu demo.

## 1. Endpoint và quyền

| Endpoint | Quyền | Query / hành vi |
| --- | --- | --- |
| `GET /admin/learning-result-statistics/classes` | Admin | `q` tên lớp (tối đa 150 ký tự), `teacher_id` UUID, `status` pending/ongoing/completed, `limit`, `offset` |
| `GET /admin/learning-result-statistics/classes/{class_id}/students` | Admin | `q` tên/email học viên (tối đa 150), `outcome_status` in_progress/not_evaluated/passed/failed, `limit`, `offset` |
| `GET /admin/classes/{class_id}/completion-check` | Admin | Kiểm tra điều kiện và danh sách thiếu điểm cuối kỳ, không ghi dữ liệu |
| `PUT /admin/classes/{class_id}` | Admin | Giữ body ClassUpdate hiện có; thêm query `missing_final_scores_token` khi xác nhận kết thúc còn thiếu điểm |
| `PATCH /classes/{class_id}/learning-results/{student_id}` | **Chỉ Teacher** | Giữ LearningResultPatch hiện có, kiểm tra lớp/phân công/ghi danh/giai đoạn ngay khi ghi |
| `PATCH /classes/{class_id}/learning-results` | **Chỉ Teacher** | Batch tối đa 200 học viên, nguyên tử; một hàng không hợp lệ thì rollback toàn batch |

Hai API thống kê dùng `limit` **10/20/50**, mặc định **10**, `offset >= 0`. Tìm kiếm và lọc trước phân trang. Thứ tự lớp: tên, ID tăng dần; học viên: tên, ID tăng dần. Không sắp xếp riêng dữ liệu một trang. Lọc giáo viên dùng đúng giáo viên được hiển thị: phân công hiện còn hiệu lực, hoặc giáo viên tại buổi xác nhận cuối đối với lớp đã kết thúc. Tái sử dụng metadata của thống kê điểm danh, không thay đổi DD01–DD06.

API đọc cũ `/classes/{id}/learning-results`, `/learning-results` và `/learning-progress/...` được giữ, không mở thêm quyền cho role khác. Student chỉ xem dữ liệu bản thân; Teacher vẫn phải có phân công còn hiệu lực theo cơ chế cũ. Admin không còn quyền ghi qua bất kỳ PATCH kết quả học tập nào.

## 2. Phạm vi đánh giá và lịch sử

- Danh sách bắt đầu từ Enrollment, LEFT JOIN LearningResult; học viên chưa có điểm vẫn xuất hiện. Gộp mỗi học viên–lớp thành một hàng, không đếm trùng khi ghi danh nhiều lần.
- Lớp chưa kết thúc: diện đánh giá là học viên có ghi danh active. Học viên đã hủy vẫn có hàng để tra cứu, nhưng không tính vào các chỉ số.
- Lớp đã kết thúc: dùng `completed_at`, `enrolled_at`, `cancelled_at` để xác định học viên còn ghi danh tại thời điểm kết thúc. Điều kiện thời gian: `enrolled_at <= completed_at < cancelled_at`, hoặc chưa có mốc hủy. Hủy sau khi hoàn thành không làm thay đổi phạm vi đánh giá chính thức. Không thay đổi API hủy ghi danh.
- `enrollment_status` hiển thị trạng thái hiện tại; `included_in_evaluation` biểu thị phạm vi thống kê, hai trường có thể khác nhau đối với ghi danh hủy sau khi lớp kết thúc.
- Thiếu `completed_at` hoặc lịch sử ghi danh không hợp lệ: `evaluation_scope_known=false`, các tổng đánh giá và tỷ lệ chính thức trả null. Không lấy ngày kết thúc dự kiến/updated_at để đoán lịch sử. Vẫn trả điểm, nhận xét và các hàng lịch sử được lưu.
- Không lọc mất học viên chỉ vì tài khoản bị khóa. Tài khoản không còn role student hoặc khoảng ghi danh không hợp lệ làm phạm vi chưa xác định.
- Cả ba chỉ số tiến độ và tổng kết lấy trên toàn bộ diện đánh giá, không phụ thuộc tìm kiếm/lọc/phân trang học viên.

Việc tái dựng này dựa vào tính nguyên vẹn của các timestamp đang lưu, không thay thế một snapshot roster nếu sau này có thao tác sửa lịch sử trực tiếp. Hiện chưa bổ sung bảng hoặc snapshot mới.

## 3. Response schemas

API 01: `{as_of, items: ClassResultSummary[], total}`.

API 02: `{as_of, class_summary: ClassResultSummary, items: StudentResultSummary[], total}`. Modal cá nhân dùng ngay một item và `class_summary`, không cần API riêng.

`as_of` là giờ UTC chốt cho request, không phải query. Các truy vấn đọc vẫn theo transaction hiện hành; đây không phải cam kết snapshot database xuyên nhiều request.

### ClassResultSummary

| Nhóm | Fields |
| --- | --- |
| Lớp/khóa/giáo viên | `class_id`, `class_name`, `course_id`, `course_name`, `class_status`, `teacher_id`, `teacher_name`, `teacher_source` |
| Điểm chuẩn | `passing_score`: number/null, `passing_score_source`: current_course/completion_snapshot, `passing_score_known`: boolean |
| Phạm vi | `current_enrollments`, `historical_students`: integer; `evaluation_students`: integer/null; `evaluation_scope_known`: boolean; `evaluation_scope_at`: completed_at hoặc null nếu đang dùng phạm vi hiện tại |
| Giảng dạy | `teaching`: TeachingCompletion, `can_enter_final_score`: boolean (điều kiện chung của lớp; vẫn phải kiểm tra quyền và ghi danh từng học viên khi ghi) |
| Tiến độ | `midterm_progress`, `final_progress`, `comment_progress`: EvaluationProgress |
| Tổng kết | `officially_evaluated`, `passed`, `failed`, `not_evaluated`, `missing_final_scores`: integer/null; `pass_rate`: number/null |

`teacher_source` = current_assignment/last_confirmed_session/null, giống thống kê điểm danh. Không gọi giáo viên lưu ở buổi cuối là giáo viên hiện tại.

### TeachingCompletion

`required_sessions`: chỉ tiêu snapshot của lớp hoặc null; `confirmed_sessions`, `scheduled_sessions`, `unconfirmed_sessions`, `invalid_confirmed_sessions`, `attendance_conflict_sessions`: integer; `teaching_complete`: boolean; `issues`: string[].

Các mã `issues`:
- `missing_session_target`: chưa chốt chỉ tiêu.
- `session_count_mismatch`: số buổi hợp lệ chưa bằng chỉ tiêu.
- `scheduled_sessions`: còn lịch chưa xử lý.
- `unconfirmed_sessions`: bản ghi completed cũ chưa được xác nhận.
- `invalid_confirmed_sessions`: đã có xác nhận nhưng chưa qua giờ kết thúc thực tế.
- `attendance_conflict_sessions`: buổi hủy còn điểm danh, buổi completed thiếu điểm danh hoặc chứa học viên ngoài phạm vi buổi.

Buổi hợp lệ: completed, có confirmed_at, đã qua giờ kết thúc thực tế theo Asia/Ho_Chi_Minh. Học bù hợp lệ được tính; buổi hủy không tăng số đã giảng dạy. Giữ kiểm tra đầy đủ điểm danh hiện có khi xác nhận hoàn thành giảng dạy/lớp. Không tính buổi thi hoặc thi bù thành buổi giảng dạy mới.

### EvaluationProgress

`{completed: integer|null, total: integer|null, completion_rate: number|null, status: string}`.

| status | Ý nghĩa |
| --- | --- |
| `not_due` | Chưa đến giai đoạn; rate=null, kể cả có điểm cũ được nhập trước đây |
| `not_started` | Đã đến giai đoạn, chưa nhập; rate=0 hợp lệ |
| `in_progress` | Đã nhập một phần |
| `complete` | Đã nhập đủ |
| `no_students` | Không có học viên thuộc diện đánh giá; total=0, rate=null |
| `unknown` | Chưa biết chỉ tiêu/giai đoạn hoặc phạm vi học viên; rate=null, tổng không xác định không bị đổi thành 0 |

- Giữa kỳ: mốc hiển thị `ceil(required_sessions / 2)` buổi đã xác nhận; **không khóa quyền nhập giữa kỳ theo mốc này**.
- Cuối kỳ: chỉ đến giai đoạn khi lớp ongoing và `teaching_complete=true`. Lớp completed hiển thị tiến độ đã lưu nhưng không được sửa.
- Nhận xét: theo dõi từ giai đoạn ongoing; không tạo điều kiện khóa ghi nhận xét ở pending ngoài quy tắc cũ.
- Điểm 0 là đã nhập. Nhận xét null, rỗng hoặc chỉ chứa khoảng trắng Unicode không được tính.
- Khi đã đến giai đoạn: rate=`completed / total * 100`; không có học viên thì null. Đối với unknown scope, completed và total cũng null.

### StudentResultSummary

`student_id`, `student_name`, `student_email`, `enrollment_id`, `enrollment_status` active/cancelled/null, `enrolled_at`, `cancelled_at`, `enrollment_count`, `result_id` nullable, `midterm_score`, `final_score`, `passing_score` (number/null), `comment` đầy đủ nullable, `result_updated_at` nullable, `outcome_status`, `included_in_evaluation` boolean/null, `has_midterm_score`, `has_final_score`, `has_comment`.

Không có LearningResult: result_id/điểm/nhận xét/thời điểm cập nhật null, các cờ đã nhập false. Hủy ghi danh không biến thành không đạt; điểm lịch sử vẫn hiển thị cùng trạng thái và cờ phạm vi.

## 4. Công thức kết quả chính thức

Tái sử dụng `evaluate_course_outcome` và biểu thức SQL tương ứng tại model LearningResult, không có công thức riêng trong service thống kê:
- Chưa completed: `in_progress`, chưa có tổng đạt/trượt chính thức; các bộ đếm tổng kết và pass_rate null.
- Completed nhưng thiếu điểm cuối kỳ hoặc snapshot điểm chuẩn: `not_evaluated`.
- Final >= snapshot: `passed`; nhỏ hơn: `failed`.
- `officially_evaluated = passed + failed`; `pass_rate = passed / officially_evaluated * 100`. Mẫu số 0 thì null; tất cả trượt thì 0% hợp lệ.

Chỉ tính các học viên thuộc diện đánh giá. Midterm, chuyên cần, nhận xét không tham gia công thức. Completed chỉ dùng passing_score_snapshot, không fallback về điểm chuẩn Course mới. Lịch sử thiếu snapshot phải hiển thị Chưa đánh giá.

Các field cũ `average_score`, `results_with_average`, `class_average_score` vẫn còn trong response để tránh xóa field/API đọc nhưng được đánh dấu deprecated và **luôn trả null**, không tiếp tục tính trung bình. Bộ lọc cũ `result_status=complete` của learning-progress nay dựa vào việc có final_score, không dựa vào trung bình. Frontend cũ cần bỏ cột Trung bình.

## 5. Ghi điểm Teacher

Thang điểm 0–10, comment tối đa 1.000 ký tự, null để xóa, giữ validation và tri-state PATCH: thiếu field giữ nguyên, null yêu cầu xóa, giá trị yêu cầu cập nhật. ID/lớp/người cập nhật không được nhận từ các field tùy ý trong payload.

FIX01 bổ sung `missing_final_reason` trên PATCH một học viên và PATCH hàng loạt. Giáo viên phụ trách có thể lưu riêng lý do khi final là null. Chuỗi được cắt khoảng trắng hai đầu, dài 1–1.000 ký tự. Gửi null để bỏ lý do. Nhận xét học tập được lưu độc lập. Nhập điểm cuối kỳ, kể cả 0, sẽ xóa lý do cũ trong cùng lượt lưu. Gửi đồng thời lý do có nội dung và điểm cuối kỳ khác null trả 409. Lý do xuất hiện trên roster quản lý, phản hồi PATCH và completion-check. API lịch sử cá nhân giữ contract cũ.

Mỗi lần ghi:
1. Khóa EnglishClass và đọc lại trạng thái, sau đó kiểm tra/khóa phân công còn hiệu lực khớp lớp, lịch và ca.
2. Kiểm tra role student và ghi danh active hợp lệ của đúng học viên/lớp.
3. Nếu thực sự thay đổi final_score (kể cả xóa điểm đã có), bắt buộc lớp ongoing và hoàn thành giảng dạy. Không chỉ xét ngày kết thúc dự kiến.
4. Cập nhật đúng field được gửi, commit trong transaction hiện có. Batch dùng cùng snapshot điều kiện sau khóa lớp; lỗi một hàng rollback mọi hàng.

Final cũ gửi lại **không thay đổi** không cản việc sửa midterm/comment hợp lệ khi chưa đủ buổi. Không tự xóa final cũ; thao tác sửa/xóa final thực sự phải qua kiểm tra mới. Khi completed, mọi thay đổi điểm/nhận xét đều bị khóa; Admin không có ngoại lệ.

GET roster cũ thêm `class_status`, `can_edit_results`, `can_enter_final_score`, `final_score_entry_issues` để Teacher UI dùng sau. Các cờ là gợi ý; Backend luôn kiểm tra lại khi ghi. `can_edit_results=false` cho Admin.

## 6. Kết thúc lớp còn thiếu điểm cuối kỳ

GET completion-check trả `{as_of, class_summary, can_complete_class, missing_final_students, unexplained_missing_final_count, missing_final_scores_token, requires_missing_final_confirmation}`. Mỗi người trong danh sách có student_id, student_name, student_email và missing_final_reason. Phạm vi đánh giá và công thức tổng kết giữ nguyên.

`can_complete_class` đòi lớp ongoing, đủ buổi, xác định được phạm vi đánh giá và không còn học viên thiếu giải trình. Khi còn thiếu lý do, GET trả số người chưa giải trình, mã null và PUT kết thúc trả 409 với code `MISSING_FINAL_REASONS_REQUIRED`. Khi tất cả đã giải trình nhưng vẫn còn thiếu điểm, Admin phải xem danh sách và xác nhận riêng. Lớp đã hoàn thành trước FIX01 vẫn được tra cứu theo lịch sử gốc.

Khi xác nhận, gửi lại **body ClassUpdate hiện có** tới:

`PUT /admin/classes/{class_id}?missing_final_scores_token=<mã vừa nhận>`

Backend khóa lớp, kiểm tra lại giảng dạy và roster thực tế. Mã SHA-256 gắn class ID, tập học viên/ghi danh thuộc diện đánh giá, danh sách thiếu final và lý do tương ứng. Khi một lý do hoặc danh sách đổi, mã cũ trả 409. Nếu không còn ai thiếu final, Admin có thể kết thúc sau khi xem lại điều kiện và gửi yêu cầu không kèm mã.

Không có/sai mã khi vẫn thiếu điểm: 409 có detail dạng object:

```json
{
  "detail": {
    "code": "MISSING_FINAL_SCORES_CONFIRMATION_REQUIRED",
    "message": "Còn học viên chưa có điểm cuối kỳ. Hãy xem danh sách mới nhất và xác nhận trước khi kết thúc lớp.",
    "missing_final_scores": 1,
    "unexplained_missing_final_count": 0,
    "missing_final_students": [{
      "student_id": "00000000-0000-0000-0000-000000000001",
      "student_name": "Học viên minh họa",
      "student_email": "student@example.com",
      "missing_final_reason": "Học viên không tham dự kỳ thi cuối kỳ."
    }],
    "missing_final_scores_token": "<64 ký tự hex của mã hiện tại>"
  }
}
```

Xác nhận thiếu final không yêu cầu đủ midterm/comment, không yêu cầu mọi học viên đạt, không vượt qua điều kiện lịch/điểm danh/chỉ tiêu. Hoàn thành vẫn snapshot điểm chuẩn Course dưới khóa, ghi completed_at/by, kết thúc phân công như trước. Thi bù ngoài hệ thống nhập vào final hiện có trước khi đóng lớp. Bỏ học chưa có điểm vẫn Chưa đánh giá, không tự gán 0/hủy Enrollment.

## 7. Ví dụ JSON dữ liệu

Một item học viên (thuộc `items` API 02; teacher/class/course ở class_summary):

```json
{
  "student_id": "00000000-0000-0000-0000-000000000001",
  "student_name": "Học viên minh họa",
  "student_email": "student@example.com",
  "enrollment_id": "00000000-0000-0000-0000-000000000002",
  "enrollment_status": "active",
  "enrolled_at": "2026-10-01T02:00:00Z",
  "cancelled_at": null,
  "enrollment_count": 1,
  "result_id": "00000000-0000-0000-0000-000000000003",
  "midterm_score": 0,
  "final_score": 7,
  "passing_score": 7,
  "comment": "Đã đạt yêu cầu cuối khóa.",
  "result_updated_at": "2026-12-03T02:00:00Z",
  "outcome_status": "passed",
  "included_in_evaluation": true,
  "has_midterm_score": true,
  "has_final_score": true,
  "has_comment": true
}
```

Ví dụ một chỉ số chưa đến giai đoạn: `{"completed":0,"total":20,"completion_rate":null,"status":"not_due"}`. Sau kết thúc, 15 đạt/3 trượt/2 thiếu final: officially_evaluated=18, not_evaluated=2, pass_rate=83.33333333333333. Backend trả số chưa định dạng phần trăm; Frontend định dạng tối đa một chữ số thập phân.

## 8. Lỗi, đồng thời và bước Frontend tiếp theo

| HTTP | Trường hợp |
| --- | --- |
| 401 | Cơ chế phiên/JWT hiện có, không thay đổi refresh hoặc đăng xuất |
| 403 | Admin gọi PATCH; role sai; Teacher không có phân công hiệu lực; Student xem người khác |
| 404 | Lớp/học viên không tồn tại |
| 409 | Chưa đủ buổi; lịch/điểm danh chưa nhất quán; lớp completed; học viên không active; thiếu/sai xác nhận thiếu điểm; phạm vi ghi danh chưa xác định |
| 422 | UUID/query/payload/điểm/nhận xét hoặc mã xác nhận sai định dạng |
| 503 | Xung đột khóa/tài nguyên hoặc lỗi vận hành database theo cơ chế ghi hiện có |

Ghi điểm, kết thúc lớp, xác nhận buổi, thay chỉ tiêu và ghi/hủy ghi danh dùng khóa lớp trước các khóa phụ. Kiểm tra trạng thái được đọc lại sau khi lấy khóa; timeout ghi điểm theo scheduling hiện có. Không đổi phân quyền/JWT hoặc nghiệp vụ ghi danh. Truy vấn thống kê dùng CTE, window, aggregate, LEFT JOIN; chỉ tổng hợp các lớp trong trang hoặc một lớp được mở, không truy vấn từng học viên trong vòng lặp.

Frontend **chưa sửa**:
- Admin LearningResultManager cũ còn ô nhập/nút Lưu; Backend mới trả 403 khi ghi. Cần thay bằng UI chỉ đọc và hai API thống kê này.
- Modal hoàn thành lớp cần gọi completion-check, hiển thị danh sách thiếu final và gửi mã xác nhận sau khi Admin đồng ý. Client cần đọc `ApiError.detail.message`/code của lỗi xác nhận dạng object.
- Giáo viên được lưu độc lập điểm giữa kỳ, nhận xét và giải trình trước khi chốt kết quả. Chỉ được sửa final khi đủ buổi. Lớp completed khóa cả bốn trường.
- Teacher/Student còn cột Trung bình cũ: bỏ cột; dữ liệu trường deprecated hiện trả null. Không dùng các field này làm tiêu chí hoàn tất.
- Không sử dụng các API Admin thống kê cho role khác. Service có thể tái sử dụng về sau với scope/guard phù hợp, chưa mở quyền trong đợt này.

Giới hạn: không truy vấn demo để rà điểm cuối kỳ nhập sớm hoặc xác minh timestamp/snapshot cũ; dữ liệu đã có không bị sửa. Chưa kiểm chứng hiệu năng SQL bằng EXPLAIN, đồng thời, RBAC thực tế hoặc nghiệp vụ trên PostgreSQL. Các test cũ giả định Admin được ghi, cho sửa lớp completed hoặc còn tính trung bình cần cập nhật kỳ vọng khi kiểm thử KQ01–KQ07; chưa sửa/chạy test suite trong đợt này. Không thêm dependency, bảng, migration, cache hoặc job; không thay Frontend/database.
