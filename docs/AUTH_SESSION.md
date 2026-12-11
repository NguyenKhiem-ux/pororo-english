# Phiên đăng nhập — cấu hình và áp dụng QA-03

## Cơ chế sau thay đổi

- Access JWT mặc định 30 phút, có `sid` liên kết `auth_sessions`. Backend vẫn xác minh chữ ký, `exp`, User active và RBAC; đồng thời kiểm tra phiên chưa bị thu hồi và chưa vượt hạn tuyệt đối.
- Login tạo phiên mới, trả access token cùng thời hạn thực tế và đặt cookie `pororo_refresh` (HTTP local) hoặc `__Host-pororo_refresh` (Secure=true) HttpOnly, host-only, `Path=/`. Prefix `__Host-` khi dùng HTTPS ngăn cookie Domain từ subdomain ghi đè. Không lưu refresh token trong JavaScript/localStorage. JWT cũ không có `sid` bị từ chối; sau triển khai cần đăng nhập lại một lần.
- Phiên tối đa 12 giờ từ login. Refresh không kéo dài `expires_at`; access JWT cũng không vượt thời điểm này. User bị vô hiệu hóa không được refresh. Logout thu hồi phiên trên server và xóa cookie; access JWT của phiên đó cũng không dùng tiếp được.
- Refresh xoay vòng theo generation dưới khóa dòng PostgreSQL. Cookie được tạo bằng HMAC có context riêng với khóa JWT; database chỉ lưu digest SHA-256 của token hiện tại và token trước. Token trước được chấp nhận trong 10 giây để trả lại đúng generation hiện tại, không tiếp tục xoay hay kéo dài cửa sổ. Token đã xoay bị dùng lại ngoài cửa sổ sẽ thu hồi phiên. Đổi JWT secret làm mất hiệu lực cả access/refresh hiện có.
- Browser dùng custom header `X-Pororo-CSRF: 1` cho refresh/logout; Backend kiểm Origin trong allowlist, không bật CORS tùy tiện. Login JSON cũng kiểm Origin. CLI không có Origin vẫn phải gửi custom header khi refresh/logout. Không thêm `Domain` cho cookie.
- API client chung chủ động refresh khi token còn dưới 30 giây hoặc khi nhận 401 có mã `access_expired`. Chỉ mã này từ dependency xác thực **trước business handler** mới được retry đúng một lần. Không tự gửi lại request ghi khi lỗi mạng/503 hoặc 401 không xác định. Request đã abort không được tự gửi lại.
- Single-flight trong mỗi tab và Web Locks cùng origin ngăn refresh/login/logout chạy đồng thời; BroadcastChannel chuyển access JWT mới trong bộ nhớ giữa các tab, localStorage chỉ giữ version/ID phiên không bí mật. SessionStorage giữ access JWT. Kiểm tra SID/version trước gửi và sau đọc response ngăn request/response phiên cũ chạm phiên mới.
- Refresh thành công không đổi prop token của Dashboard, không remount form và không phát thông báo hết hạn. Khi reload, cookie được kiểm tra lại trước khi lấy hồ sơ. Refresh bị từ chối vì hết hạn/thu hồi hoặc User bị khóa sẽ xóa auth state và hiện một thông báo ở Login. 403 thiếu quyền không refresh; lỗi mạng/503 giữ phiên để thử lại. Nếu logout lỗi mạng/503, UI báo chưa đăng xuất và giữ phiên để người dùng thử lại, không giả vờ đã thu hồi.
- Yêu cầu browser hiện đại hỗ trợ Web Locks và storage/cookie, chạy localhost/loopback hoặc HTTPS. Nếu thiếu Web Locks, client báo lỗi hỗ trợ trình duyệt, không tự dùng cơ chế tranh khóa kém an toàn. Đăng nhập/đăng xuất ở tab khác đưa tab cũ về Login để tránh lẫn tài khoản; có thể reload để khôi phục phiên cookie hiện tại.

## Cấu hình

Các giá trị mặc định phù hợp cách chạy thủ công tại `http://localhost:3000`. Không cần thêm biến môi trường hằng ngày. Khi cần, cấu hình trong `.env` gốc hoặc môi trường Backend, rồi chủ động khởi động lại Backend:

