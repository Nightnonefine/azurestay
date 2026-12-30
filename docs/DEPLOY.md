# Hướng dẫn triển khai AzureStay (Frontend Vercel + Backend Docker)

> **Lưu ý quan trọng:** Vercel chỉ host được **frontend tĩnh** (bản build React + Vite). Backend **ASP.NET Core 8 Web API + SQL Server** không chạy được trên Vercel Functions nên phải triển khai trên một Docker host riêng (VPS, Railway, Render, Azure VM, v.v.).

## 1. Triển khai Frontend lên Vercel

1. Kết nối repository lên Vercel.
2. Cấu hình dự án:
   - **Root Directory:** thư mục gốc repo (`.`)
   - **Framework Preset:** `Vite` (đã khai báo sẵn trong `vercel.json`)
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
   - **SPA Rewrite:** `vercel.json` đã rewrite mọi đường dẫn về `/index.html` để `react-router-dom` hoạt động khi reload trang.
3. Khai báo biến môi trường (Environment Variables) trên Vercel:
   - `VITE_API_URL=https://<domain-backend>/api` (bắt buộc trỏ tới backend thật và kết thúc bằng `/api`, không hardcode localhost).
4. Redeploy để bản build nhận `VITE_API_URL`.

## 2. Triển khai Backend bằng Docker

Chạy trên máy chủ Docker riêng với file `.env` (sao chép từ `.env.example`, **không commit `.env`**):

```bash
docker compose up -d
```

Các biến môi trường quan trọng cho backend:

| Biến môi trường | Bắt buộc | Ghi chú |
|---|---|---|
| `ConnectionStrings__Default` | Có | Chuỗi kết nối SQL Server (trong compose mặc định trỏ tới service `db`) |
| `Jwt__Key` | Có | Chuỗi ngẫu nhiên ít nhất 32 ký tự — **bắt buộc đổi khỏi khoá dev** |
| `ApplyMigrations` | Khuyến nghị | Đặt `true` để tự chạy migration & seed khi khởi động |
| `Cors__AllowedOrigins__0` | Có | `https://<domain-vercel>` (khớp chính xác domain frontend, không có dấu `/` cuối) |
| `Auth__RefreshCookieSameSite` | Có (cross-origin) | Đặt `None` khi frontend (Vercel) và backend khác origin |
| `Auth__RefreshCookieSecure` | Có (cross-origin) | Đặt `true` (yêu cầu HTTPS ở cả frontend và backend) |
| `Email__Enabled` | Tuỳ chọn | Đặt `true` nếu muốn gửi email thông báo khi có tin nhắn liên hệ mới |
| `Email__Host`, `Email__Port`, `Email__From`, `Email__User`, `Email__Password`, `Email__To` | Tuỳ chọn | Cấu hình SMTP đi kèm khi bật `Email__Enabled=true` |
| `Google__ClientId` | Tuỳ chọn | OAuth Client ID (Web application) từ Google Cloud Console để bật `POST /api/auth/google` |

Kiểm tra backend hoạt động:

```bash
curl https://<domain-backend>/api/health
```

Kết quả mong đợi: `{ "status": "ok", "db": true }`.

## 3. Lưu ý về thanh toán VNPay

- Các biến `Vnpay__TMNCode`, `Vnpay__HashSecret`, `Vnpay__BaseUrl` hiện **chưa được cấu hình**.
- Khi chưa có khoá sandbox, các endpoint thanh toán VNPay trả mã `503` ("Cổng thanh toán chưa cấu hình"). Phần tích hợp khoá sandbox VNPay sẽ được bổ sung ở phase sau.

## 4. Đăng nhập Google (OAuth / Google Identity Services)

1. Vào Google Cloud Console → **APIs & Services → Credentials → Create Credentials → OAuth client ID**.
2. Chọn loại **Web application** (chỉ dùng Google ID token nên **không cần client secret**).
3. Thêm **Authorized JavaScript origins**:
   - Môi trường dev: `http://localhost:3000`
   - Môi trường production: `https://<domain-vercel>`
4. Khai báo cùng một Client ID ở cả hai phía:
   - Backend (Docker / hosting): `Google__ClientId=<client-id>.apps.googleusercontent.com`
   - Frontend (Vercel): `VITE_GOOGLE_CLIENT_ID=<client-id>.apps.googleusercontent.com`
5. Nếu chưa cấu hình, frontend tự ẩn nút "Tiếp tục với Google" và endpoint `POST /api/auth/google` trả mã `503` (`"Đăng nhập Google chưa được cấu hình."`).
