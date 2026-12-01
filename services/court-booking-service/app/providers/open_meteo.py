import asyncio
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx

from app.config import settings
from app.metrics import (
    WEATHER_PROVIDER_DURATION_SECONDS,
    WEATHER_PROVIDER_FAILURES_TOTAL,
    WEATHER_PROVIDER_REQUESTS_TOTAL,
)


class WeatherProviderError(Exception):
    def __init__(self, reason: str, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.reason = reason
        self.status_code = status_code


@dataclass(frozen=True)
class NormalizedHourlyForecast:
    location_key: str
    latitude: float
    longitude: float
    timezone: str
    retrieved_at: str
    hourly: dict[str, dict[str, Any]]


def _validate_provider_url(raw_url: str) -> str:
    parsed = urlparse(raw_url.strip())
    if parsed.scheme not in ("https", "http"):
        raise WeatherProviderError("invalid_url", "Unsupported weather provider URL scheme")
    if settings.app_env.lower() == "production" and (
        parsed.scheme != "https" or parsed.hostname != "api.open-meteo.com"
    ):
        raise WeatherProviderError("invalid_url", "Production mode requires official https://api.open-meteo.com")
    return raw_url.strip()


def _parse_open_meteo_payload(
    data: Any,
    *,
    location_key: str,
    latitude: float,
    longitude: float,
    retrieved_at_iso: str,
) -> NormalizedHourlyForecast:
    if not isinstance(data, dict):
        raise WeatherProviderError("malformed_payload", "Upstream weather response is not a JSON object")
    hourly = data.get("hourly")
    if not isinstance(hourly, dict):
        raise WeatherProviderError("malformed_payload", "Missing 'hourly' object in weather response")
    times = hourly.get("time")
    if not isinstance(times, list) or len(times) == 0:
        raise WeatherProviderError("malformed_payload", "Missing or empty 'hourly.time' array")

    temps = hourly.get("temperature_2m")
    probs = hourly.get("precipitation_probability")
    precips = hourly.get("precipitation")
    codes = hourly.get("weather_code")
    winds = hourly.get("wind_speed_10m")

    required_arrays = (temps, probs, precips, codes, winds)
    if not all(isinstance(arr, list) and len(arr) == len(times) for arr in required_arrays):
        raise WeatherProviderError("malformed_payload", "Mismatched hourly array lengths in weather response")

    normalized: dict[str, dict[str, Any]] = {}
    for idx, ts in enumerate(times):
        if not isinstance(ts, str) or len(ts) < 16 or "T" not in ts:
            raise WeatherProviderError("malformed_timestamp", f"Malformed timestamp at index {idx}")
        normalized[ts[:16]] = {
            "temperature_2m": temps[idx],
            "precipitation_probability": probs[idx],
            "precipitation": precips[idx],
            "weather_code": codes[idx],
            "wind_speed_10m": winds[idx],
        }

    return NormalizedHourlyForecast(
        location_key=location_key,
        latitude=latitude,
        longitude=longitude,
        timezone=str(data.get("timezone") or "Asia/Ho_Chi_Minh"),
        retrieved_at=retrieved_at_iso,
        hourly=normalized,
    )


async def fetch_open_meteo_forecast(
    *,
    location_key: str,
    latitude: float,
    longitude: float,
    forecast_days: int,
    retrieved_at_iso: str,
) -> NormalizedHourlyForecast:
    if not (-90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0):
        raise WeatherProviderError("invalid_coordinates", "Latitude/longitude out of range")

    url = _validate_provider_url(settings.weather_base_url)
    days = max(1, min(int(forecast_days), 16))
    params = {
        "latitude": f"{latitude:.4f}",
        "longitude": f"{longitude:.4f}",
        "hourly": "temperature_2m,precipitation_probability,precipitation,weather_code,wind_speed_10m",
        "timezone": "Asia/Ho_Chi_Minh",
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
        "forecast_days": days,
    }

    timeout = httpx.Timeout(
        connect=float(settings.weather_connect_timeout_seconds),
        read=float(settings.weather_read_timeout_seconds),
        write=3.0,
        pool=3.0,
    )

    last_err: WeatherProviderError | None = None
    for attempt in range(2):
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout, verify=True, follow_redirects=False) as client:
                resp = await client.get(url, params=params, headers={"Accept": "application/json"})
            WEATHER_PROVIDER_DURATION_SECONDS.labels(provider="OPEN_METEO").observe(time.perf_counter() - t0)

            if resp.status_code == 429:
                WEATHER_PROVIDER_REQUESTS_TOTAL.labels(provider="OPEN_METEO", outcome="rate_limited").inc()
                WEATHER_PROVIDER_FAILURES_TOTAL.labels(provider="OPEN_METEO", reason="http_429").inc()
                raise WeatherProviderError("http_429", "Open-Meteo rate limit exceeded", status_code=429)
            if 400 <= resp.status_code < 500:
                WEATHER_PROVIDER_REQUESTS_TOTAL.labels(provider="OPEN_METEO", outcome="client_error").inc()
                WEATHER_PROVIDER_FAILURES_TOTAL.labels(provider="OPEN_METEO", reason="http_4xx").inc()
                raise WeatherProviderError("http_4xx", f"Open-Meteo returned HTTP {resp.status_code}", status_code=resp.status_code)
            if resp.status_code >= 500:
                WEATHER_PROVIDER_REQUESTS_TOTAL.labels(provider="OPEN_METEO", outcome="server_error").inc()
                WEATHER_PROVIDER_FAILURES_TOTAL.labels(provider="OPEN_METEO", reason="http_5xx").inc()
                last_err = WeatherProviderError("http_5xx", f"Open-Meteo returned HTTP {resp.status_code}", status_code=resp.status_code)
                if attempt == 0:
                    await asyncio.sleep(0.2)
                    continue
                raise last_err

            try:
                payload = resp.json()
            except ValueError as exc:
                WEATHER_PROVIDER_REQUESTS_TOTAL.labels(provider="OPEN_METEO", outcome="invalid_json").inc()
                WEATHER_PROVIDER_FAILURES_TOTAL.labels(provider="OPEN_METEO", reason="invalid_json").inc()
                raise WeatherProviderError("invalid_json", "Invalid JSON from Open-Meteo") from exc

            parsed = _parse_open_meteo_payload(
                payload,
                location_key=location_key,
                latitude=latitude,
                longitude=longitude,
                retrieved_at_iso=retrieved_at_iso,
            )
            WEATHER_PROVIDER_REQUESTS_TOTAL.labels(provider="OPEN_METEO", outcome="success").inc()
            return parsed

        except httpx.TimeoutException as exc:
            WEATHER_PROVIDER_DURATION_SECONDS.labels(provider="OPEN_METEO").observe(time.perf_counter() - t0)
            WEATHER_PROVIDER_REQUESTS_TOTAL.labels(provider="OPEN_METEO", outcome="timeout").inc()
            WEATHER_PROVIDER_FAILURES_TOTAL.labels(provider="OPEN_METEO", reason="timeout").inc()
            last_err = WeatherProviderError("timeout", "Open-Meteo request timed out")
            if attempt == 0:
                await asyncio.sleep(0.2)
                continue
            raise last_err from exc
        except httpx.RequestError as exc:
            WEATHER_PROVIDER_DURATION_SECONDS.labels(provider="OPEN_METEO").observe(time.perf_counter() - t0)
            WEATHER_PROVIDER_REQUESTS_TOTAL.labels(provider="OPEN_METEO", outcome="network_error").inc()
            WEATHER_PROVIDER_FAILURES_TOTAL.labels(provider="OPEN_METEO", reason="network_error").inc()
            last_err = WeatherProviderError("network_error", f"Open-Meteo network error: {type(exc).__name__}")
            if attempt == 0:
                await asyncio.sleep(0.2)
                continue
            raise last_err from exc

    raise last_err or WeatherProviderError("unknown", "Weather provider failed")