| Tên | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Access JWT, số nguyên dương; hạn còn bị giới hạn bởi phiên |
| `AUTH_SESSION_MAX_HOURS` | `12` | Hạn tuyệt đối tính từ login, số nguyên dương |
| `AUTH_COOKIE_SECURE` | `false` | Chỉ dùng false cho HTTP local; môi trường HTTPS phải đặt true |
| `AUTH_COOKIE_SAMESITE` | `lax` | `lax`, `strict` hoặc `none`; none bắt buộc Secure=true |
| `AUTH_ALLOWED_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Danh sách origin chính xác, phân cách dấu phẩy; không wildcard/path |

Giữ JWT secret hiện tại. Khi triển khai HTTPS, cấu hình Secure=true, allowlist origin HTTPS thật và chọn SameSite theo topology. Chỉ phát cookie qua HTTPS; không giảm CSRF hoặc SameSite để bỏ qua lỗi cấu hình. Frontend vẫn dùng `/api` qua Next rewrite tới Backend, không cần đọc cookie bằng JavaScript.

## Áp dụng một lần vào demo — người vận hành thực hiện

**Codex chưa áp dụng migration lên demo.** Revision mới `b8d2f6a91c30`, nối từ `a7c3e5f19b24`, chỉ thêm `auth_sessions` và indexes/constraints. Không cập nhật/xóa dữ liệu cũ. Backend có code mới cần bảng này trước khi sử dụng login/refresh. Không chạy seed hoặc đổi mật khẩu.

1. Khi sẵn sàng cập nhật, tự dừng Uvicorn của bạn để không phục vụ login trong lúc schema chưa cập nhật. Mở Docker Desktop. Từ thư mục gốc, sao lưu đúng database demo và xác minh archive; không in thông tin bí mật:

```powershell
$ErrorActionPreference = 'Stop'
. .\scripts\demo-env.ps1
Assert-DemoConfig
$docker = Get-DemoDocker
$name = 'pororo-demo-before-auth-session-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.dump'
$dir = Join-Path $DemoRoot 'backups'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$file = Join-Path $dir $name
$env:PGPASSWORD = $env:PORORO_DEMO_DB_PASSWORD
try {
    & $docker exec -e PGPASSWORD pororo_demo_db pg_dump -U english_demo -d english_center_demo -Fc -f "/tmp/$name"
    if ($LASTEXITCODE -ne 0) { throw 'Backup failed' }
    & $docker cp "pororo_demo_db:/tmp/$name" $file
    if ($LASTEXITCODE -ne 0 -or (Get-Item -LiteralPath $file).Length -lt 100) { throw 'Backup copy failed' }
    & $docker cp $file "pororo_demo_db:/tmp/check-$name"
    if ($LASTEXITCODE -ne 0) { throw 'Verification copy failed' }
    & $docker exec -e PGPASSWORD pororo_demo_db pg_restore --list "/tmp/check-$name" *> $null
    if ($LASTEXITCODE -ne 0) { throw 'Invalid archive TOC' }
    & $docker exec -e PGPASSWORD pororo_demo_db pg_restore --file /dev/null "/tmp/check-$name"
    if ($LASTEXITCODE -ne 0) { throw 'Unreadable backup payload' }
    Get-FileHash -LiteralPath $file -Algorithm SHA256
} finally { Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue }
```

2. Chỉ sau backup thành công, tại `backend`:

```powershell
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic heads
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -c "from sqlalchemy import inspect; from app.database import engine,DATABASE_URL; assert (DATABASE_URL.host,DATABASE_URL.port,DATABASE_URL.database,DATABASE_URL.username)==('127.0.0.1',5434,'english_center_demo','english_demo'); print('auth_sessions exists:',inspect(engine).has_table('auth_sessions'))"
```

Current dự kiến trước áp dụng là `a7c3e5f19b24`, head là `b8d2f6a91c30`; sau áp dụng current phải là `b8d2f6a91c30`, bảng tồn tại. Nếu revision/đích kết nối khác dự kiến, dừng để kiểm tra, không reset/downgrade/sửa alembic_version. Không restore đè database chỉ để thử.

3. Khởi động như cũ:

```powershell
# Terminal backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# Terminal frontend
npm run dev
```

4. Tải lại ứng dụng và đăng nhập bằng tài khoản/mật khẩu hiện có. Refresh cookie được tạo từ lần login này. Không cần script khởi động hay nạp thêm env mỗi ngày.

## Phạm vi đã xác minh và cần kiểm tra tiếp

Đã kiểm tra tĩnh TypeScript, ESLint và cú pháp Python các phần sửa. DDL của migration đã được xác minh trong schema tạm trên `english_center_test:5433`: cột, indexes, check constraints và FK, không tạo tài khoản hoặc bản ghi dữ liệu; schema đã dọn. Không chạy Playwright, chức năng trình duyệt, Backend suite hoặc tạo fixture QA; không thay thời hạn để thử.

Chưa chứng nhận refresh/auth chức năng PASS. Người vận hành cần kiểm: cookie HttpOnly/Secure/SameSite qua proxy thật; refresh khi Access JWT hết hạn và giữ draft; request ghi không bị lặp; reload; nhiều tab; logout/revocation; tài khoản bị khóa; hết hạn tuyệt đối 12h; replay sau rotation; phân biệt 403/503/mạng; response cũ sau đổi tài khoản. Không rút ngắn thời hạn demo để kiểm thử khi chưa có quyết định riêng.

API client hoặc helper nội bộ ký JWT trực tiếp không có `sid` không còn dùng được với API bảo vệ; phải lấy token qua login hoặc cập nhật helper khi có nhiệm vụ kiểm thử Backend riêng. Bộ test cũ chưa chạy/chưa điều chỉnh trong nhiệm vụ này theo giới hạn không tạo fixture và không chạy suite. Không suy ra kết quả của các bộ test cũ từ kiểm tra cú pháp.
