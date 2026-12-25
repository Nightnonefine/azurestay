# Phase 4A — Hoàn thiện backend theo đề tài (không VNPay)

AzureStay đã xong 1A → 1B → 1C → 2A → 2B → 3a (Docker). Đối chiếu đề tài số 2 (website booking khách sạn,
PTIT HCM) thì còn thiếu các mục dưới. Phase này chỉ làm **backend + docs/SPEC.md + smoke test**; frontend làm
ở phase 4B, VNPay để sau (không đụng), không đụng repo `hotel-booking`.

Đọc `docs/SPEC.md` trước khi sửa. **SPEC là hợp đồng**: cập nhật SPEC trước rồi mới code, đúng như đặc tả dưới.

## 0. Quy tắc chung

- Giữ nguyên convention: Controller (không Minimal API), DTO trong `Models/Dtos/`, không trả entity thẳng,
  lỗi `{ message }`, danh sách `{ total, page, pageSize, items }`, thông báo + comment tiếng Việt ở chỗ nghiệp vụ.
- Không sửa migration cũ; chỉ thêm migration mới.
- Không đụng `src/`, không đụng Payments/VNPay, không đụng DB khác ngoài `AzureStayDb`.
- Không đổi hành vi endpoint cũ ngoài các thay đổi nêu dưới. `dotnet build` 0 warning.
- Working dir là worktree `C:\Users\Public\azs-phase4` (branch `phase-4`). Đừng sửa bản `D:\Hoc tap\...`.
- **KHÔNG commit, KHÔNG push** — người giao việc sẽ kiểm tra rồi tự commit.

## 1. Lọc theo loại phòng khi tìm khách sạn (đề: tìm theo thành phố, khoảng giá, loại phòng, thời gian ở)

- `GET /api/hotels` thêm param `roomType` (string, optional): chỉ trả khách sạn `Status = Active` có ít nhất một
  `RoomType` với `IsActive = true` và `Name` chứa keyword (`EF.Functions.Like(Name, "%kw%")`). AND với các điều kiện khác.
- `GET /api/meta/room-types` (ẩn danh) → `[{ name, hotelCount }]`: các `Name` distinct của RoomType `IsActive`
  thuộc khách sạn `Active`, sắp theo `name` tăng dần. Dùng cho select trong FilterPanel (4B).
- Cập nhật SPEC mục 4 (Công khai) cho cả hai.

## 2. Danh sách loại phòng của Owner phải phân trang + tìm kiếm + sắp xếp + lọc (yêu cầu cứng của đề)

- Đổi contract `GET /api/owner/hotels/{hotelId}/room-types` thành phân trang:
  - query: `q` (tìm theo `Name` hoặc `BedType`, LIKE), `status` = `all` (default) | `active` | `inactive`,
    `sort` = `price-asc` (default) | `price-desc` | `name` | `rooms` | `newest`, `page` (default 1),
    `pageSize` (default 10, clamp 1..50).
  - response `{ total, page, pageSize, items: RoomTypeOwnerDto[] }` (DTO giữ nguyên field, vẫn có
    `bookedToday`/`available`).
  - Khách sạn không thuộc owner → 404 như cũ (lọc chủ sở hữu trong query).
- Đây là thay đổi contract có chủ ý → sửa cả SPEC lẫn case cũ trong `smoke_test.py`.

## 3. Khách đã đăng nhập: danh sách đơn của tôi thêm tìm kiếm + sắp xếp

- `GET /api/bookings/my`: thêm `q` (mã đơn / tên khách sạn / tên loại phòng — LIKE) và
  `sort` = `newest` (default) | `oldest` | `checkin` | `total-asc` | `total-desc`.
- `BookingDto` thêm field cuối `bool Reviewed` (đơn đã có đánh giá chưa). Cập nhật mọi chỗ map DTO
  (Create, GetMyBookings, GetBookingByCode, Cancel, ToDto). Trong danh sách thì lấy 1 lần tập BookingId đã
  có review, tránh N+1.

## 4. Khách đánh giá sau khi đã lưu trú (SPEC nói "chỉ được review khi booking Completed" nhưng thiếu endpoint)

- `POST /api/bookings/{id}/review`, `[Authorize]`, body `{ rating (1..5), comment? (≤ 1000) }`:
  - Không tìm thấy booking hoặc không thuộc user hiện tại → **404** (như quy tắc cũ).
  - Status != `Completed` → 400 "Chỉ có thể đánh giá đơn đặt phòng đã hoàn tất."
  - Đã có review cho booking → 400 "Bạn đã đánh giá đơn đặt phòng này rồi."
  - Thành công → 201 `ReviewDto(Id, BookingId, HotelId, HotelName, UserId, UserFullName, Rating, Comment, CreatedAt)`.
