# Backend theo dõi điểm danh — hợp đồng API

Ngày bàn giao: 02/12/2026. Chỉ triển khai Backend; chưa kiểm thử nghiệp vụ trên database hoặc trình duyệt. Các JSON bên dưới minh họa hợp đồng, không phải dữ liệu truy vấn từ demo.

## Phạm vi và phân quyền

Cả ba endpoint chỉ hỗ trợ GET, dùng `require_roles("admin")` và cơ chế JWT/phiên hiện có. Không có API sửa điểm danh hay xác nhận giảng dạy mới. Consultant, Teacher và Student chưa được cấp quyền truy cập các API này.

| Endpoint | Query parameters | Response |
| --- | --- | --- |
| `GET /admin/attendance-statistics/classes` | `q` tìm tên/mã lớp, tối đa 150 ký tự; `teacher_id` UUID; `status` = `pending`, `ongoing`, `completed`; `limit`, `offset` | `ClassAttendanceList` |
| `GET /admin/attendance-statistics/classes/{class_id}/students` | `q` tìm tên/email học viên, tối đa 150 ký tự; `limit`, `offset` | `ClassAttendanceStudents` |
| `GET /admin/attendance-statistics/classes/{class_id}/students/{student_id}/history` | `limit`, `offset` | `StudentAttendanceHistory` |

Chung: `limit` chỉ nhận **10/20/50**, mặc định **10**; `offset` là số nguyên >= 0, mặc định 0. Không hỗ trợ lọc ngày/tuần/tháng. `as_of` là thời điểm UTC do Backend chốt một lần trong mỗi request, không phải query parameter.

- Lớp: sắp tên lớp tăng dần, ID làm tiêu chí phụ; tìm kiếm/lọc trước phân trang. Lọc giáo viên dựa trên đúng `teacher_id` được hiển thị trong response.
- Học viên: sắp tỷ lệ chưa làm tròn tăng dần, tỷ lệ null xếp cuối; tiếp theo tên và ID. Tổng lớp và `students_below_70` không phụ thuộc từ khóa hoặc trang học viên.
- Lịch sử: ngày học, giờ bắt đầu, ID giảm dần. `total` là số buổi phù hợp trước phân trang.
- 401/403 theo cơ chế xác thực/RBAC hiện có; 404 khi lớp không tồn tại hoặc học viên không có bất kỳ Enrollment nào trong lớp trên URL; 422 khi UUID/query không hợp lệ. Không suy quyền từ Frontend.

## Công thức và phạm vi

`attendance_rate = present / total_required * 100`, dạng số 0–100 hoặc null, không kèm ký hiệu phần trăm. Toàn lớp lấy **tổng lượt có mặt / tổng lượt phải tham gia**, không lấy trung bình tỷ lệ học viên.

Chỉ tính ClassSession `status="completed"`, có `confirmed_at`, và đã qua giờ kết thúc thực tế. Buổi quá giờ nhưng chưa xác nhận, completed cũ thiếu xác nhận, buổi chưa diễn ra và buổi hủy đều không được tính. Cả chính khóa và học bù đã xác nhận được tính; buổi gốc đã hủy không tăng mẫu số.

Nghĩa vụ tham gia được xét tại giờ bắt đầu thực tế của buổi, theo `Asia/Ho_Chi_Minh`, đổi rõ ràng sang timestamp UTC trong SQL:

`Enrollment.enrolled_at <= session_start < Enrollment.cancelled_at`

Với ghi danh chưa hủy, vế trên không có thời điểm kết thúc. Tái sử dụng các predicate từ `session_lifecycle.enrollment_eligibility_conditions`; không dùng `confirmed_at` hay `updated_at` thay ngày ghi danh/hủy. Không lọc bỏ tài khoản học viên bị khóa khỏi lịch sử.

Mỗi cặp học viên–buổi chỉ xuất hiện một lần, dù có nhiều Enrollment hoặc các khoảng ghi danh giao nhau. Học viên hủy rồi ghi danh lại được tính trên hợp các khoảng hợp lệ. Hủy ghi danh không xóa lịch sử trước đó.

