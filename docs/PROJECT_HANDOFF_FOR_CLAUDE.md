> Tài liệu này chứa các snapshot lịch sử. Hướng dẫn cài đặt/khởi chạy hiện hành nằm ở [README.md](../README.md); dependency Backend nằm ở [requirements.txt](../backend/requirements.txt). Chuẩn bị GitHub không đồng nghĩa đã cài thử trên máy sạch hoặc kiểm thử lại CMS.

# Pororo English — Tài liệu bàn giao cho Claude

## Cập nhật bàn giao 01/12/2026 — phòng theo từng buổi

**[D/S]** Đã thay quy trình phòng ưu tiên bằng phòng thực tế `ClassSession.room_id`. Admin **Phân bổ phòng học** (`?view=room-allocation`) dùng chung `WeeklyScheduling` với Consultant: chọn phòng riêng mỗi ngày, lưu một phần tuần, giữ draft khi lỗi, cả đợt nguyên tử. Admin **Lịch học** (`?view=schedules`) đã có màn thật; dùng chung `SessionWeek` với Consultant Lịch học/Hủy buổi & Học bù. Đã nối modal Đổi phòng và Lịch sử vào API thật, giữ Preview tham khảo.

**[D/S]** Admin/Consultant đều lập lịch, đổi phòng trước giờ, hủy, bù và đọc lịch sử. Hủy trong giờ cần xác nhận thực tế chưa diễn ra; từ giờ kết thúc chỉ Admin, vẫn bắt buộc xác nhận. Không hủy khi có điểm danh/đã xác nhận; không điểm danh/xác nhận lớp Chờ mở. Chỉ Admin quản lý phòng, phân công, khai giảng/hoàn thành và ngoại lệ. Giữ scope Teacher/Student, lịch sử và quy tắc kết quả học tập.

**[S]** Đã đóng ghi allocation và tự sinh lịch legacy bằng 410; GET lịch sử giữ nguyên, không migrate/chuyển đổi dữ liệu. Không cần migration mới. QA-03 giữ nguyên; xem `AUTH_SESSION.md` cho bước áp dụng riêng của Auth Session.

**[U]** Chưa kiểm thử API/trình duyệt/PostgreSQL của quy trình này. Chỉ kiểm tra tĩnh theo yêu cầu; các số liệu PASS trong tài liệu cũ không áp dụng cho thay đổi mới. Danh sách API và test cũ cần cập nhật nằm ở đầu [ROOM_ALLOCATION_BACKEND_DESIGN.md](ROOM_ALLOCATION_BACKEND_DESIGN.md). Không seed/reset, đổi mật khẩu hoặc cấu hình, không dừng server.

Các kế hoạch/phần mô tả phòng ưu tiên, Admin Lịch học placeholder và “chưa tích hợp đổi phòng” ở ảnh chụp 29/11 bên dưới đã được thay thế bởi cập nhật này. Việc kế tiếp là người dùng kiểm thử quy trình mới, không làm lại Preview/seed/môi trường. Chưa được tự sửa các việc ngoài phạm vi, gồm Teacher lưu điểm và Student xem trước ghi danh.

**File của thay đổi phân phòng 01/12:**

- Backend sửa: `app/api/attendance.py`, `class_sessions.py`, `classes.py`, `room_allocations.py`, `scheduling.py`; `app/schemas/class_session.py`, `scheduling.py`; `app/services/scheduling_rules.py` (đều trong `backend/`). Không sửa model hoặc Auth Session.
- Backend thêm: `backend/tests/test_session_policy.py` (kiểm tra thuần bộ nhớ, chưa chạy; không tạo dữ liệu/fixture/database).
- Frontend thêm: `frontend/src/features/scheduling/session-week.tsx`.
- Frontend sửa: `features/scheduling/weekly-scheduling.tsx`, `schedule-utils.ts`, `makeup-form.tsx`, `room-change-modals.tsx`; `features/admin/admin-dashboard.tsx`, `admin-menu.ts`, `room-allocation-manager.tsx`; `features/consultant/consultant-views.tsx`, `room-change-preview-data.ts` (đều dưới `frontend/src/`).
- Tài liệu: `docs/PROJECT_HANDOFF_FOR_CLAUDE.md`, `UI_FOUNDATION.md`, `ROOM_ALLOCATION_BACKEND_DESIGN.md`, `DEMO_GUIDE.md`.

**Áp dụng:** không cài dependency hoặc migration cho thay đổi phòng. Tại terminal của người vận hành, khởi động lại Backend bằng `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000` trong `backend`; Frontend bằng `npm run dev` trong `frontend`. Không chạy seed. QA-03 có hướng dẫn áp dụng riêng trong `AUTH_SESSION.md`, không được bỏ qua nếu chưa áp dụng.

---


**Cập nhật:** 29/11/2026, sau đợt tinh gọn source. Đây là tài liệu bàn giao chính, đã gộp nội dung còn hiệu lực của `CLAUDE_START_HERE.md` và bản audit 18–19/11 (hai bản cũ lưu trữ ngoài project). Tài liệu là ảnh chụp trạng thái, **không phải lệnh triển khai**.

**Ký hiệu kiểm chứng:** **[S]** đã đối chiếu source ngày 29/11/2026; **[T]** đã chạy kiểm tra (ghi ngày); **[D]** quyết định hoặc xác nhận của người dùng; **[U]** chưa xác minh. "Có UI/API [S]" không có nghĩa đã thử toàn bộ luồng trên trình duyệt hoặc PostgreSQL.

**Đọc theo thứ tự:**

