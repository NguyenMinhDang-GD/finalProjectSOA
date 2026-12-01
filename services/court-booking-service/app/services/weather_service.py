import asyncio
import json
import logging
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.metrics import (
    WEATHER_ADVISORIES_TOTAL,
    WEATHER_CACHE_HITS_TOTAL,
    WEATHER_REQUESTS_TOTAL,
)
from app.models import Court, Location
from app.providers.open_meteo import (
    NormalizedHourlyForecast,
    WeatherProviderError,
    fetch_open_meteo_forecast,
)
from app.schemas import (
    IndoorCourtRecommendationItem,
    WeatherAdvisoryResponse,
)
from app.services.booking_service import get_availability

logger = logging.getLogger(__name__)
VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")

# Representative academic demo coordinates for seeded HCMC venue locations (not GPS-verified physical courts)
_LOCATION_COORDS: list[tuple[str, str, float, float]] = [
    ("nguyễn thị thập", "hcmc_q7_ntt", 10.7405, 106.7195),
    ("phú mỹ hưng", "hcmc_q7_pmh", 10.7289, 106.7218),
    ("thảo điền", "hcmc_thuduc_td", 10.8038, 106.7336),
    ("quận 7", "hcmc_q7_default", 10.7350, 106.7200),
    ("nam sài gòn", "hcmc_q7_default", 10.7350, 106.7200),
    ("thủ đức", "hcmc_thuduc_default", 10.8038, 106.7336),
    ("tp.hcm", "hcmc_center_demo", 10.7769, 106.7009),
    ("hồ chí minh", "hcmc_center_demo", 10.7769, 106.7009),
]

_FETCH_LOCKS: dict[str, asyncio.Lock] = {}


def _get_location_lock(location_key: str) -> asyncio.Lock:
    lock = _FETCH_LOCKS.get(location_key)
    if lock is None:
        lock = asyncio.Lock()
        _FETCH_LOCKS[location_key] = lock
    return lock


def resolve_court_coordinates(court: Court) -> tuple[str | None, float | None, float | None, str]:
    loc = court.location if court.location and not court.location.is_deleted else None
    loc_label = f"{loc.name} — {loc.address}" if loc else ""
    haystack = f"{loc.name if loc else ''} {loc.address if loc else ''}".lower()
    for needle, key, lat, lon in _LOCATION_COORDS:
        if needle in haystack:
            return key, lat, lon, loc_label
    return None, None, None, loc_label


def _interpret_wmo_code(code: int | None) -> str:
    if code is None:
        return "Không xác định"
    if code == 0:
        return "Trời quang"
    if code in (1, 2, 3):
        return "Có mây"
    if code in (45, 48):
        return "Sương mù"
    if code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82):
        return "Có mưa"
    if code in (95, 96, 99):
        return "Dông bão"
    return "Thời tiết biến đổi"


def _evaluate_advisory(
    *,
    court_type: str,
    max_precip_prob: int | None,
    condition_label: str,
) -> tuple[str, str]:
    if max_precip_prob is None:
        return "UNAVAILABLE", "Chưa có dữ liệu xác suất mưa cho khung giờ này."

    if max_precip_prob >= settings.weather_rain_warning_percent:
        if court_type == "INDOOR":
            return (
                "RAIN_WARNING",
                f"Dự báo bên ngoài có khả năng mưa ({max_precip_prob}%). Sân trong nhà có mái che, ít chịu ảnh hưởng trực tiếp bởi mưa.",
            )
        return (
            "RAIN_WARNING",
            f"Có khả năng mưa trong khung giờ đã chọn (xác suất tối đa {max_precip_prob}%). Quý khách có thể cân nhắc sân trong nhà nếu muốn tránh mưa.",
        )

    if max_precip_prob >= settings.weather_caution_percent:
        if court_type == "INDOOR":
            return (
                "CAUTION",
                f"Có khả năng xuất hiện mưa nhẹ bên ngoài ({max_precip_prob}%). Sân trong nhà vẫn đảm bảo điều kiện thi đấu ổn định.",
            )
        return (
            "CAUTION",
            f"Có khả năng mưa nhẹ hoặc mây dông trong khung giờ đã chọn (xác suất tối đa {max_precip_prob}%).",
        )

    return "NONE", f"Thời tiết dự báo tương đối thuận lợi ({condition_label.lower()}, xác suất mưa tối đa {max_precip_prob}%)."


