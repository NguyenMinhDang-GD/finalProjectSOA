import React, { useEffect, useRef, useState } from 'react';
import { CloudRain, CloudSun, Droplets, ShieldAlert, Sun, Wind } from 'lucide-react';
import { apiRequest, formatVND } from '../api/client';
import { WeatherAdvisory } from '../types';

interface WeatherAdvisoryCardProps {
  courtId: string | null;
  playDate: string;
  startHour: number | null;
  endHour: number | null;
  onSelectAlternativeCourt?: (courtId: string) => void;
}

export const WeatherAdvisoryCard: React.FC<WeatherAdvisoryCardProps> = ({
  courtId,
  playDate,
  startHour,
  endHour,
  onSelectAlternativeCourt,
}) => {
  const [weather, setWeather] = useState<WeatherAdvisory | null>(null);
  const [loading, setLoading] = useState(false);
  const [fetchError, setFetchError] = useState(false);
  const seqRef = useRef(0);

  useEffect(() => {
    if (!courtId || !playDate || startHour === null || endHour === null || startHour >= endHour) {
      setWeather(null);
      setLoading(false);
      setFetchError(false);
      return;
    }

    const seq = ++seqRef.current;
    setLoading(true);
    setFetchError(false);

    const timer = window.setTimeout(async () => {
      try {
        const params = new URLSearchParams({
          play_date: playDate,
          start_hour: String(startHour),
          end_hour: String(endHour),
        });
        const data = await apiRequest<WeatherAdvisory>(
          `/api/bookings/courts/${courtId}/weather?${params.toString()}`
        );
        if (seqRef.current === seq) {
          setWeather(data);
        }
      } catch {
        if (seqRef.current === seq) {
          setWeather(null);
          setFetchError(true);
        }
      } finally {
        if (seqRef.current === seq) {
          setLoading(false);
        }
      }
    }, 150);

    return () => window.clearTimeout(timer);
  }, [courtId, playDate, startHour, endHour]);

  if (!courtId || startHour === null || endHour === null) {
    return null;
  }

  if (loading) {
    return (
      <div
        aria-live="polite"
        className="rounded-xl border border-[#D4D6CD] bg-warm-white p-3.5 mb-4 text-xs text-court-muted animate-pulse"
      >
        Đang tải dự báo thời tiết Open-Meteo cho khung giờ đã chọn...
      </div>
    );
  }

  if (fetchError) {
    return (
      <div className="rounded-xl border border-[#D4D6CD] bg-warm-white p-3.5 mb-4 text-xs text-court-muted">
        Tạm thời không lấy được dự báo thời tiết. Bạn vẫn có thể tiếp tục đặt sân bình thường.
      </div>
    );
  }

  if (!weather) return null;

  const isWarn = weather.advisory_severity === 'RAIN_WARNING' && weather.court_type === 'OUTDOOR';
  const isCaution = weather.advisory_severity === 'CAUTION' && weather.court_type === 'OUTDOOR';
  const boxTone = isWarn
    ? 'border-[#C97A2B] bg-[#FFF8EE]'
    : isCaution
    ? 'border-[#D4A72C] bg-[#FFFDF2]'
    : 'border-[#D4D6CD] bg-warm-white';

  const Icon =
    weather.advisory_severity === 'RAIN_WARNING'
      ? CloudRain
      : weather.advisory_severity === 'CAUTION'
      ? CloudSun
      : weather.advisory_severity === 'UNAVAILABLE'
      ? ShieldAlert
      : Sun;

  return (
    <section
      aria-label="Dự báo thời tiết khung giờ chơi"
      className={`rounded-xl border p-3.5 mb-4 text-xs space-y-2.5 ${boxTone}`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 font-bold text-charcoal">
          <Icon className="w-4 h-4 text-court shrink-0" aria-hidden="true" />
          <span>
            Thời tiết dự kiến{' '}
            {weather.forecast_available && weather.weather_condition
              ? `• ${weather.weather_condition}`
              : ''}
          </span>
        </div>
        <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-white border border-[#D4D6CD] text-court-muted shrink-0">
          {weather.freshness_status === 'STALE'
            ? 'Dữ liệu lưu tạm'
            : weather.cache_status === 'HIT_FRESH'
            ? 'Cache'
            : weather.freshness_status === 'FRESH'
            ? 'Mới nhất'
            : 'Không khả dụng'}
        </span>
      </div>

      {weather.forecast_available && (
        <div className="grid grid-cols-3 gap-2 text-[11px] bg-white/80 rounded-lg p-2 border border-[#E5E6DF]">
          <div>
            <span className="text-court-muted block">Nhiệt độ</span>
            <strong className="font-mono text-charcoal">
              {weather.temperature_min_c !== null && weather.temperature_max_c !== null
                ? weather.temperature_min_c === weather.temperature_max_c
                  ? `${weather.temperature_max_c}°C`
                  : `${weather.temperature_min_c}–${weather.temperature_max_c}°C`
                : '—'}
            </strong>
          </div>
          <div>
            <span className="text-court-muted flex items-center gap-1">
              <Droplets className="w-3 h-3" aria-hidden="true" />
              Mưa
            </span>
            <strong className="font-mono text-charcoal">
              {weather.max_precipitation_probability !== null
                ? `${weather.max_precipitation_probability}%`
                : '—'}
              {weather.total_precipitation_mm !== null ? ` (${weather.total_precipitation_mm}mm)` : ''}
            </strong>
          </div>
          <div>
            <span className="text-court-muted flex items-center gap-1">
              <Wind className="w-3 h-3" aria-hidden="true" />
              Gió
            </span>
            <strong className="font-mono text-charcoal">
              {weather.max_wind_speed_kmh !== null ? `${weather.max_wind_speed_kmh} km/h` : '—'}
            </strong>
          </div>
        </div>
      )}

      <p className="text-[11px] leading-relaxed text-charcoal">{weather.advisory_message}</p>

      {isWarn && (
        <div className="bg-white rounded-lg p-2.5 border border-[#E2C29B] space-y-1.5">
          <div className="font-semibold text-[11px] text-[#8C4A08]">
            Gợi ý sân trong nhà còn trống cùng khung giờ:
          </div>
          {weather.indoor_alternatives.length > 0 ? (
            <ul className="space-y-1">
              {weather.indoor_alternatives.map((alt) => (
                <li key={alt.court_id} className="flex items-center justify-between gap-2 text-[11px]">
                  <span className="truncate font-medium text-charcoal">
                    {alt.court_name} ({formatVND(alt.total_price)})
                  </span>
                  {onSelectAlternativeCourt && (
                    <button
                      type="button"
                      onClick={() => onSelectAlternativeCourt(alt.court_id)}
                      className="text-court font-bold underline hover:no-underline shrink-0 cursor-pointer"
                    >
                      Chọn sân này
                    </button>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <div className="text-[11px] text-court-muted">
              Hiện chưa còn sân trong nhà trống vào khung giờ này. Bạn vẫn có thể tiếp tục đặt sân ngoài trời.
            </div>
          )}
        </div>
      )}

      <div className="text-[10px] text-court-muted flex flex-wrap items-center justify-between gap-1 pt-0.5">
        <span>{weather.attribution}</span>
        {weather.retrieved_at && (
          <span className="font-mono">
            {new Date(weather.retrieved_at).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })}
          </span>
        )}
      </div>
    </section>
  );
};