1. Tài liệu này.
2. [DEMO_GUIDE.md](DEMO_GUIDE.md): môi trường demo, tài khoản, khởi động thủ công, kịch bản trình diễn, xử lý lỗi môi trường, lưu trữ.
3. [ROOM_ALLOCATION_BACKEND_DESIGN.md](ROOM_ALLOCATION_BACKEND_DESIGN.md): nghiệp vụ lịch và phòng, quyết định D-01 đến D-15, chi tiết API (mục 8.2–8.6), kết quả kiểm thử Backend (mục 11).
4. [UI_FOUNDATION.md](UI_FOUNDATION.md): chuẩn giao diện, ba màn Admin đã duyệt (mục 7) và Preview còn lại (mục 8). Đọc trước khi sửa giao diện.
5. [frontend/AGENTS.md](../frontend/AGENTS.md): Next.js 16 có thay đổi lớn; đọc hướng dẫn trong `node_modules/next/dist/docs/` trước khi viết code Next.

## 1. Trạng thái hiện tại

- **Môi trường đã chốt [D]:** container `pororo_demo_db`, volume `pororo_demo_pgdata`, database `english_center_demo`, user `english_demo`, địa chỉ `127.0.0.1:5434`, revision `a7c3e5f19b24`. Hằng ngày chỉ mở Docker Desktop, chạy Uvicorn và `npm run dev` thủ công theo DEMO_GUIDE; không cần script khởi động hoặc nhập biến môi trường.
- **Backend tự đọc `.env.demo` [S]:** [database.py](../backend/app/database.py) chỉ chấp nhận `english_demo` tại `127.0.0.1:5434/english_center_demo` có mật khẩu và xác minh kết nối lúc startup; cấu hình sai hoặc container chưa chạy sẽ dừng startup, không fallback về database cũ cổng 5432.
- **Xác thực đã chốt [T 29/11, lượt trước][D]:** 38/38 tài khoản dùng mật khẩu chung do người dùng đặt (không lưu trong source hoặc tài liệu); đăng nhập đại diện bốn vai trò qua cổng 8000 và 3000 đạt 8/8 HTTP 200 sau restart; người dùng đăng nhập Admin trên trình duyệt và thấy đủ 5 khóa học.
- **Dữ liệu demo [D]:** 38 tài khoản (1 Admin, 2 Consultant, 5 Teacher, 30 Student), 5 khóa học, 8 lớp, 5 phòng, 31 buổi, 34 ghi danh, 99 điểm danh, 7 kết quả. Không seed lại, không đặt lại mật khẩu.
- **Backend [S][T]:** Bước 0–7 của thiết kế phân bổ phòng đã nghiệm thu trên PostgreSQL test riêng; API đổi phòng và lịch sử đổi phòng đã có. Không cần sửa Backend để tích hợp Consultant.
- **Frontend [S]:** Admin Course/Class/Room chính thức đã duyệt; Consultant Lập lịch theo tuần và Học bù đã nối API thật. **Đổi phòng/Lịch sử đổi phòng mới có Preview được duyệt và modal dùng chung, chưa nối màn Consultant chính thức.**
- **Tinh gọn source 29/11/2026:** ảnh và script QA, Preview Admin Course/Class/Room, script khởi động nền, backup và tài liệu cũ đã chuyển sang `C:\Users\admin\Documents\english-center-ai-archive` (kiểm tra SHA-256). Không xóa test nào. Chi tiết ở DEMO_GUIDE mục Lưu trữ.

## 2. Kiến trúc hệ thống

### 2.1. Công nghệ

| Thành phần | Đã xác minh |
| --- | --- |
| Frontend | Next.js 16.4.6, React 19.3.0, TypeScript 5, Tailwind CSS 4.3.3 (`@tailwindcss/turbopack`), ESLint 9; [package.json](../frontend/package.json) **[S]** |
| Backend | FastAPI 0.162.4, SQLAlchemy 2.1.8, Alembic 1.20.1, Pydantic 2.14.3, psycopg 3.3.8, PyJWT 2.15.1, Argon2; venv Python **3.14.4** trong khi README ghi 3.12 **[T 29/11]** |
| Database | PostgreSQL 17 + pgvector: demo cổng 5434 ([docker-compose.demo.yml](../docker-compose.demo.yml)), test cổng 5433 ([docker-compose.test.yml](../docker-compose.test.yml)), database cũ cổng 5432 ([docker-compose.yml](../docker-compose.yml), không dùng để phát triển) **[S]** |
| Proxy | Next rewrite `/api/:path*` tới `http://127.0.0.1:8000/:path*` trong [next.config.ts](../frontend/next.config.ts) **[S]** |

Biến môi trường, **chỉ liệt kê tên**: `.env` có `DB_PASSWORD` (không còn được dùng để kết nối), `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`, `ALLOW_ADMIN_BOOTSTRAP`; `.env.demo` có `PORORO_DEMO_DB_PASSWORD`, `PORORO_DATABASE_MODE`, `PORORO_DATABASE_URL`, `DEMO_SEED_ENV`, `DEMO_SEED_DATABASE_URL`. Seed dùng thêm `DEMO_SEED_PASSWORD`; test PostgreSQL dùng `STAFF_TEST_POSTGRES`, `TEST_DATABASE_URL`; Next config đọc `NEXT_KEY_AUDIT_DIR` (thư mục build tách riêng, mặc định `.next`). Không sao chép giá trị bí mật. Backend đã có manifest runtime trực tiếp có pin phiên bản ở [requirements.txt](../backend/requirements.txt); [requirements-dev.txt](../backend/requirements-dev.txt) gồm runtime, pytest và httpx. Chưa cài thử trên môi trường sạch.

### 2.2. Cấu trúc source