## Dữ liệu trả về

### `attendance` — dùng chung cho lớp và học viên

| Field | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `total_required` | integer/null | Số lượt phải tham gia; đối với một học viên chính là số buổi |
| `present`, `excused`, `absent` | integer/null | Số lượt có mặt, có phép, vắng trong phạm vi hợp lệ |
| `missing` | integer/null | Lượt hợp lệ chưa có điểm danh dùng được; không được coi là vắng |
| `excluded_attendance` | integer | Bản ghi điểm danh tại các buổi đã xác nhận nhưng ngoài phạm vi ghi danh xác định được; không cộng vào các bộ đếm trên |
| `unlinked_attendance` | integer | Phần của `excluded_attendance` không có bất kỳ Enrollment học viên–lớp tương ứng; là dấu hiệu thiếu liên kết lịch sử |
| `enrollment_scope_known` | boolean | Có xác định được mẫu số từ lịch sử lưu trữ không |
| `attendance_rate` | number/null | Tỷ lệ chưa làm tròn để Frontend định dạng |
| `warning_level` | string | `good` >=90; `attention` >=70 và <90; `warning` <70; `not_evaluated` nếu tỷ lệ null |
| `data_status` | string | `complete`, `no_data`, `incomplete` |
| `data_issues` | string[] | `invalid_enrollment_history`, `missing_enrollment_history`, `missing_attendance` |

Ngưỡng cảnh báo so sánh tử số và mẫu số chưa làm tròn, không căn cứ vào chuỗi phần trăm hiển thị. Nghỉ có phép vẫn thuộc mẫu số. Các cảnh báo không tác động điểm, kết quả đầu ra hoặc hoàn thành lớp.

| Trường hợp | Bộ đếm | Tỷ lệ / trạng thái |
| --- | --- | --- |
| Không có buổi phải tham gia | Các bộ đếm bằng 0 | null / `no_data` / `not_evaluated` |
| Có 3 buổi, ghi 2 có mặt, thiếu 1 | required=3, present=2, missing=1 | null / `incomplete` / `not_evaluated` |
| Có 3 buổi, vắng cả 3, đủ điểm danh | required=3, absent=3, present=0, missing=0 | 0 / `complete` / `warning` |
| Không xác định được khoảng ghi danh | required/present/excused/absent/missing đều null | null / `incomplete` / `not_evaluated` |

Khi biết phạm vi: `total_required = present + excused + absent + missing`. Chỉ tính tỷ lệ khi mẫu số >0 và missing=0.

Lịch sử không hợp lệ gồm thiếu `enrolled_at`, cancelled thiếu `cancelled_at`, active có `cancelled_at`, thời điểm hủy trước ghi danh, trạng thái không nhận diện được hoặc tài khoản không còn có role student theo quy tắc điểm danh hiện tại. Không thay thế các giá trị này bằng `updated_at` hoặc ngày lớp.

Điểm danh ngoài một khoảng ghi danh hợp lệ chỉ tăng `excluded_attendance`, không làm học viên vắng hoặc làm thay đổi tỷ lệ hợp lệ. Nếu hoàn toàn không có Enrollment liên kết, thống kê lớp có `missing_enrollment_history`, mẫu số không xác định và không trả tỷ lệ chính thức. Học viên không có Enrollment vẫn không được truy cập qua API lịch sử của lớp đó.

### Thông tin lớp

`class_summary` và phần tử API danh sách lớp có cùng cấu trúc:

- `class_id`, `class_name`, `course_id`, `course_name`, `class_status`.
- `teacher_id`, `teacher_name`, `teacher_source`: phân công hiện còn hiệu lực, khớp lịch/ca; lớp chưa kết thúc yêu cầu giáo viên còn active. Với lớp completed không còn phân công hiệu lực, dùng giáo viên lưu trên buổi đã xác nhận cuối cùng; nếu không có bằng chứng thì trả null. Không đoán từ phân công đã hủy gần nhất. `teacher_source` là `current_assignment`, `last_confirmed_session` hoặc null.
- `current_enrollments`: số học viên có Enrollment active hiện tại, phù hợp cơ chế sĩ số đang dùng.
- `historical_students`: số học viên phân biệt có Enrollment được lưu trong lớp, bao gồm người đã hủy và người chưa có nghĩa vụ ở các buổi đã xác nhận.
- `confirmed_sessions`: số buổi đủ điều kiện của lớp, không phải số buổi trong chương trình dự kiến.
- `attendance`: thống kê toàn lớp trên toàn bộ lịch sử được lưu.

Giáo viên chỉ là thông tin phụ trách/nguồn lịch sử hiển thị. Tỷ lệ là của lớp, không đánh giá năng lực giáo viên.

### Thông tin học viên

`student_id`, `student_name`, `student_email`, `enrollment_id`, `enrollment_status`, `enrolled_at`, `cancelled_at`, `enrollment_count`, `attendance`.

Khi có nhiều Enrollment, các field trạng thái/ngày đại diện cho lần active nếu có, nếu không là lần ghi danh mới nhất (ID làm tiêu chí phụ). `enrollment_count` cho biết tổng số lần. Thống kê vẫn hợp **tất cả** các khoảng hợp lệ, không chỉ lần đại diện. Trạng thái không hợp lệ được biểu diễn null cùng `invalid_enrollment_history`; không tạo trạng thái database mới.

### Lịch sử buổi học

Mỗi item có `session_id`, `session_date`, `shift_code`, `session_type` (`regular`/`makeup`), `attendance_status` (`present`/`excused`/`absent`/`missing`), `note` nullable. Ngày và ca là dữ liệu thực tế của buổi. Note chỉ được trả qua API Admin trong giai đoạn này.

`history_scope_complete` chỉ nói có biết đầy đủ phạm vi ghi danh không; nó vẫn true khi chỉ thiếu điểm danh. Khi false, danh sách/`total` chỉ là các buổi chắc chắn hợp lệ từ khoảng ghi danh còn xác định được, không phải mẫu số chính thức. Có thể danh sách còn buổi hợp lệ nhưng các bộ đếm chính thức đều null.

## Ví dụ API 01

`GET /admin/attendance-statistics/classes?status=ongoing&limit=10&offset=0`

```json
{
  "as_of": "2026-12-02T03:00:00Z",
  "items": [{
    "class_id": "10000000-0000-0000-0000-000000000001",
    "class_name": "A1-01",
    "course_id": "20000000-0000-0000-0000-000000000001",
    "course_name": "Tiếng Anh A1",
    "class_status": "ongoing",
    "teacher_id": "30000000-0000-0000-0000-000000000001",
    "teacher_name": "Lê Thu Hà",
    "teacher_source": "current_assignment",
    "current_enrollments": 1,
    "historical_students": 2,
    "confirmed_sessions": 3,
    "attendance": {
      "total_required": 5, "present": 4, "excused": 0, "absent": 1, "missing": 0,
      "excluded_attendance": 0, "unlinked_attendance": 0, "enrollment_scope_known": true,
      "attendance_rate": 80.0, "warning_level": "attention", "data_status": "complete", "data_issues": []
    }
  }],
  "total": 1
}
```

## Ví dụ API 02

`GET /admin/attendance-statistics/classes/10000000-0000-0000-0000-000000000001/students?limit=10&offset=0`

