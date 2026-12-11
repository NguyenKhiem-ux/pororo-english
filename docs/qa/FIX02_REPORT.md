# FIX02 — Khắc phục QA-AUTH trong bộ test Backend

Helper đăng nhập mới đã loại bỏ toàn bộ HTTP 401 ngoài mong đợi trong suite. Trong 330 phương thức được nêu ở QA-AUTH, 98 hiện PASS và 232 chạy đến một lỗi khác. [Danh mục QA ban đầu](SUITE_REGRESSION.md) · [Kết quả từng phương thức](evidence/fix02-suite.json)

## Kết quả trước và sau

| Toàn bộ suite trên PostgreSQL test | Tổng phương thức | PASS | FAIL | BLOCKED | Có 401 ngoài mong đợi |
|---|---:|---:|---:|---:|---:|
| Trước FIX02 | 438 | 49 | 389 | 0 | 377 |
| Sau FIX02 | 438 | 159 | 279 | 0 | 0 |

So sánh cùng 438 phương thức. Có 110 phương thức chuyển từ FAIL sang PASS. Cả 49 phương thức PASS ban đầu vẫn PASS. Mỗi phương thức được đếm một lần, kể cả khi nhiều subtest lỗi. Con số 330 trong báo cáo cũ thuộc lần chạy SQLite có 48 phương thức bị chặn. Trên PostgreSQL, 376 phương thức có sai lệch dạng `401 != kỳ vọng`. Một phương thức xét duyệt đồng thời nhận hai phản hồi 401.

**Môi trường.** PostgreSQL 17.11, `127.0.0.1:5433/english_center_test`, user `english_test`. Hai lần chạy dùng `STAFF_TEST_POSTGRES=1`, Python 3.14.4 và pytest 9.2.0. Đã truy vấn tên database, user và kiểm tra database trống trước khi chạy. Suite dùng schema riêng, có chốt chặn kết nối PostgreSQL ngoài database test. Một số unit test tự chọn SQLite trong RAM hoặc không cần database theo thiết kế. Sau lần kiểm tra cuối, database còn 0 schema QA và 0 bảng người dùng. Container test đã trở lại trạng thái dừng ban đầu.

## Nguyên nhân và thay đổi

Hai helper cũ gọi `create_access_token(user.id)` trực tiếp. JWT có chữ ký nhưng thiếu `sid`, đồng thời fixture không tạo bản ghi `auth_sessions`. Backend đọc `sid` để tìm phiên còn hạn, chưa bị thu hồi và thuộc đúng người dùng. Yêu cầu vì vậy dừng tại xác thực trước khi tới nghiệp vụ. Khi chuyển sang đăng nhập thật, hai tiền điều kiện khác cũng cần cập nhật là hash mật khẩu của tài khoản test và migration tạo bảng phiên trong fixture dùng chung. [Dependency xác thực](../../backend/app/core/dependencies.py) · [Luồng đăng nhập](../../backend/app/api/auth.py)

| File trong `backend/tests/` | Thay đổi |
|---|---|
| [auth_fixture.py](../../backend/tests/auth_fixture.py) | Helper chung gọi `POST /auth/login` bằng mật khẩu ngẫu nhiên dùng trong test. Mỗi lần đăng nhập dùng cookie jar riêng để giữ được các phiên đồng thời. |
| [test_courses.py](../../backend/tests/test_courses.py) | Cập nhật fixture cha, hash mật khẩu và danh sách migration với `b8d2f6a91c30`. Các lớp test kế thừa nhận helper mới. |
| [test_admin_staff.py](../../backend/tests/test_admin_staff.py) | Dùng helper chung và dọn phiên trong fixture. Giữ các ca gửi token sai, hết hạn hoặc thiếu header. |
| [test_classes.py](../../backend/tests/test_classes.py), [test_rooms.py](../../backend/tests/test_rooms.py), [test_teacher_assignments.py](../../backend/tests/test_teacher_assignments.py), [test_registrations.py](../../backend/tests/test_registrations.py), [test_attendance.py](../../backend/tests/test_attendance.py), [test_learning_results.py](../../backend/tests/test_learning_results.py) | Với ca kiểm tra 403 của tài khoản không hoạt động, tạo phiên khi tài khoản hoạt động rồi chuyển sang trạng thái cần kiểm tra trong fixture. Giữ quyền, endpoint và mã phản hồi mà test yêu cầu. |