```text
english-center-ai/
├── .vscode/settings.json          ẩn thư mục phụ trong Explorer (không ảnh hưởng build/test)
├── backend/
│   ├── alembic/versions/          15 migration tuyến tính, head a7c3e5f19b24
│   ├── app/
│   │   ├── api/                   router theo nghiệp vụ
│   │   ├── core/                  dependencies (RBAC), security (JWT/Argon2), transactions
│   │   ├── models/  schemas/      SQLAlchemy model, Pydantic schema
│   │   ├── services/              scheduling_rules.py, session_lifecycle.py
│   │   ├── database.py            cấu hình database demo, không fallback
│   │   └── main.py                gắn router, kiểm tra kết nối lúc startup
│   ├── scripts/                   seed_admin.py, seed_demo.py
│   └── tests/                     unittest/pytest, chặn PostgreSQL ngoài database test
├── frontend/
│   ├── public/images/             logo và ảnh trang đăng nhập chính thức
│   └── src/
│       ├── app/                   page.tsx (route "/" điều hướng ?view=), layout, globals.css,
│       │                          ui-preview/consultant/room-change (Preview còn lại)
│       ├── components/            layout (Sidebar, Header), shared, ui (UI Foundation)
│       ├── features/              admin, auth, consultant, portal, registration,
│       │                          scheduling, student, teacher
│       └── lib/api/admin-api.ts   apiRequest, adminRequest, ApiError
├── docs/                          4 tài liệu chính
└── scripts/                       demo-env.ps1, setup-demo.ps1
```

### 2.3. Luồng dữ liệu

- Trình duyệt gọi `/api/...`; Next rewrite chuyển tới FastAPI. [page.tsx](../frontend/src/app/page.tsx) giữ JWT trong `sessionStorage` với key `pororo-admin-token` cho cả bốn vai trò, gọi `/auth/me` rồi chọn dashboard theo role/status (Admin, Consultant, Teacher/Student qua portal) **[S]**. [admin-api.ts](../frontend/src/lib/api/admin-api.ts) cung cấp `apiRequest`/`adminRequest`; Backend quyết định quyền qua `require_roles(...)` trong [dependencies.py](../backend/app/core/dependencies.py).
- Backend chia `api/` → `schemas/` → `models/` → `services/`. [transactions.py](../backend/app/core/transactions.py) commit/rollback, ánh xạ `IntegrityError` thành HTTP 409 (thông báo riêng cho unique index đã biết) và `OperationalError` thành 503 **[S]**. Các đường ghi lịch/phòng dùng khóa hàng, `lock_timeout` 5 giây trên PostgreSQL và unique index làm chốt chặn cuối.
- Khóa học giữ cấu hình; lớp giữ `total_sessions_snapshot` từ lần xếp lịch đầu hoặc khi Admin bổ sung chỉ tiêu, và `passing_score_snapshot` khi hoàn thành. Lịch tuần/học bù tạo `ClassSession` với `room_id` riêng; `RoomAllocation` chỉ là phòng ưu tiên cấp lớp, không giữ chỗ. `WeekSession` là schema request, không phải bảng.

### 2.4. Model và migration

| Model / bảng | Ý nghĩa chính |
| --- | --- |
| `User` / `users` | Bốn vai trò, trạng thái, mật khẩu băm, duyệt nhân sự |
| `Course` / `courses` | name, program, description (≤1.000), tháng, học phí, `total_sessions`, `passing_score`, trạng thái, xóa mềm |
| `EnglishClass` / `english_classes` | FK Course, min/max, lịch `246`/`357`, ca, pending/ongoing/completed, snapshot buổi/điểm, audit hoàn thành |
| `Room`, `RoomAllocation` | Phòng (xóa mềm) và phòng ưu tiên cấp lớp, tối đa một bản ghi active mỗi lớp, không giữ chỗ |
| `TeacherAssignment`, `ClassSession` | Phân công cấp lớp; buổi học gắn lớp, giáo viên, phòng thực tế, liên kết buổi bị hủy, audit hủy/xác nhận |
| `ClassSessionRoomChange` | Lịch sử đổi phòng từng buổi: phòng cũ/mới, người đổi, thời điểm, lý do, ngoại lệ |
| `RegistrationRequest`, `RegistrationRequestHistory`, `Enrollment` | Yêu cầu, đề xuất lớp thay thế, lịch sử; ghi danh active/cancelled |
| `Attendance`, `AttendanceChange`, `LearningResult` | Điểm danh mỗi buổi/học viên; audit sửa sau xác nhận; điểm giữa/cuối kỳ và kết quả |

Chuỗi Alembic **[S]**: `6c9100fb5899` users → `a482c7e910bd` courses → `b715da809e23` classes → `c926e4f310ab` rooms/allocations → `d037f5a421bc` assignments → `e148a6b532cd` registration/enrollment → `f259b7c643de` sessions → `a36c8e9d104f` attendance → `b47d9f6e205a` results → `d92c4a7b1e63` course outcomes → `e8a4f1c2b903` flexible weeks → `f61e2d4c9a70` lifecycle → `b93d8f4c2a61` attendance audit → `c04e9a3b7d82` course description → **`a7c3e5f19b24`** lịch sử đổi phòng (head).

### 2.5. Phân quyền

| Quy tắc | Nguồn |
| --- | --- |
| `/auth/register`, `/auth/login`, `/auth/me`; Student tự đăng ký thành active, Teacher/Consultant chờ Admin duyệt qua `/admin/staff/...` | [auth.py](../backend/app/api/auth.py), [admin_staff.py](../backend/app/api/admin_staff.py) **[S]** |
| JWT được kiểm cùng trạng thái User trong database; `require_roles(...)` chặn sai vai trò ở Backend | [dependencies.py](../backend/app/core/dependencies.py), [security.py](../backend/app/core/security.py) **[S]** |
| Menu theo vai trò và `?view=`; ẩn menu không thay thế RBAC | [admin-menu.ts](../frontend/src/features/admin/admin-menu.ts), [consultant-menu.ts](../frontend/src/features/consultant/consultant-menu.ts), [portal-menu.ts](../frontend/src/features/portal/portal-menu.ts) **[S]** |
| Tài khoản Admin chỉ tạo bằng [seed_admin.py](../backend/scripts/seed_admin.py) khi bật `ALLOW_ADMIN_BOOTSTRAP` thủ công; không đăng ký công khai | **[S]** |