```json
{
  "as_of": "2026-12-02T03:00:00Z",
  "class_summary": {
    "class_id": "10000000-0000-0000-0000-000000000001", "class_name": "A1-01",
    "course_id": "20000000-0000-0000-0000-000000000001", "course_name": "Tiếng Anh A1", "class_status": "ongoing",
    "teacher_id": "30000000-0000-0000-0000-000000000001", "teacher_name": "Lê Thu Hà", "teacher_source": "current_assignment",
    "current_enrollments": 1, "historical_students": 2, "confirmed_sessions": 3,
    "attendance": {
      "total_required": 5, "present": 4, "excused": 0, "absent": 1, "missing": 0,
      "excluded_attendance": 0, "unlinked_attendance": 0, "enrollment_scope_known": true,
      "attendance_rate": 80.0, "warning_level": "attention", "data_status": "complete", "data_issues": []
    }
  },
  "students_below_70": 1,
  "items": [
    {
      "student_id": "40000000-0000-0000-0000-000000000001", "student_name": "Nguyễn Đức Anh", "student_email": "student.one@example.com",
      "enrollment_id": "50000000-0000-0000-0000-000000000001", "enrollment_status": "active",
      "enrolled_at": "2026-11-20T03:00:00Z", "cancelled_at": null, "enrollment_count": 1,
      "attendance": {
        "total_required": 3, "present": 2, "excused": 0, "absent": 1, "missing": 0,
        "excluded_attendance": 0, "unlinked_attendance": 0, "enrollment_scope_known": true,
        "attendance_rate": 66.66666666666667, "warning_level": "warning", "data_status": "complete", "data_issues": []
      }
    },
    {
      "student_id": "40000000-0000-0000-0000-000000000002", "student_name": "Trần Minh Châu", "student_email": "student.two@example.com",
      "enrollment_id": "50000000-0000-0000-0000-000000000002", "enrollment_status": "cancelled",
      "enrolled_at": "2026-11-20T03:00:00Z", "cancelled_at": "2026-11-26T03:00:00Z", "enrollment_count": 1,
      "attendance": {
        "total_required": 2, "present": 2, "excused": 0, "absent": 0, "missing": 0,
        "excluded_attendance": 0, "unlinked_attendance": 0, "enrollment_scope_known": true,
        "attendance_rate": 100.0, "warning_level": "good", "data_status": "complete", "data_issues": []
      }
    }
  ],
  "total": 2
}
```

## Ví dụ API 03

`GET /admin/attendance-statistics/classes/10000000-0000-0000-0000-000000000001/students/40000000-0000-0000-0000-000000000001/history?limit=10&offset=0`

```json
{
  "as_of": "2026-12-02T03:00:00Z",
  "class_summary": {
    "class_id": "10000000-0000-0000-0000-000000000001", "class_name": "A1-01",
    "course_id": "20000000-0000-0000-0000-000000000001", "course_name": "Tiếng Anh A1", "class_status": "ongoing",
    "teacher_id": "30000000-0000-0000-0000-000000000001", "teacher_name": "Lê Thu Hà", "teacher_source": "current_assignment",
    "current_enrollments": 1, "historical_students": 2, "confirmed_sessions": 3,
    "attendance": {
      "total_required": 5, "present": 4, "excused": 0, "absent": 1, "missing": 0,
      "excluded_attendance": 0, "unlinked_attendance": 0, "enrollment_scope_known": true,
      "attendance_rate": 80.0, "warning_level": "attention", "data_status": "complete", "data_issues": []
    }
  },
  "student": {
    "student_id": "40000000-0000-0000-0000-000000000001", "student_name": "Nguyễn Đức Anh", "student_email": "student.one@example.com",
    "enrollment_id": "50000000-0000-0000-0000-000000000001", "enrollment_status": "active",
    "enrolled_at": "2026-11-20T03:00:00Z", "cancelled_at": null, "enrollment_count": 1,
    "attendance": {
      "total_required": 3, "present": 2, "excused": 0, "absent": 1, "missing": 0,
      "excluded_attendance": 0, "unlinked_attendance": 0, "enrollment_scope_known": true,
      "attendance_rate": 66.66666666666667, "warning_level": "warning", "data_status": "complete", "data_issues": []
    }
  },
  "history_scope_complete": true,
  "items": [
    { "session_id": "60000000-0000-0000-0000-000000000003", "session_date": "2026-11-27", "shift_code": "evening_1", "session_type": "regular", "attendance_status": "absent", "note": null },
    { "session_id": "60000000-0000-0000-0000-000000000002", "session_date": "2026-11-25", "shift_code": "evening_1", "session_type": "makeup", "attendance_status": "present", "note": "Buổi học bù" },
    { "session_id": "60000000-0000-0000-0000-000000000001", "session_date": "2026-11-23", "shift_code": "evening_1", "session_type": "regular", "attendance_status": "present", "note": null }
  ],
  "total": 3
}
```

