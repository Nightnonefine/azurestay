# Phase 4B — Hoàn thiện frontend + chuẩn bị hosting Vercel

Phase 4A đã xong backend (xem `docs/SPEC.md` đã cập nhật). Phase này làm **frontend React** cho đủ các mục còn
thiếu so với đề tài, sửa chỗ lệch quyền, và thêm cấu hình để sau này deploy frontend lên Vercel.
Không đụng backend (trừ khi phát hiện bug thật — báo lại), không đụng VNPay, không đụng repo `hotel-booking`.

Working dir: `C:\Users\Public\azs-phase4` (branch `phase-4`). **KHÔNG commit, KHÔNG push.**

## Quy ước

- Gọi API chỉ qua `src/services/api.js`; list dùng hook `useList`; CSS thuần trong `src/styles/` (biến màu ở
  `src/index.css`) — không thêm thư viện, không Tailwind. Text tiếng Việt, không hardcode URL API (đã có `API_URL`).
- Mọi danh sách phải có phân trang + tìm kiếm + sắp xếp + lọc (yêu cầu cứng của đề).
- Tái dùng component sẵn có (`Pagination`, `ConfirmDialog`, `EmptyState`, `Spinner`, `StatusBadge`, `useDebounce`).

## 1. `src/services/api.js`

Thêm/sửa:
- `metaApi.roomTypes: () => api.get('/meta/room-types').then(r => r.data)`
- `bookingApi.review: (id, payload) => api.post(`/bookings/${id}/review`, payload).then(r => r.data)`
- `contactApi = { create: (payload) => api.post('/contact', payload).then(r => r.data) }`
- `ownerApi.roomTypes: (hotelId, params) => api.get(`/owner/hotels/${hotelId}/room-types`, { params: cleanParams(params) }).then(r => r.data)`
  (đổi từ không tham số sang có `params`; trả `{ total, page, pageSize, items }`)
- `adminApi`: `createHotel(payload)`, `updateHotel(id, payload)`, `deleteHotel(id)`,
  `deleteUser(id)`, `contactMessages(params)`, `updateContactStatus(id, payload)`.

## 2. Tìm kiếm công khai: lọc theo loại phòng

- `useHotelSearch`: thêm `'roomType'` vào `FILTER_KEYS`, đọc `roomType` từ URL (default `''`).
- `HotelList`: gọi thêm `metaApi.roomTypes()` (song song với cities/amenities), truyền `roomTypes` xuống
  `FilterPanel`, truyền `roomType: filters.roomType` vào `hotelApi.search(...)`.
- `FilterPanel`: thêm select "Loại phòng" (option đầu "Tất cả loại phòng" value rỗng, các option còn lại
  `value={name}`, nhãn `name`), thay đổi gọi `onFiltersChange({ roomType: value })`.

## 3. Owner — `OwnerHotelDetail.jsx`: danh sách loại phòng phân trang/tìm/sắp xếp/lọc

API `/owner/hotels/{id}/room-types` giờ trả `{ total, page, pageSize, items }` và nhận
`q, status (all|active|inactive), sort (price-asc|price-desc|name|rooms|newest), page, pageSize`.
- Dùng `useList` với params như trên (PAGE_SIZE 6 hoặc 10), thêm thanh công cụ: ô tìm kiếm (debounce 300ms),
  select sắp xếp, lọc trạng thái (Tất cả / Đang hoạt động / Ngừng hoạt động), `Pagination`.
- Sau khi tạo/sửa/xoá loại phòng vẫn `reload()` danh sách như cũ. Mọi chỗ khác trong trang dùng `items` thay
  cho mảng cũ. Không đổi hành vi form CRUD/ảnh/upload.

## 4. Owner/Admin route lệch quyền (bug đã biết)

- `App.jsx`: nhóm route `/owner*` đổi `RequireRole roles={['Owner']}` (không cho Admin nữa).
- `Navbar.jsx`: `canAccessOwner = isOwner` (bỏ `|| isAdmin`), để Admin không thấy link "Kênh chủ khách sạn"
  (cả desktop, dropdown, mobile drawer).