## 3. Tiến độ Backend

Phần lịch, phòng, sĩ số và phân công giáo viên đã nghiệm thu trên PostgreSQL test riêng (thiết kế Backend mục 11, 13) **[T 18–19/11]**.

| Nhóm route | Vai trò / nghiệp vụ | Source |
| --- | --- | --- |
| `/auth`, `/admin/staff` | Đăng ký, đăng nhập, hồ sơ; Admin duyệt nhân sự | [auth.py](../backend/app/api/auth.py), [admin_staff.py](../backend/app/api/admin_staff.py) |
| `/admin/courses`, `/admin/classes`, `/admin/rooms` | Admin CRUD; lớp có `PATCH /{id}/session-target`, chuyển trạng thái qua PUT; Class/Room có sắp xếp phía server, Course chưa có | [courses.py](../backend/app/api/courses.py), [classes.py](../backend/app/api/classes.py), [rooms.py](../backend/app/api/rooms.py) |
| `/admin/room-allocations`, `/admin/teacher-assignments` | Phòng ưu tiên của lớp; phân công giáo viên | [room_allocations.py](../backend/app/api/room_allocations.py), [teacher_assignments.py](../backend/app/api/teacher_assignments.py) |
| `/student/registration-*`, `/staff/registration-*`, `/staff/enrollments` | Student gửi/tra cứu, phản hồi đề xuất; Admin/Consultant xử lý yêu cầu, ghi danh, hủy ghi danh | [student_registrations.py](../backend/app/api/student_registrations.py), [registration_reviews.py](../backend/app/api/registration_reviews.py) |
| `/scheduling`, `/class-sessions`, `/admin/class-sessions` | Lịch tuần, phòng khả dụng, học bù, tiến độ; xem/hủy/xác nhận buổi; đổi phòng và lịch sử đổi phòng; ngoại lệ Admin | [scheduling.py](../backend/app/api/scheduling.py), [class_sessions.py](../backend/app/api/class_sessions.py), [scheduling_rules.py](../backend/app/services/scheduling_rules.py), [session_lifecycle.py](../backend/app/services/session_lifecycle.py) |
| `/attendance`, `/classes/{id}/learning-results`, `/learning-progress` | Điểm danh, nhập điểm, xét đầu ra, tiến độ theo quyền | [attendance.py](../backend/app/api/attendance.py), [learning_results.py](../backend/app/api/learning_results.py), [learning_progress.py](../backend/app/api/learning_progress.py) |

**API lịch và phòng Frontend cần dùng [S]**

| API | Quyền | Mục đích và dữ liệu |
| --- | --- | --- |
| `GET /scheduling/classes` | Admin, Consultant | Lớp để lập lịch; có `study_pattern`, `shift_code`, `start_date`, `end_date`, `max_students`, `default_room_id`, `default_room_name`, `default_room_usable`, tiến độ |
| `GET /scheduling/room-options` | Admin, Consultant | Phòng theo `class_id`, `session_date`, `shift_code`, `purpose` (`regular`, `makeup`, `room_change`), `session_id` khi đổi phòng. Trả `slot_valid`, `slot_detail`, `slot_reason_code`, `items[]` gồm `room_id`, `room_name`, `capacity`, `available`, `reason_code`, `detail`, `is_default` |
| `GET /scheduling/availability` | Admin, Consultant | Kiểm tra một phòng tại một ngày và ca, có `reason_code` |
| `GET /scheduling/week` | Admin, Consultant, Teacher, Student | Lịch tuần theo phạm vi dữ liệu của vai trò |
| `POST /scheduling/week` | Consultant | Lưu lịch tuần; lỗi 409 nêu số thứ tự buổi |
| `POST /scheduling/sessions/{id}/makeup` | Consultant | Xếp học bù cho buổi đã hủy |
| `PATCH /class-sessions/{id}/room` | Consultant | Đổi phòng trước giờ học. Body `room_id`, `expected_room_id`, `reason` (5–500 ký tự) |
| `PATCH /admin/class-sessions/{id}/room` | Admin | Đổi phòng, kể cả ngoại lệ sau giờ bắt đầu khi buổi còn `scheduled` và chưa có điểm danh |
| `GET /class-sessions/{id}/room-changes` | Admin, Consultant | Lịch sử: `old_room_name`, `new_room_name`, `changed_by_name`, `changed_at`, `reason`, `is_exception` |
| `/admin/room-allocations` | Admin | Phòng ưu tiên; mỗi dòng có `room_usable` |
| `PUT /admin/classes/{id}`, `POST`/`PUT /admin/teacher-assignments`, `PUT`/`DELETE /admin/rooms/{id}` | Admin | Trả 409 cho sĩ số vượt phòng thực tế, đổi/xóa ngày không hợp lệ, giáo viên trùng lịch, phòng còn buổi hoặc đã có lịch sử |

- `room_usable` và `default_room_usable` chỉ cho biết phòng còn hoạt động và đủ sức chứa, **không có nghĩa phòng đang trống**; phòng trống theo ngày/ca lấy từ `room-options`.
- Lỗi nghiệp vụ trả `detail` dạng chuỗi: 409 là vi phạm quy tắc, 503 là database bận và có thể thử lại. Frontend chỉ hiển thị kết quả, không tự tính lại quy tắc.
- `POST /admin/class-sessions` và `POST /admin/class-sessions/generate` đã đóng băng (deprecated, chỉ Admin): không dùng cho màn hình mới, nhưng API và test vẫn còn.

## 4. Tiến độ Frontend