## Tổ chức truy vấn và bảo toàn nghiệp vụ

- Service `app/services/attendance_statistics.py` dùng một đồ thị CTE: buổi đã xác nhận → hợp các cặp học viên–buổi hợp lệ → LEFT JOIN Attendance → tổng hợp học viên → tổng hợp lớp. Các endpoint dùng cùng hàm tính tỷ lệ và phân loại.
- API 01 phân trang lớp trước khi tổng hợp. API 02/03 chỉ tổng hợp lớp đang xem. Tìm kiếm/sắp xếp/phân trang học viên và lịch sử thực hiện trong SQL; không tải toàn bộ bảng điểm danh vào Python, không gọi API/truy vấn riêng cho từng học viên.
- Các lớp không có buổi hoặc Enrollment vẫn có thể xuất hiện với bộ đếm 0 và tỷ lệ null. Danh sách lớp/học viên có thứ tự phụ theo ID.
- Predicate thời gian ghi danh được tách ra từ service vòng đời buổi học để tái sử dụng, giữ nguyên điều kiện của API điểm danh/xác nhận hiện có. Công thức API chuyên cần cũ không bị sửa trong giai đoạn này vì phạm vi của nó khác.
- Không sửa JWT/RBAC, transaction ghi danh, hủy, xác nhận, giáo viên, phòng, điểm số hoặc snapshot hoàn thành lớp. Không migration, bảng thống kê, cache hay background job.

## Rà soát và giới hạn bàn giao

- Model và migration hiện có lưu `enrolled_at` không nullable; hủy lưu `cancelled_at` và `cancelled_by`, giữ bản ghi cũ. Unique index chỉ chặn hai Enrollment active cùng học viên–lớp, nên ghi danh lại sau hủy được hỗ trợ. Chưa phát hiện blocker cấu trúc DD03 trên source.
- Không truy cập database để xác minh dữ liệu thực tế. Không thể tái dựng một khoảng ghi danh bị xóa hoàn toàn hoặc timestamp sai nhưng vẫn hợp lệ về cấu trúc. `excluded_attendance`, `unlinked_attendance` và cờ dữ liệu giúp nhận diện các dấu vết có thể quan sát; không tự sửa hoặc suy ngày còn thiếu.
- Lớp completed sẽ hủy phân công active theo nghiệp vụ hiện có; nếu không còn phân công hợp lệ, metadata dùng giáo viên buổi đã xác nhận cuối cùng với nguồn được chỉ rõ. Đây không phải snapshot giáo viên phụ trách toàn khóa hoặc đánh giá giáo viên.
- `as_of` cố định mốc thời gian trong mỗi request, không khóa dữ liệu để tạo snapshot giữa các HTTP request. Khi nguồn không thay đổi, các tổng hợp dùng cùng phạm vi/công thức. Thay đổi dữ liệu đồng thời có thể được thấy ở lần đọc kế tiếp.
- Kiểm tra tĩnh: cú pháp Python; giải quyết schema Pydantic; biên dịch các query sang dialect PostgreSQL mà không mở engine/kết nối database. Không có Ruff/Mypy cài sẵn nên không chạy các công cụ đó.
- Context7 và skill Security Best Practices không khả dụng trong phiên. Đã áp dụng Ponytail; tham khảo [SQLAlchemy 2.1](https://docs.sqlalchemy.org/en/21/core/selectable.html) và [toán tử ngày giờ PostgreSQL](https://www.postgresql.org/docs/current/functions-datetime.html) cho phần truy vấn.
- Chưa chạy Backend test suite, live API, kiểm thử phân quyền, kiểm tra query plan/hiệu năng trên PostgreSQL hoặc trình duyệt. Không tạo fixture, dữ liệu QA, môi trường mới; không sửa Frontend và không commit/push.