## 5. Admin — thêm/sửa/xoá khách sạn

- Trang mới `src/pages/admin/AdminHotelForm.jsx` cho cả tạo và sửa, route `/admin/hotels/new` và
  `/admin/hotels/:id/edit` (đặt trong nhóm `RequireRole ['Admin']`).
  - Trường: tên, thành phố, quận/huyện, địa chỉ, mô tả, hạng sao (1–5), tiện ích (checkbox lấy từ
    `metaApi.amenities()`, ghép CSV như trang Owner đang làm), chủ khách sạn (select: `adminApi.users({ role: 'Owner', pageSize: 50 })`
    → value `id`, nhãn `email — fullName`), checkbox "Nổi bật (Featured)".
  - Tạo: `adminApi.createHotel(payload)` → quay về `/admin/hotels`; Sửa: lấy dữ liệu từ `adminApi.hotels({ q: ... })`
    hoặc lưu ý API admin không có GET /admin/hotels/{id} — tìm dòng theo id trong `adminApi.hotels({ q: <tên>, pageSize: 50 })`
    để điền form (hoặc dùng `GET /api/hotels/{slug}` công khai cho field nội dung; cách nào chắc chắn chạy được thì làm).
  - Hiển thị lỗi `getApiErrorMessage`, disable nút khi đang lưu.
- `AdminHotels.jsx`: thêm nút "Thêm khách sạn" (→ `/admin/hotels/new`), cột thao tác thêm nút "Sửa" (→ edit) và
  "Xoá" (ConfirmDialog; gọi `adminApi.deleteHotel(id)`; nếu API trả 400 thì hiện message trong dialog/alert,
  không đóng dialog khi lỗi). Giữ nguyên duyệt/tạm ngưng/featured.
- Thêm link vào `PortalNav`? Không cần — nút Thêm nằm trong trang danh sách.

## 6. Admin — xoá user

- `AdminUsers.jsx`: thêm nút "Xoá" trong thao tác từng dòng (ConfirmDialog; gọi `adminApi.deleteUser(id)`).
  API có thể trả 400 (tài khoản có dữ liệu / chính mình) — hiện message, không đóng dialog khi lỗi; thành công
  thì reload. Không hiển thị nút xoá cho chính dòng admin đang đăng nhập? Vẫn hiện nhưng bấm sẽ báo lỗi rõ ràng.

## 7. Admin — Tin nhắn liên hệ (mới)

- Trang mới `src/pages/admin/AdminMessages.jsx` (route `/admin/messages`, tab "Tin nhắn liên hệ" trong
  `PortalNav` ADMIN_TABS, nhóm `RequireRole ['Admin']`).
  - Danh sách phân trang (`Pagination`), ô tìm kiếm `q` (debounce 300ms), lọc `status` (Tất cả / Mới / Đã đọc),
    sắp xếp `sort=oldest|newest`, mỗi dòng hiện: người gửi (họ tên + email + điện thoại), tiêu đề, nội dung
    (rút gọn, xem đầy đủ trong dialog/modal), ngày gửi, badge trạng thái, nút "Đánh dấu đã đọc"/"Đánh dấu chưa đọc"
    (gọi `adminApi.updateContactStatus(id, { status })` rồi reload).

## 8. Trang Liên hệ — gọi API thật

- `Contact.jsx`: thay submit giả bằng `contactApi.create({ fullName, email, phone, subject, message })`.
  Thêm trường Số điện thoại (không bắt buộc) và Tiêu đề (không bắt buộc); loading khi gửi; thành công thì hiện
  alert xanh và reset form; lỗi hiện `getApiErrorMessage(err, ...)` (alert đỏ). Validate phía client tối thiểu
  (họ tên, email, nội dung ≥ 10 ký tự).

## 9. Trang Giới thiệu — thêm mục "Đội ngũ"