| Vai trò / màn hình | Trạng thái [S] | Giới hạn / việc còn lại |
| --- | --- | --- |
| Admin: Khóa học, Lớp học, Phòng học | Chính thức, UI Foundation, API thật; đã duyệt (UI_FOUNDATION mục 7) **[D]** | Không làm lại. Khóa học chưa sắp xếp theo tên vì API chưa hỗ trợ |
| Admin: Tổng quan, Phê duyệt tài khoản | [admin-dashboard.tsx](../frontend/src/features/admin/admin-dashboard.tsx) → `/admin/staff/...` | Giao diện cũ |
| Admin: Phân bổ phòng | [room-allocation-manager.tsx](../frontend/src/features/admin/room-allocation-manager.tsx) → `/admin/room-allocations` | Màn cũ: vẫn gọi là "phân bổ", còn câu "Lớp kết thúc sẽ tự giải phóng phòng", chưa hiển thị `room_usable`; chưa có thiết kế duyệt |
| Admin: Phân công giáo viên, Kết quả học tập, Yêu cầu/Ghi danh | [teacher-assignment-manager.tsx](../frontend/src/features/admin/teacher-assignment-manager.tsx), [learning-result-manager.tsx](../frontend/src/features/admin/learning-result-manager.tsx), [registration-manager.tsx](../frontend/src/features/registration/registration-manager.tsx) | Có UI/API, giao diện cũ. Danh sách ghi danh chỉ tải `limit=100` |
| Admin: Lịch học, Học viên, Giáo viên, Tư vấn viên, Điểm danh | `schedules`, `students`, `teachers`, `consultants`, `attendance` là Placeholder | Chưa triển khai; cần đặc tả trước |
| Consultant: Tổng quan, Lớp học, Xem lịch, Tiến độ, Yêu cầu đăng ký, Ghi danh | [consultant-dashboard.tsx](../frontend/src/features/consultant/consultant-dashboard.tsx), [consultant-views.tsx](../frontend/src/features/consultant/consultant-views.tsx), registration-manager | Nối API hiện có |
| Consultant: Lập lịch theo tuần (`?view=weekly-scheduling`) | [weekly-scheduling.tsx](../frontend/src/features/scheduling/weekly-scheduling.tsx) gọi `/scheduling/classes`, `/scheduling/week`, `room-options?purpose=regular`, `/scheduling/availability`; UI Foundation | Đã được người dùng chấp nhận **[D]**. QA lưu trữ: 53/53 trên FastAPI + SQLite cô lập |
| Consultant: Hủy buổi & Học bù (`?view=cancel-makeup`) | `SessionWeek mode="manage"` gọi API hủy; [makeup-form.tsx](../frontend/src/features/scheduling/makeup-form.tsx) gọi `room-options?purpose=makeup` và POST học bù, xử lý 409/422/503 | QA lưu trữ: 36/36 trên SQLite cô lập. Giữ nguyên khi tích hợp đổi phòng |
| Consultant: Đổi phòng & Lịch sử | Preview `/ui-preview/consultant/room-change` đã duyệt **[D]**; [room-change-modals.tsx](../frontend/src/features/scheduling/room-change-modals.tsx) và type trong [schedule-utils.ts](../frontend/src/features/scheduling/schedule-utils.ts) sẵn sàng | **Chưa tích hợp:** modal chỉ được import ở Preview; `SessionWeek` chưa có thao tác hoặc callback API đổi phòng |
| Teacher | [teacher-views.tsx](../frontend/src/features/teacher/teacher-views.tsx), [teacher-attendance.tsx](../frontend/src/features/teacher/teacher-attendance.tsx), [portal-shared.tsx](../frontend/src/components/shared/portal-shared.tsx) → lịch tuần, điểm danh, xác nhận buổi, điểm, tiến độ | Danh sách lớp suy từ buổi đã xếp (lớp đã phân công chưa có buổi không hiện); lỗi lưu điểm hiển thị qua vùng thông báo như thành công; lịch sử sửa điểm danh chưa có API/UI |
| Student | [student-views.tsx](../frontend/src/features/student/student-views.tsx), portal-shared, registration-manager → lớp, lịch, chuyên cần, kết quả, đăng ký | Chưa xem được lịch buổi thực tế trước khi đăng ký |

Chỉ có một Preview trong source: `/ui-preview/consultant/room-change` (UI_FOUNDATION mục 8). Preview Admin Course/Class/Room đã gỡ ngày 29/11/2026 vì màn chính thức đã duyệt và không còn phụ thuộc. Chưa có Frontend unit test.

## 5. Quyết định nghiệp vụ đã thống nhất

