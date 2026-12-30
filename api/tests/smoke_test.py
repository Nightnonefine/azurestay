import os
import sys
import time
from datetime import datetime, timedelta, timezone
import requests

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE_URL = os.environ.get("AZURESTAY_API_URL", "http://localhost:5080")
results = []


def record(name: str, passed: bool, detail: str = "") -> None:
    status = "PASS" if passed else "FAIL"
    suffix = f" - {detail}" if detail else ""
    print(f"[{status}] {name}{suffix}")
    results.append(passed)


def main() -> int:
    session = requests.Session()
    unique_email = f"smoke_{int(time.time() * 1000)}@azurestay.vn"
    password_v1 = "SmokeTest@123"
    password_v2 = "SmokeTest@456"

    # 1. Health check
    r = requests.get(f"{BASE_URL}/api/health", timeout=10)
    ok_health = r.status_code == 200 and r.json().get("status") == "ok" and r.json().get("db") is True
    record("GET /api/health -> 200 {status: ok, db: true}", ok_health, f"code={r.status_code}, body={r.text}")

    # 2. Chưa có token gọi /me -> 401
    r = requests.get(f"{BASE_URL}/api/auth/me", timeout=10)
    record("GET /api/auth/me without token -> 401", r.status_code == 401, f"code={r.status_code}")

    # 3. Đăng ký user mới -> 201 (không trả accessToken)
    r = requests.post(
        f"{BASE_URL}/api/auth/register",
        json={"email": unique_email, "password": password_v1, "fullName": "Người Dùng Smoke Test", "phone": "0909123456"},
        timeout=10,
    )
    reg_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    smoke_user_id = reg_body.get("id")
    ok_reg = (
        r.status_code == 201
        and reg_body.get("email") == unique_email
        and reg_body.get("role") == "Customer"
        and "accessToken" not in reg_body
    )
    record("POST /api/auth/register -> 201 user without token", ok_reg, f"code={r.status_code}")

    # 4. Đăng ký trùng email -> 409
    r = requests.post(
        f"{BASE_URL}/api/auth/register",
        json={"email": unique_email, "password": password_v1, "fullName": "Trùng Email"},
        timeout=10,
    )
    record("POST /api/auth/register duplicate email -> 409", r.status_code == 409, f"code={r.status_code}")

    # 5. Đăng nhập sai mật khẩu -> 401
    r = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": unique_email, "password": "WrongPassword123"},
        timeout=10,
    )
    record("POST /api/auth/login wrong password -> 401", r.status_code == 401, f"code={r.status_code}")

    # 6. Đăng nhập thành công -> 200 + accessToken + cookie refreshToken
    r = session.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": unique_email, "password": password_v1},
        timeout=10,
    )
    login_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    access_token = login_body.get("accessToken")
    old_refresh_cookie = session.cookies.get("refreshToken")
    ok_login = r.status_code == 200 and bool(access_token) and bool(old_refresh_cookie)
    record("POST /api/auth/login -> 200 accessToken + refresh cookie", ok_login, f"code={r.status_code}")

    # 7. GET /api/auth/me với token -> 200
    headers = {"Authorization": f"Bearer {access_token}"}
    r = requests.get(f"{BASE_URL}/api/auth/me", headers=headers, timeout=10)
    ok_me = r.status_code == 200 and r.json().get("email") == unique_email
    record("GET /api/auth/me with token -> 200", ok_me, f"code={r.status_code}")

    # 8. PUT /api/auth/me cập nhật profile -> 200
    r = requests.put(
        f"{BASE_URL}/api/auth/me",
        headers=headers,
        json={"fullName": "Tên Đã Cập Nhật", "phone": "0911222333"},
        timeout=10,
    )
    ok_put_me = r.status_code == 200 and r.json().get("fullName") == "Tên Đã Cập Nhật"
    record("PUT /api/auth/me -> 200 updated profile", ok_put_me, f"code={r.status_code}")

    # 9. POST /api/auth/refresh -> 200 accessToken mới + xoay cookie
    r = session.post(f"{BASE_URL}/api/auth/refresh", timeout=10)
    refresh_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    new_access_token = refresh_body.get("accessToken")
    new_refresh_cookie = session.cookies.get("refreshToken")
    ok_refresh = (
        r.status_code == 200
        and bool(new_access_token)
        and bool(new_refresh_cookie)
        and new_refresh_cookie != old_refresh_cookie
    )
    record("POST /api/auth/refresh -> 200 rotated token", ok_refresh, f"code={r.status_code}")

    # 10. Dùng lại refresh token cũ đã bị revoke -> 401
    r = requests.post(f"{BASE_URL}/api/auth/refresh", cookies={"refreshToken": old_refresh_cookie or ""}, timeout=10)
    record("POST /api/auth/refresh with revoked token -> 401", r.status_code == 401, f"code={r.status_code}")

    # 11. Đổi mật khẩu -> 200
    headers = {"Authorization": f"Bearer {new_access_token}"}
    r = session.post(
        f"{BASE_URL}/api/auth/change-password",
        headers=headers,
        json={"currentPassword": password_v1, "newPassword": password_v2},
        timeout=10,
    )
    record("POST /api/auth/change-password -> 200", r.status_code == 200, f"code={r.status_code}")

    # 12. Đăng nhập lại bằng mật khẩu mới -> 200
    r = session.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": unique_email, "password": password_v2},
        timeout=10,
    )
    relogin_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    relogin_token = relogin_body.get("accessToken")
    record("POST /api/auth/login with new password -> 200", r.status_code == 200 and bool(relogin_token), f"code={r.status_code}")

    # 13. Đăng xuất -> 200, sau đó refresh bị 401
    r = session.post(
        f"{BASE_URL}/api/auth/logout",
        headers={"Authorization": f"Bearer {relogin_token}"},
        timeout=10,
    )
    record("POST /api/auth/logout -> 200", r.status_code == 200, f"code={r.status_code}")

    r = session.post(f"{BASE_URL}/api/auth/refresh", timeout=10)
    record("POST /api/auth/refresh after logout -> 401", r.status_code == 401, f"code={r.status_code}")

    # 14. Kiểm tra tài khoản seed (admin / owner / demo)
    seed_tokens = {}
    for email, pwd, expected_role in [
        ("admin@azurestay.vn", "Admin@12345", "Admin"),
        ("owner@azurestay.vn", "Owner@12345", "Owner"),
        ("demo@azurestay.vn", "Demo@12345", "Customer"),
    ]:
        r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pwd}, timeout=10)
        body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        ok_seed = r.status_code == 200 and body.get("user", {}).get("role") == expected_role
        if ok_seed:
            seed_tokens[email] = body.get("accessToken")
        record(f"Seed login {email} ({expected_role}) -> 200", ok_seed, f"code={r.status_code}")

    # ==========================================================
    # Nhóm 1B: Khách sạn, loại phòng, tồn kho theo ngày, đặt phòng
    # ==========================================================
    vn_today = datetime.now(timezone(timedelta(hours=7))).date()
    future_in = (vn_today + timedelta(days=40)).isoformat()
    future_out = (vn_today + timedelta(days=42)).isoformat()
    past_in = (vn_today - timedelta(days=2)).isoformat()
    past_out = (vn_today - timedelta(days=1)).isoformat()

    # 15. Meta cities & amenities
    r = requests.get(f"{BASE_URL}/api/meta/cities", timeout=10)
    cities_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else []
    ok_cities = r.status_code == 200 and isinstance(cities_body, list) and len(cities_body) >= 5
    record("GET /api/meta/cities -> 200 list of cities", ok_cities, f"code={r.status_code}, count={len(cities_body) if isinstance(cities_body, list) else 0}")

    r = requests.get(f"{BASE_URL}/api/meta/amenities", timeout=10)
    amenities_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else []
    ok_amenities = r.status_code == 200 and isinstance(amenities_body, list) and any(a.get("code") == "wifi" for a in amenities_body)
    record("GET /api/meta/amenities -> 200 standardized amenities", ok_amenities, f"code={r.status_code}")

    # 16. Tìm khách sạn không lọc -> có items, total > 0
    r = requests.get(f"{BASE_URL}/api/hotels", timeout=10)
    all_hotels = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    total_all = all_hotels.get("total", 0)
    items_all = all_hotels.get("items", [])
    ok_all_hotels = r.status_code == 200 and total_all > 0 and len(items_all) > 0
    record("GET /api/hotels (unfiltered) -> 200 total > 0", ok_all_hotels, f"code={r.status_code}, total={total_all}")

    # 17. Lọc theo city và checkIn/checkOut/guests -> total <= total_all, priceFrom > 0
    r = requests.get(
        f"{BASE_URL}/api/hotels",
        params={"city": "Đà Nẵng", "checkIn": future_in, "checkOut": future_out, "guests": 2},
        timeout=10,
    )
    filtered_hotels = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    filtered_items = filtered_hotels.get("items", [])
    ok_filtered = (
        r.status_code == 200
        and 0 < filtered_hotels.get("total", 0) <= total_all
        and all(item.get("priceFrom", 0) > 0 for item in filtered_items)
    )
    record("GET /api/hotels filtered by city + dates + guests -> priceFrom > 0", ok_filtered, f"code={r.status_code}, total={filtered_hotels.get('total')}")

    # 18. GET /api/hotels/{slug} trả roomTypes không rỗng; slug sai -> 404
    target_slug = "azure-bay-resort-da-nang"
    r = requests.get(f"{BASE_URL}/api/hotels/{target_slug}", timeout=10)
    detail = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    room_types = detail.get("roomTypes", [])
    ok_detail = r.status_code == 200 and detail.get("slug") == target_slug and len(room_types) > 0
    record(f"GET /api/hotels/{target_slug} -> 200 with roomTypes", ok_detail, f"code={r.status_code}, rooms={len(room_types)}")

    r = requests.get(f"{BASE_URL}/api/hotels/slug-khong-ton-tai-999", timeout=10)
    record("GET /api/hotels/invalid-slug -> 404", r.status_code == 404, f"code={r.status_code}")

    # 19. Availability của một loại phòng: available = total - booked và khớp dữ liệu seed
    # Seed: Hotel 1 (azure-bay-resort-da-nang), RoomType 2 (Premier Hướng Biển): TotalRooms=8, Booking 12 (2026-12-01..2026-12-04, Confirmed, Rooms=2)
    r = requests.get(
        f"{BASE_URL}/api/hotels/{target_slug}/availability",
        params={"from": "2026-12-01", "to": "2026-12-04"},
        timeout=10,
    )
    avail_days = r.json() if r.headers.get("content-type", "").startswith("application/json") else []
    ok_seed_avail = False
    if r.status_code == 200 and isinstance(avail_days, list) and len(avail_days) == 3:
        ok_seed_avail = all(
            all(rt["available"] == rt["total"] - rt["booked"] for rt in day["roomTypes"])
            for day in avail_days
        )
        first_day_rt2 = next((rt for rt in avail_days[0]["roomTypes"] if rt["id"] == 2), None)
        ok_seed_avail = ok_seed_avail and first_day_rt2 is not None and first_day_rt2["total"] == 8 and first_day_rt2["booked"] == 2 and first_day_rt2["available"] == 6
    record("GET /api/hotels/{slug}/availability matches seed math (8 - 2 = 6)", ok_seed_avail, f"code={r.status_code}")

    # 20. Reviews của khách sạn -> 200
    r = requests.get(f"{BASE_URL}/api/hotels/{target_slug}/reviews", timeout=10)
    reviews_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    ok_reviews = r.status_code == 200 and reviews_body.get("total", 0) >= 1 and "***" in reviews_body["items"][0].get("guestName", "")
    record("GET /api/hotels/{slug}/reviews -> 200 masked guestName", ok_reviews, f"code={r.status_code}")

    # Lấy tồn kho hiện tại cho ngày future_in..future_out trước khi đặt phòng
    target_room_type_id = room_types[0]["id"] if room_types else 1
    r = requests.get(
        f"{BASE_URL}/api/hotels/{target_slug}/availability",
        params={"from": future_in, "to": future_out},
        timeout=10,
    )
    future_avail_days = r.json() if r.status_code == 200 else []
    avail_before = min(
        (rt["available"] for day in future_avail_days for rt in day["roomTypes"] if rt["id"] == target_room_type_id),
        default=0,
    )

    # 21. POST /api/bookings khi chưa có token -> 401
    booking_payload = {
        "roomTypeId": target_room_type_id,
        "checkIn": future_in,
        "checkOut": future_out,
        "rooms": 1,
        "adults": 2,
        "children": 0,
        "guestName": "Lê Hoàng Nam",
        "guestPhone": "0903000004",
        "guestEmail": "demo@azurestay.vn",
        "note": "Smoke test booking",
    }
    r = requests.post(f"{BASE_URL}/api/bookings", json=booking_payload, timeout=10)
    record("POST /api/bookings without token -> 401", r.status_code == 401, f"code={r.status_code}")

    # Đăng nhập customer A (demo@azurestay.vn) và customer B (khach2@azurestay.vn)
    token_a = seed_tokens.get("demo@azurestay.vn", "")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    r = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": "khach2@azurestay.vn", "password": "Demo@12345"},
        timeout=10,
    )
    token_b = r.json().get("accessToken", "") if r.status_code == 200 else ""
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 22. Đặt phòng hợp lệ -> 201, đọc lại GET /api/bookings/{code} -> 200
    r = requests.post(f"{BASE_URL}/api/bookings", headers=headers_a, json=booking_payload, timeout=10)
    created_booking = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    booking_id = created_booking.get("id")
    booking_code = created_booking.get("code")
    ok_create = (
        r.status_code == 201
        and bool(booking_id)
        and bool(booking_code)
        and len(booking_code) == 8
        and created_booking.get("status") == "Pending"
        and created_booking.get("nights") == 2
    )
    record("POST /api/bookings valid -> 201 Pending", ok_create, f"code={r.status_code}, bookingCode={booking_code}")

    r = requests.get(f"{BASE_URL}/api/bookings/{booking_code}", headers=headers_a, timeout=10)
    ok_read_own = r.status_code == 200 and r.json().get("code") == booking_code
    record("GET /api/bookings/{code} by owner -> 200", ok_read_own, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/bookings/my", headers=headers_a, params={"status": "Pending"}, timeout=10)
    my_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    ok_my = r.status_code == 200 and any(item.get("code") == booking_code for item in my_body.get("items", []))
    record("GET /api/bookings/my?status=Pending -> contains created booking", ok_my, f"code={r.status_code}")

    # 23. User B đọc đơn của user A -> 404
    r = requests.get(f"{BASE_URL}/api/bookings/{booking_code}", headers=headers_b, timeout=10)
    record("GET /api/bookings/{code} by other user -> 404", r.status_code == 404, f"code={r.status_code}")

    # 24. Đặt quá số phòng còn trống -> 400
    over_payload = dict(booking_payload, rooms=avail_before + 1)
    r = requests.post(f"{BASE_URL}/api/bookings", headers=headers_a, json=over_payload, timeout=10)
    record("POST /api/bookings over available rooms -> 400", r.status_code == 400, f"code={r.status_code}")

    # 25. checkOut <= checkIn -> 400; ngày trong quá khứ -> 400
    bad_dates_payload = dict(booking_payload, checkOut=future_in)
    r = requests.post(f"{BASE_URL}/api/bookings", headers=headers_a, json=bad_dates_payload, timeout=10)
    record("POST /api/bookings checkOut <= checkIn -> 400", r.status_code == 400, f"code={r.status_code}")

    past_payload = dict(booking_payload, checkIn=past_in, checkOut=past_out)
    r = requests.post(f"{BASE_URL}/api/bookings", headers=headers_a, json=past_payload, timeout=10)
    record("POST /api/bookings past checkIn -> 400", r.status_code == 400, f"code={r.status_code}")

    # 26. Huỷ đơn Pending -> 200 và GET lại thấy Cancelled; huỷ lần 2 -> 400
    r = requests.post(
        f"{BASE_URL}/api/bookings/{booking_id}/cancel",
        headers=headers_a,
        json={"reason": "Đổi kế hoạch chuyến đi"},
        timeout=10,
    )
    ok_cancel = r.status_code == 200 and r.json().get("status") == "Cancelled"
    record("POST /api/bookings/{id}/cancel Pending -> 200 Cancelled", ok_cancel, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/bookings/{booking_code}", headers=headers_a, timeout=10)
    ok_get_cancelled = r.status_code == 200 and r.json().get("status") == "Cancelled"
    record("GET /api/bookings/{code} after cancel -> Cancelled", ok_get_cancelled, f"code={r.status_code}")

    r = requests.post(
        f"{BASE_URL}/api/bookings/{booking_id}/cancel",
        headers=headers_a,
        json={"reason": "Huỷ lần 2"},
        timeout=10,
    )
    record("POST /api/bookings/{id}/cancel second time -> 400", r.status_code == 400, f"code={r.status_code}")

    # Seed booking Id=1 (AZS10001) thuộc demo@azurestay.vn và đang Completed -> không thể huỷ (400)
    r = requests.post(
        f"{BASE_URL}/api/bookings/1/cancel",
        headers=headers_a,
        json={"reason": "Thử huỷ đơn đã hoàn tất"},
        timeout=10,
    )
    record("POST /api/bookings/1/cancel Completed -> 400", r.status_code == 400, f"code={r.status_code}")

    # 27. Sau khi huỷ, available tăng lại đúng số phòng ban đầu
    r = requests.get(
        f"{BASE_URL}/api/hotels/{target_slug}/availability",
        params={"from": future_in, "to": future_out},
        timeout=10,
    )
    after_days = r.json() if r.status_code == 200 else []
    avail_after = min(
        (rt["available"] for day in after_days for rt in day["roomTypes"] if rt["id"] == target_room_type_id),
        default=-1,
    )
    record("Availability restored after cancel", avail_after == avail_before, f"before={avail_before}, after={avail_after}")

    # ==========================================================
    # Nhóm 1C: Owner, Admin, Upload ảnh, Thống kê
    # ==========================================================
    admin_token = seed_tokens.get("admin@azurestay.vn", "")
    owner_a_token = seed_tokens.get("owner@azurestay.vn", "")
    headers_admin = {"Authorization": f"Bearer {admin_token}"}
    headers_owner_a = {"Authorization": f"Bearer {owner_a_token}"}

    r = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": "owner2@azurestay.vn", "password": "Owner@12345"},
        timeout=10,
    )
    owner_b_token = r.json().get("accessToken", "") if r.status_code == 200 else ""
    headers_owner_b = {"Authorization": f"Bearer {owner_b_token}"}

    # 28. Phân quyền 401 / 403 cho Owner & Admin
    r = requests.get(f"{BASE_URL}/api/owner/hotels", timeout=10)
    record("GET /api/owner/hotels without token -> 401", r.status_code == 401, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/owner/hotels", headers=headers_a, timeout=10)
    record("GET /api/owner/hotels as Customer -> 403", r.status_code == 403, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/admin/users", timeout=10)
    record("GET /api/admin/users without token -> 401", r.status_code == 401, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/admin/users", headers=headers_owner_a, timeout=10)
    record("GET /api/admin/users as Owner -> 403", r.status_code == 403, f"code={r.status_code}")

    # 29. Owner A tạo khách sạn -> 201 Pending; Owner B PUT -> 404; Owner B GET list không thấy
    hotel_suffix = int(time.time() * 1000)
    new_hotel_name = f"Khách Sạn Bình Minh {hotel_suffix}"
    hotel_payload = {
        "name": new_hotel_name,
        "city": "Đà Nẵng",
        "district": "Ngũ Hành Sơn",
        "address": "99 Trường Sa, Quận Ngũ Hành Sơn, Đà Nẵng",
        "description": "Khách sạn mới tạo để kiểm thử Phase 1C.",
        "starRating": 4,
        "amenities": "wifi,pool,parking",
    }
    r = requests.post(f"{BASE_URL}/api/owner/hotels", headers=headers_owner_a, json=hotel_payload, timeout=10)
    created_hotel = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    new_hotel_id = created_hotel.get("id")
    new_hotel_slug = created_hotel.get("slug")
    ok_create_hotel = (
        r.status_code == 201
        and bool(new_hotel_id)
        and bool(new_hotel_slug)
        and created_hotel.get("status") == "Pending"
        and created_hotel.get("featured") is False
    )
    record("POST /api/owner/hotels -> 201 Pending", ok_create_hotel, f"code={r.status_code}, id={new_hotel_id}")

    r = requests.put(
        f"{BASE_URL}/api/owner/hotels/{new_hotel_id}",
        headers=headers_owner_b,
        json=dict(hotel_payload, name="Chiếm Quyền Sửa"),
        timeout=10,
    )
    record("PUT /api/owner/hotels/{id} by Owner B -> 404", r.status_code == 404, f"code={r.status_code}")

    r = requests.get(
        f"{BASE_URL}/api/owner/hotels",
        headers=headers_owner_b,
        params={"q": new_hotel_name, "pageSize": 50},
        timeout=10,
    )
    owner_b_items = r.json().get("items", []) if r.status_code == 200 else []
    ok_owner_b_hidden = r.status_code == 200 and not any(item.get("id") == new_hotel_id for item in owner_b_items)
    record("GET /api/owner/hotels by Owner B hides Owner A hotel", ok_owner_b_hidden, f"code={r.status_code}")

    # 30. Owner A gửi status: "Active" trong PUT -> vẫn Pending
    r = requests.put(
        f"{BASE_URL}/api/owner/hotels/{new_hotel_id}",
        headers=headers_owner_a,
        json=dict(hotel_payload, status="Active", featured=True),
        timeout=10,
    )
    updated_hotel = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    ok_ignore_status = r.status_code == 200 and updated_hotel.get("status") == "Pending" and updated_hotel.get("featured") is False
    record("PUT /api/owner/hotels/{id} ignores status/featured from client -> stays Pending", ok_ignore_status, f"code={r.status_code}, status={updated_hotel.get('status')}")

    # Tạo loại phòng + kiểm tra lịch trống cho khách sạn mới
    r = requests.post(
        f"{BASE_URL}/api/owner/hotels/{new_hotel_id}/room-types",
        headers=headers_owner_a,
        json={
            "name": "Deluxe Smoke Test",
            "bedType": "1 Giường King",
            "viewType": "Hướng biển",
            "hasBathtub": True,
            "maxAdults": 2,
            "maxChildren": 1,
            "sizeM2": 32,
            "pricePerNight": 1500000,
            "totalRooms": 5,
            "description": "Phòng kiểm thử",
            "amenities": "wifi,tv",
        },
        timeout=10,
    )
    rt_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    new_rt_id = rt_body.get("id")
    ok_create_rt = r.status_code == 201 and bool(new_rt_id) and rt_body.get("available") == 5
    record("POST /api/owner/hotels/{id}/room-types -> 201", ok_create_rt, f"code={r.status_code}")

    # 31. Admin duyệt Active -> xuất hiện công khai; tạm ngưng Suspended -> biến mất + GET slug -> 404
    r = requests.put(
        f"{BASE_URL}/api/admin/hotels/{new_hotel_id}/status",
        headers=headers_admin,
        json={"status": "Active"},
        timeout=10,
    )
    ok_approve = r.status_code == 200 and r.json().get("status") == "Active"
    record("PUT /api/admin/hotels/{id}/status Active -> 200", ok_approve, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/hotels", params={"q": new_hotel_name, "pageSize": 20}, timeout=10)
    pub_items = r.json().get("items", []) if r.status_code == 200 else []
    ok_pub_visible = r.status_code == 200 and any(item.get("id") == new_hotel_id for item in pub_items)
    record("GET /api/hotels shows approved hotel", ok_pub_visible, f"code={r.status_code}")

    r = requests.put(
        f"{BASE_URL}/api/admin/hotels/{new_hotel_id}/status",
        headers=headers_admin,
        json={"status": "Suspended"},
        timeout=10,
    )
    ok_suspend = r.status_code == 200 and r.json().get("status") == "Suspended"
    record("PUT /api/admin/hotels/{id}/status Suspended -> 200", ok_suspend, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/hotels", params={"q": new_hotel_name, "pageSize": 20}, timeout=10)
    pub_after_suspend = r.json().get("items", []) if r.status_code == 200 else []
    ok_pub_hidden = r.status_code == 200 and not any(item.get("id") == new_hotel_id for item in pub_after_suspend)
    record("GET /api/hotels hides suspended hotel", ok_pub_hidden, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/hotels/{new_hotel_slug}", timeout=10)
    record("GET /api/hotels/{slug} for suspended hotel -> 404", r.status_code == 404, f"code={r.status_code}")

    # 32. Admin tự hạ quyền chính mình -> 400
    r = requests.get(f"{BASE_URL}/api/auth/me", headers=headers_admin, timeout=10)
    admin_id = r.json().get("id", 1) if r.status_code == 200 else 1
    r = requests.put(
        f"{BASE_URL}/api/admin/users/{admin_id}/role",
        headers=headers_admin,
        json={"role": "Customer"},
        timeout=10,
    )
    record("PUT /api/admin/users/{self}/role Customer -> 400", r.status_code == 400, f"code={r.status_code}")

    # 33. Admin khoá customer -> login 403; mở lại -> login 200
    r = requests.put(
        f"{BASE_URL}/api/admin/users/{smoke_user_id}",
        headers=headers_admin,
        json={"fullName": "Tên Đã Cập Nhật", "phone": "0911222333", "status": "Locked"},
        timeout=10,
    )
    ok_lock = r.status_code == 200 and r.json().get("status") == "Locked"
    record("PUT /api/admin/users/{id} Locked -> 200", ok_lock, f"code={r.status_code}")

    r = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": unique_email, "password": password_v2},
        timeout=10,
    )
    record("Locked customer login -> 403", r.status_code == 403, f"code={r.status_code}")

    r = requests.put(
        f"{BASE_URL}/api/admin/users/{smoke_user_id}",
        headers=headers_admin,
        json={"fullName": "Tên Đã Cập Nhật", "phone": "0911222333", "status": "Active"},
        timeout=10,
    )
    ok_unlock = r.status_code == 200 and r.json().get("status") == "Active"
    record("PUT /api/admin/users/{id} Active -> 200", ok_unlock, f"code={r.status_code}")

    r = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": unique_email, "password": password_v2},
        timeout=10,
    )
    record("Unlocked customer login -> 200", r.status_code == 200, f"code={r.status_code}")

    # 34. Owner đổi trạng thái đơn: Pending -> CheckedIn (400); Pending -> Confirmed (200)
    b_in = (vn_today + timedelta(days=45)).isoformat()
    b_out = (vn_today + timedelta(days=47)).isoformat()
    r = requests.post(
        f"{BASE_URL}/api/bookings",
        headers=headers_a,
        json=dict(booking_payload, checkIn=b_in, checkOut=b_out, note="Test owner transition"),
        timeout=10,
    )
    owner_test_booking_id = r.json().get("id") if r.status_code == 201 else None

    r = requests.put(
        f"{BASE_URL}/api/owner/bookings/{owner_test_booking_id}/status",
        headers=headers_owner_a,
        json={"status": "CheckedIn"},
        timeout=10,
    )
    record("PUT /api/owner/bookings/{id}/status Pending->CheckedIn -> 400", r.status_code == 400, f"code={r.status_code}")

    r = requests.put(
        f"{BASE_URL}/api/owner/bookings/{owner_test_booking_id}/status",
        headers=headers_owner_a,
        json={"status": "Confirmed"},
        timeout=10,
    )
    ok_confirm = r.status_code == 200 and r.json().get("status") == "Confirmed"
    record("PUT /api/owner/bookings/{id}/status Pending->Confirmed -> 200", ok_confirm, f"code={r.status_code}")

    # Huỷ đơn vừa test để không giữ tồn kho qua các lần chạy smoke test
    requests.put(
        f"{BASE_URL}/api/owner/bookings/{owner_test_booking_id}/status",
        headers=headers_owner_a,
        json={"status": "Cancelled", "note": "Dọn dẹp sau smoke test"},
        timeout=10,
    )

    # 35. Upload ảnh: .txt -> 400; .png hợp lệ -> 201 và GET URL trả 200
    r = requests.post(
        f"{BASE_URL}/api/uploads",
        headers=headers_owner_a,
        files={"file": ("not_image.txt", b"hello azurestay", "text/plain")},
        timeout=10,
    )
    record("POST /api/uploads .txt -> 400", r.status_code == 400, f"code={r.status_code}")

    # PNG 1x1 tối thiểu hợp lệ
    minimal_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
        b"\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    r = requests.post(
        f"{BASE_URL}/api/uploads",
        headers=headers_owner_a,
        files={"file": ("smoke.png", minimal_png, "image/png")},
        timeout=10,
    )
    upload_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    uploaded_url = upload_body.get("url", "")
    ok_upload = r.status_code == 201 and uploaded_url.startswith("/uploads/")
    record("POST /api/uploads .png -> 201", ok_upload, f"code={r.status_code}, url={uploaded_url}")

    r = requests.get(f"{BASE_URL}{uploaded_url}", timeout=10) if uploaded_url else None
    ok_get_upload = r is not None and r.status_code == 200 and r.content.startswith(b"\x89PNG")
    record("GET uploaded static file -> 200", ok_get_upload, f"code={r.status_code if r else 'N/A'}")

    # 36. Thống kê Owner & Admin trả 200 với các trường số không âm
    r = requests.get(f"{BASE_URL}/api/owner/stats", headers=headers_owner_a, timeout=10)
    o_stats = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    ok_owner_stats = (
        r.status_code == 200
        and o_stats.get("totalRevenue", -1) >= 0
        and o_stats.get("totalBookings", -1) >= 0
        and o_stats.get("soldRoomNights", -1) >= 0
        and isinstance(o_stats.get("roomTypeOccupancy"), list)
        and isinstance(o_stats.get("topRoomTypes"), list)
    )
    record("GET /api/owner/stats -> 200 non-negative fields", ok_owner_stats, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/admin/stats", headers=headers_admin, timeout=10)
    a_stats = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    ok_admin_stats = (
        r.status_code == 200
        and a_stats.get("totalUsers", -1) >= 0
        and a_stats.get("totalHotels", -1) >= 0
        and a_stats.get("totalPaidRevenue", -1) >= 0
        and a_stats.get("totalBookings", -1) >= 0
        and isinstance(a_stats.get("topHotels"), list)
    )
    record("GET /api/admin/stats -> 200 non-negative fields", ok_admin_stats, f"code={r.status_code}")

    # ==========================================================
    # Nhóm 4A: Hoàn thiện backend (roomType, owner paged, booking search/sort, review, contact, admin CRUD)
    # ==========================================================
    # 37. Meta room-types & lọc khách sạn theo roomType
    r = requests.get(f"{BASE_URL}/api/meta/room-types", timeout=10)
    meta_rts = r.json() if r.headers.get("content-type", "").startswith("application/json") else []
    rt_names = [x.get("name", "") for x in meta_rts] if isinstance(meta_rts, list) else []
    ok_meta_rt = (
        r.status_code == 200
        and isinstance(meta_rts, list)
        and len(meta_rts) >= 1
        and all("name" in x and x.get("hotelCount", 0) >= 1 for x in meta_rts)
        and rt_names == sorted(rt_names)
    )
    record("GET /api/meta/room-types -> 200 sorted [{name, hotelCount}]", ok_meta_rt, f"code={r.status_code}, count={len(meta_rts) if isinstance(meta_rts, list) else 0}")

    seed_rt_name = "Deluxe Hướng Vườn"
    r = requests.get(f"{BASE_URL}/api/hotels", params={"roomType": seed_rt_name, "pageSize": 20}, timeout=10)
    rt_hotels_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    rt_hotels = rt_hotels_body.get("items", [])
    ok_rt_filter = r.status_code == 200 and rt_hotels_body.get("total", 0) >= 1
    if ok_rt_filter:
        for h_item in rt_hotels:
            dr = requests.get(f"{BASE_URL}/api/hotels/{h_item['slug']}", timeout=10)
            h_rts = dr.json().get("roomTypes", []) if dr.status_code == 200 else []
            if not any(seed_rt_name.lower() in rt.get("name", "").lower() for rt in h_rts):
                ok_rt_filter = False
                break
    record("GET /api/hotels?roomType=<seed> -> 200 all hotels match", ok_rt_filter, f"code={r.status_code}, total={rt_hotels_body.get('total')}")

    r = requests.get(f"{BASE_URL}/api/hotels", params={"roomType": "loai-phong-rac-xyz-999"}, timeout=10)
    rt_junk = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    record("GET /api/hotels?roomType=junk -> total 0", r.status_code == 200 and rt_junk.get("total") == 0, f"code={r.status_code}, total={rt_junk.get('total')}")

    r = requests.get(f"{BASE_URL}/api/hotels", params={"roomType": "Suite", "city": "Đà Nẵng"}, timeout=10)
    rt_and_city = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    ok_rt_and_city = (
        r.status_code == 200
        and rt_and_city.get("total", 0) >= 1
        and all(h.get("city") == "Đà Nẵng" for h in rt_and_city.get("items", []))
    )
    record("GET /api/hotels?roomType=Suite&city=Đà Nẵng -> AND works", ok_rt_and_city, f"code={r.status_code}, total={rt_and_city.get('total')}")

    # 38. Owner room-types phân trang + tìm kiếm + lọc + sắp xếp
    r = requests.get(f"{BASE_URL}/api/owner/hotels/1/room-types", headers=headers_owner_a, timeout=10)
    ort_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    ok_ort_shape = (
        r.status_code == 200
        and isinstance(ort_body, dict)
        and {"total", "page", "pageSize", "items"}.issubset(ort_body.keys())
        and ort_body.get("total", 0) >= 3
        and all("bookedToday" in x and "available" in x for x in ort_body.get("items", []))
    )
    record("GET /api/owner/hotels/1/room-types -> 200 paged shape", ok_ort_shape, f"code={r.status_code}, total={ort_body.get('total')}")

    r = requests.get(f"{BASE_URL}/api/owner/hotels/1/room-types", headers=headers_owner_a, params={"pageSize": 1}, timeout=10)
    ort_p1 = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    ok_ort_p1 = r.status_code == 200 and len(ort_p1.get("items", [])) == 1 and ort_p1.get("total", 0) >= 3 and ort_p1.get("pageSize") == 1
    record("GET /api/owner/hotels/1/room-types?pageSize=1 -> 1 item", ok_ort_p1, f"code={r.status_code}, total={ort_p1.get('total')}")

    r = requests.get(f"{BASE_URL}/api/owner/hotels/1/room-types", headers=headers_owner_a, params={"q": "Premier"}, timeout=10)
    ort_q = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    ok_ort_q = (
        r.status_code == 200
        and ort_q.get("total", 0) >= 1
        and all("premier" in x.get("name", "").lower() or "premier" in x.get("bedType", "").lower() for x in ort_q.get("items", []))
    )
    record("GET /api/owner/hotels/1/room-types?q=Premier -> filtered", ok_ort_q, f"code={r.status_code}, total={ort_q.get('total')}")

    r = requests.get(f"{BASE_URL}/api/owner/hotels/1/room-types", headers=headers_owner_a, params={"sort": "price-desc"}, timeout=10)
    ort_desc = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    desc_prices = [x.get("pricePerNight", 0) for x in ort_desc.get("items", [])]
    record("GET /api/owner/hotels/1/room-types?sort=price-desc -> descending", r.status_code == 200 and len(desc_prices) >= 2 and desc_prices == sorted(desc_prices, reverse=True), f"prices={desc_prices}")

    r = requests.get(f"{BASE_URL}/api/owner/hotels/1/room-types", headers=headers_owner_b, timeout=10)
    record("GET /api/owner/hotels/1/room-types by Owner B -> 404", r.status_code == 404, f"code={r.status_code}")

    # Tạo 1 room type inactive trên new_hotel_id để test status=active/inactive
    r = requests.post(
        f"{BASE_URL}/api/owner/hotels/{new_hotel_id}/room-types",
        headers=headers_owner_a,
        json={
            "name": "Phòng Tạm Ngưng 4A",
            "bedType": "2 Giường Đơn",
            "viewType": "Hướng vườn",
            "hasBathtub": False,
            "maxAdults": 2,
            "maxChildren": 0,
            "sizeM2": 24,
            "pricePerNight": 900000,
            "totalRooms": 2,
            "description": "Phòng kiểm thử inactive",
            "amenities": "wifi",
            "isActive": False,
        },
        timeout=10,
    )
    r_act = requests.get(f"{BASE_URL}/api/owner/hotels/{new_hotel_id}/room-types", headers=headers_owner_a, params={"status": "active"}, timeout=10)
    act_items = r_act.json().get("items", []) if r_act.status_code == 200 else []
    ok_status_active = r_act.status_code == 200 and len(act_items) >= 1 and all(x.get("isActive") is True for x in act_items)
    record("GET /api/owner/hotels/{id}/room-types?status=active -> only active", ok_status_active, f"code={r_act.status_code}, count={len(act_items)}")

    r_inact = requests.get(f"{BASE_URL}/api/owner/hotels/{new_hotel_id}/room-types", headers=headers_owner_a, params={"status": "inactive"}, timeout=10)
    inact_items = r_inact.json().get("items", []) if r_inact.status_code == 200 else []
    ok_status_inactive = r_inact.status_code == 200 and len(inact_items) >= 1 and all(x.get("isActive") is False for x in inact_items)
    record("GET /api/owner/hotels/{id}/room-types?status=inactive -> only inactive", ok_status_inactive, f"code={r_inact.status_code}, count={len(inact_items)}")

    r_bad_st = requests.get(f"{BASE_URL}/api/owner/hotels/{new_hotel_id}/room-types", headers=headers_owner_a, params={"status": "bogus"}, timeout=10)
    record("GET /api/owner/hotels/{id}/room-types?status=bogus -> 400", r_bad_st.status_code == 400, f"code={r_bad_st.status_code}")

    # 39. /bookings/my tìm kiếm q và sắp xếp
    r = requests.get(f"{BASE_URL}/api/bookings/my", headers=headers_a, params={"q": "AZS10001"}, timeout=10)
    my_q_code = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    ok_my_q_code = r.status_code == 200 and my_q_code.get("total") == 1 and my_q_code["items"][0].get("code") == "AZS10001"
    record("GET /api/bookings/my?q=AZS10001 -> exact booking", ok_my_q_code, f"code={r.status_code}, total={my_q_code.get('total')}")

    r = requests.get(f"{BASE_URL}/api/bookings/my", headers=headers_a, params={"q": "Hoàn Kiếm"}, timeout=10)
    my_q_hotel = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    ok_my_q_hotel = (
        r.status_code == 200
        and my_q_hotel.get("total", 0) >= 1
        and all("hoàn kiếm" in x.get("hotelName", "").lower() for x in my_q_hotel.get("items", []))
    )
    record("GET /api/bookings/my?q=Hoàn Kiếm -> matches hotel name", ok_my_q_hotel, f"code={r.status_code}, total={my_q_hotel.get('total')}")

    r = requests.get(f"{BASE_URL}/api/bookings/my", headers=headers_a, params={"sort": "total-asc", "pageSize": 50}, timeout=10)
    my_tasc = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    totals = [x.get("totalAmount", 0) for x in my_tasc.get("items", [])]
    record("GET /api/bookings/my?sort=total-asc -> ascending total", r.status_code == 200 and len(totals) >= 2 and totals == sorted(totals), f"count={len(totals)}")

    r = requests.get(f"{BASE_URL}/api/bookings/my", headers=headers_a, params={"sort": "oldest", "pageSize": 50}, timeout=10)
    my_old = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    old_keys = [(x.get("createdAt", ""), x.get("id", 0)) for x in my_old.get("items", [])]
    record("GET /api/bookings/my?sort=oldest -> ascending createdAt/id", r.status_code == 200 and len(old_keys) >= 2 and old_keys == sorted(old_keys), f"count={len(old_keys)}")

    # 40. Đánh giá sau khi hoàn tất (mở lại Active cho new_hotel_id để không làm bẩn review của hotel seed)
    requests.put(
        f"{BASE_URL}/api/admin/hotels/{new_hotel_id}/status",
        headers=headers_admin,
        json={"status": "Active"},
        timeout=10,
    )
    rv_in_1 = (vn_today + timedelta(days=50)).isoformat()
    rv_out_1 = (vn_today + timedelta(days=52)).isoformat()
    rv_in_2 = (vn_today + timedelta(days=53)).isoformat()
    rv_out_2 = (vn_today + timedelta(days=55)).isoformat()

    r = requests.post(
        f"{BASE_URL}/api/bookings",
        headers=headers_a,
        json={
            "roomTypeId": new_rt_id,
            "checkIn": rv_in_1,
            "checkOut": rv_out_1,
            "rooms": 1,
            "adults": 2,
            "children": 0,
            "guestName": "Lê Hoàng Nam",
            "guestPhone": "0903000004",
            "guestEmail": "demo@azurestay.vn",
        },
        timeout=10,
    )
    rv_b1 = r.json() if r.status_code == 201 else {}
    rv_b1_id = rv_b1.get("id")
    rv_b1_code = rv_b1.get("code")

    r = requests.post(f"{BASE_URL}/api/bookings/{rv_b1_id}/review", headers=headers_a, json={"rating": 2, "comment": "Chưa hoàn tất"}, timeout=10)
    record("POST /api/bookings/{id}/review on Pending -> 400", r.status_code == 400, f"code={r.status_code}")

    for st in ("Confirmed", "CheckedIn", "Completed"):
        requests.put(f"{BASE_URL}/api/owner/bookings/{rv_b1_id}/status", headers=headers_owner_a, json={"status": st}, timeout=10)

    r = requests.post(f"{BASE_URL}/api/bookings/{rv_b1_id}/review", headers=headers_b, json={"rating": 5, "comment": "Đánh giá hộ"}, timeout=10)
    record("POST /api/bookings/{id}/review by other user -> 404", r.status_code == 404, f"code={r.status_code}")

    r = requests.post(f"{BASE_URL}/api/bookings/{rv_b1_id}/review", headers=headers_a, json={"rating": 2, "comment": "Phòng tạm ổn, cần cải thiện."}, timeout=10)
    rv1_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    ok_rv1 = (
        r.status_code == 201
        and rv1_body.get("bookingId") == rv_b1_id
        and rv1_body.get("hotelId") == new_hotel_id
        and rv1_body.get("rating") == 2
        and "userFullName" in rv1_body
    )
    record("POST /api/bookings/{id}/review on Completed -> 201 ReviewDto", ok_rv1, f"code={r.status_code}")

    r = requests.post(f"{BASE_URL}/api/bookings/{rv_b1_id}/review", headers=headers_a, json={"rating": 5, "comment": "Đánh giá lần 2"}, timeout=10)
    record("POST /api/bookings/{id}/review second time -> 400", r.status_code == 400, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/bookings/{rv_b1_code}", headers=headers_a, timeout=10)
    record("GET /api/bookings/{code} reviewed=true after review", r.status_code == 200 and r.json().get("reviewed") is True, f"code={r.status_code}, reviewed={r.json().get('reviewed') if r.status_code == 200 else None}")

    r = requests.get(f"{BASE_URL}/api/bookings/my", headers=headers_a, params={"q": rv_b1_code}, timeout=10)
    my_rv_items = r.json().get("items", []) if r.status_code == 200 else []
    record("GET /api/bookings/my reviewed=true after review", r.status_code == 200 and len(my_rv_items) == 1 and my_rv_items[0].get("reviewed") is True, f"code={r.status_code}")

    # Booking 2 (rating 5) để kiểm tra sort rating-desc / rating-asc
    r = requests.post(
        f"{BASE_URL}/api/bookings",
        headers=headers_b,
        json={
            "roomTypeId": new_rt_id,
            "checkIn": rv_in_2,
            "checkOut": rv_out_2,
            "rooms": 1,
            "adults": 2,
            "children": 0,
            "guestName": "Phạm Thảo Vy",
            "guestPhone": "0903000005",
            "guestEmail": "khach2@azurestay.vn",
        },
        timeout=10,
    )
    rv_b2_id = r.json().get("id") if r.status_code == 201 else None
    for st in ("Confirmed", "CheckedIn", "Completed"):
        requests.put(f"{BASE_URL}/api/owner/bookings/{rv_b2_id}/status", headers=headers_owner_a, json={"status": st}, timeout=10)
    requests.post(f"{BASE_URL}/api/bookings/{rv_b2_id}/review", headers=headers_b, json={"rating": 5, "comment": "Rất tuyệt vời!"}, timeout=10)

    r = requests.get(f"{BASE_URL}/api/hotels/{new_hotel_slug}/reviews", params={"sort": "rating-desc"}, timeout=10)
    rd_ratings = [x.get("rating") for x in (r.json().get("items", []) if r.status_code == 200 else [])]
    record("GET /api/hotels/{slug}/reviews?sort=rating-desc -> [5, 2]", r.status_code == 200 and rd_ratings == [5, 2], f"ratings={rd_ratings}")

    r = requests.get(f"{BASE_URL}/api/hotels/{new_hotel_slug}/reviews", params={"sort": "rating-asc"}, timeout=10)
    ra_ratings = [x.get("rating") for x in (r.json().get("items", []) if r.status_code == 200 else [])]
    record("GET /api/hotels/{slug}/reviews?sort=rating-asc -> [2, 5]", r.status_code == 200 and ra_ratings == [2, 5], f"ratings={ra_ratings}")

    # 41. Tin nhắn liên hệ (Contact)
    contact_marker = f"SmokeContact-{hotel_suffix}"
    r = requests.post(
        f"{BASE_URL}/api/contact",
        json={
            "fullName": "Nguyễn Liên Hệ",
            "email": "contact@azurestay.vn",
            "phone": "0908123456",
            "subject": contact_marker,
            "message": f"Tôi cần hỗ trợ kiểm thử liên hệ {contact_marker}.",
        },
        timeout=10,
    )
    record("POST /api/contact valid -> 201", r.status_code == 201 and "message" in r.json(), f"code={r.status_code}")

    r = requests.post(
        f"{BASE_URL}/api/contact",
        json={"fullName": "Ngắn", "email": "short@azurestay.vn", "message": "Ngắn"},
        timeout=10,
    )
    record("POST /api/contact short message -> 400", r.status_code == 400, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/admin/contact-messages", timeout=10)
    record("GET /api/admin/contact-messages without token -> 401", r.status_code == 401, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/admin/contact-messages", headers=headers_a, timeout=10)
    record("GET /api/admin/contact-messages as Customer -> 403", r.status_code == 403, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/admin/contact-messages", headers=headers_admin, params={"q": contact_marker}, timeout=10)
    cm_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    cm_items = cm_body.get("items", [])
    cm_id = cm_items[0].get("id") if cm_items else None
    ok_cm_list = (
        r.status_code == 200
        and {"total", "page", "pageSize", "items"}.issubset(cm_body.keys())
        and bool(cm_id)
        and cm_items[0].get("status") == "New"
    )
    record("GET /api/admin/contact-messages as Admin -> 200 paged finds message", ok_cm_list, f"code={r.status_code}, id={cm_id}")

    r = requests.put(f"{BASE_URL}/api/admin/contact-messages/{cm_id}/status", headers=headers_admin, json={"status": "Read"}, timeout=10)
    record("PUT /api/admin/contact-messages/{id}/status Read -> 200", r.status_code == 200 and r.json().get("status") == "Read", f"code={r.status_code}")

    r = requests.put(f"{BASE_URL}/api/admin/contact-messages/{cm_id}/status", headers=headers_admin, json={"status": "Garbage"}, timeout=10)
    record("PUT /api/admin/contact-messages/{id}/status invalid -> 400", r.status_code == 400, f"code={r.status_code}")

    # 42. Admin Hotels CRUD
    admin_hotel_name = f"Admin Hotel {hotel_suffix}"
    admin_hotel_payload = {
        "name": admin_hotel_name,
        "city": "Đà Nẵng",
        "district": "Hải Châu",
        "address": "10 Bạch Đằng, Hải Châu, Đà Nẵng",
        "description": "Khách sạn do admin tạo để kiểm thử Phase 4A.",
        "starRating": 5,
        "amenities": "wifi,pool,spa",
        "ownerId": 2,
        "featured": True,
    }

    r = requests.post(f"{BASE_URL}/api/admin/hotels", headers=headers_a, json=admin_hotel_payload, timeout=10)
    record("POST /api/admin/hotels as Customer -> 403", r.status_code == 403, f"code={r.status_code}")

    missing_owner_payload = {k: v for k, v in admin_hotel_payload.items() if k != "ownerId"}
    r = requests.post(f"{BASE_URL}/api/admin/hotels", headers=headers_admin, json=missing_owner_payload, timeout=10)
    record("POST /api/admin/hotels missing ownerId -> 400", r.status_code == 400, f"code={r.status_code}")

    customer_owner_payload = dict(admin_hotel_payload, ownerId=4)
    r = requests.post(f"{BASE_URL}/api/admin/hotels", headers=headers_admin, json=customer_owner_payload, timeout=10)
    record("POST /api/admin/hotels Customer ownerId -> 400", r.status_code == 400, f"code={r.status_code}")

    r = requests.post(f"{BASE_URL}/api/admin/hotels", headers=headers_admin, json=admin_hotel_payload, timeout=10)
    ah_body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    ah_id = ah_body.get("id")
    ah_slug = ah_body.get("slug")
    ok_ah_create = r.status_code == 201 and bool(ah_id) and ah_body.get("status") == "Active" and ah_body.get("featured") is True
    record("POST /api/admin/hotels valid owner -> 201 Active", ok_ah_create, f"code={r.status_code}, id={ah_id}")

    r = requests.get(f"{BASE_URL}/api/hotels", params={"q": admin_hotel_name}, timeout=10)
    ah_pub = r.json().get("items", []) if r.status_code == 200 else []
    record("GET /api/hotels shows admin-created hotel", r.status_code == 200 and any(x.get("id") == ah_id for x in ah_pub), f"code={r.status_code}")

    renamed = f"{admin_hotel_name} Updated"
    r = requests.put(
        f"{BASE_URL}/api/admin/hotels/{ah_id}",
        headers=headers_admin,
        json=dict(admin_hotel_payload, name=renamed, status="Suspended"),
        timeout=10,
    )
    ok_ah_update = r.status_code == 200 and r.json().get("name") == renamed and r.json().get("status") == "Active"
    record("PUT /api/admin/hotels/{id} updates name & ignores status -> 200", ok_ah_update, f"code={r.status_code}")

    r = requests.delete(f"{BASE_URL}/api/admin/hotels/{ah_id}", headers=headers_admin, timeout=10)
    record("DELETE /api/admin/hotels/{id} without bookings -> 200", r.status_code == 200, f"code={r.status_code}")

    r = requests.get(f"{BASE_URL}/api/hotels/{ah_slug}", timeout=10)
    record("GET /api/hotels/{slug} after admin delete -> 404", r.status_code == 404, f"code={r.status_code}")

    r = requests.delete(f"{BASE_URL}/api/admin/hotels/{new_hotel_id}", headers=headers_admin, timeout=10)
    record("DELETE /api/admin/hotels/{id} with bookings -> 400", r.status_code == 400, f"code={r.status_code}")

    # 43. Admin Delete User
    r = requests.delete(f"{BASE_URL}/api/admin/users/{admin_id}", headers=headers_admin, timeout=10)
    record("DELETE /api/admin/users/{self} -> 400", r.status_code == 400, f"code={r.status_code}")

    r = requests.delete(f"{BASE_URL}/api/admin/users/4", headers=headers_admin, timeout=10)
    record("DELETE /api/admin/users/4 (has bookings) -> 400", r.status_code == 400, f"code={r.status_code}")

    r = requests.delete(f"{BASE_URL}/api/admin/users/{smoke_user_id}", headers=headers_admin, timeout=10)
    record("DELETE /api/admin/users/{fresh_customer} -> 200", r.status_code == 200, f"code={r.status_code}")

    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": unique_email, "password": password_v2}, timeout=10)
    record("Deleted customer login -> 401", r.status_code == 401, f"code={r.status_code}")

    # 44. Google OAuth (không dùng token Google thật)
    r = requests.post(f"{BASE_URL}/api/auth/google", json={}, timeout=10)
    record("POST /api/auth/google empty body -> 400", r.status_code == 400, f"code={r.status_code}, body={r.text}")

    r = requests.post(f"{BASE_URL}/api/auth/google", json={"idToken": ""}, timeout=10)
    record("POST /api/auth/google missing idToken -> 400", r.status_code == 400, f"code={r.status_code}, body={r.text}")

    r = requests.post(f"{BASE_URL}/api/auth/google", json={"idToken": "abc"}, timeout=10)
    g503_msg = r.json().get("message", "") if r.headers.get("content-type", "").startswith("application/json") else ""
    ok_g503 = r.status_code == 503 and "chưa được cấu hình" in g503_msg.lower()
    record("POST /api/auth/google unconfigured ClientId -> 503", ok_g503, f"code={r.status_code}, body={r.text}")

    failed = sum(1 for ok in results if not ok)
    print(f"\nTong ket: {len(results) - failed}/{len(results)} PASS, {failed} FAIL")
    return 1 if failed > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