- `About.jsx`: thêm section "Đội ngũ của chúng tôi" (đề yêu cầu "Giới thiệu đội ngũ") với 4 thẻ thành viên theo
  vai trò (không bịa tên người thật): "Ban điều hành & phát triển sản phẩm", "Đội ngũ kỹ thuật",
  "Bộ phận chăm sóc khách hàng", "Quan hệ đối tác khách sạn" — mỗi thẻ có avatar chữ cái (CSS), vai trò, mô tả ngắn.
  Dùng `.features-grid`/`.feature-card` sẵn có hoặc thêm ít CSS vào `src/styles/pages.css`.

## 10. Khách đánh giá sau khi hoàn tất lưu trú

- `BookingDetail.jsx`: khi `booking.status === 'Completed' && !booking.reviewed` hiện form đánh giá:
  chọn 1–5 sao (button/radio), textarea nhận xét (≤ 1000 ký tự), nút "Gửi đánh giá" → `bookingApi.review(booking.id, { rating, comment })`
  → hiện thông báo cảm ơn và reload chi tiết. Khi `reviewed === true` hiện dòng "Bạn đã đánh giá đơn này."
  Lỗi hiện message từ API.

## 11. Danh sách đơn của tôi — thêm tìm kiếm + sắp xếp

- `MyBookings.jsx`: thêm ô tìm kiếm `q` (debounce 300ms, truyền `bookingApi.mine({ status, q, sort, page, pageSize })`)
  và select sắp xếp: Mới nhất (`newest`), Cũ nhất (`oldest`), Ngày nhận phòng (`checkin`),
  Tổng tiền tăng (`total-asc`), Tổng tiền giảm (`total-desc`). Đổi filter/sort/q thì về trang 1.

## 12. Admin đổi mật khẩu

- `PortalNav` ADMIN_TABS thêm `{ to: '/account', label: 'Tài khoản & mật khẩu' }` (trang `/account` = Profile đã
  có đổi mật khẩu và đã nằm trong `RequireAuth` nên Admin vào được). Kiểm tra `Profile.jsx` không giả định role Customer.

## 13. Chuẩn bị deploy Vercel (chỉ chuẩn bị, không deploy)

- Tạo `vercel.json` ở thư mục gốc repo:
  ```json
  {
    "framework": "vite",
    "buildCommand": "npm run build",
    "outputDirectory": "dist",
    "rewrites": [{ "source": "/(.*)", "destination": "/index.html" }]
  }
  ```
- `.env.example` (frontend) thêm `VITE_API_URL=https://api.example.com/api` kèm ghi chú.
- `docs/DEPLOY.md` (mới, tiếng Việt): Vercel chỉ host được **frontend** tĩnh (Vite); backend ASP.NET Core +
  SQL Server phải chạy trên Docker host riêng (không chạy được trên Vercel Functions). Ghi rõ:
  - Vercel: Root Directory = thư mục gốc repo, Framework Vite, env `VITE_API_URL` trỏ tới backend `/api`.
  - Backend: `docker compose up -d` với `.env` (ConnectionStrings__Default, Jwt__Key, ApplyMigrations=true,
    Cors__AllowedOrigins__0=https://<domain-vercel>, Auth__RefreshCookieSameSite=None,
    Auth__RefreshCookieSecure=true, Email__* tuỳ chọn).
  - Nhắc VNPay chưa cấu hình → endpoint trả 503; sẽ thêm sau.
- `README.md`: cập nhật bảng phase (thêm 4A/4B), bảng API thêm endpoint mới (roomType filter, /meta/room-types,
  /bookings/{id}/review, /contact, /admin/contact-messages, POST/PUT/DELETE /admin/hotels, DELETE /admin/users),
  ghi chú biến môi trường mới.

## 14. Kiểm tra

- `cd C:\Users\Public\azs-phase4; npm install` (nếu chưa có `node_modules`), rồi `npm run build` — phải sạch,
  0 lỗi; `npm run lint` — 0 error (warning cũng nên = 0).
- Rà lại mọi chỗ còn dùng `ownerApi.roomTypes(hotelId)` kiểu cũ (grep) và sửa hết.
- Báo cáo: file tạo/sửa, output build + lint thật, chỗ nào lệch đặc tả kèm lý do, việc còn thiếu (nếu có).