1. **Lịch 246/357 [D][S]:** `246` học thứ 2/4/6, `357` học thứ 3/5/7; `evening_1` là 18:00–19:45, `evening_2` là 20:00–21:45. Buổi chính khóa phải đúng thứ, đúng ca, nằm trong khoảng ngày của lớp nếu có, và chưa đến giờ bắt đầu.
2. **Phòng ưu tiên (`RoomAllocation`):** gợi ý cấp lớp, tối đa một phòng ưu tiên hiệu lực mỗi lớp; không giữ chỗ, nhiều lớp dùng chung được; đổi hoặc hủy không làm thay đổi buổi đã xếp.
3. **Phòng thực tế (`ClassSession.room_id`):** phòng của từng buổi và là nguồn giữ chỗ duy nhất. Một phòng không có hai buổi cùng ngày và ca. Phòng còn buổi `scheduled` không được ngừng hoạt động hoặc giảm sức chứa dưới nhu cầu của các buổi đó.
4. **Phòng khả dụng:** `room-options` trả danh sách phòng và lý do không dùng được theo ngày, ca; chỉ là gợi ý, API ghi luôn kiểm tra lại.
5. **Đổi phòng từng buổi:** Consultant đổi trước giờ bắt đầu; Admin được đổi sau giờ bắt đầu như ngoại lệ nếu buổi còn `scheduled` và chưa có điểm danh; mỗi lần đổi bắt buộc có lý do.
6. **Lịch sử đổi phòng:** lưu phòng cũ, phòng mới, người đổi, thời điểm, lý do, ngoại lệ; không có API sửa hoặc xóa.
7. **Học bù:** chỉ xếp cho buổi đã hủy; được miễn thứ, ca và khoảng ngày của lớp nhưng vẫn phải chưa đến giờ, có phòng hợp lệ, không trùng lịch và còn chỉ tiêu. Mỗi buổi hủy tối đa một buổi bù trực tiếp. Buổi bù hiện chuyển thẳng sang `scheduled`; **chưa có bước Consultant xác nhận riêng** hay dữ liệu đồng ý của các bên.
8. **Sĩ số:** tăng `max_students` bị từ chối nếu phòng thực tế của bất kỳ buổi `scheduled` nào không đủ chỗ, kể cả buổi quá giờ chưa xử lý. Hệ thống không tự đổi phòng.
9. **Phân công giáo viên:** một giáo viên không nhận hai lớp cùng mẫu lịch, cùng ca và có khoảng ngày giao nhau; nếu một trong hai lớp thiếu ngày, hệ thống từ chối và yêu cầu nhập ngày.
10. **Khoảng ngày của lớp:** đổi ngày không được đẩy buổi chính khóa đang hợp lệ ra ngoài (D-12); lớp còn buổi `scheduled` không được xóa ngày đã thiết lập (D-13).
11. **Khai giảng và hoàn thành:** khai giảng chỉ `pending → ongoing`, cần ghi danh active đạt `min_students` và phân công hợp lệ với Teacher active. Hoàn thành cần chỉ tiêu đã cố định, đủ số buổi **đã xác nhận**, không còn buổi `scheduled`/chưa xác nhận; lưu người/thời điểm và `passing_score_snapshot`; không bắt mọi học viên đạt.
12. **Kết quả học tập:** lớp chưa hoàn thành → `in_progress`; hoàn thành nhưng thiếu điểm cuối kỳ hoặc điểm chuẩn → `not_evaluated`; điểm cuối kỳ ≥ chuẩn → `passed`, thấp hơn → `failed`; không dùng chuyên cần.
13. **Buổi học và điểm danh:** hủy trước giờ bắt đầu, có lý do, chưa có điểm danh; Teacher xác nhận sau giờ kết thúc khi đủ điểm danh; tiến độ chỉ đếm buổi đã xác nhận. Teacher sửa điểm danh sau buổi được nhưng không sau khi lớp hoàn thành; sửa sau xác nhận được audit.
14. **Ghi danh:** Student gửi yêu cầu; nhân sự có thể đề xuất lớp khác **cùng Course** trước khi duyệt, Student xác nhận/từ chối; Admin/Consultant hủy được Enrollment active (`POST /staff/enrollments/{id}/cancel`).
15. **Student xem lịch trước khi đăng ký [D]:** đã thống nhất là cần, nhưng API hiện chỉ cho Student có Enrollment active xem lịch buổi.

**Tạm hoãn để hỏi ý kiến giảng viên [D], không tự triển khai:** Student tự hủy đăng ký trước khai giảng; chuyển lớp sau ghi danh; chuyển Course; học phí khi chuyển lớp; giao diện minh chứng, thỏa thuận và phê duyệt học bù chi tiết. Hủy ghi danh bởi nhân sự là nghiệp vụ khác đã có.

## 6. Đang dang dở và nhiệm vụ tiếp theo

**Đã triển khai trong source 01/12/2026, chờ người dùng kiểm thử:** Admin Phân bổ phòng học/Lịch học, Consultant chọn phòng từng buổi, Đổi phòng/Lịch sử và hủy khẩn cấp. Xem mục cập nhật đầu tài liệu và thiết kế hiện hành. Preview chưa xóa. Không quay lại cơ chế phòng ưu tiên.

**Ngoài nhiệm vụ này, chưa thực hiện:** sửa Teacher danh sách lớp từ phân công/lỗi lưu điểm; quyền Student xem trước ghi danh; hoàn thiện các luồng đang tạm hoãn. Không tự nối tiếp khi chưa được giao.

**Nợ kỹ thuật còn mở**

| Mức | Vấn đề | Hướng xử lý tối thiểu |
| --- | --- | --- |
| Cao | Student chưa ghi danh không xem được buổi/ngày/phòng của lớp định đăng ký | Xác định phạm vi dữ liệu công khai và API đọc an toàn cho lớp đang tuyển |
| Cao | Học bù tạo thẳng `scheduled`, chưa có bước Consultant xác nhận hoặc lưu thỏa thuận | Chốt trạng thái, actor và nghĩa của "xác nhận" trước khi thêm nghiệp vụ |
| Vừa | Quy trình phân phòng mới chưa được kiểm thử tích hợp | Kiểm thử theo đặc tả hiện hành 01/12; đã bỏ phòng ưu tiên khỏi vận hành |
| Vừa | Danh sách ghi danh nhân sự chỉ tải 100 bản ghi; bản ghi 101+ không xem được | Phân trang thật ở UI ([registration-manager.tsx](../frontend/src/features/registration/registration-manager.tsx)) |
| Vừa | Teacher: lớp đã phân công nhưng chưa có buổi không hiện; lỗi lưu điểm hiển thị như thành công | Sửa trong [teacher-views.tsx](../frontend/src/features/teacher/teacher-views.tsx) |
| Vừa | Thiếu manifest dependency runtime Backend; venv Python 3.14.4 lệch README 3.12 | Chốt phiên bản và thêm manifest trong nhiệm vụ môi trường riêng |
| Thấp | Database cũ `english_center` cổng 5432 còn ở `c04e9a3b7d82`, chưa có `a7c3e5f19b24`; ghi chú Q3/Q10 trong thiết kế Backend là audit 18/11 | Không thuộc quy trình phát triển; chỉ xử lý khi có phê duyệt riêng, sau backup |