## Xác thực và refresh khi đang thao tác

- Cả 10 phương thức quản lý/phê duyệt nhân sự PASS trên PostgreSQL, gồm token hết hạn hoặc sai, thiếu header, sai role, tài khoản bị khóa và xét duyệt đồng thời. Ba phương thức kiểm tra token, role và trạng thái cũng PASS khi chạy riêng trên SQLite trong RAM.
- **Thu hồi phiên, PASS.** Trong phép thử riêng trên PostgreSQL, logout trả 204. Access token vừa thu hồi và yêu cầu refresh sau logout đều trả 401. Hai phiên được tạo độc lập qua helper vẫn đọc đúng tài khoản và trả 200. Phép thử này và ca trình duyệt được đếm riêng với 438 phương thức.
- **Trình duyệt, PASS.** Giáo viên sửa hai hàng trong sổ điểm rồi lưu một hàng ở thời điểm còn 20 giây theo đồng hồ của trang. Quan sát một lần `POST /auth/refresh` trả 200, kế tiếp đúng một PATCH trả 200. Đọc lại API xác nhận chỉ hàng đã lưu thay đổi. Bản nháp hàng kia vẫn hiển thị. Bài kiểm tra chỉ đặt thời gian của trang Playwright, giữ nguyên đồng hồ hệ điều hành và TTL Backend. [Bằng chứng trình duyệt](evidence/fix02-refresh.json)

## Phân loại 279 phương thức còn FAIL

Mỗi phương thức nằm ở một nhóm theo lỗi đầu tiên. Một số fixture dừng ngay ở khâu chuẩn bị nên các assertion phía sau chưa được thực thi. [Bằng chứng theo phương thức](evidence/fix02-suite.json)

| Nhóm | Số | Quan sát |
|---|---:|---|
| Trạng thái khai giảng | 138 | API hoặc dịch vụ báo lớp chưa khai giảng, kể cả ca kỳ vọng kiểm tra ngày, ca học, phòng hoặc điểm danh. |
| Phòng ưu tiên và API cũ | 102 | Gặp HTTP 410 ở luồng ghi cũ hoặc thiếu trường `is_default` / `default_room_id` mà test còn đọc. |
| Ngày bắt đầu giảng dạy | 4 | Fixture tạo buổi trước ngày Backend cho phép. |
| QA-SEED | 12 | Giống trước sửa. 11 phương thức lập lịch lớp chưa khai giảng, một phương thức chạy seed lần hai nhận 1 thay vì 0. |
| Kết quả học tập | 7 | Có ca nhập điểm cuối kỳ nhận 409 vì chưa hoàn thành giảng dạy. Một ca Admin sửa điểm cho ghi danh đã hủy nhận 403 trong khi test đòi 200. Các ca còn lại cần đối chiếu điều kiện nhập điểm và dữ liệu trả về. |
| Phòng và khóa đồng thời cần đối chiếu | 6 | Gồm phản hồi thiếu `id`, ràng buộc hoặc chờ khóa khác kỳ vọng. |
| Lập lịch và đổi phòng cần đối chiếu | 10 | Gồm 409 khác mã mong đợi, kết quả đặt lịch đồng thời, danh sách phòng hoặc dữ liệu đổi phòng khác kỳ vọng. |

Ưu tiên đối chiếu fixture khai giảng và API phòng cũ trước khi kết luận về nghiệp vụ nằm sau chúng. FIX02 chỉ thay đổi mã kiểm thử. QA-SEED và các sai lệch nghiệp vụ vẫn mở. Phép thử refresh xác nhận luồng lưu điểm nêu trên, chưa bao phủ mọi tình huống mất kết nối hoặc hết hạn phiên.
