# Pororo English — CMS

CMS quản lý trung tâm tiếng Anh, trước giai đoạn phát triển LMS. Backend FastAPI và Frontend Next.js nằm trong một workspace; hướng tổ chức Git đề xuất là một repository chung tại thư mục gốc.

## Công nghệ và dependency

- Backend: Python 3.14 (môi trường đã dùng: 3.14.4), FastAPI, SQLAlchemy, PostgreSQL 17, Alembic.
- Frontend: Next.js 16.4.6, React 19.3.0, TypeScript, Tailwind CSS. Next yêu cầu Node.js >=20.9.0 theo lockfile hiện tại.
- Xác thực: phiên đăng nhập, JWT, Argon2 và phân quyền Admin / Consultant / Teacher / Student.
- `backend/requirements.txt`: dependency runtime trực tiếp, pin theo môi trường hiện có.
- `backend/requirements-dev.txt`: gồm runtime, pytest và httpx dùng bởi TestClient.
- `frontend/package.json` và `package-lock.json`: giữ cùng nhau, cài bằng `npm ci`.

Manifest Backend chưa khóa toàn bộ dependency gián tiếp. Chưa cài thử trong virtualenv hoặc máy sạch ở bước chuẩn bị GitHub; không coi việc pin phiên bản là bằng chứng cài đặt lại đã PASS.

## Cấu trúc

```text
backend/app/                 API, model, schema, service, xác thực và phân quyền
backend/alembic/             Chuỗi migration, giữ nguyên lịch sử
backend/scripts/             Seed Admin và seed demo Phase 8B
backend/tests/               Test và guard database cách ly
frontend/src/                Giao diện Admin, Consultant, Teacher, Student
frontend/public/             Asset giao diện
docs/                       Tài liệu nghiệp vụ và báo cáo các phase
scripts/                    Công cụ local cho demo
docker-compose.demo.yml     PostgreSQL demo local, cổng 5434
docker-compose.test.example.yml  Mẫu cấu hình PostgreSQL test, cổng 5433
```

`docker-compose.yml` là cấu hình database legacy cổng 5432, không phải môi trường demo hiện hành.

## Khởi chạy demo hiện có

Giữ nguyên `.env`, `.env.demo`, container, volume và dữ liệu đang dùng. Không chép đè file môi trường, migrate hoặc seed lại chỉ để khởi động.

1. Mở Docker Desktop. Nếu container demo đã dừng, khởi động lại:

```powershell
docker start pororo_demo_db
```

2. Từ thư mục gốc, chạy Backend trong một terminal:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

3. Chạy Frontend trong terminal khác:

```powershell
cd frontend
npm.cmd run dev
```

Giao diện: http://localhost:3000. Backend: http://127.0.0.1:8000; health: http://127.0.0.1:8000/health; Swagger: http://127.0.0.1:8000/docs.

Backend tự đọc cấu hình local, chỉ chấp nhận demo tại `127.0.0.1:5434/english_center_demo`, user `english_demo`, container `pororo_demo_db`. Thiếu cấu hình hoặc sai đích sẽ dừng startup. Frontend proxy `/api` tới Backend cổng 8000.

## Cài đặt trên máy mới

Các bước này dành cho checkout mới; không thực hiện lại trên demo có dữ liệu.

```powershell
# Tại thư mục gốc
py -3.14 -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix frontend ci

# Chỉ sao chép khi chưa có file local
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
if (-not (Test-Path .env.demo)) { Copy-Item .env.demo.example .env.demo }
```

Điền cấu hình riêng trên máy:

- `.env`: `JWT_SECRET_KEY` ngẫu nhiên, riêng tư, ít nhất 32 ký tự.
- `.env.demo`: `PORORO_DATABASE_MODE=demo`, `PORORO_DEMO_DB_PASSWORD` và `PORORO_DATABASE_URL`.
- URL dùng driver `postgresql+psycopg`, host `127.0.0.1`, port `5434`, database `english_center_demo`, user `english_demo`. Mật khẩu trong URL phải khớp mật khẩu Compose; percent-encode ký tự đặc biệt.
- Các file example để trống thông tin nhạy cảm, không cung cấp tài khoản hay mật khẩu dùng chung.

Chỉ trên máy mới, khi chưa có container/volume demo:

```powershell
docker compose --env-file .env.demo -f docker-compose.demo.yml up -d --wait
```

