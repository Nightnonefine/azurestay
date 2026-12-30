# Phase 5 — Đăng ký / đăng nhập bằng tài khoản Google

Mục tiêu: thêm nút "Tiếp tục với Google" ở trang Đăng nhập và Đăng ký; backend xác thực Google ID token
(Google Identity Services) rồi tìm/tạo user và phát JWT như đăng nhập thường. Đây là điểm cộng "Đăng nhập Auth"
trong đề tài.

Nguyên tắc: chỉ dùng **Google ID token** (không cần client secret). Nếu chưa cấu hình `Google:ClientId` thì
endpoint trả **503** với thông báo rõ ràng (giống cách VNPay chưa cấu hình), app vẫn chạy bình thường và ẩn nút
Google ở frontend. Không đụng VNPay, không đụng repo khác.

Working dir: `C:\Users\Public\azs-phase5` (branch `phase-5`). **KHÔNG commit, KHÔNG push.**

## 0. Quy ước chung

- Cập nhật `docs/SPEC.md` trước khi code (mục 3 Nghiệp vụ xác thực, mục 4 bảng endpoint Auth, mục cấu hình).
- Giữ convention hiện có: Controller, DTO record trong `Models/Dtos/`, lỗi `{ message }`, tiếng Việt, comment tiếng Việt.
- Không thêm gói NuGet mới nếu gói đang có dùng được (`Microsoft.IdentityModel.Protocols.OpenIdConnect` đã có
  gián tiếp qua `Microsoft.AspNetCore.Authentication.JwtBearer` → dùng `ConfigurationManager<OpenIdConnectConfiguration>`
  + `JsonWebTokenHandler`/`JwtSecurityTokenHandler` để validate ID token theo JWKS của Google:
  `https://accounts.google.com/.well-known/openid-configuration`). Nếu buộc phải thêm gói thì ghi lý do.
- `dotnet build` 0 warning; `npm run lint` 0/0; `npm run build` OK.

## 1. Backend

### 1.1. Model + DB
- `User`: thêm `[MaxLength(64)] public string? GoogleSub { get; set; }` (Google `sub` — định danh bền của tài khoản Google).
- `AppDbContext.OnModelCreating`: `HasIndex(u => u.GoogleSub).IsUnique().HasFilter("[GoogleSub] IS NOT NULL");`
- Migration mới: `AddGoogleAuth` (chạy trong `api/AzureStay.Api` sau `dotnet tool restore` trong `api/`).

### 1.2. Xác thực Google ID token — `Services/GoogleTokenService.cs`
- `record GoogleIdentity(string Sub, string Email, string? Name);` (đặt trong Services hoặc Models).
- Interface/class `GoogleTokenService` đăng ký DI (singleton hoặc scoped, ConfigurationManager dùng chung/thread-safe).
- Validate ID token:
  - Chữ ký theo JWKS của Google (lấy từ metadata OIDC ở trên; `ConfigurationManager` tự cache + refresh),
    `ValidateIssuer = true` với `ValidIssuers = { "accounts.google.com", "https://accounts.google.com" }`,
    `ValidateAudience = true`, `ValidAudience = Google:ClientId`, `ValidateLifetime = true`, `ClockSkew = 30s`.
  - `email_verified` phải là true (Google trả boolean hoặc chuỗi "true") — nếu không, coi là không hợp lệ.
  - Trả về `GoogleIdentity(sub, email, name)`; mọi lỗi → throw hoặc trả null (controller map 401).
- Không được gọi mạng mỗi request (ConfigurationManager tự cache).

### 1.3. Endpoint `POST /api/auth/google` (`AuthController`, `[AllowAnonymous]`)
- Body `GoogleLoginRequest(string? IdToken)` (thêm vào `AuthDtos.cs`).
- Thứ tự kiểm tra:
  1. `IdToken` rỗng → 400 `{ message: "Thiếu mã đăng nhập Google." }`.
  2. `Google:ClientId` rỗng → 503 `{ message: "Đăng nhập Google chưa được cấu hình." }`.
  3. Token không hợp lệ/hết hạn → 401 `{ message: "Đăng nhập Google không hợp lệ hoặc đã hết hạn." }`.
- Tìm/tạo user (email so sánh không phân biệt hoa thường, trim):
  - Có user với `GoogleSub == sub`: nếu `Status == Locked` → 403 `{ message: "Tài khoản đã bị khoá." }` (giống login); không thì đăng nhập.
  - Chưa có, nhưng có user theo `Email`: nếu `Status == Locked` → 403; nếu user đó đã có `GoogleSub` khác → 400
    `{ message: "Email này đã được liên kết với một tài khoản Google khác." }`; nếu `GoogleSub` null → gán `sub`
    (liên kết tài khoản mật khẩu sẵn có), nếu `FullName` trống thì điền tên từ Google.
  - Chưa có user nào → tạo mới: `GoogleSub = sub`, `Email`, `FullName` = tên Google (nếu trống lấy phần trước `@`),
    `Role = Customer`, `Status = Active`, `PasswordHash = PasswordHasher.Hash(...)` với mật khẩu ngẫu nhiên
    không ai biết (`RandomNumberGenerator.GetBytes(32)` → base64) để không đăng nhập mật khẩu được.
- Phát token giống `Login`: access token + refresh token + `SetRefreshCookie(...)`, trả 200 `LoginResponse(accessToken, ToDto(user))`.
  (Nếu `Login` đang viết lặp thì tách helper riêng dùng chung, đừng nhân đôi logic phát token.)
