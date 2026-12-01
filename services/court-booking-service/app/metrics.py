import time
from fastapi import APIRouter, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from app.config import settings

HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["service", "method", "route", "status_code"],
)

HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["service", "method", "route"],
)

BOOKINGS_CREATED_TOTAL = Counter(
    "pickleball_bookings_created_total",
    "Total bookings created",
    ["court_type", "customer_type"],
)

BOOKINGS_EXPIRED_TOTAL = Counter(
    "pickleball_bookings_expired_total",
    "Total bookings automatically expired",
)

BOOKINGS_PAID_TOTAL = Counter(
    "pickleball_bookings_paid_total",
    "Total bookings confirmed paid via RabbitMQ",
)

BOOKINGS_RESCHEDULED_TOTAL = Counter(
    "pickleball_bookings_rescheduled_total",
    "Total booking reschedules",
    ["outcome"],
)

WALK_IN_BOOKINGS_TOTAL = Counter(
    "pickleball_walk_in_bookings_total",
    "Total walk-in bookings created",
)

MAINTENANCE_BLOCKS_TOTAL = Counter(
    "pickleball_maintenance_blocks_total",
    "Total court maintenance block actions",
    ["action"],
)

BOOKINGS_LIFECYCLE_TOTAL = Counter(
    "pickleball_bookings_lifecycle_total",
    "Total operational lifecycle transitions",
    ["status"],
)

WEATHER_REQUESTS_TOTAL = Counter(
    "pickleball_weather_requests_total",
    "Total weather advisory requests",
    ["cache_status", "severity"],
)

WEATHER_PROVIDER_REQUESTS_TOTAL = Counter(
    "pickleball_weather_provider_requests_total",
    "Total upstream weather provider requests",
    ["provider", "outcome"],
)

WEATHER_CACHE_HITS_TOTAL = Counter(
    "pickleball_weather_cache_hits_total",
    "Total weather cache lookups",
    ["layer"],
)

WEATHER_PROVIDER_FAILURES_TOTAL = Counter(
    "pickleball_weather_provider_failures_total",
    "Total upstream weather provider failures",
    ["provider", "reason"],
)

WEATHER_PROVIDER_DURATION_SECONDS = Histogram(
    "pickleball_weather_provider_duration_seconds",
    "Upstream weather provider latency in seconds",
    ["provider"],
)

WEATHER_ADVISORIES_TOTAL = Counter(
    "pickleball_weather_advisories_total",
    "Total weather advisories evaluated",
    ["court_type", "severity"],
)

OUTBOX_PENDING_GAUGE = Gauge(
    "pickleball_outbox_pending_events",
    "Current number of pending outbox events",
    ["service"],
)

OUTBOX_PUBLISHED_TOTAL = Counter(
    "pickleball_outbox_published_total",
    "Total outbox events published",
    ["service", "event_type"],
)

OUTBOX_FAILED_TOTAL = Counter(
    "pickleball_outbox_failed_total",
    "Total outbox publication failures",
    ["service", "event_type"],
)

EVENTS_RETRY_TOTAL = Counter(
    "pickleball_consumer_retry_total",
    "Total consumer retries",
    ["service", "event_type"],
)

EVENTS_DUPLICATE_TOTAL = Counter(
    "pickleball_consumer_duplicate_total",
    "Total duplicate events skipped by inbox",
    ["service", "event_type"],
)

EVENTS_DLQ_TOTAL = Counter(
    "pickleball_consumer_dlq_total",
    "Total events routed to DLQ",
    ["service", "event_type"],
)

BOOKING_COMPENSATION_REQUIRED_TOTAL = Counter(
    "pickleball_booking_compensation_required_total",
    "Total booking confirmations requiring compensation",
    ["reason"],
)

BOOKING_CONFLICTS_TOTAL = Counter(
    "pickleball_booking_conflicts_total",
    "Total booking slot conflicts (Redis or DB)",
    ["source"],
)

REDIS_LOCK_FAILURES_TOTAL = Counter(
    "pickleball_redis_lock_failures_total",
    "Total Redis lock acquisition/release errors falling back to DB",
)

REDIS_LOCK_MISMATCH_TOTAL = Counter(
    "pickleball_redis_lock_ownership_mismatch_total",
    "Total lock release skipped due to ownership token mismatch",
)

AUTH_REJECTED_TOTAL = Counter(
    "pickleball_auth_rejected_total",
    "Total unauthorized or forbidden resource access attempts",
    ["service", "endpoint"],
)

metrics_router = APIRouter(tags=["Observability"])


@metrics_router.get("/metrics", include_in_schema=False)
async def prometheus_metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


async def prometheus_middleware(request: Request, call_next):
    if request.url.path == "/metrics":
        return await call_next(request)
    start = time.perf_counter()
    status_code = "500"
    try:
        response = await call_next(request)
        status_code = str(response.status_code)
        return response
    finally:
        elapsed = time.perf_counter() - start
        route_obj = request.scope.get("route")
        route_path = getattr(route_obj, "path", request.url.path)
        HTTP_REQUESTS_TOTAL.labels(
            service=settings.service_name,
            method=request.method,
            route=route_path,
            status_code=status_code,
        ).inc()
        HTTP_REQUEST_DURATION.labels(
            service=settings.service_name,
            method=request.method,
            route=route_path,
        ).observe(elapsed)