Database mới hoàn toàn chưa có bảng. Sau khi xác nhận đúng instance local mới, chủ dự án có thể chạy migration từ thư mục Backend:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Head mã nguồn hiện tại: `f96c1e5a742b`. Database đã tồn tại phải được đối chiếu và sao lưu riêng trước mọi thay đổi; không reset, downgrade hay tự chuyển dữ liệu.

Database rỗng chưa có tài khoản đăng nhập. Việc tạo dữ liệu là thao tác riêng, chủ động, theo [hướng dẫn seed/demo](docs/DEMO_GUIDE.md). Seed Phase 8B sử dụng `DEMO_SEED_DATABASE_URL`, `DEMO_SEED_ENV`, `DEMO_SEED_PASSWORD`; giữ các giá trị riêng tư ngoài Git. Không chạy seed khi khởi động hằng ngày.

## Phạm vi CMS hiện tại

- Quản lý khóa học, mã khóa và sĩ số mặc định; khóa học không cấu hình lịch–ca.
- Tạo lớp theo lịch 246/357 và hai ca hiện có; phân công giáo viên, khai giảng từ tuần kế tiếp.
- Đăng ký khóa học và nguyện vọng, tổng hợp nhu cầu, xếp lớp và ghi danh.
- Ngừng khóa, hủy lớp, bảo lưu/học lại, bỏ học/hoàn tác và bảo toàn lịch sử Enrollment.
- Lập lịch theo tuần, chọn phòng từng buổi, đổi phòng, hủy và học bù.
- Điểm danh, xác nhận buổi, kết quả học tập và tiến độ.
- Những API ghi legacy đã ngừng vẫn giữ contract 410 và khả năng đọc lịch sử.

Theo báo cáo Phase 8B: demo mới có 47 tài khoản, 5 khóa, 8 lớp, 4 phòng. Đây là số liệu lúc bàn giao, có thể đổi khi chủ dự án thao tác demo. Giao diện Ghi danh đã được chỉnh sau đó bằng source; đợt UI đó chưa chạy kiểm thử. LMS chưa triển khai trong phạm vi này.

## Kiểm thử và artifact

Bước chuẩn bị GitHub không chạy test, lint, typecheck hoặc build. Khi tổ chức QA riêng, cài dependency development bằng `backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt`.

PostgreSQL test phải cách ly tại cổng 5433. File local `docker-compose.test.yml` không đưa lên Git vì chứa credential; mẫu `docker-compose.test.example.yml` yêu cầu tự cung cấp `PORORO_TEST_DB_PASSWORD`. Không chép đè cấu hình test đang có hoặc dùng database demo cho test ghi/xóa.

Giữ Backend tests, migration và báo cáo văn bản trong Git. `docs/qa/evidence`, `docs/qa/checks`, log, ảnh QA, cache và build output là file local, được ignore; liên kết evidence trong báo cáo lịch sử cần bộ artifact ngoài Git tương ứng. Không tuyên bố các file này đã được chuyển ra archive.

## Tài liệu và bảo mật

- [DEMO_GUIDE.md](docs/DEMO_GUIDE.md): seed, tài khoản giả lập và tình huống demo; mật khẩu ở ngoài repository.
- [PROJECT_HANDOFF_FOR_CLAUDE.md](docs/PROJECT_HANDOFF_FOR_CLAUDE.md): snapshot lịch sử; thông tin cũ cần đối chiếu README và báo cáo Phase mới.
- [PHASE8A_REPORT.md](docs/qa/PHASE8A_REPORT.md), [PHASE8B_REPORT.md](docs/qa/PHASE8B_REPORT.md): kết quả kiểm chứng tại thời điểm từng phase.
- [ROOM_ALLOCATION_BACKEND_DESIGN.md](docs/ROOM_ALLOCATION_BACKEND_DESIGN.md), [UI_FOUNDATION.md](docs/UI_FOUNDATION.md): quyết định nghiệp vụ và chuẩn giao diện.

Không đưa file môi trường, credential, session/token, tài liệu mật khẩu local hoặc database backup lên GitHub. Các giá trị giả lập trong unit test và URL placeholder trong Alembic không phải credential triển khai. Không dùng chúng làm cấu hình thật.

Không chạy `docker compose down -v`, reset/reseed demo hoặc thay đổi database để chuẩn bị GitHub.