async def _load_cached_forecast(
    redis_client: Redis | None,
    location_key: str,
    forecast_days: int,
) -> tuple[NormalizedHourlyForecast | None, str]:
    if not redis_client:
        return None, "disabled"
    fresh_key = f"weather:v1:{location_key}:days={forecast_days}"
    stale_key = f"weather:v1:stale:{location_key}:days={forecast_days}"
    try:
        raw = await redis_client.get(fresh_key)
        if raw:
            data = json.loads(raw)
            WEATHER_CACHE_HITS_TOTAL.labels(layer="fresh").inc()
            return NormalizedHourlyForecast(**data), "HIT_FRESH"
        raw_stale = await redis_client.get(stale_key)
        if raw_stale:
            data = json.loads(raw_stale)
            WEATHER_CACHE_HITS_TOTAL.labels(layer="stale").inc()
            return NormalizedHourlyForecast(**data), "HIT_STALE"
        WEATHER_CACHE_HITS_TOTAL.labels(layer="miss").inc()
        return None, "MISS"
    except (RedisError, ValueError, TypeError) as exc:
        logger.warning("Redis weather cache read failed for %s: %s", location_key, exc)
        return None, "CACHE_ERROR"


async def _save_cached_forecast(
    redis_client: Redis | None,
    forecast: NormalizedHourlyForecast,
    forecast_days: int,
) -> None:
    if not redis_client:
        return
    fresh_key = f"weather:v1:{forecast.location_key}:days={forecast_days}"
    stale_key = f"weather:v1:stale:{forecast.location_key}:days={forecast_days}"
    payload = json.dumps(
        {
            "location_key": forecast.location_key,
            "latitude": forecast.latitude,
            "longitude": forecast.longitude,
            "timezone": forecast.timezone,
            "retrieved_at": forecast.retrieved_at,
            "hourly": forecast.hourly,
        }
    )
    try:
        await redis_client.set(fresh_key, payload, ex=max(60, settings.weather_cache_ttl_seconds))
        await redis_client.set(stale_key, payload, ex=max(300, settings.weather_stale_max_seconds))
    except RedisError as exc:
        logger.warning("Redis weather cache write failed for %s: %s", forecast.location_key, exc)


def _select_interval_metrics(
    hourly: dict[str, dict[str, Any]],
    play_date: date,
    start_hour: int,
    end_hour: int,
) -> tuple[bool, float | None, float | None, int | None, float | None, float | None, str]:
    temps: list[float] = []
    probs: list[int] = []
    precips: list[float] = []
    winds: list[float] = []
    codes: list[int] = []

    date_str = play_date.isoformat()
    for hr in range(start_hour, end_hour):
        ts_key = f"{date_str}T{hr:02d}:00"
        entry = hourly.get(ts_key)
        if entry:
            if entry.get("temperature_2m") is not None:
                temps.append(float(entry["temperature_2m"]))
            if entry.get("wind_speed_10m") is not None:
                winds.append(float(entry["wind_speed_10m"]))
            if entry.get("weather_code") is not None:
                codes.append(int(entry["weather_code"]))

        # Open-Meteo hourly precipitation AND precipitation_probability both refer to the preceding hour.
        # For playing hour [hr:00, (hr+1):00), sample (hr+1):00 (or next day 00:00 if hr==23) without fallback to hr:00.
        if hr < 23:
            next_key = f"{date_str}T{hr + 1:02d}:00"
        else:
            next_key = f"{(play_date + timedelta(days=1)).isoformat()}T00:00"
        p_entry = hourly.get(next_key)
        if p_entry:
            if p_entry.get("precipitation_probability") is not None:
                probs.append(int(round(float(p_entry["precipitation_probability"]))))
            if p_entry.get("precipitation") is not None:
                precips.append(float(p_entry["precipitation"]))

    if not probs and not temps:
        return False, None, None, None, None, None, "Không xác định"

    temp_min = round(min(temps), 1) if temps else None
    temp_max = round(max(temps), 1) if temps else None
    max_prob = max(probs) if probs else None
    total_precip = round(sum(precips), 2) if precips else None
    max_wind = round(max(winds), 1) if winds else None
    rep_code = max(codes) if codes else None
    return (
        max_prob is not None,
        temp_min,
        temp_max,
        max_prob,
        total_precip,
        max_wind,
        _interpret_wmo_code(rep_code),
    )