- Nhớ `_db.SaveChangesAsync(ct)`.

### 1.4. Cấu hình
- `appsettings.json`: thêm `"Google": { "ClientId": "" }` (để trống mặc định).
- README: bổ sung biến môi trường `Google__ClientId`.

## 2. Frontend

- `.env.example`: thêm `VITE_GOOGLE_CLIENT_ID=` kèm ghi chú (cùng giá trị với `Google__ClientId` backend).
- `services/api.js`: `authApi.googleLogin = (payload) => api.post('/auth/google', payload).then(r => r.data)`.
- `context/AuthContext.jsx`: thêm `loginWithGoogle(idToken)` (gọi `authApi.googleLogin({ idToken })`, `persistSession(data.accessToken, data.user)`, trả về `data.user`) và đưa vào value của context.
- Component mới `src/components/GoogleLoginButton.jsx`:
  - Props `{ onCredential, disabled }`. Nếu `!import.meta.env.VITE_GOOGLE_CLIENT_ID` → `return null` (không render gì).
  - Nạp script `https://accounts.google.com/gsi/client` một lần (dùng chung promise ở module scope), chờ load,
    rồi `window.google.accounts.id.initialize({ client_id, callback: (resp) => onCredential(resp.credential) })`
    và `renderButton(ref.current, { theme: 'outline', size: 'large', type: 'standard', text: 'continue_with', shape: 'pill', width: 320, locale: 'vi' })`.
  - Cleanup khi unmount (bỏ qua nếu API không có); lỗi nạp script thì hiện dòng text nhỏ "Không tải được Google" (không crash trang).
- `pages/Login.jsx` và `pages/Register.jsx`:
  - Dưới form: `<div className="auth-divider"><span>hoặc</span></div>` + `<GoogleLoginButton onCredential={handleGoogle} disabled={submitting} />`.
  - `handleGoogle`: set submitting + xoá lỗi cũ → `await loginWithGoogle(credential)` → Login: `navigate(safeNext, { replace: true })`;
    Register: `navigate('/account', { replace: true })`; lỗi → `setServerError(getApiErrorMessage(err, 'Đăng nhập Google thất bại.'))`.
- CSS `.auth-divider` (đường kẻ ngang + chữ "hoặc", dùng biến màu có sẵn) thêm vào `src/styles/pages.css` (hoặc nơi `.auth-*` đang nằm).

## 3. Kiểm thử

- `api/tests/smoke_test.py` thêm (giữ toàn bộ case cũ):
  - `POST /auth/google` body rỗng / thiếu idToken → 400.
  - `POST /auth/google` với `idToken = "abc"` khi `Google:ClientId` rỗng → 503 (message nói chưa cấu hình).
- Tự kiểm thủ công: chạy API với env `Google__ClientId=test.apps.googleusercontent.com` (chỉ để test) rồi
  `POST /auth/google {"idToken":"abc"}` → phải 401 (không phải 500), sau đó chạy lại bình thường (rỗng) → 503.
  Xong thì tắt env test.
- Không cố kiểm token Google thật trong smoke test (cần tài khoản Google thật) — ghi rõ điều này trong báo cáo.

## 4. Tài liệu

- `docs/SPEC.md`: mục xác thực thêm đoạn Google (luồng, quy tắc liên kết email, 503 khi thiếu ClientId);
  bảng endpoint Auth thêm `POST /api/auth/google` (`AllowAnonymous`, body `idToken`, trả `LoginResponse`);
  danh sách cấu hình thêm `Google:ClientId`.
- `docs/DEPLOY.md`: thêm mục "Đăng nhập Google": tạo OAuth Client ID loại "Web application" trong Google Cloud
  Console → Authorized JavaScript origins: `http://localhost:3000` và `https://<domain-vercel>`; không cần client
  secret; đặt `Google__ClientId` cho backend và `VITE_GOOGLE_CLIENT_ID` cho Vercel (cùng giá trị); thiếu cấu hình
  thì nút Google ẩn và endpoint trả 503.
- `README.md`: thêm endpoint vào bảng API + biến môi trường.

## 5. Chạy & báo cáo

- Python: `C:\Users\HiepNguyen\AppData\Local\Programs\Python\Python313\python.exe`
- Build: `cd C:\Users\Public\azs-phase5\api\AzureStay.Api; dotnet build --nologo`
- EF: `cd C:\Users\Public\azs-phase5\api; dotnet tool restore`, rồi trong `AzureStay.Api`:
  `dotnet ef migrations add AddGoogleAuth -o Migrations` và `dotnet ef database update`.
- Chạy API nền qua WMI: tạo `C:\Users\Public\run_api_p5.cmd` (CRLF) `cd /d C:\Users\Public\azs-phase5\api\AzureStay.Api` +
  `dotnet run --no-build > C:\Users\Public\api_run_p5.log 2>&1`, `Invoke-CimMethod -ClassName Win32_Process -MethodName Create ...`,
  chờ port 5080, chạy smoke_test.py, xong kill `AzureStay.Api` và tiến trình `dotnet` có `AzureStay` trong CommandLine.
- `npm install` trong worktree nếu chưa có `node_modules` (dùng lại nếu ổn), rồi `npm run lint` + `npm run build`.
- Báo cáo: file tạo/sửa, tên migration, tổng số case smoke PASS/FAIL (dán output thật), kết quả 2 lần thử 503/401,
  điểm nào lệch đặc tả kèm lý do.