- `GET /api/hotels/{slug}/reviews`: thêm `sort` = `newest` (default) | `rating-desc` | `rating-asc`.
- Không cần đổi schema (bảng `Reviews` đã có, `BookingId` unique).

## 5. Tin nhắn liên hệ (đề: trang Liên hệ) — bảng mới

- SPEC §2 thêm bảng `ContactMessages`:
  `Id, FullName, Email, Phone?, Subject?, Message, Status (New|Read), CreatedAt, UpdatedAt`.
- Model `ContactMessage` (MaxLength: FullName 120, Email 160, Phone 20, Subject 150, Message 2000), `DbSet`, cấu hình trong `AppDbContext`.
- `POST /api/contact` (`[AllowAnonymous]`): body `{ fullName (2..120), email (valid, ≤160), phone? (≤20),
  subject? (≤150), message (10..2000) }` → 201 `{ message: "Cảm ơn bạn đã liên hệ..." }`; lưu DB `Status = New`.
  Validate lỗi tiếng Việt, 400.
- `GET /api/admin/contact-messages?q&status&sort&page&pageSize` (`[Authorize(Admin)]`) → paged
  `ContactMessageDto(Id, FullName, Email, Phone, Subject, Message, Status, CreatedAt)`;
  `q` tìm theo fullName/email/subject/message; `status` = `New` | `Read` (giá trị khác → 400);
  `sort` = `newest` (default) | `oldest`.
- `PUT /api/admin/contact-messages/{id}/status` body `{ status: "New"|"Read" }` → 200 `ContactMessageDto`;
  id không có → 404; status khác → 400.
- Migration mới `AddContactMessages`.

## 6. Admin: thêm / sửa / xoá khách sạn (đề: quản lý danh sách khách sạn, thêm, sửa, xoá)

- DTO `AdminHotelUpsertRequest`: các field của `HotelUpsertRequest` (name, city, district, address, description,
  starRating, amenities CSV) **+** `OwnerId` (Required, phải tồn tại và có `Role = Owner`; nếu không → 400
  "Chủ khách sạn không hợp lệ.") **+** `Featured` (bool?, optional).
- `POST /api/admin/hotels`: tạo `Status = Active` (admin tạo coi như đã duyệt), `Featured = request.Featured ?? false`,
  Slug qua `SlugService` → 201 `AdminHotelDto`.
- `PUT /api/admin/hotels/{id}`: cùng body; cập nhật field, `OwnerId` đổi được nếu owner mới hợp lệ; **bỏ qua**
  `Status` trong body (đổi trạng thái qua endpoint `/status` như cũ); `UpdatedAt = UtcNow` → 200 `AdminHotelDto`; 404 nếu không có.
- `DELETE /api/admin/hotels/{id}`:
  - Có booking → 400 "Không thể xoá khách sạn đã có đơn đặt phòng."
  - Không có booking → xoá ảnh khách sạn, xoá các loại phòng (kèm ảnh loại phòng), rồi xoá khách sạn →
    200 `{ message: "Đã xoá khách sạn.", id }`.
  - Không tồn tại → 404.
- Cập nhật SPEC §4 Admin.

## 7. Admin: xoá user (đề: quản lý tài khoản, hỗ trợ xóa, sửa thông tin)

- `DELETE /api/admin/users/{id}` (`[Authorize(Admin)]`):
  - Là chính mình → 400 "Bạn không thể xoá tài khoản của chính mình."
  - Là Admin duy nhất còn lại → 400 "Không thể xoá quản trị viên cuối cùng của hệ thống."
  - Còn dữ liệu (có booking / review / khách sạn nếu là Owner) → 400
    "Tài khoản đã phát sinh dữ liệu (đơn đặt phòng/khách sạn/đánh giá) nên không thể xoá — hãy chuyển sang trạng thái Khoá."
  - Hợp lệ: xoá RefreshTokens của user rồi xoá user → 200 `{ message: "Đã xoá tài khoản.", id }`; 404 nếu không có.

## 8. Cấu hình CORS + cookie cho hosting khác origin (chuẩn bị Vercel)

- CORS: đọc `Cors:AllowedOrigins` (mảng string trong `appsettings.json`, mặc định 4 origin localhost:3000/5173
  như hiện tại); `Program.cs` dùng danh sách này.
- Cookie refresh: `Auth:RefreshCookieSameSite` (`Lax` default | `None` | `Strict`) và
  `Auth:RefreshCookieSecure` (bool?, mặc định theo `Request.IsHttps`). Nếu SameSite = `None` thì Secure luôn `true`.
  Áp dụng cho cả `SetRefreshCookie` và `DeleteRefreshCookie`.