async def get_court_weather_advisory(
    db: AsyncSession,
    redis_client: Redis | None,
    *,
    court_id: uuid.UUID,
    play_date: date,
    start_hour: int,
    end_hour: int,
) -> WeatherAdvisoryResponse:
    if start_hour < 5 or end_hour > 23 or start_hour >= end_hour:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Khung giờ phải nằm trong khoảng 05:00 - 23:00 và giờ bắt đầu < giờ kết thúc",
        )

    court = await db.scalar(
        select(Court)
        .options(selectinload(Court.location).selectinload(Location.branch))
        .where(Court.id == court_id, Court.is_deleted.is_(False))
    )
    if not court:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy sân")

    loc_key, lat, lon, loc_label = resolve_court_coordinates(court)
    base_kwargs = {
        "court_id": court.id,
        "court_name": court.name,
        "court_type": court.court_type,
        "location_name": loc_label,
        "play_date": play_date,
        "start_hour": start_hour,
        "end_hour": end_hour,
        "provider": settings.weather_provider,
        "attribution": "Dữ liệu thời tiết từ Open-Meteo (open-meteo.com) • Tọa độ minh họa học thuật",
    }

    if not settings.weather_enabled:
        WEATHER_REQUESTS_TOTAL.labels(cache_status="disabled", severity="UNAVAILABLE").inc()
        return WeatherAdvisoryResponse(
            **base_kwargs,
            forecast_available=False,
            advisory_severity="UNAVAILABLE",
            advisory_message="Tính năng dự báo thời tiết hiện đang tạm tắt.",
            cache_status="DISABLED",
            freshness_status="UNAVAILABLE",
        )

    if not loc_key or lat is None or lon is None:
        WEATHER_REQUESTS_TOTAL.labels(cache_status="no_coords", severity="UNAVAILABLE").inc()
        return WeatherAdvisoryResponse(
            **base_kwargs,
            forecast_available=False,
            advisory_severity="UNAVAILABLE",
            advisory_message="Chưa cấu hình tọa độ dự báo cho địa điểm sân này.",
            cache_status="UNAVAILABLE",
            freshness_status="UNAVAILABLE",
        )

    today_vn = datetime.now(VN_TZ).date()
    max_date = today_vn + timedelta(days=max(1, settings.weather_forecast_days) - 1)
    if play_date < today_vn or play_date > max_date:
        WEATHER_REQUESTS_TOTAL.labels(cache_status="out_of_horizon", severity="UNAVAILABLE").inc()
        return WeatherAdvisoryResponse(
            **base_kwargs,
            forecast_available=False,
            advisory_severity="UNAVAILABLE",
            advisory_message=f"Dự báo chỉ hỗ trợ từ hôm nay đến tối đa {settings.weather_forecast_days} ngày tới.",
            cache_status="OUT_OF_HORIZON",
            freshness_status="UNAVAILABLE",
        )

    cached, cache_state = await _load_cached_forecast(redis_client, loc_key, settings.weather_forecast_days)
    forecast: NormalizedHourlyForecast | None = None
    freshness = "UNAVAILABLE"
    final_cache_status = cache_state

    if cached and cache_state == "HIT_FRESH":
        forecast = cached
        freshness = "FRESH"
    else:
        lock = _get_location_lock(loc_key)
        async with lock:
            # Re-check fresh cache after acquiring lock
            cached2, cache_state2 = await _load_cached_forecast(redis_client, loc_key, settings.weather_forecast_days)
            if cached2 and cache_state2 == "HIT_FRESH":
                forecast = cached2
                freshness = "FRESH"
                final_cache_status = "HIT_FRESH"
            else:
                try:
                    now_iso = datetime.now(timezone.utc).isoformat()
                    forecast = await fetch_open_meteo_forecast(
                        location_key=loc_key,
                        latitude=lat,
                        longitude=lon,
                        forecast_days=settings.weather_forecast_days,
                        retrieved_at_iso=now_iso,
                    )
                    await _save_cached_forecast(redis_client, forecast, settings.weather_forecast_days)
                    freshness = "FRESH"
                    final_cache_status = "MISS_FETCHED"
                except WeatherProviderError as exc:
                    logger.warning("Weather provider error for %s: %s", loc_key, exc)
                    stale_candidate = cached2 or cached
                    if stale_candidate:
                        forecast = stale_candidate
                        freshness = "STALE"
                        final_cache_status = "STALE_FALLBACK"
                    else:
                        WEATHER_REQUESTS_TOTAL.labels(cache_status="unavailable", severity="UNAVAILABLE").inc()
                        WEATHER_ADVISORIES_TOTAL.labels(court_type=court.court_type, severity="UNAVAILABLE").inc()
                        return WeatherAdvisoryResponse(
                            **base_kwargs,
                            forecast_available=False,
                            advisory_severity="UNAVAILABLE",
                            advisory_message="Tạm thời không lấy được dữ liệu thời tiết từ Open-Meteo. Quý khách vẫn có thể đặt sân bình thường.",
                            cache_status="UNAVAILABLE",
                            freshness_status="UNAVAILABLE",
                        )

    assert forecast is not None
    avail_ok, t_min, t_max, max_prob, total_precip, max_wind, cond = _select_interval_metrics(
        forecast.hourly, play_date, start_hour, end_hour
    )
    if not avail_ok:
        WEATHER_REQUESTS_TOTAL.labels(cache_status=final_cache_status.lower(), severity="UNAVAILABLE").inc()
        WEATHER_ADVISORIES_TOTAL.labels(court_type=court.court_type, severity="UNAVAILABLE").inc()
        return WeatherAdvisoryResponse(
            **base_kwargs,
            forecast_available=False,
            advisory_severity="UNAVAILABLE",
            advisory_message="Dữ liệu thời tiết chưa đầy đủ cho khung giờ đã chọn.",
            retrieved_at=forecast.retrieved_at,
            cache_status=final_cache_status,
            freshness_status=freshness,
        )

    severity, message = _evaluate_advisory(
        court_type=court.court_type,
        max_precip_prob=max_prob,
        condition_label=cond,
    )

    alternatives: list[IndoorCourtRecommendationItem] = []
    if court.court_type == "OUTDOOR" and severity == "RAIN_WARNING":
        avail_resp = await get_availability(db, play_date)
        req_hours = set(range(start_hour, end_hour))
        for c_item in avail_resp.courts:
            if c_item.court.court_type != "INDOOR" or c_item.court.status != "ACTIVE":
                continue
            slot_map = {s.start_hour: s for s in c_item.slots}
            if all(h in slot_map and slot_map[h].status == "AVAILABLE" for h in req_hours):
                total_p = sum(slot_map[h].price for h in req_hours)
                alternatives.append(
                    IndoorCourtRecommendationItem(
                        court_id=c_item.court.id,
                        court_name=c_item.court.name,
                        branch_name=c_item.court.branch_name,
                        location_name=c_item.court.location_name,
                        total_price=total_p,
                    )
                )
            if len(alternatives) >= 3:
                break

    WEATHER_REQUESTS_TOTAL.labels(cache_status=final_cache_status.lower(), severity=severity).inc()
    WEATHER_ADVISORIES_TOTAL.labels(court_type=court.court_type, severity=severity).inc()

    return WeatherAdvisoryResponse(
        **base_kwargs,
        forecast_available=True,
        weather_condition=cond,
        temperature_min_c=t_min,
        temperature_max_c=t_max,
        max_precipitation_probability=max_prob,
        total_precipitation_mm=total_precip,
        max_wind_speed_kmh=max_wind,
        advisory_severity=severity,
        advisory_message=message,
        retrieved_at=forecast.retrieved_at,
        cache_status=final_cache_status,
        freshness_status=freshness,
        indoor_alternatives=alternatives,
    )
