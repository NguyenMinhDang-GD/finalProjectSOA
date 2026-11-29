# Chương 18 — Docker & Triển khai (Docker & Deployment)

## Mục tiêu học tập
- Phân biệt rõ 3 file Compose (`docker-compose.yml`, `docker-compose.prod.yml`, `docker-compose.test.yml`), cơ chế mạng/volume/healthcheck, và bảo toàn dữ liệu trên Windows.

## Ba cấu hình Docker Compose trong dự án
1. **`docker-compose.yml` (Development):** Mở cổng `8080` (Gateway), `8001–8005` (Swagger/debug từng service), `5432` (Postgres), `6379` (Redis), `5672/15672` (RabbitMQ), `1025/8025` (Mailpit), `9090` (Prometheus), `3100` (Grafana). Bật `SEED_DEMO_USERS=true` và `VITE_ENABLE_DEMO_CONTROLS=true`.
2. **`docker-compose.prod.yml` (Production-like cô lập mạng):**
   - Toàn bộ service, DB, Redis, RabbitMQ, Mailpit nằm trong mạng nội bộ **`pkb-internal`**, chỉ mở duy nhất cổng **`18081 -> 80`** của `api-gateway`.
   - `APP_ENV=production`: tắt Swagger `/docs` (`404`), từ chối secret yếu/mặc định, `SEED_DEMO_USERS=false`, `VITE_ENABLE_DEMO_CONTROLS=false`, Redis bật AOF (`--appendonly yes`).
   - *Lưu ý:* Chưa bao gồm TLS termination ngoài (cần Nginx/Cloudflare/ALB phía trước nếu đưa lên Internet thật).
3. **`docker-compose.test.yml` (`pkb-test`):** Môi trường kiểm thử cô lập hoàn toàn trên cổng `18080`/`18025` để các script `verify-b04.ps1`, `verify-b05.ps1` chạy mà không đụng volume `finalprojectsoa_pg_data` của owner.

## Vận hành & Bảo toàn dung lượng ổ C: trên Windows
- Dừng an toàn giữ dữ liệu: `docker compose down` (**tuyệt đối không thêm `-v`** nếu muốn giữ đơn đặt sân).
- Đồng bộ code mới: `docker compose up -d --build`.
- Không chạy `docker system prune -a --volumes` hay xóa VHDX; chỉ dọn tài nguyên test thuộc project `pkb-test` bằng `docker compose -p pkb-test -f docker-compose.test.yml down -v --remove-orphans`.

## Tóm tắt ôn tập
Dev (`8080`, mở cổng debug) vs Prod-like (`18081`, `pkb-internal`, tắt Swagger/demo) vs Test (`pkb-test`, `18080`).