## 7. Kiểm thử và giới hạn

| Lần chạy | Kết quả |
| --- | --- |
| Toàn suite 18/11/2026, PostgreSQL test riêng | **401/401 đạt** **[T]** |
| Toàn suite 18/11/2026, SQLite | 332 đạt, 0 lỗi, 69 bỏ qua (test chỉ chạy trên PostgreSQL) **[T]** |
| Test đồng thời 18/11/2026 | 69 test × 3 vòng, 207/207 đạt **[T]** |
| Sau D-14/D-15, nhóm trọng tâm | PostgreSQL test 76/76 đạt; SQLite 64 đạt, 12 bỏ qua **[T]** (thiết kế Backend mục 11.10, 11.11) |
| QA trình duyệt 21–22/11/2026 (lưu trữ) | Lập lịch tuần 53/53, học bù 36/36 trên FastAPI + SQLite cô lập; Preview đổi phòng 37/37 dữ liệu mẫu. Không phải kiểm thử tích hợp trên PostgreSQL demo |
| Kiểm tra sau tinh gọn 29/11/2026 | Xem mục 7.1 |

Sau D-14/D-15 chưa chạy lại toàn bộ suite. Hiện có **435 test** trong 21 file (pytest collect 29/11). SQLite không chứng minh tính đúng đồng thời của PostgreSQL; chưa kiểm thử tải lớn; chưa chứng nhận mọi luồng Frontend của bốn vai trò trên trình duyệt.

**Chạy test an toàn:** từ `backend`, `.\.venv\Scripts\python.exe -m pytest -q`. [conftest.py](../backend/tests/conftest.py) chặn mọi kết nối PostgreSQL ngoài `english_center_test` tại `127.0.0.1:5433` ngay trước khi mở socket; [postgres_guard.py](../backend/tests/postgres_guard.py) chỉ trả `TEST_DATABASE_URL` hợp lệ cho database test đó. Test PostgreSQL cần `STAFF_TEST_POSTGRES=1`, `TEST_DATABASE_URL` và container `pororo_test_db`. Không dùng `.env.demo` làm đích test có ghi/xóa. Frontend: `npx tsc --noEmit`, `npm run lint`, `npm run build`.

**Nhóm test:** xác thực/nhân sự ([test_admin_staff.py](../backend/tests/test_admin_staff.py)); khóa, lớp, phòng ([test_courses.py](../backend/tests/test_courses.py), [test_classes.py](../backend/tests/test_classes.py), [test_rooms.py](../backend/tests/test_rooms.py)); sĩ số, giáo viên, phòng ưu tiên ([test_class_capacity_teacher_rules.py](../backend/tests/test_class_capacity_teacher_rules.py), [test_preferred_room_rules.py](../backend/tests/test_preferred_room_rules.py), [test_teacher_assignments.py](../backend/tests/test_teacher_assignments.py)); lịch, học bù, đổi phòng ([test_scheduling.py](../backend/tests/test_scheduling.py), [test_scheduling_rules.py](../backend/tests/test_scheduling_rules.py), [test_scheduling_foundation.py](../backend/tests/test_scheduling_foundation.py), [test_session_room_changes.py](../backend/tests/test_session_room_changes.py), [test_class_sessions.py](../backend/tests/test_class_sessions.py), [test_session_lifecycle.py](../backend/tests/test_session_lifecycle.py), [test_legacy_session_api.py](../backend/tests/test_legacy_session_api.py)); ghi danh, điểm danh, kết quả ([test_registrations.py](../backend/tests/test_registrations.py), [test_attendance.py](../backend/tests/test_attendance.py), [test_learning_results.py](../backend/tests/test_learning_results.py), [test_learning_progress.py](../backend/tests/test_learning_progress.py)); bảo vệ database và seed ([test_database_config.py](../backend/tests/test_database_config.py), [test_postgres_guard.py](../backend/tests/test_postgres_guard.py), [test_seed_demo.py](../backend/tests/test_seed_demo.py)). `test_scheduling_rules.py`, `test_courses.py`, `test_session_room_changes.py`, `test_class_capacity_teacher_rules.py` còn là base class của các file khác.

**Rà soát test ngày 29/11/2026, không xóa test nào:** `test_scheduling.py` có phần không file nào khác kiểm (`week_start` không phải thứ Hai → 422, `/scheduling/week` không đăng nhập → 401, quyền xem lịch tuần theo Teacher/Student, API cũ `/scheduling/rooms`); `test_scheduling_foundation.py` kiểm `lock_teacher`, `current_time()` theo múi giờ nghiệp vụ, ánh xạ lỗi của `database_write`, dừng chờ khóa của mọi đường ghi lịch; `test_legacy_session_api.py` bảo vệ hai API tạo buổi đã đóng băng nhưng còn tồn tại; `test_scheduling_rules.py` là base của bốn file. Cặp gần trùng duy nhất là `test_generate_is_atomic_when_one_date_conflicts` (foundation) với `test_generate_checks_every_remaining_day_before_saving` (legacy): cùng tính nguyên tử của `/generate` nhưng dữ liệu khác nhau, nên giữ cả hai.

### 7.1. Kiểm tra sau tinh gọn 29/11/2026

Kiểm tra trọng tâm, không chạy lại toàn bộ test, không ghi database demo **[T 29/11]**:

| Kiểm tra | Kết quả |
| --- | --- |
| Import Backend, OpenAPI | Đạt: 59 path, 74 operation, giống hệt danh sách chụp trước khi dọn |
| Alembic | Head `a7c3e5f19b24`, 15 migration, không đổi (chỉ đọc script, không kết nối database) |
| Test discovery | 435 test, bằng trước khi dọn |
| Test bảo vệ database | `test_postgres_guard.py` + `test_database_config.py`: 19 đạt, 33 subtest đạt |
| Đích database | `demo 127.0.0.1 5434 english_center_demo english_demo` |
| TypeScript / ESLint | `npx tsc --noEmit`: đạt; `npm run lint`: đạt (cả trước và sau khi dọn) |
| Production build | `next build` đạt với thư mục build tách riêng `NEXT_KEY_AUDIT_DIR` (không đụng `.next` của dev server); route: `/`, `/_not-found`, `/ui-preview/consultant/room-change` |
| Route trên dev server 3000 | `/` 200; `/ui-preview/consultant/room-change` 200 (có nội dung Đổi phòng/Lịch sử); `/ui-preview/admin`, `/classes`, `/rooms` 404 như dự kiến |
| Liên kết tài liệu | 189 liên kết tương đối trong 6 file Markdown, 0 lỗi |
| Lưu trữ | 70 file trong `MANIFEST.tsv`, SHA-256 khớp 70/70 |

## 8. Quy tắc làm việc và an toàn

- Luôn đối chiếu source/schema/API hiện tại trước khi tin tài liệu; ghi rõ **[S]/[T]/[D]/[U]** khi báo cáo; không gọi Placeholder hoặc Preview là tính năng đã xong. Không báo PASS cho kiểm tra chưa chạy.
- Giữ nguyên UI Foundation, Sidebar, Header, logo, màu và các màn đã duyệt. Thiết kế chưa có trong UI Foundation phải được đề xuất và duyệt (đặc tả/Preview) trước khi áp dụng.
- Không tự triển khai các nghiệp vụ tạm hoãn ở mục 5. Không đổi JWT/RBAC, snapshot, audit điểm danh, lịch sử đổi phòng, công thức kết quả và dữ liệu lịch sử. Backend kiểm nghiệp vụ, Frontend chỉ trình bày.
- Không in hoặc commit `.env`, `.env.demo`, mật khẩu, JWT, URL chứa bí mật hay dữ liệu cá nhân. Không seed, migrate, reset, downgrade, sửa `alembic_version` hoặc đổi cấu hình database khi tiếp tục Frontend. Không truy cập hoặc sửa database cũ cổng 5432.
- Test ghi dữ liệu chỉ chạy trên `english_center_test` cổng 5433. `seed_demo.py --apply` chỉ ghi vào database `_demo` hoặc `_test` được chỉ định tường minh qua `DEMO_SEED_DATABASE_URL`; mọi chế độ của seed từ chối server PostgreSQL chính.
- Người dùng có thể đang chạy Backend 8000 (`--reload`) và Frontend 3000 (`next dev`): không dừng tiến trình của họ, không xóa `frontend/.next` khi Frontend đang chạy. Next 16 không cho chạy `next dev` thứ hai trong cùng thư mục; build kiểm tra có thể dùng `NEXT_KEY_AUDIT_DIR` để tách thư mục build. Sau khi xóa `.next`, chạy `npx next typegen` trước `tsc`.
- Root workspace không phải Git repository; `frontend/` là repository riêng chỉ có commit khởi tạo create-next-app. Không commit/push khi chưa được yêu cầu; chuẩn bị bản sao lưu trước thay đổi lớn, không giả định `git reset` hoàn tác được.

## 9. Bản đồ đọc file

1. Kiến trúc và quyền: [main.py](../backend/app/main.py), [database.py](../backend/app/database.py), [dependencies.py](../backend/app/core/dependencies.py), [transactions.py](../backend/app/core/transactions.py), [page.tsx](../frontend/src/app/page.tsx), [admin-api.ts](../frontend/src/lib/api/admin-api.ts).
2. Lịch và phòng: [scheduling_rules.py](../backend/app/services/scheduling_rules.py), [scheduling.py](../backend/app/api/scheduling.py), [class_sessions.py](../backend/app/api/class_sessions.py), [session_lifecycle.py](../backend/app/services/session_lifecycle.py), [room_allocations.py](../backend/app/api/room_allocations.py), [class_session.py](../backend/app/models/class_session.py), [room_allocation.py](../backend/app/models/room_allocation.py).
3. Consultant và lập lịch Frontend: [consultant-views.tsx](../frontend/src/features/consultant/consultant-views.tsx), [weekly-scheduling.tsx](../frontend/src/features/scheduling/weekly-scheduling.tsx), [makeup-form.tsx](../frontend/src/features/scheduling/makeup-form.tsx), [room-change-modals.tsx](../frontend/src/features/scheduling/room-change-modals.tsx), [schedule-utils.ts](../frontend/src/features/scheduling/schedule-utils.ts), Preview [room-change-preview.tsx](../frontend/src/features/consultant/room-change-preview.tsx).
4. Admin đã duyệt: [course-manager.tsx](../frontend/src/features/admin/course-manager.tsx), [class-manager.tsx](../frontend/src/features/admin/class-manager.tsx), [room-manager.tsx](../frontend/src/features/admin/room-manager.tsx), [components/ui](../frontend/src/components/ui), [admin-sidebar.tsx](../frontend/src/components/layout/admin-sidebar.tsx), [admin-header.tsx](../frontend/src/components/layout/admin-header.tsx).
5. Lớp, ghi danh, giáo viên: [classes.py](../backend/app/api/classes.py), [registration_reviews.py](../backend/app/api/registration_reviews.py), [teacher_assignments.py](../backend/app/api/teacher_assignments.py).
6. Seed và môi trường: [seed_demo.py](../backend/scripts/seed_demo.py), [seed_admin.py](../backend/scripts/seed_admin.py), [setup-demo.ps1](../scripts/setup-demo.ps1), [demo-env.ps1](../scripts/demo-env.ps1).
