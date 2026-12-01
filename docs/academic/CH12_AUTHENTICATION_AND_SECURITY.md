# Chương 12 — Xác thực & Bảo mật (Authentication & Security)

## Mục tiêu học tập
- Trình bày đầy đủ cơ chế xác thực, phân quyền, bảo vệ guest token, chống IDOR, cô lập mạng và kết quả kiểm toán phụ thuộc (dependency audit).

## Các lớp bảo mật thực tế trong mã nguồn

1. **Mật khẩu, Google OIDC & JWT (`auth-service`):**
   - Tài khoản cục bộ (`auth_provider='LOCAL'`): mật khẩu băm bằng `bcrypt` (có salt).
   - Đăng nhập Google OIDC (`ENABLE_GOOGLE_AUTH=true`, `auth_provider='GOOGLE'`, `password_hash=NULL`): xác thực Google ID token phía server, thử thách nonce dùng 1 lần gắn trình duyệt (`google_auth_nonces` + cookie `HttpOnly` `pkb_g_challenge`), chỉ cấp quyền `CUSTOMER`, không tự động liên kết email với tài khoản `LOCAL` (`409`).
   - Đăng nhập cấp JWT (`HS256`, có `sub`, `email`, `role`, `exp`).
   - User bị vô hiệu hóa (`is_active=false`) bị chặn đăng nhập (`403`) và bị `court-booking-service` kiểm tra qua `/api/auth/internal/users/{id}/status` khi tạo/sửa đơn.
2. **RBAC (`require_roles(...)`):**
   - Phân tách 3 vai trò `CUSTOMER`, `STAFF`, `ADMIN`. Customer gọi API của Staff/Admin nhận `403 Forbidden`; thiếu token nhận `401 Unauthorized`.
3. **Bảo vệ Guest Token (`X-Guest-Token`):**
   - Khách vãng lai tạo đơn nhận 1 lần chuỗi `guest_access_token` ngẫu nhiên. DB **chỉ lưu `SHA-256` hash + thời hạn + trạng thái thu hồi** (`guest_token_hash`, `guest_token_expires_at`, `guest_token_revoked_at`), không lưu token thô.
   - Tra cứu/thanh toán/đổi lịch/hủy đơn của khách phải khớp chủ sở hữu JWT hoặc `X-Guest-Token` hợp lệ (chống IDOR).
4. **Bảo vệ nội bộ & Gateway (`infra/gateway/nginx.conf`, `X-Internal-Key`):**
   - Nginx chặn mọi URL `/api/*/internal/*` từ ngoài Internet (`403`/`404`).
   - Các endpoint `/internal/*` yêu cầu header `X-Internal-Key` khớp `settings.internal_api_key`.
   - `docker-compose.prod.yml` cô lập toàn bộ service và DB trong mạng `pkb-internal`, chỉ mở duy nhất cổng gateway `18081`, tắt Swagger `/docs` (`404`) và tắt demo controls (`VITE_ENABLE_DEMO_CONTROLS=false`).
5. **Chống XSS, SSRF & Xác thực Webhook:**
   - Email HTML trong `email_service.py` dùng `html.escape(..., quote=True)`.
   - Webhook thanh toán & hoàn tiền xác thực chữ ký `HMAC-SHA256` (`X-Webhook-Signature`).
   - Open-Meteo adapter (`open_meteo.py`) khóa URL `https://api.open-meteo.com` ở mode `production`, bật `verify=True`, tắt redirect (`follow_redirects=False`), không gửi header cá nhân/auth.

## Kết quả Dependency Audit thực tế (`FV06` — Trung thực)
- **Frontend (`npm audit --omit=dev`, `EXIT=1`):** `react-router-dom@6.30.6` có 2 advisory mức *moderate* (`GHSA-wrjc-x8rr-h8h6` open redirect via backslash, `GHSA-337j-9hxr-rhxg` SSR hydration). Dự án chạy client-side Vite SPA không dùng SSR hydration; không ép nâng cấp phá vỡ lên `7.18.7`.
- **Python (`pip-audit 2.10.1`, `EXIT=1` trên 5 service):** Ghi nhận advisory trên `pyjwt 2.10.1`, `starlette 0.41.3`, và `pillow 11.0.0` (Pillow chỉ dùng xuất ảnh PNG QR nội bộ, không giải mã ảnh người dùng tải lên). Xem chi tiết tại [B05_SECURITY_REVIEW.md](../verification/B05_SECURITY_REVIEW.md).

## Tóm tắt ôn tập
JWT + `is_active` + RBAC + `X-Guest-Token` SHA-256 + `X-Internal-Key` + `pkb-internal` + HMAC + HTML escaping; ghi nhận trung thực các advisory phụ thuộc còn lại.