- Ghi các key mặc định vào `appsettings.json`; thêm vào README mục biến môi trường deploy
  (`Cors__AllowedOrigins__0=...`, `Auth__RefreshCookieSameSite=None`, `Auth__RefreshCookieSecure=true`).

## 9. Gửi email (điểm cộng "Gửi mail -> +1"), không được chặn luồng chính

- `Services/EmailService.cs` (interface `IEmailSender` + implementation), config:
  `Email:Enabled` (false mặc định), `Email:Host`, `Email:Port` (587), `Email:From`, `Email:User`,
  `Email:Password`, `Email:To` (hộp thư nhận tin liên hệ).
- `Email:Enabled = false` hoặc thiếu cấu hình → ghi log rồi return, **không throw**. Gọi trong try/catch,
  lỗi gửi mail không làm hỏng request.
- Gửi khi:
  - Tạo booking thành công → email xác nhận tới `GuestEmail` (tiêu đề "AzureStay — Xác nhận đặt phòng {Code}",
    nội dung text thuần: khách sạn, loại phòng, ngày, số phòng, tổng tiền VND).
  - Có tin liên hệ mới → gửi tới `Email:To` (nếu có) nội dung tin nhắn.
- Dev mặc định `Enabled = false` nên test không cần SMTP.

## 10. Test — mở rộng `api/tests/smoke_test.py`

Giữ toàn bộ case cũ (sửa case gọi `/owner/hotels/{id}/room-types` theo shape phân trang mới). Thêm tối thiểu:

- `roomType` filter: `GET /api/hotels?roomType=<tên một loại phòng của seed>` trả ≥ 1, mọi kết quả có loại phòng
  khớp; keyword rác → total 0. `GET /api/meta/room-types` → 200, mảng ≥ 1, có `name` + `hotelCount`.
- Owner room-types: shape `{total,page,pageSize,items}`; `pageSize=1` → 1 item, total ≥ 1; `q` lọc đúng;
  `status=active`/`inactive` lọc đúng; `sort=price-desc` đúng thứ tự; Owner B gọi hotel của Owner A → 404.
- `/bookings/my`: `q` theo mã đơn trả đúng đơn; `sort=total-asc` / `oldest` đúng thứ tự.
- Review: review đơn `Pending` → 400; owner đẩy tới `Completed` → review 201; review lần 2 → 400;
  `GET /api/hotels/{slug}/reviews?sort=rating-desc` đúng thứ tự; user khác review đơn đó → 404;
  `BookingDto.reviewed = true` sau khi review.
- Contact: `POST /api/contact` → 201; message quá ngắn → 400; admin list → 200 paged thấy message vừa gửi;
  customer gọi admin list → 403; PUT status `Read` → 200; status rác → 400; không token gọi admin list → 401.
- Admin hotels CRUD: POST thiếu OwnerId / OwnerId là Customer → 400; POST owner hợp lệ → 201 `Status = Active`
  và xuất hiện trong `GET /api/hotels` công khai; PUT sửa tên → 200; DELETE hotel chưa có booking → 200 và
  `GET /api/hotels/{slug}` → 404; DELETE hotel có booking → 400; customer gọi POST → 403.
- Admin delete user: xoá chính mình → 400; xoá customer mới đăng ký chưa có dữ liệu → 200 và login lại → 401;
  xoá user có booking → 400.
- Tổng số case mới ≥ 25, tất cả PASS.

## 11. Chạy & báo cáo

- Python: `C:\Users\HiepNguyen\AppData\Local\Programs\Python\Python313\python.exe`
- Build: `cd C:\Users\Public\azs-phase4\api\AzureStay.Api; dotnet build --nologo`
- EF: `cd C:\Users\Public\azs-phase4\api; dotnet tool restore` rồi trong `AzureStay.Api`:
  `dotnet ef migrations add AddContactMessages -o Migrations` và `dotnet ef database update`
- Chạy API nền (phải sống ngoài phiên ssh): tạo `C:\Users\Public\run_api_p4.cmd` (CRLF) gồm
  `cd /d C:\Users\Public\azs-phase4\api\AzureStay.Api` + `dotnet run --no-build > C:\Users\Public\api_run_p4.log 2>&1`,
  rồi `Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine='cmd.exe /c C:\Users\Public\run_api_p4.cmd'}`,
  chờ port 5080 bằng `Test-NetConnection localhost -Port 5080`, sau đó chạy smoke_test.py. Xong thì kill `AzureStay.Api`.
- Báo cáo cuối: file tạo/sửa, tên migration, tổng số case PASS/FAIL (dán output thật), lệnh đã chạy,
  chỗ nào lệch SPEC kèm lý do.
